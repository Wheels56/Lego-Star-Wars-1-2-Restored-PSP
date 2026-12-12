"""play.py - play the port like a tester: controller input only, game state read from memory, no position writes.

Why: warps and teleports skip what the game sets up on the way (entrance doors, scripts, party positions) and moved the
game into states no player can reach (TC-14's script, a party behind a shut door). This drives player 1 with the stick
and buttons in emulated time and only READS memory.

  nav = Nav.for_area('negotiations_a')           # walkable grid from the area's own terrain (.ter, LSW1 files)
  bot = Bot(f, nav)                               # f: fast.Fast (headless or windowed PPSSPP)
  bot.walk_to(6.88, -9.9)                         # A* on the grid, closed-loop stick, stuck recovery; returns a report
  bot.press('triangle'); bot.wait(60)             # tag, jump, use ... as a player would
  bot.trace                                       # positions / areas / events of the run (for the reviewer)

Observation (memory, read-only): player 1 position (+0x6c of the active character 0x25c0fc), current area
(0x25c4a0 -> +0x11c), next area (0x25c420), faults (fast.Fast raises Crash on a strict-memory stop).
Navigation: floor quads (normal y > 0.6) of every terrain block (block position + quad, as LSW1 stores the static ones)
fill a 0.1-unit height grid; wall quads (|normal y| < 0.3) that rise into the player's body block their cells, grown by
the player's radius; A* over free cells with a step limit. Doors and platforms move, so a blocked walk re-plans.
Control: the stick-to-world mapping depends on the camera, which turns while walking; it is re-estimated from the last
frames' movement (least squares on (stick, displacement) pairs), so the bot steers by what it sees the player do."""
import heapq, json, math, os, struct, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, 'LSW1-PSP', 'tools'))
CUR_AREA, NEXT_LEVEL, P1 = 0x25c4a0, 0x25c420, 0x25c0fc
CELL = 0.1
BODY = (0.12, 0.45)          # wall heights above the floor that block the body
RADIUS = 0.13                # player radius for growing walls
STEP = 0.18                  # highest step up between neighbouring cells


def _blocks(ter):
    d0 = struct.unpack_from('<I', ter, 0)[0] * 2; e = d0; off = 4
    while e + 0x34 <= len(ter):
        size, = struct.unpack_from('<I', ter, e + 4)
        if size == 0 or off + size * 2 > d0: break
        ty, ii = struct.unpack_from('<hh', ter, e + 0x14); pos = struct.unpack_from('<3f', ter, e + 8)
        yield ty, ii, pos, ter[off:off + size * 2]
        off += size * 2; e += 0x34


def _quads(blk):
    p = 0
    while p + 20 <= len(blk):
        a, cnt = struct.unpack_from('<hh', blk, p)
        if a < 0 or cnt <= 0 or p + 20 + 100 * cnt > len(blk): return
        for q in range(cnt):
            qo = p + 20 + q * 100; bx = struct.unpack_from('<6f', blk, qo); e = 1e-3
            vs = [v for v in (struct.unpack_from('<3f', blk, qo + 24 + 12 * i) for i in range(4))
                  if bx[0] - e <= v[0] <= bx[1] + e and bx[2] - e <= v[1] <= bx[3] + e and bx[4] - e <= v[2] <= bx[5] + e]
            if len(vs) >= 3: yield vs, struct.unpack_from('<3f', blk, qo + 72)
        p += 20 + 100 * cnt


def _wall_lines(ter):
    """LSW1 wall polylines: after each 0x12345678 marker word before the block directory, a point count and that many
    (x, y, z) points; the polyline is cut into 16-point chunks whose first 4 points carry the chunk's bounding box
    (xmin, xmax, zmin, zmax) in y - the points themselves lie at y 0 (floor level of the outline)"""
    d0 = struct.unpack_from('<I', ter, 0)[0] * 2; mk = struct.pack('<I', 0x12345678); out = []
    for m in range(4, d0 - 7, 4):
        if ter[m:m + 4] != mk: continue
        n, = struct.unpack_from('<I', ter, m + 4)
        if not 1 < n < 20000 or m + 8 + 12 * n > d0: continue
        out.append([(struct.unpack_from('<f', ter, m + 8 + 12 * k)[0], struct.unpack_from('<f', ter, m + 8 + 12 * k + 8)[0]) for k in range(n)])
    return out


