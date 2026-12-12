r"""Make a 100% save (LSW2 + LSW1) in a running game, for testing while progression blockers are open.

It writes progress into the game's memory through PPSSPP's remote debugger; the game itself then saves it when you close
a shop. Nothing is copied from the disc and no save file is edited directly (PPSSPP keeps saves encrypted).

Needs: Python 3 with websocket-client (pip install websocket-client), and PPSSPP with the remote debugger on a known
port, for example started with an extra ini (see docs/TESTING_GUIDE.md):
    [General]
    RemoteDebuggerOnStartup = True
    RemoteISOPort = 45011

Usage, with the game in the Mos Eisley Cantina or Dexter's Diner (not in a menu):
    python tools/testing/make_save100.py            # write everything, then wait for you to open and close a shop
    python tools/testing/make_save100.py --check    # only report what the loaded save has
    python tools/testing/make_save100.py --port 45011

What it sets
  LSW2: the progress block of a 100% LSW2 save (levels, characters, extras, gold bricks, studs).
  LSW1: every chapter (levels 32-45, 50-52) unlocked and done in story and free play with True Jedi and all minikits,
        the bonus level (49) done, all LSW1 characters unlocked and bought, all Dexter's shop codes, hints and extras.
        The three ending records (46-48) stay as they are: they are never played and do not count.
        Minikit pickups inside the levels are not marked, so the canisters still appear for testing.
The LSW1 save arrays are found by their code (lsw1_save_defaults in the blob), so the tool works on any build whose
save code has the same shape; it stops if it cannot find them."""
import argparse, base64, json, struct, sys, time, zlib
try:
    import websocket
except ImportError:
    sys.exit("needs websocket-client: pip install websocket-client")

BASE = 0x08804000                 # module base in PPSSPP: Ghidra address + BASE
SAVE = 0x36e880                   # LSW2 SAVE block (0x408 bytes)
POINTS, TOTAL = 0x36ec50, 0x25c2e0  # SAVE+0x3d0 u16 % points, gp-0x6588 s32 % maximum (LSW2 + LSW1)
CUR_AREA, PLAYER = 0x25c4a0, 0x25c0fc
HUBS = {176: "Mos Eisley Cantina", 59: "Dexter's Diner"}
BLOB = 0x3ad700                   # our code segment (tools/inject.py LSW2_BASE)
LEVELS = range(32, 53); ENDINGS = (46, 47, 48); BONUS = 49
DONE = bytes.fromhex("01010101010a0101")   # unlocked, story, True Jedi (story / free play), all kits, 10 kits, -, -
# lsw1_save_defaults, first 40 instructions with address and jump fields masked (lui/addiu/lw/sw immediates, jal)
SIG = [0x27bd0000, 0xe7b40000, 0xafbf0000, 0xafb30000, 0xafb20000, 0xafb10000, 0xafb00000, 0x3c010000, 0x24300000,
       0x2002025, 0x24050000, 0xc000000, 0x24060000, 0x3c010000, 0x24240000, 0x24050000, 0xc000000, 0x24060000,
       0x3c010000, 0x24240000, 0x24050000, 0xc000000, 0x24060000, 0x3c010000, 0x24240000, 0x24050000, 0xc000000,
       0x24060000, 0x3c010000, 0x24240000, 0x24050000, 0xc000000, 0x24060000, 0x3c010000, 0x24240000, 0x24050000,
       0xc000000, 0x24060000, 0x3c010000, 0x24210000]
LSW2_100 = zlib.decompress(base64.b64decode(
    "eNpjYOVnZGRk4GDjYmRgYABhBjDNz8DOwMyAACAeO1CcEUkExGdGEoEAZqBefhQ+O4M8AzpgB6phw9CLqoIRbD4zih50+9gZuFHcyQxWger2GiCWRzGFHauNED8jmy8Pdj0E/GdG+BvZVRAbYRAB6nHYQhpgBAEuYAwxiLkg2CY42Kou2NVfckYxE0pv2NHpDGMXP6hwxq6XdDY2u2bGTYHbNf+GBxF2JZJtVyn/WrhdK5kCnRmhnGNS81DVMxJmn7l73S13/WeXGn8msPk1gl1uIX85XDvYIfw1Nw67XQ3Sd13zHRL7D+yhqQUE+ME0mC/AwSDFycouKAhkc7IwyTBAU9D/2f9+8lf+BCv3Z2CIACaa9BwGo1/TrzOWECX//z/j//WsDAwHlnMwaGS/y2NKlr95bqs7SM7ZOMBAIdwzxEPBUcE91I/By9XFU8HH1dORQQEEUPwJAEq/YVo="))


class Dbg:
    def __init__(self, port):
        try:
            self.ws = websocket.create_connection("ws://127.0.0.1:%d/debugger" % port, timeout=10)
        except OSError as e:
            sys.exit("cannot reach PPSSPP's debugger on port %d (%s): see docs/TESTING_GUIDE.md" % (port, e))
        self.t = 0

    def call(self, ev, **p):
        self.t += 1; t = str(self.t)
        self.ws.send(json.dumps(dict(p, event=ev, ticket=t)))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("ticket") == t:
                if m.get("event") == "error": raise RuntimeError(m.get("message"))
                return m

    def read(self, a, n):   # replacements=False: the original instructions, not the JIT's markers
        return base64.b64decode(self.call("memory.read", address=a + BASE, size=n, replacements=False)["base64"])
    def write(self, a, d): self.call("memory.write", address=a + BASE, base64=base64.b64encode(d).decode())
    def u32(self, a): return struct.unpack("<I", self.read(a, 4))[0]


