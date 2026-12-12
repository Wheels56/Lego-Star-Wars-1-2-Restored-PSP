"""PINE client for PCSX2 (the original PS2 LSW1 as a reference). PCSX2: Settings > Advanced > PINE (EnablePINE = true).
Socket: macOS / Linux $TMPDIR (or /tmp) /pcsx2.sock for the default slot 28011, pcsx2.sock.<slot> otherwise; Windows TCP.
    p = Pine(); p.read32(0x3662b8); p.write32(0x3662b8, 2); p.status()
LSW1 (SLUS-210.83) addresses used by the tests: next area 0x3662b8 (-1 none; LSW1 area index, manifest 'lsw1_index'),
reset request 0x345d90, P1 / P2 character 0x35f4f0 / 0x35f4f4 (see work/lsw1_levels/src)."""
import os, socket, struct, sys, tempfile

LSW1_NEXT_AREA, LSW1_RESET_REQ, LSW1_PCHAR = 0x3662b8, 0x345d90, 0x35f4f0


class Pine:
    R8, R16, R32, R64, W8, W16, W32, W64, VERSION, STATUS = 0, 1, 2, 3, 4, 5, 6, 7, 8, 15

    def __init__(self, slot=28011):
        if sys.platform == 'win32':
            self.s = socket.create_connection(('127.0.0.1', slot))
        else:
            base = os.environ.get('XDG_RUNTIME_DIR') or os.environ.get('TMPDIR') or tempfile.gettempdir()
            path = os.path.join(base, 'pcsx2.sock' if slot == 28011 else 'pcsx2.sock.%d' % slot)
            if not os.path.exists(path): path = os.path.join('/tmp', os.path.basename(path))
            self.s = socket.socket(socket.AF_UNIX); self.s.connect(path)

    def _call(self, payload):
        self.s.sendall(struct.pack('<I', len(payload) + 4) + payload)
        hdr = self._recv(4); n, = struct.unpack('<I', hdr); body = self._recv(n - 4)
        if body[0] != 0: raise RuntimeError('PINE call failed')
        return body[1:]

    def _recv(self, n):
        b = b''
        while len(b) < n:
            c = self.s.recv(n - len(b))
            if not c: raise ConnectionError('PINE socket closed')
            b += c
        return b

    def read32(self, a): return struct.unpack('<I', self._call(struct.pack('<BI', self.R32, a)))[0]
    def read8(self, a): return self._call(struct.pack('<BI', self.R8, a))[0]
    def write32(self, a, v): self._call(struct.pack('<BII', self.W32, a, v & 0xffffffff))
    def write8(self, a, v): self._call(struct.pack('<BIB', self.W8, a, v & 0xff))
    def read(self, a, n): return b''.join(struct.pack('<I', self.read32(a + k)) for k in range(0, n, 4))[:n]
    def read_block(self, a, n, batch=40000):
        """n bytes from a (8-byte aligned), many R64 commands per PINE message"""
        out = bytearray()
        for base in range(a, a + n, 8 * batch):
            k = min(batch, (a + n - base + 7) // 8)
            body = self._call(b''.join(struct.pack('<BI', self.R64, base + 8 * i) for i in range(k)))
            out += body[:8 * k]
        return bytes(out[:n])
    def readf(self, a): return struct.unpack('<f', struct.pack('<I', self.read32(a)))[0]
    def writef(self, a, v): self.write32(a, struct.unpack('<I', struct.pack('<f', v))[0])
    def status(self): return struct.unpack('<I', self._call(struct.pack('<B', self.STATUS)))[0]   # 0 running, 1 paused, 2 shutdown
    def version(self):
        r = self._call(struct.pack('<B', self.VERSION)); return r[4:].split(b'\0')[0].decode()



def lsw1_teleport(p, x, y, z, player=0, hold=0.5):
    """LSW1 character position +0x68 (and its copies +0x98; +0x8c / +0xa4 are the same 0.21 higher), as fast.teleport does
    for the port's +0x6c block; repeated for `hold` s so the game latches it"""
    import time
    c = p.read32(LSW1_PCHAR + 4 * player); end = time.time() + hold
    while True:
        for off, dy in ((0x68, 0), (0x98, 0), (0x8c, 0.21), (0xa4, 0.21)):
            for k, v in enumerate((x, y + dy, z)): p.writef(c + off + 4 * k, v)
        if time.time() >= end: return c
        time.sleep(0.05)

if __name__ == '__main__':
    p = Pine(); print(p.version(), 'status', p.status(), 'next area', hex(p.read32(LSW1_NEXT_AREA)))