class Nav:
    """height grid of one area: floor height per cell (None = no floor), blocked cells"""
    def __init__(self, ter, platforms=True):
        floors = []; walls = []
        for ty, ii, pos, blk in _blocks(ter):
            if ty not in (0, 1) or (ty == 1 and not platforms): continue
            for vs, n in _quads(blk):
                w = [(pos[0] + v[0], pos[1] + v[1], pos[2] + v[2]) for v in vs]
                if n[1] > 0.6: floors.append(w)
                elif abs(n[1]) < 0.3: walls.append(w)
        xs = [v[0] for q in floors for v in q]; zs = [v[2] for q in floors for v in q]
        self.x0, self.z0 = min(xs) - 1, min(zs) - 1
        self.nx, self.nz = int((max(xs) + 1 - self.x0) / CELL) + 1, int((max(zs) + 1 - self.z0) / CELL) + 1
        self.h = {}
        for q in floors: self._fill(q)
        self.block = set()
        for q in walls: self._wall(q)
        self.lines = _wall_lines(ter)
        for line in self.lines:
            for a, b in zip(line, line[1:]):
                y = 0.0
                self._wall([(a[0], y - 1, a[1]), (a[0], y + 3, a[1]), (b[0], y + 3, b[1]), (b[0], y - 1, b[1])], floor_any=True)

    @classmethod
    def for_area(cls, name, **kw):
        sys.path.insert(0, os.path.join(ROOT, 'work', 'lsw1_levels', 'tools'))
        man = json.load(open(os.path.join(ROOT, 'work', 'lsw1_levels', 'build', 'manifest.json')))
        a = next(a for a in man['areas'] if a['name'].lower() == name.lower())
        src = os.path.join(ROOT, 'LSW1-PSP', 'work', 'lsw1', a['src_dir'].replace('\\', '/'), a['name'].lower() + '.ter')
        if not os.path.exists(src):          # the developer tree of this Mac lives in the build folder
            src = os.path.join(os.path.expanduser('~/dev/lsw-work/root/LSW1-PSP/work/lsw1'), a['src_dir'].replace('\\', '/'), a['name'].lower() + '.ter')
        return cls(open(src, 'rb').read(), **kw)

    def cell(self, x, z): return int((x - self.x0) / CELL), int((z - self.z0) / CELL)
    def world(self, c): return self.x0 + (c[0] + 0.5) * CELL, self.z0 + (c[1] + 0.5) * CELL

    def _fill(self, q):
        tris = [(q[0], q[1], q[2])] + ([(q[1], q[2], q[3]), (q[0], q[2], q[3])] if len(q) == 4 else [])
        for a, b, c in tris:
            lo = self.cell(min(a[0], b[0], c[0]), min(a[2], b[2], c[2])); hi = self.cell(max(a[0], b[0], c[0]), max(a[2], b[2], c[2]))
            den = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2])
            if abs(den) < 1e-9: continue
            for i in range(lo[0], hi[0] + 1):
                for j in range(lo[1], hi[1] + 1):
                    x, z = self.world((i, j))
                    l1 = ((b[2] - c[2]) * (x - c[0]) + (c[0] - b[0]) * (z - c[2])) / den
                    l2 = ((c[2] - a[2]) * (x - c[0]) + (a[0] - c[0]) * (z - c[2])) / den; l3 = 1 - l1 - l2
                    if min(l1, l2, l3) < -0.02: continue
                    y = l1 * a[1] + l2 * b[1] + l3 * c[1]
                    if (i, j) not in self.h or y > self.h[(i, j)]: self.h[(i, j)] = y

    def _wall(self, q, floor_any=False):
        ylo, yhi = min(v[1] for v in q), max(v[1] for v in q)
        a, b = min(q, key=lambda v: (v[0], v[2])), max(q, key=lambda v: (v[0], v[2]))
        L = math.hypot(b[0] - a[0], b[2] - a[2]); n = max(1, int(L / (CELL / 2)))
        r = int(RADIUS / CELL + 0.5)
        for k in range(n + 1):
            x = a[0] + (b[0] - a[0]) * k / n; z = a[2] + (b[2] - a[2]) * k / n; ci, cj = self.cell(x, z)
            for di in range(-r, r + 1):
                for dj in range(-r, r + 1):
                    c = (ci + di, cj + dj); fy = self.h.get(c)
                    if fy is None: continue
                    if (floor_any or ylo < fy + BODY[1] and yhi > fy + BODY[0]) and math.hypot(di, dj) * CELL <= RADIUS + CELL / 2: self.block.add(c)

    def free(self, c): return c in self.h and c not in self.block

    def learn_block(self, x, z, r=0.22):
        """the player could not get past (x, z): something the terrain file does not show where we expect it (a rotated
        platform, a closed door, a character) - block a disc there so the next plan goes round it"""
        ci, cj = self.cell(x, z); n = int(r / CELL + 0.5); out = 0
        for di in range(-n, n + 1):
            for dj in range(-n, n + 1):
                if math.hypot(di, dj) * CELL <= r and (ci + di, cj + dj) in self.h: self.block.add((ci + di, cj + dj)); out += 1
        return out

    def path(self, start, goal):
        s, g = self.cell(*start), self.cell(*goal)
        s = self._near_free(s); g = self._near_free(g)
        if s is None or g is None: return None
        openq = [(0, s)]; came = {s: None}; cost = {s: 0}
        while openq:
            _, c = heapq.heappop(openq)
            if c == g: break
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                n = (c[0] + di, c[1] + dj)
                if not self.free(n) or self.h[n] - self.h[c] > STEP: continue
                if di and dj and not (self.free((c[0] + di, c[1])) and self.free((c[0], c[1] + dj))): continue
                nc = cost[c] + (1.414 if di and dj else 1)
                if n not in cost or nc < cost[n]:
                    cost[n] = nc; came[n] = c
                    heapq.heappush(openq, (nc + math.hypot(g[0] - n[0], g[1] - n[1]), n))
        if g not in came: return None
        out = []; c = g
        while c is not None: out.append(self.world(c)); c = came[c]
        return self._smooth(out[::-1])

    def _near_free(self, c, r=6):
        if self.free(c): return c
        best = None
        for di in range(-r, r + 1):
            for dj in range(-r, r + 1):
                n = (c[0] + di, c[1] + dj)
                if self.free(n) and (best is None or di * di + dj * dj < best[0]): best = (di * di + dj * dj, n)
        return best and best[1]

    def _clear(self, a, b):
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / (CELL / 2)))
        return all(self.free(self.cell(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)) for k in range(n + 1))

    def _smooth(self, pts):
        out = [pts[0]]; i = 0
        while i < len(pts) - 1:
            j = len(pts) - 1
            while j > i + 1 and not self._clear(pts[i], pts[j]): j -= 1
            out.append(pts[j]); i = j
        return out