def mask(w):
    op = w >> 26
    if op in (2, 3): return w & 0xfc000000
    if op in (0x0f, 0x09, 0x0d, 0x23, 0x2b, 0x21, 0x25, 0x20, 0x24, 0x29, 0x28, 0x31, 0x39): return w & 0xffff0000
    return w


def find_arrays(d):
    """lsw1_save_defaults memsets levels, area bits, unlocked, bought, free-play bits, shop words, in that order."""
    span = 0x100000; data = b"".join(d.read(BLOB + k, 0x10000) for k in range(0, span, 0x10000))
    ws = struct.unpack("<%dI" % (len(data) // 4), data); n = len(SIG); hits = []
    for i in range(len(ws) - n):
        if mask(ws[i]) == SIG[0] and all(mask(ws[i + k]) == SIG[k] for k in range(1, n)): hits.append(i)
    if len(hits) != 1: sys.exit("save code not found (%d matches): this build's save code differs; ask in the issues" % len(hits))
    hi = {}; refs = []
    for w in ws[hits[0]:hits[0] + 80]:
        op, rs, rt, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xffff
        if op == 0x0f: hi[rt] = imm << 16
        elif op == 0x09 and rs in hi: refs.append((hi[rs] + (imm - 0x10000 if imm & 0x8000 else imm)) & 0xffffffff)
    a = [r - BASE for r in refs[:6]]
    if [a[1] - a[0], a[2] - a[1], a[3] - a[2], a[4] - a[3], a[5] - a[4]] != [0x180, 0x200, 0x20, 0x20, 4]:
        sys.exit("save arrays look wrong (%s): stopping without writing" % [hex(x) for x in a])
    return dict(levels=a[0], area=a[1], unl=a[2], bought=a[3], fp=a[4], shop=a[5])


def report(d, A):
    pts = struct.unpack("<H", d.read(POINTS, 2))[0]; tot = struct.unpack("<i", d.read(TOTAL, 4))[0]
    done = sum(d.read(A["levels"] + 12 * (l - 32), 2) == b"\x01\x01" for l in LEVELS if l not in ENDINGS)
    print("%% complete: %d / %d points = %.1f%%" % (pts, tot, 100.0 * pts / tot if tot else 0))
    print("LSW1 chapters done: %d of %d; characters unlocked bits: %d; shop: %s"
          % (done, len(LEVELS) - len(ENDINGS), bin(int.from_bytes(d.read(A["unl"], 32), "little")).count("1"),
             d.read(A["shop"], 8).hex()))
    return pts, tot


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", type=int, default=45011); ap.add_argument("--check", action="store_true")
    ap.add_argument("--wait", type=int, default=600, help="seconds to wait for the shop to be closed (default 600)")
    a = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    d = Dbg(a.port)
    g = (d.call("game.status").get("game") or {})
    if g.get("id") != "ULUS10155": sys.exit("the running game is %r, not LEGO Star Wars II (ULUS10155)" % g.get("id"))
    A = find_arrays(d)
    p = d.u32(CUR_AREA); area = d.u32(p - BASE + 0x11c) if 0x08800000 <= p < 0x0a000000 else -1
    if a.check: report(d, A); return
    if area not in HUBS or d.u32(PLAYER) < 0x08800000:
        sys.exit("go to the Mos Eisley Cantina or Dexter's Diner first (now in area %d)" % area)
    d.write(SAVE, LSW2_100)
    for l in LEVELS:
        if l in ENDINGS: continue
        at = A["levels"] + 12 * (l - 32); r = bytearray(d.read(at, 12))
        if l == BONUS: r[0] = r[1] = 1
        else: r[0:8] = DONE
        d.write(at, bytes(r))
    d.write(A["unl"], b"\xff" * 32); d.write(A["bought"], b"\xff" * 32); d.write(A["fp"], b"\xff" * 4)
    d.write(A["shop"], struct.pack("<2I", 0x7fffffff, 0x03ff1fff))
    d.write(POINTS, b"\0\0")                            # the game's recount (shop close) sets it again
    print("written in %s. Now open a shop and close it again (Cantina: the shop at the bar; Diner: the waitress's spot"
          " inside the grey outline). Closing it recounts the %% and saves." % HUBS[area])
    t0 = time.time()
    while time.time() - t0 < a.wait:                    # closing a shop runs the game's own recount: points = total
        pts = struct.unpack("<H", d.read(POINTS, 2))[0]; tot = struct.unpack("<i", d.read(TOTAL, 4))[0]
        if tot and pts == tot: break
        time.sleep(0.5)
    else:
        sys.exit("the %% was not recounted in %d s: close a shop, or run again with --wait" % a.wait)
    report(d, A)
    print("recounted: 100%. The game saves now; on a new game it asks for a slot first: pick one and confirm."
          " Then quit, load the save and run this tool with --check.")


if __name__ == "__main__":
    main()
