"""LSW1 door-trigger check (memory + teleport only, no presses): area, door, pad.
P1 is teleported onto one pad and the partner into the same room; the partner AI must walk onto the other pad (jedi.scp: PlayerOnDoorTrigger ->
GoToDoorTrigger) and the door must unlock/open. Prints pad +0x24 states, door +0x8b (locked bit 2) / +0x24.
usage: check_doortrig.py [area door pad [time]]  (default negotiations_a mini_door1 mini_pad_1 40)"""
import os, sys, time, struct
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
import check_level_end as C
lt = C.lt
area, door, pad = (sys.argv[1:4] if len(sys.argv) > 3 else ('negotiations_a', 'mini_door1', 'mini_pad_1'))
limit = float(sys.argv[4]) if len(sys.argv) > 4 else 40
def gizmo(f, name):
    a = f.read_u32(lt.CUR_AREA); arr = f.read_u32(a + 0x250); n = f.read_u32(a + 0x1cc)
    for k in range(min(n, 500)):
        g = f.read_u32(arr + 4 * k)
        if C.cstr(f, g, 32).lower() == name.lower(): return g
def gpos(f, g):
    sub = f.read_u32(g + 0x20)
    return [f.read_f32(g + 0x10 + 4 * i) for i in range(3)], sub
f = C.start()
aid = C.AREA[area]['id']; f.write_u32(lt.NEXT_LEVEL, aid)
print('reached', lt.wait_area(f, aid, 150, presses_max=0)); f.wait_frames(90)
d = gizmo(f, door); p = gizmo(f, pad)
print('door', hex(d or 0), 'pad', hex(p or 0))
if not d or not p: print('RESULT: FAIL (gizmo missing)'); sys.exit(1)
st = lambda g: (f.read_u32(g + 0x24), (f.read_u32(g + 0x88) >> 24) & 0xff)
pos, sub = gpos(f, p); print('pad pos', [round(x, 2) for x in pos], 'sub', hex(sub), 'door', st(d), 'pad', st(p))
# the partner into the pad's room as well (it cannot follow through a locked door, e.g. Negotiations A's C3PO_door_02),
# 1.5 behind the pad, then P1 onto the pad
c2 = f.read_u32(0x2498dc + 4)
if c2 > 0x08800000:
    for n_, v_ in enumerate((pos[0], pos[1] + 0.05, pos[2] - 1.5)): f.write_u32(c2 + 0x6c + 4 * n_, struct.unpack('<I', struct.pack('<f', v_))[0])
f.teleport(pos[0], pos[1] + 0.05, pos[2], hold=0.3)    # once: P1 stands on the pad as a player would (re-teleporting
t0 = time.time(); ok = False                            # every second lifted him off: the pad never got past state 1)
others = [g for g in (gizmo(f, pad[:-1] + c) for c in 'abcdef12' if pad[:-1] + c != pad) if g]
while time.time() - t0 < limit:
    print('t=%2d door %s pad %s P1 %s others %s' % (time.time() - t0, st(d), st(p), lt.pos(f), [st(g)[0] for g in others]), flush=True)
    if st(d)[0] != 0 or not (st(d)[1] & 2): ok = True; break
    time.sleep(1)
__import__('killmine').killmine()
print('RESULT:', 'PASS' if ok else 'FAIL')
