"""Scene lights of LSW1 light files (.rtl) for LSW2's engine.

An LSW1 .rtl has 128 light records of 0x8c bytes after a u32 version (3 for levels, 4 for the Diner's map_e): position
+0x00, direction +0x0c, colours +0x18 / +0x24, range inner / outer +0x3c / +0x40, type byte +0x58 (1 ambient, 2 point,
4 directional, ...), u16 +0x5e != 0: the light also lights the static scene. Every LSW1 area has exactly one scene
ambient (110 areas; 3 have none), so LSW1 used it for the whole area.

LSW2's engine (BOOT 0xaa178 / 0xa9368) picks lights for the static scene once a frame at one point (module 0x81558:
the camera target, in the Diner the player) and only takes scene lights whose range reaches that point. The Diner's
scene ambient and directional lights sit at x ~200, 200 units outside the building (range 64): every engine-lit static
mesh there (door-sign faces, panels, stool bases...) got no light and drew near black, depending on where the player
stood. The scene lights are moved to the centre of the area's instances and given a range that covers them all; the
colours and directions are unchanged. The engine's light grid (0xa8ce4, sized to positions + ranges) stays the size of
the area. Lights that already reach every instance are left alone."""
import math, struct

REC, N = 0x8c, 128


def area_extent(gsc):
    """centre and radius of an LSW1 scene's instance positions (INST chunk)"""
    from nu20 import chunks
    c = {k: (p, s) for k, p, s in chunks(gsc)[0]}
    ip = c['INST'][0]; n = struct.unpack_from('<I', gsc, ip + 8)[0]
    pos = [struct.unpack_from('<3f', gsc, ip + 16 + i * 80 + 48) for i in range(n)]
    if not pos: return None
    lo = [min(p[a] for p in pos) for a in range(3)]; hi = [max(p[a] for p in pos) for a in range(3)]
    cen = [(lo[a] + hi[a]) / 2 for a in range(3)]
    return cen, max(math.dist(cen, p) for p in pos), pos


def scene_lights_cover(rtl, gsc, margin=10.0):
    """returns (rtl, number of scene lights moved)"""
    ext = area_extent(gsc) if gsc else None
    if not ext: return rtl, 0
    cen, rad, pos = ext
    d = bytearray(rtl); moved = 0
    for k in range(N):
        o = 4 + k * REC
        if o + REC > len(d): break
        if d[o + 0x58] not in (1, 4) or not struct.unpack_from('<H', d, o + 0x5e)[0]: continue
        lp = struct.unpack_from('<3f', d, o); outer = struct.unpack_from('<f', d, o + 0x40)[0]
        if all(math.dist(lp, p) <= outer for p in pos): continue          # already reaches the whole area
        r = rad + margin
        struct.pack_into('<3f', d, o, *cen); struct.pack_into('<2f', d, o + 0x3c, r, r)
        moved += 1
    return bytes(d), moved