def parse_ai2(d):
    """LevelPath section of an LSW1 .ai2 (version 14): the AI's route graph, drawn by the level's makers.
    0x18 u16 links, u16 nodes; links of 22 bytes (u8 node a, u8 node b, 8 bytes, u16 heading, u16, f32 length x2);
    4 bytes; nodes: f32 pos[3], f32 extent[3], u16 link count, 5 bytes, u8 name length (+ name + 3 floats when set),
    u16 link ids (padded to 4 bytes), u32, u32 tag length + tag (the tag names the NEXT node: DOOR1_A, LIFT1_B ...)"""
    assert d[8:17] == b'LevelPath', 'not a LevelPath .ai2'
    nl, nn = struct.unpack_from('<HH', d, 0x18)
    links = [struct.unpack_from('<BB', d, 0x1c + 22 * k) + struct.unpack_from('<f', d, 0x1c + 22 * k + 14) for k in range(nl)]
    o = 0x1c + 22 * nl + 4; nodes = []; tag = ''
    for i in range(nn):
        pos = struct.unpack_from('<3f', d, o); n, = struct.unpack_from('<H', d, o + 24); o += 26
        l1 = d[o + 5]; o += 6; name = ''
        if l1: name = d[o:o + l1].split(b'\0')[0].decode('latin-1'); o += l1 + 12
        ls = struct.unpack_from('<%dH' % n, d, o); o += 2 * n + (2 if n & 1 else 0)
        l2, = struct.unpack_from('<I', d, o + 4); o += 8
        nodes.append(dict(pos=pos, links=ls, name=name, tag=tag))
        tag = d[o:o + l2].split(b'\0')[0].decode('latin-1') if 0 < l2 < 64 else ''; o += l2 if l2 < 64 else 0
    for a, b, _ in links: assert a < nn and b < nn
    return nodes, links


