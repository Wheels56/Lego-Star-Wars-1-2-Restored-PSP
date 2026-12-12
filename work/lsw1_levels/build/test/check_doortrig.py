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
_gz = {}
def gizmo(f, name):                                     # the area's gizmo names read once (one request per gizmo, not per lookup)
    if not _gz:
        a = f.read_u32(lt.CUR_AREA); arr = f.read_u32(a + 0x250); n = min(f.read_u32(a + 0x1cc), 500)
        for g in struct.unpack('<%dI' % n, f.read(arr, 4 * n)): _gz.setdefault(C.cstr(f, g, 32).lower(), g)
    return _gz.get(name.lower())
def gpos(f, g):
    sub = f.read_u32(g + 0x20)
    return [f.read_f32(g + 0x10 + 4 * i) for i in range(3)], sub
f = C.start()
aid = C.AREA[area]['id']; f.write_u32(lt.NEXT_LEVEL, aid)
print('reached', lt.wait_area(f, aid, 150, presses_max=0)); f.wait_frames(int(os.environ.get('DT_SETTLE', '90')))   # DT_SETTLE: frames before the teleport (Retake_B places P1 late)
d = gizmo(f, door); p = gizmo(f, pad)
print('door', hex(d or 0), 'pad', hex(p or 0))
if not d or not p: print('RESULT: FAIL (gizmo missing)'); sys.exit(1)
st = lambda g: (f.read_u32(g + 0x24), (f.read_u32(g + 0x88) >> 24) & 0xff)
if os.environ.get('DT_CLEAR') == '1':                 # test assist: the enemies are beaten first, as a player would (hp 0)
    base_ = f.read_u32(C.CHARS); n_ = f.read_u32(C.NCHARS); k_ = 0
    for i_ in range(min(n_, 64)):
        c_ = base_ + i_ * C.CSTRIDE
        if f.read_u32(c_ + 0x208) & 1:                 # out of play: live bit off, moved far below (hp 0 alone left them
            f.write_u32(c_ + 0x20c, f.read_u32(c_ + 0x20c) & ~1)   # counted as enemies: the party stayed in GenericDefend)
            for o_ in (0x6c, 0x90, 0x9c, 0xa8): f.write(c_ + o_, struct.pack('<3f', 0.0, -500.0, 0.0))
            k_ += 1
    f.wait_frames(240); print('enemies cleared', k_)
if os.environ.get('DT_PRE'):                          # first into a trigger area at x,y,z (Kashyyyk_A: "Order66" plays its cut and
    x_, y_, z_ = (float(v) for v in os.environ['DT_PRE'].split(','))   # makes the clone guards killable), then the cut is waited out
    f.teleport(x_, y_ + 0.1, z_, hold=0.5); t_ = time.time(); seen_ = False
    while time.time() - t_ < 120:
        cut_ = f.read_u32(0x25dec8)
        if cut_: seen_ = True
        elif seen_: break
        f.wait_frames(30)
    f.wait_frames(120); print('pre area', os.environ['DT_PRE'], 'cut seen', seen_, round(time.time() - t_), 's', flush=True)
if os.environ.get('DT_KILL_TYPES'):                   # test assist: these character types beaten (hp 0), e.g. Kashyyyk_A's clone guards
    kt_ = {int(x) for x in os.environ['DT_KILL_TYPES'].split(',')}; base_ = f.read_u32(C.CHARS); n_ = f.read_u32(C.NCHARS); k_ = 0
    for i_ in range(min(n_, 64)):
        c_ = base_ + i_ * C.CSTRIDE
        if (f.read_u32(c_ + 0xf20) >> 16) & 0xffff not in kt_: continue
        for _ in range(12):                            # real hits through the engine's damage call (lsw1_flow.c test hook)
            if f.read(c_ + 0x29b, 1)[0] or not f.read(c_ + 0xf35, 1)[0]: break
            f.write(c_ + 0xed0, struct.pack('<f', 0.0))   # its invulnerability after the last hit
            f.write_u32(f.sym('lsw1_test_hit_by'), f.read_u32(0x2498dc)); f.write_u32(f.sym('lsw1_test_hit'), c_); f.wait_frames(12)
        if os.environ.get('DT_DEBUG'): print('   hit', hex(c_), 'hp', f.read(c_ + 0xf35, 1)[0], 'dead', f.read(c_ + 0x29b, 1)[0], 'hook', f.read_u32(f.sym('lsw1_test_hit')), flush=True)
        k_ += bool(f.read(c_ + 0x29b, 1)[0] or not f.read(c_ + 0xf35, 1)[0])
    f.wait_frames(300); print('killed', k_)
