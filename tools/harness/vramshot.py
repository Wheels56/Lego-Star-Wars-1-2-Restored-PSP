"""Picture of the PSP screen read straight from emulated VRAM (for the headless emulator, which has no window).
LSW2 PSP double-buffers 512-pixel-wide frames in VRAM; this saves every candidate buffer and format, so the right
one can be chosen once and then passed as --buf / --fmt.
usage: python tools/harness/vramshot.py [--port 45011] [--out DIR] [--buf N] [--fmt 8888|565|5551|4444]"""
import argparse, os, sys, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fast import Fast
from PIL import Image

VRAM, W, H, STRIDE = 0x04000000, 480, 272, 512


def decode(raw, fmt):
    if fmt == '8888':
        im = Image.frombuffer('RGBA', (STRIDE, H), raw[:STRIDE * H * 4], 'raw', 'RGBA', 0, 1)
        return im.crop((0, 0, W, H)).convert('RGB')
    px = struct.unpack('<%dH' % (STRIDE * H), raw[:STRIDE * H * 2]); out = bytearray()
    for y in range(H):
        for v in px[y * STRIDE:y * STRIDE + W]:
            if fmt == '565': r, g, b = (v & 31) << 3, ((v >> 5) & 63) << 2, ((v >> 11) & 31) << 3
            elif fmt == '5551': r, g, b = (v & 31) << 3, ((v >> 5) & 31) << 3, ((v >> 10) & 31) << 3
            else: r, g, b = (v & 15) << 4, ((v >> 4) & 15) << 4, ((v >> 8) & 15) << 4
            out += bytes((r, g, b))
    return Image.frombytes('RGB', (W, H), bytes(out))


def shot(f, path, buf=None, fmt=None):
    """save one picture (buf / fmt known) or all candidates (path gets _bN_FMT); returns the paths"""
    paths = []
    for b in ([buf] if buf is not None else range(3)):
        for fm in ([fmt] if fmt else ('8888', '565')):
            size = STRIDE * H * (4 if fm == '8888' else 2)
            off = b * size
            raw = b''.join(f.read(VRAM + off + k, min(0x10000, size - k)) for k in range(0, size, 0x10000))
            p = path if (buf is not None and fmt) else path.replace('.png', '_b%d_%s.png' % (b, fm))
            decode(raw, fm).save(p); paths.append(p)
    return paths


if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('--port', type=int, default=45011); a.add_argument('--out', default='vram.png')
    a.add_argument('--buf', type=int); a.add_argument('--fmt')
    o = a.parse_args()
    print('\n'.join(shot(Fast.attach(o.port), os.path.abspath(o.out), o.buf, o.fmt)))
