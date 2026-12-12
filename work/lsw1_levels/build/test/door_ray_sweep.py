"""G5: every LSW1 locked door, shut at area start, must stop a ray through it (engine ray test, door_ray.py). The doors
come from the LSW1 files: obstacles with lock=... in the area .txt whose obj= specials own a terrain platform (.ter).
Each ray runs through the middle of the door's LSW1 collision (the .ter platform: quad vertices are world-axis offsets
from the platform position) along its thinnest axis (y for floor hatches), from 1.2 (0.6 vertically) before to behind it.
A door blocks when each ray stops at the door's own face (within 0.2 of where the face is), not at some wall behind it.
Diagonal pieces (no thin axis) are reported as n/a.
usage: python door_ray_sweep.py list                 print the doors
       LT_PORT=4501x python door_ray_sweep.py run W N [area ...]   worker W of N (give each worker its own LT_PORT),
                                                     results to ~/dev/saves/door_ray_W.jsonl"""
import os, re, struct, sys, json, glob, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
import check_level_end as C
lt = C.lt
sys.path.insert(0, os.path.join(C.ROOT, 'LSW1-PSP', 'tools'))
from nu20 import chunks
import terfix

LV = os.path.join(C.ROOT, 'LSW1-PSP', 'work', 'lsw1', 'levels')


def locked_obstacles(txt):
    s = re.sub(r'//[^\r\n]*', '', txt); out = []
    for m in re.finditer(r'(?is)(?<![A-Za-z_])obstacle_start(.*?)obstacle_end', s):
        b = m.group(1); lock = re.search(r'(?i)(?<![A-Za-z_])lock=(\w+)', b)
        if not lock and not re.search(r'(?im)^\s*locked\s*$', b): continue        # lock=... or a bare `locked`
        name = re.search(r'(?i)name="([^"]*)"', b)
        out.append(dict(name=name.group(1) if name else '', lock=lock.group(1) if lock else 'locked',
                        objs=[o.lower() for o in re.findall(r'(?i)(?<![A-Za-z_])obj="([^"]*)"', b)]))
    return out


def plat_box(ter, off, size, e):
    """world bounds of a platform block's collision quads"""
    v = []; p = off; end = off + size
    while p + 20 <= end:
        a, cnt = struct.unpack_from('<hh', ter, p)
        if a < 0 or cnt <= 0 or p + 20 + 100 * cnt > end: break
        for q in range(cnt): v += terfix._used(ter, p + 20 + 100 * q)
        p += 20 + 100 * cnt
    if not v: return None
    pos = struct.unpack_from('<3f', ter, e + 8)
    return [[pos[k] + min(x[k] for x in v) for k in range(3)], [pos[k] + max(x[k] for x in v) for k in range(3)]]


def doors():
    """[(area, obstacle, special name, instance, platform world box)]"""
    res = []
    for ter in sorted(glob.glob(os.path.join(LV, '**', '*.ter'), recursive=True)):
        an = os.path.basename(ter)[:-4].lower(); gp = ter[:-4] + '.gsc'; tp = ter[:-4] + '.txt'
        if an not in C.AREA and 'l1' + an in C.AREA: an = 'l1' + an          # areas LSW2 has too are renamed (install)
        if not os.path.exists(gp) or not os.path.exists(tp) or an not in C.AREA: continue
        g = open(gp, 'rb').read(); c = {t: (p, s) for t, p, s in chunks(g)[0]}
        if 'SPEC' not in c: continue
        np_ = c['NTBL'][0]; sp = c['SPEC'][0]; ns = struct.unpack_from('<I', g, sp + 8)[0]
        spec = {}
        for i in range(ns):
            inst, no = struct.unpack_from('<II', g, sp + 16 + i * 80 + 64)
            spec.setdefault(inst, []).append(g[np_ + 0xc + no:g.index(b'\0', np_ + 0xc + no)].decode('latin-1'))
        tb = open(ter, 'rb').read()
        plat = {ii: plat_box(tb, off, size, e) for e, off, size, ty, ii in terfix.platform_blocks(tb) if ty in (0, 1) and ii > 0}
        obs = locked_obstacles(open(tp, 'rb').read().decode('latin-1'))
        for ii in sorted(plat):
            for nm in spec.get(ii, []):
                for o in obs:
                    if nm.lower() in o['objs'] and plat[ii]: res.append((an, o['name'], nm, ii, json.dumps(plat[ii])))
    return [r[:4] + (json.loads(r[4]),) for r in sorted(set(res))]


