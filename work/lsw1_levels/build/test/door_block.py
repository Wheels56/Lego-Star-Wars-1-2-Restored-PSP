"""Door collision (memory only): in an area, put player 1 0.8 in front of a door and walk at it for 2 s, on both axes and
both sides; report how far the player got past the door's plane. Also finds the door's runtime terrain-platform records
(0x38 bytes: pos +0, type +0x2c, instance +0x30) by scanning RAM for its position.
usage: python door_block.py AREA X Z [INST ...]      (env KEEP_EMU=1 leaves the emulator for experiments)"""
import os, struct, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
import check_level_end as C
lt = C.lt


def scan_records(f, x, z, insts=()):
    """runtime platform records at the door position: pos (x, *, z) floats, +0x2c type 0/1, +0x30 instance"""
    want = struct.pack('<f', x); out = []
    for base in range(0x08800000, 0x0c000000, 0x10000):
        blk = f.read(base, 0x10000); i = blk.find(want)
        while i >= 0:
            if i % 4 == 0 and i + 0x38 <= len(blk):
                px, py, pz = struct.unpack_from('<3f', blk, i)
                typ, = struct.unpack_from('<i', blk, i + 0x2c); ii, = struct.unpack_from('<h', blk, i + 0x30)
                if abs(pz - z) < 1e-3 and typ in (0, 1) and (not insts or ii in insts):
                    out.append(dict(addr=hex(base + i), pos=[round(px, 3), round(py, 3), round(pz, 3)], type=typ, inst=ii))
            i = blk.find(want, i + 1)
    return out


def push(f, x, z, axis, sign, frames=120):
    """start 0.8 before the plane on `axis` (0 x, 2 z), walk toward +sign; returns how far past the plane P1 got"""
    p = [x, 0.05, z]; p[axis] -= sign * 0.8
    f.teleport(*p, hold=0.4); f.wait_frames(10)
    best = None
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):        # find the stick direction that moves along +sign*axis
        a0 = lt.pos(f)[axis]; f.walk(sx, sy, 8); d = (lt.pos(f)[axis] - a0) * sign
        f.teleport(*p, hold=0.2); f.wait_frames(5)
        if best is None or d > best[0]: best = (d, sx, sy)
    f.stick(best[1], best[2]); f.wait_frames(frames); f.stick(0, 0)
    return round((lt.pos(f)[axis] - (x, 0, z)[axis]) * sign, 3)


if __name__ == '__main__':
    name, x, z = sys.argv[1].lower(), float(sys.argv[2]), float(sys.argv[3]); insts = [int(a) for a in sys.argv[4:]]
    aid = C.AREA[name]['id']
    f = C.start()
    f.write_u32(lt.NEXT_LEVEL, aid); print('loaded', lt.wait_area(f, aid, 150, presses_max=0), flush=True); f.wait_frames(120)
    print('records', json.dumps(scan_records(f, x, z, insts)), flush=True)
    for axis in (0, 2):
        for sign in (1, -1):
            print('axis', 'xz'[axis // 2], 'dir', sign, 'past plane by', push(f, x, z, axis, sign), flush=True)
    recs = [int(r['addr'], 16) for r in scan_records(f, x, z, insts)]
    for what, off, fmt, val in (('type -1', 0x2c, '<i', -1), ('type 2', 0x2c, '<i', 2), ('y -100', 4, '<f', None)):   # EXPERIMENT=1
        if not os.environ.get('EXPERIMENT') or not recs: break
        old = [f.read(r + off, 4) for r in recs]
        for r, o in zip(recs, old): f.write(r + off, struct.pack(fmt, val if val is not None else struct.unpack('<f', o)[0] - 100.0))
        f.wait_frames(10)
        print('with', what, 'x+ past by', push(f, x, z, 0, 1), 'x- past by', push(f, x, z, 0, -1), flush=True)
        for r, o in zip(recs, old): f.write(r + off, o)
    if not os.environ.get('KEEP_EMU'): __import__('killmine').killmine()
