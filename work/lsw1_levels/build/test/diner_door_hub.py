"""Diner as the hub (lsw1_flow.c lsw1_hubnum_frame: once loaded the Diner reports the hub's level number 28; the
per-frame door detection calls 0xf53d8 / 0xf5548 see its own number, lsw1_realnum_pre/post).
Run with an emulator already in the Diner (e.g. KEEP_EMU=1 crash_neg_diner.py, which leaves P1 at Negotiations' door).
Checks: the Diner reports the hub's number between frames' door calls; walking into
door_to_E1_01 with the stick registers the door (chapter-menu level = Negotiations); Story (cross) loads a level area.
The hub HUD and studs going to the saved total were checked by the owner in play (2026-12-11).
usage: python diner_door_hub.py [PORT]   (env HUB=0: A/B with the change off, lsw1_diner_hub = 0)"""
import json, os, struct, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'harness'))
from fast import Fast
import play
CUR_AREA, NEXT, HUB_LEVEL = 0x25c4a0, 0x25c420, 0x25e0d0
f = Fast.attach(int(sys.argv[1]) if len(sys.argv) > 1 else 45011)
S = {l.split()[1]: int(l.split()[0], 16) for l in open(os.path.join(ROOT, 'work', 'inject', 'out_lsw1', 'blob_symbols.txt')) if len(l.split()) == 2}
man = json.load(open(os.path.join(ROOT, 'work', 'lsw1_levels', 'build', 'manifest.json')))
NEG = next(l['id'] for l in man['levels'] if l['code'] == 'e1_01')
area = lambda: f.read_u32(f.read_u32(CUR_AREA) + 0x11c)
lvlno = lambda: f.read_u32(f.read_u32(CUR_AREA) + 0x120)
HUB = os.environ.get('HUB', '1') == '1'
if not HUB: f.write_u32(S['lsw1_diner_hub'], 0); print('A/B: change off')
ok = True
def check(name, cond, extra=''):
    global ok
    ok &= bool(cond); print('%-52s %s %s' % (name, 'ok' if cond else 'FAIL', extra), flush=True)
check('in the Diner', area() == 59, 'area %d' % area())
seen = {lvlno() for _ in range(20) if f.wait_frames(3) is None}
check('the Diner reports the hub level number (28)', seen == {28} or not HUB, 'seen %s' % sorted(seen))
a = f.read_u32(CUR_AREA); arr, n = f.read_u32(a + 0x1c0), f.read_u32(a + 0x1c4)
door = next((struct.unpack_from('<3f', f.read(arr + 0xa0 * k + 0x64, 12)) for k in range(n)
             if f.read(arr + 0xa0 * k, 32).split(b'\0')[0].lower() == b'door_to_e1_01'), None)
check('door_to_E1_01 found', door is not None, str(door and [round(v, 2) for v in door]))
bot = play.Bot(f)
f.write_u32(HUB_LEVEL, 0xffffffff)
bot.steer(door[0], door[2] - 0.8, tol=0.15, frames=180); f.wait_frames(20)        # out of the door, then into it
bot.steer(door[0], door[2], tol=0.12, frames=240)
t0 = time.time()
while time.time() - t0 < 20 and f.read_u32(HUB_LEVEL) != NEG: f.wait_frames(10)
# 0x25e0d0 is not always written by the time the menu is up (it read -1 while Story then loaded Negotiations): information
# only; the door is proven by what Story loads below
print('  chapter-menu level %d (Negotiations %d), P1 %s' % (f.read_u32(HUB_LEVEL), NEG, [round(v, 2) for v in (bot.pos() or ())]), flush=True)
for k in range(6):                                                            # Story: the menu's first entry
    if area() != 59 or f.read_u32(NEXT) != 0xffffffff: break
    f.wait_frames(60); f.press('cross')
t0 = time.time()
while time.time() - t0 < 150 and (area() == 59 or f.read_u32(NEXT) != 0xffffffff): f.wait_frames(30)
f.wait_frames(120)
NEG_AREAS = next(l['areas'] for l in man['levels'] if l['id'] == NEG)
check('Story loads a Negotiations area (the door of E1_01)', area() in NEG_AREAS and f.read_u32(NEXT) == 0xffffffff,
      'area %d (Negotiations areas %s)' % (area(), NEG_AREAS))
check('the level area keeps its own level number', lvlno() != 28, 'level no. %d' % lvlno())
print('RESULT', 'PASS' if ok else 'FAIL', flush=True)
