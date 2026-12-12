"""Factory_B's conveyor (LSW1 cut 51 ep2_droidfactory_conveyor, an in-game cut started at every area (re)start):
the cut runs while the player keeps control, a player standing on a belt (surface type 28 / 29, char +0x295) drifts
in x once the cut is past 32, and a stop request (l1p_fb_conveyor = 1, what the stop_conveyor gadget's activation
sets; the gadget itself needs R4 at its panel) stops it: state 2 with the cut time held once it passes 20, and the
belt no longer pushes. usage: python fb_conveyor.py   (LT_PORT selects the worker)"""
import os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
import check_level_end as C
from door_ray import load
lt = C.lt


def cut_inst(f, name):
    ar = f.read_u32(lt.CUR_AREA)
    for i in range(min(f.read_u32(ar + 0x10a8), 40)):
        r = ar + 0x8a8 + i * 0x100
        if f.read(r + 8, 48).split(b'\0')[0] == name: return f.read_u32(r + 4)


if __name__ == '__main__':
    f = C.start(); print('loaded', load(f, 'factory_b'), flush=True); f.wait_frames(60)
    inst = cut_inst(f, b'ep2_droidfactory_conveyor')
    if not inst: print('RESULT FAIL (no conveyor cut)', flush=True); __import__('killmine').killmine(); raise SystemExit(1)
    t = lambda: struct.unpack('<f', f.read(inst + 0x90, 4))[0]
    t0 = t(); f.wait_frames(60); t1 = t()
    running = (f.read_u32(inst + 0x88) & 2) != 0 and t1 != t0
    print('conveyor cut running', running, round(t0, 2), '->', round(t1, 2), flush=True)
    p1 = f.read_u32(0x2498dc)
    belt = None
    for x10 in range(20, 190, 10):
        for z10 in (-95, -100, -104, -108, -112, -116):
            f.teleport(x10 / 10, -0.5, z10 / 10, hold=0.05); f.wait_frames(8)
            if f.read(p1 + 0x295, 1)[0] in (28, 29): belt = (x10 / 10, z10 / 10); break
        if belt: break
    print('belt at', belt, flush=True)
    drift_on = drift_off = None
    if belt:
        for _ in range(600):                                # until the cut is past 32 (the push starts there), at most ~100 s
            if 32.0 <= t() <= 150.0: break
            f.wait_frames(10)
        f.teleport(belt[0], -0.5, belt[1], hold=0.1); f.wait_frames(4); a = lt.pos(f); f.wait_frames(60); b = lt.pos(f)
        drift_on = round(b[0] - a[0], 3)
    conv = lambda: f.read_u32(f.sym('l1p_fb_conveyor'))
    f.write_u32(f.sym('l1p_fb_conveyor'), 1)
    for k in range(200):
        f.wait_frames(10)
        if conv() == 2: break
    held = t(); f.wait_frames(60)
    print('conveyor state', conv(), 'cut time held', round(held, 2), '->', round(t(), 2), flush=True)
    if belt:
        f.teleport(belt[0], -0.5, belt[1], hold=0.1); f.wait_frames(4); a = lt.pos(f); f.wait_frames(60); b = lt.pos(f)
        drift_off = round(b[0] - a[0], 3)
    print('belt drift on', drift_on, 'off', drift_off, flush=True)
    ok = running and conv() == 2 and abs(t() - held) < 0.01 and (belt is None or (drift_on is not None and abs(drift_on) > 0.05 and abs(drift_off) < 0.02))
    print('checks: running', running, 'state', conv(), 'time', round(t(), 2), 'held', round(held, 2), flush=True)
    print('RESULT', 'PASS' if ok else 'FAIL', flush=True)
    __import__('killmine').killmine()
