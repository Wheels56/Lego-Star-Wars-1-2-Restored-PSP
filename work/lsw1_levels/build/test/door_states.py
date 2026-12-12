"""Door collision follows the door (lsw1_obsfx.c doorcol_frame + the door platforms kept), memory only, Negotiations A.
Player 1 is steered (camera-independent: the stick-to-world mapping is measured first and the stick re-aimed every few
frames) straight at a point beyond each doorway's centre:
  1. the locked protocol door C3PO_door_02 (0.48, 2.21, passage along z): the player must stay in front of it;
     and a player put inside the shut door is pushed out of it;
  2. the first door door_03 (0.48, -2.21): once it has opened (a player near it), standing in its doorway is allowed.
PASS when both hold. usage: python door_states.py"""
import os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
import check_level_end as C
lt = C.lt


def calibrate(f, at):
    """world (dx, dz) per unit stick x and stick y, measured from `at`"""
    m = []
    for sx, sy in ((1, 0), (0, 1)):
        f.teleport(*at, hold=0.3); f.wait_frames(5); a = lt.pos(f)
        f.walk(sx, sy, 10); b = lt.pos(f); m.append((b[0] - a[0], b[2] - a[2]))
    return m


def steer(f, start, goal, frames=300, m=None):
    """walk from start toward goal (x, z), re-aiming every 4 frames; returns the final position"""
    m = m or calibrate(f, start)
    (ax, az), (bx, bz) = m; det = ax * bz - bx * az
    f.teleport(*start, hold=0.3); f.wait_frames(5)
    for k in range(frames // 4):
        p = lt.pos(f); dx, dz = goal[0] - p[0], goal[1] - p[2]
        if dx * dx + dz * dz < 0.01: break
        sx = (dx * bz - bx * dz) / det; sy = (ax * dz - dx * az) / det; n = max(abs(sx), abs(sy)) or 1
        f.stick(sx / n, sy / n); f.wait_frames(4)
    f.stick(0, 0)
    return lt.pos(f)


if __name__ == '__main__':
    f = C.start(); aid = C.AREA['negotiations_a']['id']
    S = {l.split()[1]: int(l.split()[0], 16) for l in open(os.path.join(C.ROOT, 'work', 'inject', 'out_lsw1', 'blob_symbols.txt')) if len(l.split()) == 2}
    f.write_u32(S['from_diner'], next(l['id'] for l in C.man['levels'] if aid in l['areas']))   # a story chapter: LSW1's frame code runs
    f.write_u32(lt.NEXT_LEVEL, aid); print('loaded', lt.wait_area(f, aid, 150, presses_max=0), flush=True); f.wait_frames(120)
    a = steer(f, (0.48, 0.05, 1.3), (0.48, 3.4))
    print('locked door (plane z 2.21): steered from z 1.30 toward 3.40, stopped at', a, flush=True)
    # inside the shut locked door: pushed out of its slab
    f.teleport(0.48, 0.05, 2.21, hold=0.2); f.wait_frames(10); c = lt.pos(f)
    print('teleported into the shut locked door, now at', c, flush=True)
    # the first door opens for a player near it; once open, standing in the doorway is allowed
    rec = None
    area = f.read_u32(lt.CUR_AREA); disp = f.read_u32(f.read_u32(area + 0x144) + 0x1b8); sp = f.read_u32(disp + 0x70)
    for k in range(f.read_u32(disp + 0x6c)):
        if C.cstr(f, f.read_u32(sp + k * 0xd0 + 0xb4)).lower() == 'door_03a': rec = f.read_u32(sp + k * 0xd0 + 0xc4)
    t = 0.0
    for k in range(40):
        f.teleport(0.48, 0.05, -1.6, hold=0.1); f.wait_frames(6)
        t = struct.unpack('<f', f.read(rec + 0x4c, 4))[0]
        if t > 8: break
    f.teleport(0.48, 0.05, -2.21, hold=0.2); f.wait_frames(10); b = lt.pos(f)
    print('first door anim time %.1f; teleported into its doorway, now at' % t, b, flush=True)
    ok = a[2] < 2.21 - 0.05 and abs(c[2] - 2.21) > 0.2 and t > 8 and abs(b[2] + 2.21) < 0.1
    print('RESULT', 'PASS' if ok else 'FAIL', flush=True)
    if not os.environ.get('KEEP_EMU'): __import__('killmine').killmine()
