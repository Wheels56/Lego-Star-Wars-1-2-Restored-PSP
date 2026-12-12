"""OS window capture of PPSSPP (PrintWindow), never PPSSPP's own screenshot. grab(path, scale) -> True/False
macOS: the frame is read from emulated VRAM of the test emulator (LT_PORT, default 45011; tools/harness/vramshot.py),
front buffer 0 in 8888."""
import os, sys
from PIL import Image
if sys.platform == 'darwin':
    def grab(path, scale=0.5):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'tools', 'harness'))
        import fast, vramshot
        try:
            f = fast.Fast.attach(fast.DEFAULT_PORT); tmp = path + '.tmp.png'
            vramshot.shot(f, tmp, 0, '8888'); im = Image.open(tmp).convert('RGB'); os.remove(tmp)
            im.resize((max(1, int(480 * scale * 2)), max(1, int(272 * scale * 2)))).save(path); return True
        except Exception:
            return False
else:
    import ctypes, ctypes.wintypes as wt
    u = ctypes.windll.user32; g = ctypes.windll.gdi32
    def _find():
        res = []
        def cb(h, l):
            n = ctypes.create_unicode_buffer(200); u.GetWindowTextW(h, n, 200)
            if n.value.startswith('PPSSPP') and u.IsWindowVisible(h): res.append(h)
            return True
        u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)(cb), 0)
        return res[0] if res else None
    def grab(path, scale=0.5):
        h = _find()
        if not h: return False
        r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r)); w, ht = r.right - r.left, r.bottom - r.top
        dc = u.GetWindowDC(h); mdc = g.CreateCompatibleDC(dc); bmp = g.CreateCompatibleBitmap(dc, w, ht); g.SelectObject(mdc, bmp)
        u.PrintWindow(h, mdc, 2)
        class BI(ctypes.Structure):
            _fields_ = [('s', wt.DWORD), ('w', wt.LONG), ('h', wt.LONG), ('p', wt.WORD), ('b', wt.WORD), ('c', wt.DWORD), ('z', wt.DWORD), ('x', wt.LONG), ('y', wt.LONG), ('u', wt.DWORD), ('i', wt.DWORD)]
        bi = BI(ctypes.sizeof(BI), w, -ht, 1, 32, 0, 0, 0, 0, 0, 0); buf = ctypes.create_string_buffer(w * ht * 4)
        g.GetDIBits(mdc, bmp, 0, ht, buf, ctypes.byref(bi), 0)
        g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(h, dc)
        im = Image.frombuffer('RGBA', (w, ht), buf, 'raw', 'BGRA', 0, 1).convert('RGB')
        im.resize((int(w * scale), int(ht * scale))).save(path); return True
