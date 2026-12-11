"""List the live characters of an area (memory only): new game -> warp (as a story chapter entered from the Diner) -> wait.
usage: [VIA=area] python work/lsw1_levels/build/test/probe_chars.py AREA_NAME [WAIT_FRAMES]
prints slot, type id (+0xf20 >> 16), name, flags +0x20c / +0x208, position +0x6c."""
import json, os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
import check_level_end as C
lt = C.lt
name = sys.argv[1].lower(); wait = int(sys.argv[2]) if len(sys.argv) > 2 else 600
aid = C.AREA[name]['id']
lvl = next((l for l in C.man['levels'] if aid in l['areas']), None)
chars = json.load(open(os.path.join(C.ROOT, 'work', 'lsw1_levels', 'build', 'chars_lsw1.json')))['chars']
NAMES = {}
for c in chars:
    NAMES.setdefault(c['id'], c['name'])
    if c.get('lsw2_id') is not None: NAMES.setdefault(c['lsw2_id'], c.get('lsw2_name'))


def chars_now(f):
    base = f.read_u32(C.CHARS); n = f.read_u32(C.NCHARS); out = []
    for k in range(min(n, 64)):
        c = base + k * C.CSTRIDE
        live = f.read_u32(c + 0x20c); t = (f.read_u32(c + 0xf20) >> 16) & 0xffff
        x, y, z = struct.unpack('<3f', f.read(c + 0x6c, 12))
        out.append(dict(slot=k, type=t, name=NAMES.get(t, '?'), live=live & 1, f208=hex(f.read_u32(c + 0x208)), pos=[round(x, 2), round(y, 2), round(z, 2)]))
    return out


if __name__ == '__main__':
    f = C.start()
    S = {l.split()[1]: int(l.split()[0], 16) for l in open(os.path.join(C.ROOT, 'work', 'inject', 'out_lsw1', 'blob_symbols.txt')) if len(l.split()) == 2}
    if lvl: f.write_u32(S['from_diner'], lvl['id'])
    via = os.environ.get('VIA')          # enter through an earlier area (e.g. the intro cut), skipping cuts with START
    f.write_u32(lt.NEXT_LEVEL, C.AREA[via.lower()]['id'] if via else aid)
    if via:
        for k in range(60):
            f.wait_frames(120); a = lt.area(f)
            if a == aid and f.read_u32(lt.NEXT_LEVEL) == 0xffffffff and f.player() > 0x08800000: break
            if f.read_u32(lt.NEXT_LEVEL) == 0xffffffff: f.press('start')
        print('via', via, 'now area', lt.area(f), flush=True)
    print('loaded', lt.wait_area(f, aid, 150, presses_max=0), 'area', lt.area(f), flush=True)
    f.wait_frames(wait)
    print('player 1 at', lt.pos(f))
    for c in chars_now(f): print(json.dumps(c))
    if not os.environ.get('KEEP_EMU'): __import__('killmine').killmine()
