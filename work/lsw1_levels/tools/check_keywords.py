r"""Static check: script commands (.scp) and level-file keywords (.txt) used by the converted LSW1 levels that the PSP
engine does not know. Unknown words are ignored by the PSP parsers, so each one is behaviour LSW1 had and our build
silently lacks.

Script lines are checked against what is REGISTERED, not just against strings in BOOT.BIN (a string can exist for an
unrelated reason: LSW1's condition IAm was "known" that way while the PSP condition table had only IAmA):
  conditions (`if X ...`)  -> the PSP condition table 0x255694 (12-byte {name, eval, resolve}) + the port's own names
  actions (other lines)    -> the PSP action table 0x255cf4 (8-byte {name, fn}) + the port's own names
The port's names are the command-like string literals of work/lsw1_levels/src/*.c (a superset: the C code registers
them in several ways). Level .txt keywords are still checked against BOOT.BIN strings.
usage: python work/lsw1_levels/tools/check_keywords.py      (exit 1 when a script command is unknown)
"""
import os, re, sys, struct, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
WORKROOT = os.path.expanduser('~/dev/lsw-work/root')            # the Mac build keeps its output under the work root
FILES = next(p for p in (os.path.join(r, 'work', 'lsw1_levels', 'build', 'lsw1', 'files', 'levels', 'lsw1') for r in (ROOT, WORKROOT))
             if os.path.isdir(p))
BOOTP = next(p for p in (os.path.join(ROOT, 'work', 'inject', 'in', 'BOOT.BIN'),
                         os.path.join(ROOT, 'LEGO Star Wars II - PSP', 'PSP_GAME', 'SYSDIR', 'BOOT.BIN')) if os.path.exists(p))
B = open(BOOTP, 'rb').read(); BL = B.lower()
phoff, phn = struct.unpack_from('<I', B, 0x1c)[0], struct.unpack_from('<H', B, 0x2c)[0]
SEGS = [(s[1], s[2], s[4]) for s in (struct.unpack_from('<8I', B, phoff + 32 * i) for i in range(phn)) if s[0] == 1]


def a2o(a):
    for off, va, sz in SEGS:
        if va <= a < va + sz: return off + a - va


def cstr(a):
    o = a2o(a)
    if o is None: return None
    s = B[o:B.index(b'\0', o)]
    return s.decode('latin-1') if 0 < len(s) < 64 else None


def table(at, stride, n):
    return {cstr(struct.unpack_from('<I', B, a2o(at + stride * k))[0]).lower() for k in range(n)} - {None}


def command_tables():
    """every run of >= 8 records {name*, code*} (stride 8 or 12) in the data: the PSP keeps its script commands in several
    tables (0x243c20 general conditions, 0x255694 / 0x255cf4 the level-script ones, ...)"""
    out = {}
    for off, va, sz in SEGS:
        for stride in (8, 12):
            a = va
            while a < va + sz - stride:
                n = 0
                while True:
                    o = a2o(a + stride * n)
                    if o is None or o + 8 > len(B): break
                    w0, w1 = struct.unpack_from('<II', B, o)
                    if not (0x1000 <= w1 < 0x200000) or cstr(w0) is None or not re.match(r'^[A-Z][A-Za-z0-9_]+$', cstr(w0)): break
                    n += 1
                if n >= 8:
                    out[(a, stride)] = [cstr(struct.unpack_from('<I', B, a2o(a + stride * k))[0]) for k in range(n)]
                    a += stride * n
                else: a += 4
    return out


TABLES = command_tables()
REG = {w.lower() for names in TABLES.values() for w in names}
COND = ACT = REG                                                  # a name in any command table counts
PORT = set()
src = os.path.join(ROOT, 'work', 'lsw1_levels', 'src')
for f in os.listdir(src):
    if f.endswith('.c'):
        PORT |= {w.lower() for w in re.findall(r'"([A-Z][A-Za-z0-9_]*)"', open(os.path.join(src, f), encoding='latin-1').read())}
known = lambda w: (b'\0' + w.lower().encode() + b'\0') in BL or (w.lower().encode() + b'=') in BL or \
    (b'\0' + w.lower().encode() + b'=') in BL
cond = collections.defaultdict(set); act = collections.defaultdict(set); txt = collections.defaultdict(set)
for d, _, fs in os.walk(FILES):
    for f in fs:
        p = os.path.join(d, f); rel = os.path.relpath(p, FILES); where = rel.split(os.sep)[2] if rel.count(os.sep) > 2 else rel
        t = open(p, 'rb').read().decode('latin-1')
        t = re.sub(r'//[^\n]*|;[^\n]*', '', t)
        if f.endswith('.scp'):
            for m in re.finditer(r'(?m)^\s*(if\s+)?([A-Za-z_][A-Za-z0-9_]*)', t):
                w = m.group(2)
                if w.lower() in ('state', 'conditions', 'actions', 'if', 'goto', 'and', 'or'): continue
                (cond if m.group(1) else act)[w].add(where)
            for m in re.finditer(r'(?i)\b(?:and|or)\s+(?:if\s+)?([A-Za-z_][A-Za-z0-9_]*)', t):     # chained conditions
                cond[m.group(1)].add(where)
        elif f.endswith('.txt') and os.sep + 'ai' + os.sep not in p:
            for m in re.finditer(r'(?m)(?:^|,)\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?==|,|$)', t):
                txt[m.group(1)].add(where)
bad = 0
for name, d, reg in (('script conditions', cond, COND | PORT), ('script actions', act, ACT | PORT)):
    unk = sorted(w for w in d if w.lower() not in reg)
    bad += len(unk)
    print('== %s: %d used, %d not registered (%d PSP command tables, %d names; port %d names)' % (name, len(d), len(unk), len(TABLES), len(REG), len(PORT)))
    for w in unk: print('  %-28s %s' % (w, ', '.join(sorted(d[w])[:8]) + (' ...' if len(d[w]) > 8 else '')))
unk = sorted(w for w in txt if not known(w))
print('== level .txt keywords: %d used, %d unknown to the PSP engine (strings)' % (len(txt), len(unk)))
for w in unk: print('  %-28s %s' % (w, ', '.join(sorted(txt[w])[:8]) + (' ...' if len(txt[w]) > 8 else '')))
sys.exit(1 if bad else 0)