def runtime_specials(f):
    ar = f.read_u32(lt.CUR_AREA); disp = f.read_u32(f.read_u32(ar + 0x144) + 0x1b8)
    n, p = f.read_u32(disp + 0x6c), f.read_u32(disp + 0x70); raw = f.read(p, n * 0xd0); out = {}
    for k in range(n):
        e = raw[k * 0xd0:(k + 1) * 0xd0]
        out[struct.unpack_from('<I', e, 0xc0)[0]] = dict(m=struct.unpack_from('<16f', e, 0), lo=struct.unpack_from('<3f', e, 0x80),
                                                         hi=struct.unpack_from('<3f', e, 0x90), fl=struct.unpack_from('<I', e, 0xb8)[0],
                                                         rec=p + k * 0xd0)
    return out


def door_ray(f, box, ray, r=0.15, tol=0.2):
    """rays through the middle of the collision box along its thin axis (y for flat pieces), from both sides; each must
    stop at the box's face: hit length = half - ext / 2 - r (+- tol). None when the box has no thin axis (diagonal)."""
    lo, hi = box; ext = [hi[k] - lo[k] for k in range(3)]; c = [(hi[k] + lo[k]) / 2 for k in range(3)]
    if ext[1] < 0.3 and ext[1] < 0.5 * min(ext[0], ext[2]): axes = (1,)
    else:
        thin = min((0, 2), key=lambda a: ext[a])
        if ext[thin] > 0.5: return None
        axes = (0, 2) if abs(ext[0] - ext[2]) < 1e-3 else (thin,)
    out = []
    for ax in axes:
        half = ext[ax] / 2 + (0.6 if ax == 1 else 1.2); want = half - ext[ax] / 2 - r
        frm = list(c); frm[ax] -= half; vec = [0.0, 0.0, 0.0]; vec[ax] = 2 * half
        h1 = ray(f, frm, vec, r); h2 = ray(f, [frm[k] + vec[k] for k in range(3)], [-v for v in vec], r)
        at = lambda h: h[0] and abs(h[1] - want) <= tol
        out.append(dict(axis='xyz'[ax], centre=[round(x, 2) for x in c], fwd=h1, back=h2, face=round(want, 3), fwd_ok=at(h1), back_ok=at(h2)))
    return out

def one_door(f, sps, an, ob, nm, ii, box, log):
    from door_ray import ray
    sp = sps.get(ii)
    r = dict(area=an, obstacle=ob, special=nm, inst=ii)
    if not sp: r['error'] = 'no special'
    else:
        r['flags'] = sp['fl']; r['rays'] = door_ray(f, box, ray)
        r['blocks'] = None if r['rays'] is None else any(x['fwd_ok'] and x['back_ok'] for x in r['rays'])
        r['one_side'] = None if r['rays'] is None else any(x['fwd_ok'] or x['back_ok'] for x in r['rays'])
    print(json.dumps(r), flush=True); log.write(json.dumps(r) + '\n'); log.flush()


if __name__ == '__main__':
    D = doors()
    if sys.argv[1] == 'list':
        for d in D: print(*d[:4], [[round(x, 2) for x in v] for v in d[4]])
        print(len(D), 'doors in', len({d[0] for d in D}), 'areas'); raise SystemExit
    from door_ray import ray, load
    w, nw = int(sys.argv[2]), int(sys.argv[3]); only = set(sys.argv[4:])
    areas = sorted({d[0] for d in D if not only or d[0] in only}); mine = areas[w::nw]
    log = open(os.path.expanduser('~/dev/saves/door_ray_%d.jsonl' % w), 'w')
    f = C.start()
    for an in mine:
        try:
            ok = load(f, an)
            if ok: f.teleport(*lt.pos(f), hold=0.1); f.wait_frames(300)      # let start animations (Maul_D's lids) finish
        except Exception as e: ok = False; print(an, 'load failed', e, flush=True)
        if not ok:
            log.write(json.dumps(dict(area=an, error='load')) + '\n'); log.flush(); f = C.start(); continue
        sps = runtime_specials(f)
        for a, ob, nm, ii, box in D:
            if a != an: continue
            try: one_door(f, sps, a, ob, nm, ii, box, log)
            except Exception as e:
                log.write(json.dumps(dict(area=an, obstacle=ob, special=nm, inst=ii, error=str(e)[:200])) + '\n'); log.flush()
    __import__('killmine').killmine()
