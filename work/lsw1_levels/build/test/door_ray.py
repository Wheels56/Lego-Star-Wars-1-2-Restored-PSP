"""Door collision by the engine's own ray test (0x65714 = LSW1 0x19ce50) through the lsw1_test_ray mailbox (lsw1_flow.c):
no walking, so the camera cannot turn the player around. Calibrated on Negotiations A against door_walk.py: the shut
locked C3PO_door_02 and the shut door_03 block, door_03 once open lets the ray through.
usage: python door_ray.py            (LT_PORT selects the worker)
       import door_ray; door_ray.ray(f, from_xyz, ray_xyz, radius) -> (hit, length along the ray)"""
import os, struct, sys, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
import check_level_end as C
lt = C.lt


def ray(f, frm, vec, r=0.15):
    """symbols of the build the emulator was started with (fast.sym), not the current blob_symbols.txt"""
    f.write(f.sym('lsw1_test_ray'), struct.pack('<8f', frm[0], frm[1], frm[2], r, vec[0], vec[1], vec[2], 0.0))
    f.write_u32(f.sym('lsw1_test_ray_req'), 1)
    for _ in range(60):
        f.wait_frames(1); q = f.read_u32(f.sym('lsw1_test_ray_req'))
        if q in (2, 3): break
    else: raise RuntimeError('ray request not served')
    v = struct.unpack('<3f', f.read(f.sym('lsw1_test_ray') + 16, 12))
    return q == 2, round(math.sqrt(sum(x * x for x in v)), 3)


START_SPLINE = 0x2531dc      # GAMEL1V_start_spline: the entry door's spline name (game_syms_vehicle.txt)
ENTRY = {'kamino_c': 'door11in'}   # its first door (door10in) leads on to Kamino_D: a warp without a door starts there


def load(f, name):
    aid = C.AREA[name]['id']
    f.write_u32(f.sym('from_diner'), next(l['id'] for l in C.man['levels'] if aid in l['areas']))
    if name in ENTRY: f.write(START_SPLINE, ENTRY[name].encode() + b'\0')
    f.write_u32(lt.NEXT_LEVEL, aid); ok = lt.wait_area(f, aid, 300, presses_max=0); f.wait_frames(120)
    return ok and lt.area(f) == aid


if __name__ == '__main__':
    f = C.start(); print('loaded', load(f, 'negotiations_a'), flush=True)
    # park the players away from both doors (door_03 opens when someone comes near)
    f.teleport(-4.0, 0.05, 0.0, hold=0.3); f.wait_frames(30)
    res = {}
    res['open_space'] = ray(f, (0.48, 0.25, 1.0), (0.0, 0.0, -2.0))      # the corridor between the two doors
    res['C3PO_door_02_shut'] = ray(f, (0.48, 0.25, 1.3), (0.0, 0.0, 2.1))
    res['door_03_shut'] = ray(f, (0.48, 0.25, -1.3), (0.0, 0.0, -2.1))
    area = f.read_u32(lt.CUR_AREA); disp = f.read_u32(f.read_u32(area + 0x144) + 0x1b8); sp = f.read_u32(disp + 0x70); rec = None
    for k in range(f.read_u32(disp + 0x6c)):
        if C.cstr(f, f.read_u32(sp + k * 0xd0 + 0xb4)).lower() == 'door_03a': rec = f.read_u32(sp + k * 0xd0 + 0xc4)
    if rec is None: raise SystemExit('door_03a not found')
    t = 0.0
    for k in range(40):
        f.teleport(0.48, 0.05, -1.6, hold=0.1); f.wait_frames(6)
        t = struct.unpack('<f', f.read(rec + 0x4c, 4))[0]
        if t > 60: break
    f.wait_frames(30); t = struct.unpack('<f', f.read(rec + 0x4c, 4))[0]
    f.teleport(0.48, 0.05, 0.5, hold=0.2)
    res['door_03_open'] = ray(f, (0.48, 0.25, -1.3), (0.0, 0.0, -2.1))
    for k, v in res.items(): print(k, 'hit' if v[0] else 'clear', 'at', v[1], flush=True)
    print('door_03 anim', round(t, 1), flush=True)
    ok = (not res['open_space'][0] and res['C3PO_door_02_shut'][0] and res['door_03_shut'][0] and not res['door_03_open'][0])
    print('RESULT', 'PASS' if ok else 'FAIL', flush=True)
    if not os.environ.get('KEEP_EMU'): __import__('killmine').killmine()
