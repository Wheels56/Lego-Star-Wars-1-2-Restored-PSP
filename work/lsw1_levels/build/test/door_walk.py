"""Walk player 1 through a doorway with the stick, re-measuring the stick-to-world mapping as it goes (the camera turns at
doorways: a fixed mapping walks the player back). Negotiations A: the locked C3PO_door_02 must stop the player; the first
door door_03, once open, must let the player through. usage: python door_walk.py   (LT_PORT selects the worker)"""
import os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
import check_level_end as C
lt = C.lt


def probe(f):
    """world (dx, dz) per unit stick x and stick y from where the player stands (two short nudges, then back)"""
    m = []
    for sx, sy in ((1, 0), (0, 1)):
        a = lt.pos(f); f.stick(sx, sy); f.wait_frames(6); f.stick(0, 0); f.wait_frames(2); b = lt.pos(f)
        m.append((b[0] - a[0], b[2] - a[2]))
        f.teleport(*a, hold=0.05); f.wait_frames(2)
    return m


def walk(f, start, goal, frames=720):
    f.teleport(*start, hold=0.3); f.wait_frames(5)
    m = None; best = None
    for k in range(frames // 4):
        if k % 6 == 0: m = probe(f)
        (ax, az), (bx, bz) = m; det = ax * bz - bx * az
        p = lt.pos(f); dx, dz = goal[0] - p[0], goal[1] - p[2]
        if dx * dx + dz * dz < 0.01 or abs(det) < 1e-6: break
        sx = (dx * bz - bx * dz) / det; sy = (ax * dz - dx * az) / det; n = max(abs(sx), abs(sy)) or 1
        f.stick(sx / n, sy / n); f.wait_frames(4)
    f.stick(0, 0)
    return lt.pos(f)


if __name__ == '__main__':
    f = C.start(); aid = C.AREA['negotiations_a']['id']
    S = {l.split()[1]: int(l.split()[0], 16) for l in open(os.path.join(C.ROOT, 'work', 'inject', 'out_lsw1', 'blob_symbols.txt')) if len(l.split()) == 2}
    f.write_u32(S['from_diner'], next(l['id'] for l in C.man['levels'] if aid in l['areas']))
    f.write_u32(lt.NEXT_LEVEL, aid); print('loaded', lt.wait_area(f, aid, 300, presses_max=0), flush=True); f.wait_frames(120)
    a = walk(f, (0.48, 0.05, 1.3), (0.48, 3.4))
    print('locked door C3PO_door_02 (plane z 2.21): walked from z 1.30 toward 3.40, stopped at', a, flush=True)
    area = f.read_u32(lt.CUR_AREA); disp = f.read_u32(f.read_u32(area + 0x144) + 0x1b8); sp = f.read_u32(disp + 0x70); rec = None
    for k in range(f.read_u32(disp + 0x6c)):
        if C.cstr(f, f.read_u32(sp + k * 0xd0 + 0xb4)).lower() == 'door_03a': rec = f.read_u32(sp + k * 0xd0 + 0xc4)
    t = 0.0
    for k in range(40):
        f.teleport(0.48, 0.05, -1.6, hold=0.1); f.wait_frames(6)
        t = struct.unpack('<f', f.read(rec + 0x4c, 4))[0]
        if t > 30: break
    b = walk(f, (0.48, 0.05, -1.3), (0.48, -3.4))
    print('open door door_03 (anim %.0f, plane z -2.21): walked from z -1.30 toward -3.40, now at' % t, b, flush=True)
    ok = a[2] < 2.21 - 0.05 and b[2] < -2.21 - 0.3
    print('RESULT', 'PASS' if ok else 'FAIL', flush=True)
    if not os.environ.get('KEEP_EMU'): __import__('killmine').killmine()