pos, sub = gpos(f, p); print('pad pos', [round(x, 2) for x in pos], 'sub', hex(sub), 'door', st(d), 'pad', st(p))
# the partner into the pad's room as well (it cannot follow through a locked door, e.g. Negotiations A's C3PO_door_02),
# 1.5 behind the pad, then P1 onto the pad
c2 = f.read_u32(0x2498dc + 4)
if c2 > 0x08800000:
    for n_, v_ in enumerate((pos[0], pos[1] + 0.05, pos[2] - 1.5)): f.write_u32(c2 + 0x6c + 4 * n_, struct.unpack('<I', struct.pack('<f', v_))[0])
others = [g for g in (gizmo(f, pad[:-1] + c) for c in 'abcdef123456789' if pad[:-1] + c != pad) if g]
print('other pads', [[round(v, 2) for v in gpos(f, g)[0]] for g in others])
if os.environ.get('DT_FORCE'):                        # as in play: build a Force object first (Retake_B's form_a1 is the platform
    import special_vis as SV                            # over the gap the party crosses: its nav links only open once it is built)
    have_ = SV.specials(f); nm_ = os.environ['DT_FORCE']
    k_ = next((k for k in have_ if k.lower() == nm_.lower()), None)
    if k_:
        fl_, fp_, rec_ = have_[k_]
        SV.walk(f, (fp_[0] + 0.9, fp_[1] + 0.05, fp_[2]), (fp_[0], fp_[2]), frames=48)
        f.hold('circle'); f.wait_frames(360); f.hold('circle', False); f.wait_frames(60)
    print('force', nm_, 'found', bool(k_), 'flags %x' % (f.read_u32(rec_ + 0xb8) if k_ else 0), flush=True)
if os.environ.get('DT_GATHER'):                      # as in play: P1 first waits in the middle of the pads so the party can follow
    pads_ = [gpos(f, g)[0] for g in [p] + others]; cx_ = sum(q[0] for q in pads_) / len(pads_); cz_ = sum(q[2] for q in pads_) / len(pads_)
    f.teleport(cx_, pos[1] + 0.05, cz_, hold=0.3); f.wait_frames(60 * int(os.environ['DT_GATHER']))
    print('gathered', [[round(v, 2) for v in struct.unpack('<3f', f.read(c_ + 0x6c, 12))] for c_ in (f.read_u32(0x2498dc + 4 * k_) for k_ in range(8)) if c_], flush=True)
if os.environ.get('DT_PARTY') == '1' and not os.environ.get('DT_NOPLACE'):   # the other party members into the pad room too (they follow the player
    base_ = f.read_u32(C.CHARS); n_ = f.read_u32(C.NCHARS); j_ = 0        # there in play; a teleport skips the route)
    for i_ in range(min(n_, 64)):
        c_ = base_ + i_ * C.CSTRIDE
        if c_ in (f.read_u32(0x2498dc), c2) or f.read_u32(c_ + 0x208) & 1 or not f.read_u32(c_ + 0x20c) & 1: continue
        f.write(c_ + 0x6c, struct.pack('<3f', pos[0] + 0.6 * (j_ - 1.5), pos[1] + 0.05, pos[2] - 2.0)); j_ += 1
f.teleport(pos[0], pos[1] + 0.05, pos[2], hold=0.3)    # once: P1 stands on the pad as a player would (re-teleporting
if os.environ.get('DT_GOD') == '1':
    for c_ in (f.read_u32(0x2498dc), f.read_u32(0x2498dc + 4)):
        if c_ > 0x08800000: f.write(c_ + 0xed0, struct.pack('<f', 10.0))
