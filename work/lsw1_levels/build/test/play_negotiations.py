"""Play-test (no teleports, no position writes): Negotiations A from its start to TC-14's ring room, walking with the
stick on routes planned on the level's AI graph (.ai2 LevelPath) (tools/harness/play.py). The level is entered as a story chapter from
the Diner. Reports each walk (reached, frames, stuck events) and fails on any memory fault (strict-memory emulator).
usage: python play_negotiations.py"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
import check_level_end as C
import play
lt = C.lt
f = C.start(); aid = C.AREA['negotiations_a']['id']
S = {l.split()[1]: int(l.split()[0], 16) for l in open(os.path.join(C.ROOT, 'work', 'inject', 'out_lsw1', 'blob_symbols.txt')) if len(l.split()) == 2}
f.write_u32(S['from_diner'], next(l['id'] for l in C.man['levels'] if aid in l['areas']))
f.write_u32(lt.NEXT_LEVEL, aid); print('loaded', lt.wait_area(f, aid, 200, presses_max=0), flush=True); f.wait_frames(120)
bot = play.Bot(f, play.GraphNav.for_area('negotiations_a'))   # the level's AI route graph
print('start', bot.pos(), flush=True)
ok = True
for name, (x, z) in (('out of the start room to the junction', (0.47, -0.01)), ('along the hallway', (6.88, 0.0)),
                     ('south corridor', (6.87, -5.14)), ("to TC-14's room", (6.86, -8.36))):
    r = bot.walk_to(x, z); ok &= r['reached']
    print(name, json.dumps(r), flush=True)
print('stuck events', [e for e in bot.trace if e.get('ev') == 'stuck'][:5])
print('RESULT', 'PASS' if ok else 'FAIL', flush=True)
if not os.environ.get('KEEP_EMU'): __import__('killmine').killmine()
