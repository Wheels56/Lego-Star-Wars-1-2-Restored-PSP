"""G2: specials start shown or hidden as LSW1's instance flag says (INST tail word 1 bit 0), the special flag +0xb8
bit 1 that the PSP special draw loop (BOOT 0x14350) and show / hide (0x15f78) use. Negotiations A: its 19 hidden ones
(blowup barrel / door debris templates, LOD templates near the origin) must start hidden, the rest shown; then the
first corridor is pictured (PPSSPP_WINDOW=1) and a barrel is blown up with the Force to see its debris still fly.
usage: PPSSPP_WINDOW=1 python special_vis.py [area_name]"""
import os, struct, sys, glob
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
import check_level_end as C
lt = C.lt
sys.path.insert(0, os.path.join(C.ROOT, 'LSW1-PSP', 'tools'))
import nu20
sys.path.insert(0, os.path.join(C.ROOT, 'tools', 'harness'))
import vramshot
from door_walk import walk


def shot(f, name):
    """both VRAM frame buffers side by side (the emulator's own screenshot call fails on the Mac build)"""
    from PIL import Image
    out = os.path.join(lt.SHOTS, name); os.makedirs(lt.SHOTS, exist_ok=True)
    ps = [vramshot.shot(f, out + '_b%d.png' % b, buf=b, fmt='8888')[0] for b in (0, 1)]
    im = Image.new('RGB', (960, 272)); [im.paste(Image.open(q), (480 * k, 0)) for k, q in enumerate(ps)]
    im.save(out + '.png'); return out + '.png'


def expected(name):
    """{special name: shown at start} from the LSW1 scene"""
    stem = name[2:] if name.startswith('l1') and name not in ('l1',) else name      # areas LSW2 has too are renamed l1...
    p = (glob.glob(os.path.join(C.ROOT, 'LSW1-PSP', 'work', 'lsw1', 'levels', '**', name + '.gsc'), recursive=True)
         or glob.glob(os.path.join(C.ROOT, 'LSW1-PSP', 'work', 'lsw1', 'levels', '**', stem + '.gsc'), recursive=True))[0]
    g = open(p, 'rb').read(); c = {t: (q, s) for t, q, s in nu20.chunks(g)[0]}
    ip = c['INST'][0]; ni = struct.unpack_from('<I', g, ip + 8)[0]
    sp = c['SPEC'][0]; ns = struct.unpack_from('<I', g, sp + 8)[0]; nt = c['NTBL'][0]
    out = {}
    for k in range(ns):
        inst, no = struct.unpack_from('<II', g, sp + 16 + k * 80 + 64)
        nm = g[nt + 0xc + no:g.index(b'\0', nt + 0xc + no)].decode('latin-1')
        out[nm] = inst >= ni or bool(struct.unpack_from('<I', g, ip + 16 + inst * 80 + 68)[0] & 1)
    return out


def specials(f):
    ok = lambda x: 0x08800000 < x < 0x0c000000
    ar = f.read_u32(lt.CUR_AREA); disp = f.read_u32(f.read_u32(ar + 0x144) + 0x1b8)
    n, p = f.read_u32(disp + 0x6c), f.read_u32(disp + 0x70); raw = f.read(p, n * 0xd0); out = {}
    for k in range(n):
        e = raw[k * 0xd0:(k + 1) * 0xd0]; q = struct.unpack_from('<I', e, 0xb4)[0]
        nm = f.read(q, 48).split(b'\0')[0].decode('latin-1') if ok(q) else '?'
        out[nm] = (struct.unpack_from('<I', e, 0xb8)[0], struct.unpack_from('<3f', e, 0x30), p + k * 0xd0)
    return out


if __name__ == '__main__':
    name = sys.argv[1] if len(sys.argv) > 1 else 'negotiations_a'
    want = expected(name)
    f = C.start(); aid = C.AREA[name]['id']
    f.write_u32(f.sym('from_diner'), next(l['id'] for l in C.man['levels'] if aid in l['areas']))
    f.write_u32(lt.NEXT_LEVEL, aid); loaded = lt.wait_area(f, aid, 300, presses_max=0); f.wait_frames(60)
    loaded = loaded and lt.area(f) == aid; print('loaded', loaded, flush=True)
    have = specials(f)
    common = set(have) & set(want); print('names in both', len(common), 'of', len(want), flush=True)
    if not loaded or len(common) < 0.9 * len(want):
        print('RESULT FAIL (wrong or no area)', flush=True); __import__('killmine').killmine(); raise SystemExit(1)
    hid_want = sorted(n for n, v in want.items() if not v)
    bad_hidden = [n for n in hid_want if n in have and have[n][0] & 2]
    bad_shown = sorted(n for n, v in want.items() if v and n in have and not have[n][0] & 2)
    print('specials', len(have), 'LSW1 hidden at start', len(hid_want), flush=True)
    print('should be hidden but shown:', bad_hidden, flush=True)
    print('shown by LSW1 data but hidden now (area code may hide these, e.g. lock light pairs):', bad_shown, flush=True)
    if name == 'negotiations_a':
        f.teleport(0.5, 0.05, -0.6, hold=0.3); f.wait_frames(30); print('corridor shot', shot(f, 'g2_nega_corridor'), flush=True)
        # a Force barrel: stand next to it and hold the Force button until its blowup has run
        bar = [(n, v) for n, v in have.items() if n.lower().startswith('blowup_barrel_') and n[-1].isdigit()]
        print('force barrels', [(n, [round(x, 2) for x in v[1]]) for n, v in bar][:6], flush=True)
        if bar:
            n, (fl, pos, rec) = min(bar, key=lambda t: t[1][1][0] ** 2 + t[1][1][2] ** 2)
            walk(f, (pos[0] + 0.9, pos[1] + 0.05, pos[2]), (pos[0], pos[2]), frames=48)      # face it
            f.hold('circle'); f.wait_frames(240); f.hold('circle', False); f.wait_frames(8)
            print('after force', n, 'flags %x' % f.read_u32(rec + 0xb8), flush=True)
            print('debris shot', shot(f, 'g2_nega_barrel'), flush=True)
    print('RESULT', 'PASS' if not bad_hidden else 'FAIL', flush=True)
    __import__('killmine').killmine()