t0 = time.time(); ok = False                            # every second lifted him off: the pad never got past state 1)
while time.time() - t0 < limit:
    hp = [f.read(c + 0xf35, 1)[0] if c > 0x08800000 else None for c in (f.read_u32(0x2498dc), f.read_u32(0x2498dc + 4))]
    if os.environ.get('DT_GOD') == '1':                 # test assist: keep both players alive (droids shoot in Retake_B / E)
        for c in (f.read_u32(0x2498dc), f.read_u32(0x2498dc + 4)):
            if c > 0x08800000: f.write(c + 0xf35, bytes([4])); f.write(c + 0xed0, struct.pack('<f', 10.0))   # hp, invulnerability timer
    print('t=%2d door %s pad %s P1 %s hp %s others %s' % (time.time() - t0, st(d), st(p), lt.pos(f), hp, [st(g)[0] for g in others]), flush=True)
    if os.environ.get('DT_PARTY') == '1':             # each pad: state and opener (+0x38) as a party slot
        party_ = [f.read_u32(0x2498dc + 4 * k_) for k_ in range(8)]
        print('   pads (state, opener)', [(st(g)[0], party_.index(f.read_u32(g + 0x38)) if f.read_u32(g + 0x38) in party_ and f.read_u32(g + 0x38) else hex(f.read_u32(g + 0x38)))
                                         for g in [p] + others], flush=True)
    if os.environ.get('DT_WATCH_TYPES'):              # other characters' position, script state, hp (e.g. Kashyyyk_A's Wookiees: 67)
        wt_ = {int(x) for x in os.environ['DT_WATCH_TYPES'].split(',')}; base_ = f.read_u32(C.CHARS); n_ = f.read_u32(C.NCHARS); rows = []
        for i_ in range(min(n_, 64)):
            c_ = base_ + i_ * C.CSTRIDE
            if (f.read_u32(c_ + 0xf20) >> 16) & 0xffff in wt_:
                sp_ = f.read_u32(c_ + 0x2c0)
                rows.append(([round(v, 2) for v in struct.unpack('<3f', f.read(c_ + 0x6c, 12))], C.cstr(f, f.read_u32(sp_ + 0x18), 16) if 0x08800000 < sp_ < 0x0c000000 else None, f.read(c_ + 0xf35, 1)[0]))
        print('   watch', rows, flush=True)
    if os.environ.get('DT_AI'):                       # lsw1_cmds.c g_ai (GoToDoorTrigger users): DT_AI = its address
        base_ = f.read_u32(C.CHARS); rows = []
        for i_ in range(24):
            e_ = int(os.environ['DT_AI'], 16) + int(os.environ.get('DT_AI_SZ', '44')) * i_; cr_ = f.read_u32(e_)   # sizeof l1_ai
            if not cr_: continue
            if not 0x08800000 < cr_ < 0x0c000000: rows.append(hex(cr_)); continue
            pp_ = f.read_u32(cr_ + 0xac); ch_ = f.read_u32(pp_) if 0x08800000 < pp_ < 0x0c000000 else 0
            party_ = [f.read_u32(0x2498dc + 4 * k_) for k_ in range(8)]
            rows.append((party_.index(ch_) if ch_ and ch_ in party_ else None, struct.unpack('<b', f.read(e_ + 8, 1))[0],
                         [round(x, 2) for x in struct.unpack('<3f', f.read(e_ + 16, 12))]))
        print('   g_ai (party slot, pad, target)', rows, flush=True)
    if os.environ.get('DT_PARTY') == '1':             # where the party members are (story: they walk to the other pads)
        base_ = f.read_u32(C.CHARS); n_ = f.read_u32(C.NCHARS)
        print('   party', [([round(v, 2) for v in struct.unpack('<3f', f.read(c_ + 0x6c, 12))], C.cstr(f, f.read_u32(f.read_u32(c_ + 0x2c0) + 0x18), 16))
                            for c_ in (f.read_u32(0x2498dc + 4 * k_) for k_ in range(8)) if c_], flush=True)   # position, script state
    if st(d)[0] != 0 or not (st(d)[1] & 2): ok = True; break
    time.sleep(1)
if ok: print('door opened with pads', [st(p)[0]] + [st(g)[0] for g in others])
if os.environ.get('DT_SCAN') == '1' and not ok:                  # find lsw1_cmds.c g_ai (28-byte {cr, dt, pad, wait, tgt}) by its contents
    party_ = [f.read_u32(0x2498dc + 4 * k_) for k_ in range(8)]
    lo_, hi_ = 0x260000, 0x500000; blob_ = b''.join(f.read(lo_ + q_, 0x10000) for q_ in range(0, hi_ - lo_, 0x10000)); seen_ = {}
    for o_ in range(0, len(blob_) - 28, 4):
        cr_ = struct.unpack_from('<I', blob_, o_)[0]
        if not 0x08800000 < cr_ < 0x0c000000 or cr_ in seen_: continue
        dtp_ = struct.unpack_from('<I', blob_, o_ + 4)[0]
        if not (0x08804000 <= dtp_ < 0x08d04000): continue
        try:
            pp_ = f.read_u32(cr_ + 0xac)
            if not 0x08800000 < pp_ < 0x0c000000: continue
            ch_ = f.read_u32(pp_)
        except Exception: continue
        if ch_ and ch_ in party_:
            seen_[cr_] = 1
            print('   g_ai entry at', hex(lo_ + o_), 'party slot', party_.index(ch_), 'pad', struct.unpack_from('<b', blob_, o_ + 8)[0],
                  'tgt', [round(x, 2) for x in struct.unpack_from('<3f', blob_, o_ + 16)], flush=True)
if os.environ.get('DT_RAY') == '1':                   # is the way from each party member to each free pad blocked (engine ray)?
    import door_ray
    for c_ in (f.read_u32(0x2498dc + 4 * k_) for k_ in range(8)):
        if not c_: continue
        cp = struct.unpack('<3f', f.read(c_ + 0x6c, 12))
        for g in [p] + others:
            if st(g)[0] in (1, 2): continue
            gp_ = gpos(f, g)[0]; v_ = (gp_[0] - cp[0], 0.0, gp_[2] - cp[2])
            print('   ray', [round(x, 2) for x in cp], '->', C.cstr(f, g, 16), [round(x, 2) for x in gp_], door_ray.ray(f, (cp[0], cp[1] + 0.3, cp[2]), v_), flush=True)
__import__('killmine').killmine()
print('RESULT:', 'PASS' if ok else 'FAIL')
