"""Diner studs go to the saved total, as in the Cantina (lsw1_flow.c lsw1_hubnum_frame / lsw1_realnum_*).
Run with an emulator in the Diner (KEEP_EMU=1 crash_neg_diner.py). A stud of the area's level stud list (area +0x10d8,
0x34-byte records: position +0, active +0x2e, type +0x32; count +0x1100) is placed at player 1's feet and made
active; the player picks it up by standing on it. PASS when the saved total (SAVE +0x3cc) rises (it is counted up
over a few seconds, so the test waits 7 s). env HUB=0: A/B with
the change off (the stud then counts for the level: the saved total must not rise).
usage: python diner_stud_hub.py [PORT]"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'harness'))
from fast import Fast
f = Fast.attach(int(sys.argv[1]) if len(sys.argv) > 1 else 45011)
S = {l.split()[1]: int(l.split()[0], 16) for l in open(os.path.join(ROOT, 'work', 'inject', 'out_lsw1', 'blob_symbols.txt')) if len(l.split()) == 2}
HUB = os.environ.get('HUB', '1') == '1'
if not HUB:
    f.write_u32(S['lsw1_diner_hub'], 0); a = f.read_u32(0x25c4a0); real = f.read_u32(S['hub_real'])
    if real != 0xffffffff: f.write_u32(a + 0x120, real)
    f.wait_frames(10)
SAVE = 0x08804000 + 0x36ec4c
a = f.read_u32(0x25c4a0); lst, n = f.read_u32(a + 0x10d8), f.read_u32(a + 0x1100)
print('area', f.read_u32(a + 0x11c), 'level no.', f.read_u32(a + 0x120), 'stud list', hex(lst), 'count', n)
if not lst or not n: print('RESULT: SKIP (no stud records in this area)'); sys.exit(2)
c = f.read_u32(0x25c0fc); pos = struct.unpack('<3f', f.read(c + 0x6c, 12))
rec = lst; before = f.read_u32(SAVE)
f.write(rec, struct.pack('<3f', pos[0], pos[1] + 0.05, pos[2])); f.write(rec + 0x32, b'\0'); f.write(rec + 0x2e, b'\x01')
for k in range(30):
    f.wait_frames(6)
    if not f.read(rec + 0x2e, 1)[0]: break
f.wait_frames(420)                                        # the hub HUD counts the total up over a few seconds
after = f.read_u32(SAVE); taken = not f.read(rec + 0x2e, 1)[0]
print('stud taken', taken, 'saved total', before, '->', after)
ok = taken and ((after > before) if HUB else (after == before))
print('RESULT', 'PASS' if ok else 'FAIL', '(hub on: total must rise)' if HUB else '(A/B, hub off: total must not rise)')
