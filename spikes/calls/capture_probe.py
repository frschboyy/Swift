"""Does WDA_EXCLUDEFROMCAPTURE hold here? A small magenta window for a few seconds, never focused; only its own
rectangle is read back (GDI BitBlt, and DXGI desktop duplication copying just that box). Nothing is saved.

    python spikes/calls/capture_probe.py
"""
import ctypes, time
from ctypes import POINTER, byref, c_int, c_uint, c_void_p, wintypes as wt
import win32api, win32con, win32gui, win32ui

u32 = ctypes.windll.user32
u32.SetProcessDpiAwarenessContext(c_void_p(-4))
W, H = 160, 90
MAGENTA = (255, 0, 255)
BRUSH = win32gui.CreateSolidBrush(win32api.RGB(*MAGENTA))


def window(owner=0, dx=0):
    cls = "SwiftCaptureProbe"
    wc = win32gui.WNDCLASS()
    wc.lpszClassName, wc.lpfnWndProc = cls, {}
    try:
        win32gui.RegisterClass(wc)
    except Exception:
        pass
    ex = win32con.WS_EX_TOPMOST | win32con.WS_EX_TOOLWINDOW | win32con.WS_EX_NOACTIVATE
    h = win32gui.CreateWindowEx(ex, cls, "probe", win32con.WS_POPUP, 40 + dx, 40, W, H, owner, 0, 0, None)
    u32.ShowWindow(h, 4)  # SW_SHOWNOACTIVATE
    return h


def pump(s=0.4, *paint):
    end = time.time() + s
    while time.time() < end:
        for h in paint:  # painted directly: a class brush isn't applied through pywin32
            dc = win32gui.GetDC(h); win32gui.FillRect(dc, (0, 0, W, H), BRUSH); win32gui.ReleaseDC(h, dc)
        win32gui.PumpWaitingMessages(); time.sleep(0.01)


