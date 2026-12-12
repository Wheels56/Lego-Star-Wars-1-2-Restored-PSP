"""Door collision follows the door (lsw1_obsfx.c doorcol_frame), memory only, Negotiations A:
  1. the locked protocol door C3PO_door_02 (0.48, 2.21) blocks the player from both sides (walking, not teleporting);
  2. the first door door_03 (0.48, -2.21) opens on approach and the player walks through it.
PASS when both hold. usage: python door_states.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
import check_level_end as C
from door_block import push
lt = C.lt


def walk_through(f, x, z0, z1, secs=4):
    """start at (x, z0), walk toward z1 for `secs` emulated seconds; returns the z reached"""
    sign = 1 if z1 > z0 else -1
    f.teleport(x, 0.05, z0, hold=0.4); f.wait_frames(20)
    best = None
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        a = lt.pos(f)[2]; f.walk(sx, sy, 8); d = (lt.pos(f)[2] - a) * sign
        f.teleport(x, 0.05, z0, hold=0.2); f.wait_frames(5)
        if best is None or d > best[0]: best = (d, sx, sy)
    f.stick(best[1], best[2]); f.wait_frames(60 * secs); f.stick(0, 0)
    return lt.pos(f)[2]


if __name__ == '__main__':
    f = C.start(); aid = C.AREA['negotiations_a']['id']
    S = {l.split()[1]: int(l.split()[0], 16) for l in open(os.path.join(C.ROOT, 'work', 'inject', 'out_lsw1', 'blob_symbols.txt')) if len(l.split()) == 2}
    f.write_u32(S['from_diner'], next(l['id'] for l in C.man['levels'] if aid in l['areas']))   # a story chapter: LSW1's frame code runs
    f.write_u32(lt.NEXT_LEVEL, aid); print('loaded', lt.wait_area(f, aid, 150, presses_max=0), flush=True); f.wait_frames(120)
    locked = [push(f, 0.48, 2.21, 0, 1), push(f, 0.48, 2.21, 0, -1)]
    print('locked door: past its plane by', locked, flush=True)
    z = walk_through(f, 0.48, -0.8, -4.0)
    print('first door: walked from z -0.8 to', round(z, 2), '(door at -2.21)', flush=True)
    ok = max(locked) < 0.1 and z < -2.6
    print('RESULT', 'PASS' if ok else 'FAIL', flush=True)
    if not os.environ.get('KEEP_EMU'): __import__('killmine').killmine()
