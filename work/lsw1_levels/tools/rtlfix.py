"""Scene lights of LSW1 light files (.rtl) for LSW2's PSP engine.

An LSW1 .rtl has 128 light records of 0x8c bytes after a u32 version (3 for levels, 4 for the Diner's map_e): position
+0x00, direction +0x0c, colours +0x18 / +0x24, range inner / outer +0x3c / +0x40, type byte +0x58 (1 ambient, 2 point,
3 spot, 4 directional, 7 other), u16 +0x5e scene flag.

How LSW2 lights its scenery on the PSP (checked against LSW2's own data, PS2 vs PSP disc): the light files are
byte-identical and the engine-lit parts stay engine-lit (Mos Eisley A 195 / 195, C 25 / 25, Blockade Runner A
193 / 193); no lighting is baked. The PSP engine lights all engine-lit static meshes with ONE light set a frame
(PSP: ambient + up to 3 lights), looked up at one point (module 0x81558; the player in the Diner) among the lights
flagged for the scene whose range reaches it (BOOT 0x1d47a8 -> 0xaa178 -> 0xa9368, made current by 0xa8fe4, copied
into the scene by 0x36224); characters get their own set the same way, without the scene-flag filter.

LSW1's data does not fit that filter:
  * The Diner's interior is lit by four ambient zones (one per room) and point lights, none flagged for the scene;
    the only flagged lights are the parking lot's ambient and sun at x ~200. The scene lookup found nothing inside:
    engine-lit door signs, panels and stool bases drew near black, then (with the parking lot's lights stretched over
    the building) blue-grey on every face turned away from its sun; on PS2 they are white.
  * 105 of 108 areas have a single ambient (flagged), often not reaching every instance.
So, keeping LSW1's lights as authored wherever the PSP's one-set lookup allows:
  1. in areas lit by ambient zones (more than one ambient: the Diner, Retake intro 1, Kamino E) every ambient / point /
     spot / directional is flagged for the scene, so static meshes take the same lights near the player that
     characters already take (LSW1's local lighting within the PSP's one set a frame); single-ambient areas keep
     their own flags (their flagged ambient and directionals already light the scene);
  2. in an area with a single ambient, that ambient and the flagged directionals that do not reach every instance are
     moved to the centre of the area's instances with a range covering them (it is the area's global ambient); the
     light grid (0xa8ce4, sized to positions + ranges) stays area-sized;
  3. in areas with ambient zones (the Diner), a directional with no usable range (outer < 1: the Diner's sun has 0.1)
     takes the place and range of the nearest ambient, so it lights the zone it belongs to.
Colours and directions are never changed."""
import math, struct

REC, N = 0x8c, 128
LIGHT_TYPES = (1, 2, 3, 4)


def area_extent(gsc):
    """centre, radius and instance positions of an LSW1 scene (INST chunk)"""
    from nu20 import chunks
    c = {k: (p, s) for k, p, s in chunks(gsc)[0]}
    ip = c['INST'][0]; n = struct.unpack_from('<I', gsc, ip + 8)[0]
    pos = [struct.unpack_from('<3f', gsc, ip + 16 + i * 80 + 48) for i in range(n)]
    if not pos: return None
    lo = [min(p[a] for p in pos) for a in range(3)]; hi = [max(p[a] for p in pos) for a in range(3)]
    cen = [(lo[a] + hi[a]) / 2 for a in range(3)]
    return cen, max(math.dist(cen, p) for p in pos), pos


def scene_lights(rtl, gsc, margin=10.0):
    """returns (rtl, dict of counts: flagged, covered, sized)"""
    d = bytearray(rtl); st = dict(flagged=0, covered=0, sized=0)
    recs = [4 + k * REC for k in range(N) if 4 + k * REC + REC <= len(d)]
    ambs = [o for o in recs if d[o + 0x58] == 1]
    ext = area_extent(gsc) if gsc else None
    if len(ambs) == 1 and ext:                                       # 2. the area's single (global) ambient
        cen, rad, pos = ext
        for o in recs:
            if d[o + 0x58] not in (1, 4) or not struct.unpack_from('<H', d, o + 0x5e)[0]: continue
            lp = struct.unpack_from('<3f', d, o); outer = struct.unpack_from('<f', d, o + 0x40)[0]
            if all(math.dist(lp, p) <= outer for p in pos): continue
            r = rad + margin
            struct.pack_into('<3f', d, o, *cen); struct.pack_into('<2f', d, o + 0x3c, r, r); st['covered'] += 1
    elif len(ambs) > 1:                                              # 3. zones: directionals join their zone
        for o in recs:
            if d[o + 0x58] != 4 or struct.unpack_from('<f', d, o + 0x40)[0] >= 1.0: continue
            lp = struct.unpack_from('<3f', d, o)
            a = min(ambs, key=lambda q: math.dist(lp, struct.unpack_from('<3f', d, q)))
            d[o:o + 12] = d[a:a + 12]; d[o + 0x3c:o + 0x44] = d[a + 0x3c:a + 0x44]; st['sized'] += 1
    for o in recs if len(ambs) > 1 else ():                          # 1. zoned areas: every light lights the scene
        if d[o + 0x58] in LIGHT_TYPES and not struct.unpack_from('<H', d, o + 0x5e)[0]:
            struct.pack_into('<H', d, o + 0x5e, 1); st['flagged'] += 1
    return bytes(d), st