def gdi(x, y):
    d = win32gui.GetDC(0)
    src = win32ui.CreateDCFromHandle(d); mem = src.CreateCompatibleDC(); bmp = win32ui.CreateBitmap()
    bmp.CreateCompatibleBitmap(src, W, H); mem.SelectObject(bmp)
    mem.BitBlt((0, 0), (W, H), src, (x, y), win32con.SRCCOPY)
    c = mem.GetPixel(W // 2, H // 2)
    return (c & 255, c >> 8 & 255, c >> 16 & 255) == MAGENTA


def call(p, i, *args, types=()):
    vt = ctypes.cast(p, POINTER(POINTER(c_void_p))).contents
    return ctypes.WINFUNCTYPE(ctypes.c_long, c_void_p, *types)(vt[i])(p, *args)


class GUID(ctypes.Structure):
    _fields_ = [("a", c_uint), ("b", wt.WORD), ("c", wt.WORD), ("d", ctypes.c_ubyte * 8)]
def guid(s):
    g = GUID(); ctypes.windll.ole32.CLSIDFromString(s, byref(g)); return g
class TEX(ctypes.Structure):
    _fields_ = [(n, c_uint) for n in "w h mips arr fmt count quality usage bind cpu misc".split()]
class BOX(ctypes.Structure):
    _fields_ = [(n, c_uint) for n in "l t f r b k".split()]
class MAP(ctypes.Structure):
    _fields_ = [("p", c_void_p), ("row", c_uint), ("depth", c_uint)]


class Dup:
    def __init__(self):
        fac = c_void_p()
        ctypes.windll.dxgi.CreateDXGIFactory1(byref(guid("{770aae78-f26f-4dba-a829-253c83d1b387}")), byref(fac))
        for i in range(8):
            ad = c_void_p()
            if call(fac, 12, i, byref(ad), types=(c_uint, c_void_p)):
                break
            out = c_void_p()
            if call(ad, 7, 0, byref(out), types=(c_uint, c_void_p)):
                continue
            self.dev, self.ctx = c_void_p(), c_void_p()
            if ctypes.windll.d3d11.D3D11CreateDevice(ad, 0, None, 0, None, 0, 7, byref(self.dev), None, byref(self.ctx)) < 0:
                continue
            o1, self.dup = c_void_p(), c_void_p()
            call(out, 0, byref(guid("{00cddea8-939b-4b83-a340-a685226666cc}")), byref(o1), types=(c_void_p, c_void_p))
            hr = call(o1, 22, self.dev, byref(self.dup), types=(c_void_p, c_void_p))
            if hr == 0:
                return
        raise OSError("no duplication")

    def sees(self, x, y, h):
        seen = None
        for _ in range(6):  # the last frame wins; only the window's box is copied
            info, res = (ctypes.c_byte * 64)(), c_void_p()
            pump(0.05, h)
            if call(self.dup, 8, 150, byref(info), byref(res), types=(c_uint, c_void_p, c_void_p)):
                continue
            tex = c_void_p()
            call(res, 0, byref(guid("{6f15aaf2-d208-4e89-9ab4-489535d34f9c}")), byref(tex), types=(c_void_p, c_void_p))
            d = TEX(); ctypes.WINFUNCTYPE(None, c_void_p, c_void_p)(ctypes.cast(tex, POINTER(POINTER(c_void_p))).contents[10])(tex, byref(d))
            sd, st = TEX(W, H, 1, 1, d.fmt, 1, 0, 3, 0, 0x20000, 0), c_void_p()
            call(self.dev, 5, byref(sd), None, byref(st), types=(c_void_p, c_void_p, c_void_p))
            vt = ctypes.cast(self.ctx, POINTER(POINTER(c_void_p))).contents
            ctypes.WINFUNCTYPE(None, c_void_p, c_void_p, c_uint, c_uint, c_uint, c_uint, c_void_p, c_uint, c_void_p)(vt[46])(
                self.ctx, st, 0, 0, 0, 0, tex, 0, byref(BOX(x, y, 0, x + W, y + H, 1)))
            m = MAP()
            if call(self.ctx, 14, st, 0, 1, 0, byref(m), types=(c_void_p, c_uint, c_uint, c_uint, c_void_p)) == 0:
                px = ctypes.string_at(m.p + m.row * (H // 2) + 4 * (W // 2), 4)
                seen = (px[0], px[1], px[2]) == MAGENTA
                ctypes.WINFUNCTYPE(None, c_void_p, c_void_p, c_uint)(vt[15])(self.ctx, st, 0)
            call(self.dup, 14)
        return seen


def affinity(h):
    v = wt.DWORD(); ok = u32.GetWindowDisplayAffinity(h, byref(v)); return hex(v.value) if ok else "err"


def main():
    h = window()
    try:
        dup = Dup()
    except OSError as e:
        dup = None; print("dxgi:", e)
    def row(name, h=h, dx=0):
        pump(0.4, h)
        print(f"{name:52} affinity {affinity(h):5} GDI sees it: {gdi(40 + dx, 40)!s:5} DXGI sees it: {dup.sees(40 + dx, 40, h) if dup else 'n/a'}")
    try:
        row("no exclusion (control)")
        u32.SetWindowDisplayAffinity(h, 0x11); row("excluded")
        ex = u32.GetWindowLongW(h, -20)
        u32.SetWindowLongW(h, -20, ex | 0x80000 | 0x20); row("click-through on (layered, transparent)")
        u32.SetWindowLongW(h, -20, ex); row("click-through off")
        u32.ShowWindow(h, 0); pump(); u32.ShowWindow(h, 4); row("hidden and shown again")
        u32.SetWindowPos(h, -1, 40, 40, W, H, 0x10 | 0x40); row("placed again on top")
        tip = window(owner=h, dx=W + 20); row("a popup the excluded window owns (like a tooltip)", tip, W + 20)
        win32gui.DestroyWindow(tip)
    finally:
        win32gui.DestroyWindow(h)


main()