class GraphNav:
    """routes on the AI graph: start -> nearest node, graph A*, nearest node -> goal. Links that the player could not
    walk (a shut door, a lift that is not there) get a cost penalty so the next plan avoids them."""
    def __init__(self, nodes, links):
        self.nodes, self.links = nodes, links; self.penalty = {}
        self.adj = {i: [] for i in range(len(nodes))}
        for k, (a, b, L) in enumerate(links): self.adj[a].append((b, k)); self.adj[b].append((a, k))

    @classmethod
    def for_area(cls, name):
        man = json.load(open(os.path.join(ROOT, 'work', 'lsw1_levels', 'build', 'manifest.json')))
        a = next(a for a in man['areas'] if a['name'].lower() == name.lower()); rel = a['src_dir'].replace('\\', '/')
        for base in (os.path.join(ROOT, 'LSW1-PSP', 'work', 'lsw1'), os.path.expanduser('~/dev/lsw-work/root/LSW1-PSP/work/lsw1')):
            f = os.path.join(base, rel, 'ai', a['name'].lower() + '.ai2')
            if os.path.exists(f): return cls(*parse_ai2(open(f, 'rb').read()))
        raise FileNotFoundError(name + '.ai2')

    def xz(self, i): p = self.nodes[i]['pos']; return p[0], p[2]
    def nearest(self, x, z, k=1):
        return sorted(range(len(self.nodes)), key=lambda i: math.hypot(self.xz(i)[0] - x, self.xz(i)[1] - z))[:k]
    def find(self, tag): return next(i for i, n in enumerate(self.nodes) if n['tag'] == tag)

    def path(self, start, goal):
        s = self.nearest(*start)[0]; g = self.nearest(*goal)[0]
        dist = {s: 0}; came = {s: None}; q = [(0, 0, s)]
        while q:
            _, d, c = heapq.heappop(q)
            if c == g: break
            if d > dist[c]: continue
            for n, k in self.adj[c]:
                nd = d + self.links[k][2] + self.penalty.get(k, 0)
                if nd < dist.get(n, 1e18): dist[n] = nd; came[n] = (c, k); heapq.heappush(q, (nd + math.dist(self.xz(n), self.xz(g)), nd, n))
        if g not in came: return None
        out = []; c = g; self.last_links = []
        while c is not None:
            out.append(self.xz(c)); prev = came[c]
            if prev: self.last_links.append(prev[1])
            c = prev[0] if prev else None
        out = out[::-1]; self.last_links = self.last_links[::-1]
        if math.dist(start, out[0]) < 0.3: out = out[1:]
        return [start] + out + ([goal] if math.dist(goal, out[-1] if out else start) > 0.05 else [])

    def learn_block(self, x, z, r=None):
        """penalise the graph link closest to (x, z)"""
        def segd(k):
            a, b = self.xz(self.links[k][0]), self.xz(self.links[k][1]); vx, vz = b[0] - a[0], b[1] - a[1]
            t = max(0, min(1, ((x - a[0]) * vx + (z - a[1]) * vz) / max(1e-9, vx * vx + vz * vz)))
            return math.hypot(a[0] + t * vx - x, a[1] + t * vz - z)
        k = min(range(len(self.links)), key=segd); self.penalty[k] = self.penalty.get(k, 0) + 50
        return k


