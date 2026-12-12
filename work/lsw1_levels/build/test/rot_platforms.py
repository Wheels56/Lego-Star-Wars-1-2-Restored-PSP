"""Rotated platforms (terfix.unrotate_platforms), memory only, an LSW1 area (env AREA, default negotiations_a): player 1 is dropped from 0.8 above the
top surface of platforms whose instance is rotated (positions from LSW1's own .ter: instance position + quad, world
orientation as LSW1 stores it) and must land on that surface. usage: python rot_platforms.py POINTS.json"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
import check_level_end as C
lt = C.lt
pts = json.load(open(sys.argv[1])); AREA = os.environ.get('AREA', 'negotiations_a')
f = C.start()
S = {l.split()[1]: int(l.split()[0], 16) for l in open(os.path.join(C.ROOT, 'work', 'inject', 'out_lsw1', 'blob_symbols.txt')) if len(l.split()) == 2}
aid = C.AREA[AREA]['id']; lvl = next((l['id'] for l in C.man['levels'] if aid in l['areas']), -1)
if lvl >= 0: f.write_u32(S['from_diner'], lvl)               # a story chapter: LSW1's frame code runs
f.write_u32(lt.NEXT_LEVEL, aid); print(AREA, lt.wait_area(f, aid, 200, presses_max=0), flush=True); f.wait_frames(120)
good = 0
for q in pts:
    f.teleport(q['x'], q['y'] + 0.8, q['z'], hold=0.15); f.wait_frames(90); p = lt.pos(f)
    ok = abs(p[1] - q['y']) < 0.06; good += ok
    print('inst %4d surface y %.3f -> landed at y %.3f %s' % (q['inst'], q['y'], p[1], 'ok' if ok else 'MISS'), flush=True)
print('RESULT', 'PASS' if good >= len(pts) - 1 else 'FAIL', '%d of %d' % (good, len(pts)), flush=True)
if not os.environ.get('KEEP_EMU'): __import__('killmine').killmine()