class Bot:
    """player 1 by controller input. Every method reads memory only; position is never written."""
    def __init__(self, f, nav=None):
        self.f = f; self.nav = nav; self.trace = []; self.samples = []

    # ---- observation
    def area(self):
        p = self.f.read_u32(CUR_AREA)
        return self.f.read_u32(p + 0x11c) if 0x08800000 <= p < 0x0a000000 else -1

    def pos(self):
        c = self.f.read_u32(P1)
        if not 0x08800000 <= c < 0x0c000000: return None
        return struct.unpack('<3f', self.f.read(c + 0x6c, 12))

    def loaded(self): return self.f.read_u32(NEXT_LEVEL) == 0xffffffff and self.pos() is not None

    def note(self, **kw):
        kw['t'] = round(time.time(), 2); self.trace.append(kw)

    # ---- action
    def press(self, button, frames=6): self.f.press(button, frames=frames)
    def wait(self, frames): self.f.wait_frames(frames, timeout=max(30, frames / 20))

    def _mapping(self):
        """least squares stick -> world displacement over the last samples: [[ax, bx], [az, bz]]"""
        S = self.samples[-12:]
        if len(S) < 4: return None
        sxx = sum(s[0] * s[0] for s in S); syy = sum(s[1] * s[1] for s in S); sxy = sum(s[0] * s[1] for s in S)
        det = sxx * syy - sxy * sxy
        if abs(det) < 1e-6: return None
        res = []
        for k in (2, 3):
            px = sum(s[0] * s[k] for s in S); py = sum(s[1] * s[k] for s in S)
            res.append(((px * syy - py * sxy) / det, (py * sxx - px * sxy) / det))
        return res

    def _probe(self):
        """learn the mapping: short pushes on each axis"""
        for sx, sy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            a = self.pos(); self.f.stick(sx, sy); self.wait(6); b = self.pos()
            if a and b: self.samples.append((sx, sy, b[0] - a[0], b[2] - a[2]))
        self.f.stick(0, 0)

    def steer(self, tx, tz, tol=0.15, frames=240):
        """walk straight toward (tx, tz) until within tol; returns (reached, position)"""
        if self._mapping() is None: self._probe()
        last = self.pos(); still = 0; f0 = 0
        while f0 < frames:
            p = self.pos()
            if p is None: break
            dx, dz = tx - p[0], tz - p[2]
            if math.hypot(dx, dz) < tol: self.f.stick(0, 0); return True, p
            m = self._mapping() or ((1, 0), (0, 1))
            (ax, bx), (az, bz) = m; det = ax * bz - bx * az
            if abs(det) < 1e-6: self._probe(); continue
            sx = (dx * bz - bx * dz) / det; sy = (ax * dz - dx * az) / det; n = max(abs(sx), abs(sy)) or 1
            sx, sy = sx / n, sy / n
            self.f.stick(sx, sy); self.wait(4); f0 += 4
            q = self.pos()
            if q:
                self.samples.append((sx, sy, q[0] - p[0], q[2] - p[2]))
                if math.hypot(q[0] - p[0], q[2] - p[2]) < 0.004: still += 1
                else: still = 0
                if still >= 6:                                  # stuck: do what a player does, then give up on this leg
                    ahead = (q[0] + 0.18 * dx / max(1e-6, math.hypot(dx, dz)), q[2] + 0.18 * dz / max(1e-6, math.hypot(dx, dz)))
                    self.unstick_tries = getattr(self, 'unstick_tries', 0) + 1
                    if self.unstick_tries <= 2:                 # 1-2: use the Force on what is in the way (hold circle
                        self.note(ev='stuck', at=[round(v, 2) for v in q], action='force')   # facing it), let it finish
                        self.f.stick(sx * 0.3, sy * 0.3); self.wait(4); self.f.stick(0, 0)
                        self.f.hold('circle'); self.wait(150); self.f.hold('circle', False); self.wait(90)
                        still = 0; continue
                    if self.unstick_tries == 3:                 # 3: hit it and jump (boxes, breakable bricks)
                        self.note(ev='stuck', at=[round(v, 2) for v in q], action='attack')
                        for _ in range(4): self.press('square', 4); self.wait(10)
                        self.press('cross', 4); self.f.stick(sx, sy); self.wait(20)
                        still = 0; continue
                    if self.nav: self.nav.learn_block(*ahead)
                    self.note(ev='stuck', at=[round(v, 2) for v in q], blocked=[round(v, 2) for v in ahead])
                    self.f.stick(-sx, -sy); self.wait(8); self.f.stick(0, 0); self.unstick_tries = 0
                    return False, self.pos()
                if still == 0: self.unstick_tries = 0
        self.f.stick(0, 0)
        return False, self.pos()

    def walk_to(self, x, z, tol=0.2, max_frames=3600):
        """A* path on the area's grid, then steer from waypoint to waypoint; re-plans when a leg fails"""
        t0 = self.f.ticks(); report = dict(goal=[x, z], legs=0, replans=0)
        for attempt in range(12):
            p = self.pos()
            path = self.nav.path((p[0], p[2]), (x, z)) if self.nav else [(x, z)]
            if not path: report['error'] = 'no path'; break
            self.note(ev='path', n=len(path), pts=[[round(a, 2), round(b, 2)] for a, b in path])
            ok = True
            for wx, wz in path[1:]:
                reached, q = self.steer(wx, wz, tol=tol if (wx, wz) == path[-1] else 0.25)
                report['legs'] += 1
                if not reached: ok = False; break
            if ok: break
            report['replans'] += 1
        q = self.pos(); report['at'] = [round(v, 3) for v in q] if q else None
        report['reached'] = bool(q and math.hypot(q[0] - x, q[2] - z) <= max(tol, 0.25))
        report['frames'] = int((self.f.ticks() - t0) / (222e6 / 60))
        self.note(ev='walk', **report)
        return report

    # ---- checkpoints (PPSSPP with tools/ppsspp patch: savestate.* debugger requests)
    def save_state(self, path): return self._state('savestate.save', path)
    def load_state(self, path): return self._state('savestate.load', path)

    def _state(self, ev, path):
        f = self.f; f.pausing = True
        try:
            f.call(ev, path=os.path.abspath(path)); f._send('cpu.stepping', {})
            for k in range(400):
                st = f.call('savestate.status')
                if st.get('done'): return bool(st.get('ok')), st.get('message')
                time.sleep(0.02)
            return False, 'timeout'
        finally:
            f._send('cpu.resume', {}); time.sleep(0.05); f.pausing = False; f._last_tick = None
