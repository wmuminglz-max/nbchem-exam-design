"""实验装置图：由元件拼装。单位为磅；元件原点在底部中心，除非另注。"""
import math
import re
import numpy as np
from matplotlib.path import Path
from matplotlib.patches import PathPatch, Circle, Polygon
from . import guard
from .common import Canvas, text_size

LW = 1.0


class Pen:
    """带平移、旋转的画笔。"""

    def __init__(self, cv, x=0, y=0, ang=0, z=3):
        self.cv, self.o, self.z = cv, np.array([x, y], float), z
        a = math.radians(ang); self.R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])

    def g(self, p): return self.R @ np.array(p, float) + self.o
    def d(self, v): return self.R @ np.array(v, float)

    def line(self, pts, lw=LW, dz=0, **k):
        P = np.array([self.g(p) for p in pts]); self.cv.line(P[:, 0], P[:, 1], lw=lw, zorder=self.z + dz, **k)

    def shape(self, pts, fill="white", lw=LW, dz=0, open_top=False, ec="k", codes=None):
        P = [tuple(self.g(p)) for p in pts]; pa = Path(P, codes) if codes else Path(P + [P[0]], closed=True)
        if fill: self.cv.patch(PathPatch(pa, fc=fill, ec="none", zorder=self.z + dz), P)
        if lw:
            if open_top or codes: self.cv.patch(PathPatch(Path(P, codes) if codes else Path(P), fc="none", ec=ec, lw=lw, zorder=self.z + dz + .02, capstyle="round", joinstyle="round"), P)
            else: self.cv.patch(PathPatch(pa, fc="none", ec=ec, lw=lw, zorder=self.z + dz + .02), P)
        return pa

    def circle(self, c, r, fill="white", lw=LW, dz=0, ec="k"):
        c = self.g(c); self.cv.patch(Circle(c, r, fc=fill or "none", ec=ec if lw else "none", lw=lw, zorder=self.z + dz), [(c[0] - r, c[1] - r), (c[0] + r, c[1] + r)])

    def liquid(self, clip, level, x0, x1, y0, dz=.01):
        """在 clip 轮廓内画到 level（世界坐标水平）的液体：液面线 + 短横线。"""
        ax = self.cv.ax
        def add(xs, ys, lw):
            l, = ax.plot(xs, ys, color="k", lw=lw, zorder=self.z + dz, solid_capstyle="butt"); l._deco = True; l.set_clip_path(PathPatch(clip, transform=ax.transData))
        r = ax.fill_between([x0, x1], y0, level, color="#eef1f4", lw=0, zorder=self.z + dz - .002); r.set_clip_path(PathPatch(clip, transform=ax.transData))
        add([x0, x1], [level, level], .8); k = 0; y = level - 3.6
        while y > y0:
            x = x0 + (k % 3) * 4
            while x < x1: add([x, min(x + 6, x1)], [y, y], .45); x += 11
            y -= 3.6; k += 1

    def dots(self, clip, box, n=70, seed=1, r=.9, dz=.015, fill="k"):
        rng = np.random.default_rng(seed); x0, y0, x1, y1 = box; cp = PathPatch(clip, transform=self.cv.ax.transData)
        for x, y in zip(rng.uniform(x0, x1, n), rng.uniform(y0, y1, n)):
            q = self.g((x, y)); c = Circle(q, r, fc=fill, ec="k", lw=.4, zorder=self.z + dz); self.cv.ax.add_patch(c); c.set_clip_path(cp)

    def tube(self, pts, w=4.4, dz=1.2):
        P = np.array([self.g(p) for p in pts]); draw_tube(self.cv, P, w, self.z + dz)

    def stopper(self, y, hw, h=9, dz=.8):
        self.shape([(-hw + 1.2, y - 3.5), (-hw - .8, y + h - 3.5), (hw + .8, y + h - 3.5), (hw - 1.2, y - 3.5)], fill="#8c8c8c", dz=dz)
        return y + h - 3.5


def draw_tube(cv, P, w=4.4, z=5):
    cv.line(P[:, 0], P[:, 1], lw=w, zorder=z, cap="butt"); cv.line(P[:, 0], P[:, 1], lw=w - 2 * .85, color="white", zorder=z + .01, cap="butt")
    # 端口处白色芯略伸出，保持管口开放
    for a, b in ((P[0], P[1]), (P[-1], P[-2])):
        u = (a - b) / (np.linalg.norm(a - b) or 1); q = a + u * .7; cv.ax.plot([a[0] - u[0], q[0]], [a[1] - u[1], q[1]], lw=w - 1.7, color="white", zorder=z + .02, solid_capstyle="butt")


def smooth(pts, r):
    """折线转角处用二次曲线倒圆，返回 (顶点, codes)。"""
    V, C = [pts[0]], [Path.MOVETO]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        a, b, c = map(lambda t: np.array(t, float), (a, b, c)); u, v = (a - b), (c - b); lu, lv = np.linalg.norm(u), np.linalg.norm(v); k = min(r, lu / 2, lv / 2)
        V += [tuple(b + u / lu * k), tuple(b), tuple(b + v / lv * k)]; C += [Path.LINETO, Path.CURVE3, Path.CURVE3]
    V.append(pts[-1]); C.append(Path.LINETO); return V, C


def neck_ports(p, it, ytop, hw, ylong, yshort, ports):
    """瓶塞及插入的导管。tubes: {"名称":"long|short|hole"}，按从左到右排列。"""
    T = it.get("tubes")
    if not T:
        if it.get("stopper"): p.stopper(ytop, hw)
        return
    yt = p.stopper(ytop, hw) if it.get("stopper", True) else ytop
    n = len(T); xs = np.linspace(-hw * .55, hw * .55, n) if n > 1 else [0]
    for x, (nm, k) in zip(xs, T.items()):
        if k != "hole": p.tube([(x, ylong if k == "long" else yshort), (x, yt + 6)], w=min(4.4, 2 * hw / (n + .6)))
        ports[nm] = (p.g((x, yt + (6 if k != "hole" else 0))), p.d((0, 1)))


# ---------- 元件 ----------
def round_flask(cv, it, x, y):
    p = Pen(cv, x, y); R, nw, nh = it.get("R", 25), 10 if len(it.get("tubes", {})) > 1 else 7, it.get("neck", 20); a = math.asin(nw / R); ports = {}
    arc = [(R * math.sin(t), R - R * math.cos(t)) for t in np.linspace(-(math.pi - a), math.pi - a, 90)]; top = arc[0][1]
    n = it.get("necks", 1)
    if n > 1:
        for s, nm in ((-1, "left"), (1, "right")):
            if n == 2 and nm != it.get("side", "right"): continue
            q = Pen(cv, *p.g((0, R)), ang=-s * 40); q.shape([(-5.5, R - 3), (-5.5, R + 13), (5.5, R + 13), (5.5, R - 3)], open_top=False, dz=-.1)
            if nm in it.get("plug", []): q.stopper(R + 13, 5.5, 7)
            ports[nm] = (q.g((0, R + 13)), q.d((0, 1)))
    if it.get("side_arm"):          # 蒸馏烧瓶支管
        q0 = (nw - 1, top + nh * .55); q1 = (nw + 24, top + nh * .55 - 9); p.tube([q0, q1], dz=-.2); d = np.array(q1) - q0; ports["arm"] = (p.g(q1), p.d(d / np.linalg.norm(d)))
    body = [(-nw, top + nh)] + arc + [(nw, top + nh)]; clip = p.shape(body, open_top=True)
    if it.get("liquid"): p.liquid(clip, y + 2 * R * it["liquid"], x - R, x + R, y)
    if it.get("solid"): p.dots(clip, (-R * .7, 1, R * .7, 7), 40, r=1.3)
    if it.get("stir"): p.shape([(-6, 2), (-6, 4.6), (6, 4.6), (6, 2)], fill="k", dz=.3)
    neck_ports(p, it, top + nh, nw, 6, top + 4, ports)
    ports["top"] = (p.g((0, top + nh)), p.d((0, 1))); return ports, R


def conical_flask(cv, it, x, y):
    p = Pen(cv, x, y); W, H, nw, nh = it.get("W", 25), it.get("H", 46), it.get("nw", 10 if len(it.get("tubes", {})) > 1 else 8), 11; ports = {}
    if it.get("side_arm"): p.tube([(nw - 1, H + 1), (nw + 17, H + 1)], dz=-.2); ports["arm"] = (p.g((nw + 17, H + 1)), p.d((1, 0)))
    V, C = smooth([(-nw, H + nh), (-nw, H - 2), (-W, 0), (W, 0), (nw, H - 2), (nw, H + nh)], 5); clip = p.shape(V, codes=C, open_top=True)
    if it.get("liquid"): p.liquid(clip, y + H * it["liquid"], x - W, x + W, y)
    if it.get("solid"): p.dots(clip, (-W * .8, 1, W * .8, 6), 40, r=1.3)
    if it.get("stir"): p.shape([(-6, 2), (-6, 4.6), (6, 4.6), (6, 2)], fill="k", dz=.3)
    neck_ports(p, it, H + nh, nw, 6, H - 3, ports); ports["top"] = (p.g((0, H + nh)), p.d((0, 1))); return ports, W


def gas_bottle(cv, it, x, y):
    it = it.merged(tubes={"in": "long", "out": "short"}, liquid=.45); p = Pen(cv, x, y); W, H, nw = 18, 40, 10; ports = {}
    V, C = smooth([(-nw, H + 14), (-nw, H + 4), (-W, H + 2), (-W, 0), (W, 0), (W, H + 2), (nw, H + 4), (nw, H + 14)], 4); clip = p.shape(V, codes=C, open_top=True)
    if it.get("solid"): p.dots(clip, (-W, 1, W, H * .75), 170, r=1.4, fill="white")
    elif it["liquid"]: p.liquid(clip, y + H * it["liquid"], x - W, x + W, y)
    neck_ports(p, it, H + 14, nw, 5, H - 1, ports); ports["top"] = (p.g((0, H + 14)), p.d((0, 1))); return ports, W


def beaker(cv, it, x, y):
    p = Pen(cv, x, y); W, H = it.get("W", 24), it.get("H", 44); ports = {}
    V, C = smooth([(-W - 3, H + 2), (-W, H - 2), (-W, 0), (W, 0), (W, H)], 4); clip = p.shape(V, codes=C, open_top=True)
    liq = it.get("liquid", .5)
    if liq: p.liquid(clip, y + H * liq, x - W, x + W, y)
    if it.get("solid"): p.dots(clip, (-W * .8, 1, W * .8, 6), 40, r=1.3)
    yl = H * liq
    if it.get("funnel"):            # 倒置漏斗防倒吸：边缘恰没入/贴近液面
        p.shape([(-15, yl - 1.5), (-2.4, yl + 11), (2.4, yl + 11), (15, yl - 1.5)], open_top=False, dz=.5); p.tube([(0, yl + 11), (0, H + 14)]); ports["in"] = (p.g((0, H + 14)), p.d((0, 1)))
    else: p_in = (0, 6); ports["in"] = (p.g((0, H + 14)), p.d((0, 1))); it.get("tube_in") and p.tube([p_in, (0, H + 14)])
    ports["top"] = (p.g((0, H)), p.d((0, 1))); return ports, W + 3


def test_tube(cv, it, x, y):
    """angle: 0 竖直；加热固体常用 97（管口略向下，向右）。原点为管底。"""
    a = it.get("angle", 0); p = Pen(cv, x, y, ang=-a); w, L = it.get("w", 7), it.get("L", 66); ports = {}
    arc = [(w * math.sin(t), w - w * math.cos(t)) for t in np.linspace(-math.pi / 2, math.pi / 2, 30)]; clip = p.shape([(-w, L)] + arc + [(w, L)], open_top=True)
    if it.get("liquid"):
        gx = [p.g(q)[0] for q in ((-w, 0), (w, 0), (-w, L), (w, L))]; lv = y + L * it["liquid"] * max(math.cos(math.radians(a)), .35); p.liquid(clip, lv, min(gx), max(gx), y - w)
    if it.get("solid"): p.dots(clip, (-w, 1, -w * .05 if a > 45 else w, 22) if a <= 45 else (0, 2, w, 26), 60, r=1.1)
    neck_ports(p, it, L, w, 8, L - 9, ports); ports["top"] = (p.g((0, L)), p.d((0, 1))); return ports, w


def sep_funnel(cv, it, x, y):
    """分液漏斗；pressure:true 为恒压滴液漏斗。原点为插入处（塞子上沿/磨口），stem 为伸入长度。"""
    p = Pen(cv, x, y, ang=it.get("_ang", 0), z=4); st = it.get("stem", 24); u = 10; p.tube([(0, -st), (0, 14 + u)], w=4.4, dz=.6)
    if it.get("joint"): p.stopper(0, 5.5, 7, dz=.4)
    if it.get("pressure"):
        p.tube([(3, 6), (17, 6), (17, 66 + u), (5, 66 + u)], w=4, dz=-.5); body = [(-3, 14), (-10, 22), (-10, 58), (-5, 63), (-5, 72), (5, 72), (5, 63), (10, 58), (10, 22), (3, 14)]; top = 72 + u
    else: body = [(-2.5, 14), (-13, 36), (-14, 44), (-10, 53), (-5, 57), (-5, 64), (5, 64), (5, 57), (10, 53), (14, 44), (13, 36), (2.5, 14)]; top = 64 + u
    body = [(a, b + u) for a, b in body]; V, C = smooth(body, 5); clip = p.shape(V, codes=C); c = p.g((0, top * .6))
    if it.get("liquid", .6): p.liquid(clip, p.g((0, 14 + u + (top - 24 - u) * it.get("liquid", .6)))[1], c[0] - 40, c[0] + 40, y + 8)
    p.shape([(-6, 5 + u), (-6, 9 + u), (6, 9 + u), (6, 5 + u)], fill="white", dz=1.5); p.shape([(-6, 3 + u), (-6, 11 + u), (-8.5, 11 + u), (-8.5, 3 + u)], fill="k", dz=1.5)
    if it.get("stopper", True): p.shape([(-4, top - 3), (-5.5, top + 5), (5.5, top + 5), (4, top - 3)], fill="#8c8c8c", dz=.9)
    return {"top": (p.g((0, top)), p.d((0, 1)))}, 15


def condenser(cv, it, x, y):
    """style: straight 直形 / ball 球形。原点为进入端；angle 为延伸方向（90 竖直向上，-20 向右下）。"""
    p = Pen(cv, x, y, ang=it.get("angle", 90) - 90, z=3.5); L = it.get("L", 74); W = 8.5; up = it.get("angle", 90) > 0
    p.tube([(0, -7), (0, L + 9)], w=6.4, dz=-.3); it.get("joint") and p.stopper(0, 7, 8, dz=.4); it.get("cap") and p.stopper(L + 9, 3.6, 7, dz=2.2); V, C = smooth([(-3, 5), (-W, 10), (-W, L - 10), (-3, L - 5), (3, L - 5), (W, L - 10), (W, 10), (3, 5), (-3, 5)], 3); p.shape(V, codes=C)
    if it.get("style", "straight") == "ball":
        n = 4; r = (L - 22) / n / 2
        for k in range(n): p.circle((0, 11 + r + k * 2 * r), min(r, 6.6), dz=.1)
    else: p.line([(-2.7, 5), (-2.7, L - 5)], dz=.1, lw=.8); p.line([(2.7, 5), (2.7, L - 5)], dz=.1, lw=.8)
    # 冷却水“下口进、上口出”：按世界坐标的高低确定
    lo, hi = (15, L - 15) if p.g((0, L))[1] > p.g((0, 0))[1] else (L - 15, 15); s = it.get("water_side", 1)
    if up: a, b = (s * W, lo), (-s * W, hi); ends = [(s * (W + 9), lo), (-s * (W + 9), hi)]
    else: dn = -1 if p.d((1, 0))[1] > 0 else 1; a, b = (dn * W, lo), (-dn * W, hi); ends = [(dn * (W + 9), lo), (-dn * (W + 9), hi)]
    ports = {"end": (p.g((0, L + 9)), p.d((0, 1)))}
    for (q, e, t) in ((a, ends[0], "进水"), (b, ends[1], "出水")):
        p.tube([q, e], w=4, dz=-.2)
        g = p.g(e); u = (g - p.g(q)) / np.linalg.norm(g - p.g(q))
        if it.get("water", True): cv.text(g[0] + u[0] * 4, g[1] + u[1] * 6, t, 8, ha="center" if abs(u[0]) < .5 else ("left" if u[0] > 0 else "right"))
        ports["water_in" if t == "进水" else "water_out"] = (g, u)
    return ports, W


def burner(cv, it, x, y):
    p = Pen(cv, x, y); V, C = smooth([(-8, 0), (-15, 8), (-13, 17), (-5, 22), (5, 22), (13, 17), (15, 8), (8, 0), (-8, 0)], 5); clip = p.shape(V, codes=C); p.liquid(clip, y + 11, x - 16, x + 16, y)
    p.line([(-1, 6), (0, 24)], lw=1.4); p.shape([(-5.5, 21), (-5.5, 25), (5.5, 25), (5.5, 21)], fill="#8c8c8c", dz=.2); p.line([(-1.5, 25), (-1.5, 28)], dz=.2); p.line([(1.5, 25), (1.5, 28)], dz=.2)
    V, C = smooth([(-1.5, 27), (-4.5, 31), (0, 43), (4.5, 31), (1.5, 27), (-1.5, 27)], 5); p.shape(V, codes=C, lw=.8); return {"flame": (p.g((0, 43)), p.d((0, 1)))}, 15


def ring_gauze(cv, x, y, w=26):
    Pen(cv, x, y).line([(-w, 0), (w, 0)], lw=1.6); Pen(cv, x, y).line([(-w * .55, -1.8), (w * .55, -1.8)], lw=1.2, ls=(0, (1.5, 1)))


def bath(cv, it, x, y, W=36, H=30):
    p = Pen(cv, x, y, z=4.4); clip = p.shape([(-W, H), (-W, 0), (W, 0), (W, H)], fill=None, open_top=True); p.liquid(Path([tuple(p.g(q)) for q in ((-W, H), (-W, 0), (W, 0), (W, H), (-W, H))]), y + H * .8, x - W, x + W, y, dz=-1.6)


def stirrer(cv, it, x, y):
    p = Pen(cv, x, y); p.shape([(-30, 0), (-30, 13), (30, 13), (30, 0)]); p.shape([(-27, 13), (-27, 16), (27, 16), (27, 13)], fill="#bbb"); p.circle((-14, 6.5), 3); p.circle((14, 6.5), 3); return {"top": (p.g((0, 16)), p.d((0, 1)))}, 30


def mantle(cv, it, x, y):
    p = Pen(cv, x, y, z=2.5); p.shape([(-31, 0), (-31, 30), (31, 30), (31, 0)], fill="#dcdcdc"); cv.text(x - 0, y - 1.5, "", 8); return {}, 31


def drying_tube(cv, it, x, y):
    """球形干燥管（横放）：原点为中心。"""
    p = Pen(cv, x, y, ang=it.get("angle", 0)); p.tube([(-34, 0), (-9, 0)], w=4.6, dz=-.2); a = [(10.5 * math.cos(t), 10.5 * math.sin(t)) for t in np.linspace(.62, 2 * math.pi - .62, 60)]
    clip = p.shape([(28, 6.1)] + a + [(28, -6.1)], open_top=True); p.dots(clip, (-10, -10, 24, 10), 150, r=1.4, fill="white"); p.shape([(26, -5.4), (26, 5.4), (33, 6.6), (33, -6.6)], fill="#8c8c8c", dz=.8); p.tube([(24, 0), (42, 0)])
    return {"left": (p.g((-34, 0)), p.d((-1, 0))), "right": (p.g((42, 0)), p.d((1, 0)))}, 40


def u_tube(cv, it, x, y):
    p = Pen(cv, x, y); w, D, H = 5.5, 13, 58; o = [(-D - w, H)] + [((D + w) * math.cos(t), D + w + (D + w) * math.sin(t)) for t in np.linspace(math.pi, 2 * math.pi, 50)] + [(D + w, H), (D - w, H)] + [((D - w) * math.cos(t), D + w + (D - w) * math.sin(t)) for t in np.linspace(2 * math.pi, math.pi, 40)] + [(-D + w, H)]
    p.tube([(-D - w - 13, H - 12), (-D - w + 1, H - 12)], w=4, dz=-.2); p.tube([(D + w - 1, H - 12), (D + w + 13, H - 12)], w=4, dz=-.2); clip = p.shape(o)
    if it.get("liquid"): p.liquid(clip, y + H * it["liquid"], x - 20, x + 20, y)
    else: p.dots(clip, (-20, 0, 20, H - 16), 330, r=1.4, fill="white")
    for s in (-1, 1): Pen(cv, x + s * D, y).stopper(H, w, 8)
    return {"left": (p.g((-D - w - 13, H - 12)), p.d((-1, 0))), "right": (p.g((D + w + 13, H - 12)), p.d((1, 0)))}, 32


def hard_tube(cv, it, x, y):
    """硬质玻璃管（横放），原点为管中心下缘；内装 solid；furnace:true 画管式炉。"""
    L = it.get("L", 92); w = 7.5; p = Pen(cv, x, y + w); clip = p.shape([(-L / 2, w), (L / 2, w), (L / 2, -w), (-L / 2, -w)])
    if it.get("furnace"): p.shape([(-24, -16), (-24, -w - .5), (24, -w - .5), (24, -16)], fill="#bdbdbd"); p.shape([(-24, 16), (-24, w + .5), (24, w + .5), (24, 16)], fill="#bdbdbd")
    if it.get("solid", True): p.shape([(-15, -1), (-12, -w + .8), (12, -w + .8), (15, -1)], fill="white", dz=.2); p.dots(p.shape([(-13, -1), (-11, -6), (11, -6), (13, -1)], fill=None, lw=0), (-13, -6, 13, 0), 60, r=1.1, dz=.3)
    for s, n in ((-1, "left"), (1, "right")):
        p.shape([(s * (L / 2 - 4), -w + .8), (s * (L / 2 - 4), w - .8), (s * (L / 2 + 5), w + .6), (s * (L / 2 + 5), -w - .6)], fill="#8c8c8c", dz=.8); p.tube([(s * (L / 2 - 9), 0), (s * (L / 2 + 15), 0)])
    return {"left": (p.g((-L / 2 - 15, 0)), p.d((-1, 0))), "right": (p.g((L / 2 + 15, 0)), p.d((1, 0))), "bottom": (p.g((0, -w)), p.d((0, -1)))}, L / 2 + 6


def buchner(cv, it, x, y):
    """布氏漏斗，原点为塞子处。"""
    p = Pen(cv, x, y, z=4); p.tube([(0, -20), (0, 12)], w=6, dz=.3); p.shape([(-18, 40), (-18, 22), (-4, 11), (4, 11), (18, 22), (18, 40)], open_top=True); p.line([(-18, 24), (18, 24)], lw=1.4, ls=(0, (2, 1.2)), dz=.2); p.line([(-20, 40), (20, 40)]); p.stopper(0, 7, 8, dz=.2); return {"top": (p.g((0, 40)), p.d((0, 1)))}, 20


def thermometer(cv, it, x, y):
    p = Pen(cv, x, y, ang=it.get("_ang", 0), z=5); it.get("joint") and p.stopper(0, 5.5, 7, dz=.4); st, up = it.get("stem", 30), it.get("up", 34); p.shape([(-1.6, -st), (-1.6, up), (1.6, up), (1.6, -st)], lw=.8, dz=1.6); p.circle((0, -st), 2.5, fill="k", dz=1.7); p.line([(0, -st), (0, up * .4)], lw=1, dz=1.7)
    for k in range(6): p.line([(0, up * .3 + k * up * .11), (1.6, up * .3 + k * up * .11)], lw=.5, dz=1.7)
    return {"bulb": (p.g((0, -st)), p.d((0, -1)))}, 3


def burette(cv, it, x, y):
    """滴定管，原点为尖嘴；style: acid(活塞) / base(乳胶管+玻璃珠)。"""
    p = Pen(cv, x, y); H = it.get("L", 122); clip = p.shape([(-3.6, H), (-3.6, 27), (-1.6, 23), (-1.6, 8), (-.7, 0), (.7, 0), (1.6, 8), (1.6, 23), (3.6, 27), (3.6, H)], open_top=True); p.liquid(clip, y + H * it.get("liquid", .84), x - 4, x + 4, y)
    for k in range(17): p.line([(0 if k % 5 else -2, 36 + k * 4.8), (3.6, 36 + k * 4.8)], lw=.5, dz=.1)
    if it.get("style", "acid") == "acid": p.shape([(-5, 14), (-5, 18.5), (5, 18.5), (5, 14)], dz=.4); p.shape([(5, 12), (5, 20.5), (7.5, 20.5), (7.5, 12)], fill="k", dz=.4)
    else: p.shape([(-2.6, 10), (-2.6, 25), (2.6, 25), (2.6, 10)], fill="#d9d9d9", dz=.4); p.circle((0, 17), 2.4, fill="k", dz=.5)
    return {"tip": (p.g((0, 0)), p.d((0, -1))), "top": (p.g((0, H)), p.d((0, 1)))}, 6


def stand(cv, it, x, y):
    """铁架台：原点为底座左端立杆处；clamps:[[高度, 伸出长度],...]"""
    p = Pen(cv, x, y, z=1.5); H = it.get("H", 150); p.shape([(-8, 0), (-8, 4.5), (it.get("base", 62), 4.5), (it.get("base", 62), 0)], fill="#9a9a9a"); p.shape([(-1.4, 4.5), (-1.4, H), (1.4, H), (1.4, 4.5)], fill="#cfcfcf")
    for h, L in it.get("clamps", []): p.shape([(-4, h - 3), (-4, h + 3), (4, h + 3), (4, h - 3)], fill="#777", dz=.2); p.line([(4, h), (L, h)], lw=1.8, dz=.1)
    return {}, 30


def dish(cv, it, x, y):
    p = Pen(cv, x, y); a = [(22 * math.cos(t), 20 + 20 * math.sin(t)) for t in np.linspace(math.pi, 2 * math.pi, 50)]; clip = p.shape([(-26, 22)] + a, open_top=True)
    if it.get("liquid", .6): p.liquid(clip, y + 20 * it.get("liquid", .6), x - 24, x + 24, y)
    return {"top": (p.g((0, 20)), p.d((0, 1)))}, 26


def trough(cv, it, x, y):
    """水槽 + 倒置集气瓶（排水法）。"""
    p = Pen(cv, x, y); W, H = 40, 28; clip = p.shape([(-W, H), (-W, 0), (W, 0), (W, H)], open_top=True); p.liquid(clip, y + H * .8, x - W, x + W, y); V, C = smooth([(2, 7), (2, 13), (-2, 17), (-2, 62), (28, 62), (28, 17), (24, 13), (24, 7)], 4); clip2 = p.shape(V, codes=C, dz=.5)
    Pen(cv, x, y, z=3.6).liquid(clip2, y + it.get("fill", 40), x - 3, x + 30, y + 7); p.line([(-4, 6), (30, 6)], lw=1.4, dz=.7); p.tube([(-30, 48), (-30, 3.5), (13, 3.5), (13, 13)], w=3.8, dz=1.0)
    return {"in": (p.g((-30, 48)), p.d((0, 1)))}, 41


def funnel(cv, it, x, y):
    """普通漏斗过滤：漏斗 + 滤纸 + 玻璃棒 + 承接烧杯（漏斗颈紧靠杯壁）。原点为烧杯底中心。"""
    pr, _ = beaker(cv, guard.Spec({"liquid": it.get("filtrate", .3), "W": 23, "H": 42}), x, y); p = Pen(cv, x - 20, y + 60, z=5)
    p.shape([(-24, 22), (-2.2, 0), (-2.2, -30), (2.2, -24), (2.2, 0), (24, 22)], open_top=True, fill="white"); clip = p.shape([(-19, 18.5), (0, -.5), (19, 18.5)], fill="#f7f7f7", lw=.7, dz=.1)
    p.liquid(clip, y + 60 + 11, x - 47, x + 7, y + 58, dz=.15)
    if it.get("rod", True): p.line([(7, 9), (30, 47)], lw=2.6, dz=.4); p.line([(7, 9), (30, 47)], lw=1.2, color="white", dz=.41)
    if it.get("ring", True): q = Pen(cv, x - 20, y + 60, z=4.5); q.line([(-52, 8), (-10.5, 8)], lw=1.8); q.line([(10.5, 8), (13, 8)], lw=1.8); stand(cv, guard.Spec({"H": 108, "base": 74, "clamps": [[68, 6]]}), x - 72, y)
    return {"top": (p.g((0, 22)), p.d((0, 1)))}, 34


def volumetric_flask(cv, it, x, y):
    """容量瓶：刻度线在瓶颈，mL 写容积。"""
    p = Pen(cv, x, y); R, nh, nw = 21, 46, 4.2; a = math.asin(nw / R); arc = [(R * math.sin(t), (R - R * math.cos(t)) * .98) for t in np.linspace(-(math.pi - a), math.pi - a, 80)]; top = arc[0][1]
    clip = p.shape([(-nw, top + nh)] + [(q[0], max(q[1], 1.2)) for q in arc] + [(nw, top + nh)], open_top=True); p.liquid(clip, y + top + it.get("level", 24), x - R, x + R, y)
    p.line([(-nw - 2, top + 24), (nw + 2, top + 24)], lw=1.1, dz=.3); p.shape([(-nw + .6, top + nh - 3), (-nw - .8, top + nh + 5), (nw + .8, top + nh + 5), (nw - .6, top + nh - 3)], fill="#8c8c8c", dz=.8)
    if it.get("mL"): cv.text(x, y + R * .92, f"{it['mL']} mL", 7.5, over=True, bg="white", zorder=9)
    return {"top": (p.g((0, top + nh)), p.d((0, 1))), "mark": (p.g((nw + 2, top + 24)), p.d((1, 0)))}, R


def cylinder(cv, it, x, y):
    """量筒。"""
    p = Pen(cv, x, y); H, w = it.get("H", 74), 8; p.shape([(-14, 0), (-14, 3.5), (14, 3.5), (14, 0)]); clip = p.shape([(-w - 2.5, H + 3), (-w, H - 1), (-w, 3.5), (w, 3.5), (w, H)], open_top=True); p.liquid(clip, y + 4 + (H - 8) * it.get("liquid", .6), x - w, x + w, y + 3.5)
    for k in range(13): p.line([(w - (6 if k % 4 == 0 else 3.5), 12 + k * (H - 20) / 12), (w, 12 + k * (H - 20) / 12)], lw=.55, dz=.2)
    return {"top": (p.g((0, H)), p.d((0, 1)))}, 14


def crucible(cv, it, x, y):
    """坩埚（带盖），配泥三角；heat 写 burner 时自动架高。"""
    p = Pen(cv, x, y); V, C = smooth([(-14, 24), (-8, 0), (8, 0), (14, 24)], 4); clip = p.shape(V, codes=C, open_top=True)
    if it.get("solid", True): p.dots(clip, (-12, 1, 12, 8), 60, r=1.1)
    if it.get("lid", True): p.shape([(-16, 24), (-12, 28), (12, 28), (16, 24)], dz=.3); p.circle((0, 30), 2.2, dz=.3)
    return {"top": (p.g((0, 28)), p.d((0, 1)))}, 16


def separation(cv, it, x, y):
    """分液：分液漏斗架在铁圈上，下接烧杯。upper / lower 写两层液体名称。"""
    stand(cv, guard.Spec({"H": 138, "base": 82, "clamps": [[86, 42]]}), x - 42, y); beaker(cv, guard.Spec({"liquid": .28, "W": 20, "H": 36}), x + 17, y); f = guard.Spec({"stem": 27, "liquid": .7}); sep_funnel(cv, f, x, y + 50)
    p = Pen(cv, x, y + 50, z=4.3); yy = 24 + 26; p.line([(-13.6, yy - 6), (13.6, yy - 6)], lw=1.1, dz=.2); ports = {"upper": (p.g((11, yy + 5)), p.d((1, 0))), "lower": (p.g((9, yy - 14)), p.d((1, 0))), "top": (p.g((0, 74)), p.d((0, 1)))}
    for k in ("upper", "lower"):
        if it.get(k): a = ports[k][0]; cv.line([a[0], a[0] + 24], [a[1], a[1] + (4 if k == "upper" else -4)], lw=.7, zorder=12, deco=True); cv.text(a[0] + 26, a[1] + (4 if k == "upper" else -4), it[k], 9.5, ha="left")
    return ports, 46


KINDS = {k: v for k, v in globals().items() if callable(v) and k in ("round_flask conical_flask gas_bottle beaker test_tube sep_funnel condenser burner stirrer mantle drying_tube u_tube hard_tube buchner thermometer burette stand dish trough funnel volumetric_flask cylinder crucible separation".split())}
HALF = dict(round_flask=26, conical_flask=25, gas_bottle=18, beaker=27, test_tube=8, burner=15, drying_tube=40, u_tube=32, hard_tube=62, burette=8, stand=10, dish=26, trough=41, stirrer=30, funnel=72, volumetric_flask=22, cylinder=15, crucible=17, separation=52)


def route(p, dp, q, dq, H):
    """两管口之间的正交走线。"""
    P = [p]; up = lambda d: d[1] > .7; hor = lambda d: abs(d[1]) <= .7
    if up(dp) and up(dq): h = H if H is not None else max(p[1], q[1]) + 5; P += [(p[0], h), (q[0], h)]
    elif hor(dp) and up(dq):
        if p[1] >= q[1] + 2: P += [(q[0], p[1])] if abs(dp[1]) < .2 else [p + dp * 8, (q[0], (p + dp * 8)[1])]
        else: h = H if H is not None else q[1] + 9; m = p[0] + np.sign(dp[0]) * 6; P += [(m, p[1]), (m, h), (q[0], h)]
    elif up(dp) and hor(dq):
        if q[1] >= p[1] + 2: P += [(p[0], q[1])]
        else: h = H if H is not None else p[1] + 9; m = q[0] + np.sign(dq[0]) * 6; P += [(p[0], h), (m, h), (m, q[1])]
    elif abs(p[1] - q[1]) > 1: m = (p[0] + q[0]) / 2; P += [(m, p[1]), (m, q[1])]
    P.append(q); return np.array([tuple(t) for t in P], float)


# ---------- 成套装置：只写药品和目的，仪器与导管自动配好 ----------
def _need(s, *ks):
    for k in ks:
        if not s.get(k): raise ValueError(f"成套装置“{s['成套']}”要写“{k}”")


def _lab(L, spec):
    """给一串仪器编 A、B、C…；编号写 false 则不编。"""
    if spec.get("编号", True):
        for k, i in enumerate(L): i["label"] = spec["编号"][k] if isinstance(spec.get("编号"), (list, str)) else chr(65 + k)
    return L


def setup_gas(s):
    """制气：{"成套":"制气","固体":"MnO2","液体":"浓盐酸","加热":true,"净化":["饱和食盐水","浓硫酸"],"反应":"铁粉","反应加热":true,"收集":"向上排空气","尾气":"NaOH溶液"}；写上"气体":"Cl2"会核对干燥剂、收集法和尾气"""
    solid, liq, dry, react, col, tail = s.get("固体"), s.get("液体"), [d for d in ([s["净化"]] if isinstance(s.get("净化"), str) else s.get("净化") or [])], s.get("反应"), s.get("收集"), s.get("尾气")
    if not solid: raise ValueError("制气要写“固体”；有液体再写“液体”")
    I, T = [], []
    s.get("加热")                                      # 只有固体时本来就要加热，写不写都一样
    if liq: I += [{"kind": "round_flask" if s.get("加热") else "conical_flask", "id": "g", "liquid": .3, "solid": True, "tubes": {"fun": "hole", "out": "short"}, **({"heat": "burner"} if s.get("加热") else {}), "content": f"{liq}\n{solid}" if s.get("标药品", True) else None}]; last = "g.out"
    else: I += [{"kind": "test_tube", "id": "g", "angle": 97, "solid": True, "tubes": {"out": "short"}, "heat": "burner", "content": solid if s.get("标药品", True) else None}]; last = "g.out"
    solidDry = ("碱石灰", "无水CaCl2", "无水氯化钙", "P2O5", "五氧化二磷", "无水CuSO4", "无水硫酸铜")
    for k, d in enumerate(dry):
        if any(q in guard.autofmt(d).replace("_{", "").replace("}", "") for q in solidDry): I.append({"kind": "u_tube", "id": f"d{k}", "content": d}); T.append([last, f"d{k}.left"]); last = f"d{k}.right"
        else: I.append({"kind": "gas_bottle", "id": f"d{k}", "content": d}); T.append([last, f"d{k}.in"]); last = f"d{k}.out"
    if react: I.append({"kind": "hard_tube", "id": "r", **({"heat": "burner"} if s.get("反应加热", True) else {}), "content": react}); T.append([last, "r.left"]); last = "r.right"
    if col:
        if "向上" in col: I.append({"kind": "gas_bottle", "id": "c", "liquid": 0}); T.append([last, "c.in"]); last = "c.out"
        elif "向下" in col: I.append({"kind": "gas_bottle", "id": "c", "liquid": 0, "tubes": {"in": "short", "out": "long"}}); T.append([last, "c.in"]); last = "c.out"
        elif "排水" in col: I.append({"kind": "trough", "id": "c"}); T.append([last, "c.in"]); last = None
        else: raise ValueError("“收集”可写：向上排空气、向下排空气、排水")
    if tail:
        if not last: raise ValueError("排水法收集后不再接尾气吸收")
        if s.get("防倒吸", True): I.append({"kind": "beaker", "id": "t", "funnel": True, "liquid": .5, "content": tail})
        else: I.append({"kind": "beaker", "id": "t", "tube_in": True, "liquid": .5, "content": tail})
        T.append([last, "t.in"]); last = None
    if last: T.append({"from": last, "open": "right", "text": s.get("去向", "")})
    _lab(I, s)
    if liq: I.insert(1, {"kind": "sep_funnel", "on": "g.fun", "stem": 36 if s.get("加热") else 30, "joint": False})
    txt = guard.autofmt(" ".join(map(str, dry))); gas = str(s.get("气体", ""))
    if gas:
        g = re.sub(r"[_{}]", "", guard.autofmt(gas)); D = " ".join(dry)
        for bad, why in (({"NH3"}, ("浓硫酸", "P2O5", "五氧化二磷", "氯化钙", "CaCl2")), ({"Cl2", "SO2", "CO2", "HCl", "H2S", "NO2"}, ("碱石灰", "NaOH", "CaO", "生石灰"))):
            if g in bad and any(w in D for w in why): guard.issue(f"{g} 会与净化试剂反应，换干燥剂或除杂试剂（现为 {D}）")
        if g in ("NO", "C2H4", "CO", "N2") and col and "空气" in col: guard.issue(f"{g} 不宜用排空气法收集")
        if g in ("NH3", "HCl", "SO2", "NO2") and col and "排水" in col: guard.issue(f"{g} 不能用排水法收集")
        if g in ("NH3", "H2", "CH4") and col and "向上" in col: guard.issue(f"{g} 密度比空气小，应向下排空气")
        if g in ("Cl2", "SO2", "CO2", "HCl", "NO2", "O2") and col and "向下" in col: guard.issue(f"{g} 密度比空气大，应向上排空气")
        if g in ("Cl2", "SO2", "H2S", "NO2", "NO", "CO") and not tail: guard.issue(f"{g} 有毒，要写“尾气”处理")
    return I, T, []


def setup_reflux(s):
    """回流：{"成套":"回流","瓶内":"反应物","加热":"水浴","搅拌":true,"滴加":"溴乙烷","温度计":true,"通入":"N2","尾气":"NaOH溶液"}"""
    ext = [k for k in ("滴加", "温度计", "通入") if s.get(k)]
    if len(ext) > 2: raise ValueError("三颈烧瓶除冷凝管外只剩两个口，“滴加”“温度计”“通入”最多写两个")
    heat = {"水浴": "bath", "油浴": "bath", "热水浴": "bath", "冰水浴": "bath", "酒精灯": "burner", "电热套": "mantle", "磁力搅拌": "stirrer", True: "bath"}.get(s.get("加热", "水浴"))
    if not heat: raise ValueError("“加热”可写：水浴、油浴、冰水浴、酒精灯、电热套、磁力搅拌")
    I = [{"kind": "round_flask", "id": "f", "necks": 1 + len(ext), "R": 27, "liquid": .42, "heat": heat, "content": s.get("瓶内"), **({"stir": True} if s.get("搅拌") else {})}, {"kind": "condenser", "id": "k", "on": "f.top", "style": "ball", "water_side": 1, **({"cap": True} if s.get("尾气") else {})}]; side = ["right", "left"]; T, N = [], []
    for k, e in enumerate(ext):
        o = f"f.{side[k]}"
        if e == "滴加": I.append({"kind": "sep_funnel", "id": "l", "on": o, "pressure": True, "stem": 20})
        elif e == "温度计": I.append({"kind": "thermometer", "id": "h", "on": o, "stem": 51})
        else: I.append({"kind": "gas_in", "id": "n", "on": o, "text": s["通入"]})
    if s.get("滴加"): N.append({"at": "l.top", "text": s["滴加"], "to": [16, 8]})
    if s.get("尾气"): I.append({"kind": "beaker", "id": "t", "funnel": True, "content": s["尾气"], "dx": 34 if s.get("滴加") else 0}); T.append(["k.end", "t.in"])
    return I, T, N


def setup_distill(s):
    """蒸馏：{"成套":"蒸馏","瓶内":"粗产品","加热":"酒精灯","接收":"锥形瓶"}"""
    return [{"kind": "stand", "id": "s", "x": -58, "H": 160, "base": 82, "clamps": [[119, 52]]}, {"kind": "round_flask", "id": "f", "x": 0, "liquid": .4, "solid": True, "side_arm": True, "neck": 30, "stopper": True, "heat": "burner", "content": s.get("瓶内")},
            {"kind": "thermometer", "id": "h", "on": "f.top", "stem": 17, "up": 32, "joint": False}, {"kind": "condenser", "id": "k", "on": "f.arm", "angle": -20, "L": 84}, {"kind": "conical_flask", "id": "r", "x": 192, "liquid": .16, "content": s.get("接收")}], [["k.end", "r.top"]], []


def setup_titrate(s):
    """滴定：{"成套":"滴定","滴定管":"0.1000 mol/L NaOH标准溶液","锥形瓶":"待测液、酚酞","碱式":true}"""
    _need(s, "滴定管", "锥形瓶")
    return [{"kind": "stand", "id": "s", "x": -34, "H": 196, "base": 70, "clamps": [[172, 30], [128, 30]]}, {"kind": "conical_flask", "id": "f", "x": 0, "y": 4.5, "liquid": .3}, {"kind": "burette", "id": "b", "x": 0, "y": 68, "style": "base" if s.get("碱式") else "acid"}], [], [
        {"at": [3.5, 165], "text": s["滴定管"], "to": [22, 6]}, {"at": [14, 12], "text": s["锥形瓶"], "to": [24, 8]}]


def setup_suction(s):
    """抽滤：{"成套":"抽滤","滤饼":"粗产品"}"""
    return [{"kind": "conical_flask", "id": "f", "W": 28, "H": 50, "side_arm": True, "liquid": .22, "content": "吸滤瓶" if s.get("标仪器", True) else None}, {"kind": "buchner", "id": "b", "on": "f.top"}, {"kind": "gas_bottle", "id": "s", "liquid": 0, "tubes": {"in": "short", "out": "short"}, "dx": 14, "content": "安全瓶" if s.get("标仪器", True) else None}], [["f.arm", "s.in"], {"from": "s.out", "open": "right", "text": "接抽气泵"}], ([{"at": [15, 92], "text": s["滤饼"], "to": [26, 6]}] if s.get("滤饼") else [])


def gas_in(cv, it, x, y):
    """插入侧口的通气管，外端画进气箭头。"""
    p = Pen(cv, x, y, ang=it.get("_ang", 0), z=5); p.stopper(0, 5.5, 7, dz=.4); p.tube([(0, -34), (0, 20)], w=4, dz=.6); e = p.g((0, 20)); d = p.d((0, 1)); a = e + d * 24; cv.arrow(tuple(a), tuple(e + d * 3)); w = text_size(str(it.get("text", "")), 10)[0]
    cv.text(a[0] + (d[0] > 0 and 1 or -1) * (w / 2 + 2), a[1] + 6, it.get("text", ""), 10); return {"end": (e, d)}, 6


SETUPS = {"制气": setup_gas, "回流": setup_reflux, "蒸馏": setup_distill, "滴定": setup_titrate, "抽滤": setup_suction}
KINDS["gas_in"] = gas_in


def expand(spec):
    """把“成套”说明书换成元件清单；items、tubes、notes 里另写的内容会追加上去。"""
    if not spec.get("成套"): return spec
    if spec["成套"] not in SETUPS: raise ValueError(f"“成套”可写：{'、'.join(SETUPS)}。其他装置用 items 拼装。")
    I, T, N = SETUPS[spec["成套"]](spec); clean = lambda d: {k: v for k, v in d.items() if v is not None}
    spec["items"] = [guard.Spec(clean(i)) for i in I] + list(spec.get("items", [])); spec["tubes"] = T + list(spec.get("tubes", [])); spec["notes"] = [guard.Spec(n) for n in N] + list(spec.get("notes", [])); return spec


def draw_apparatus(spec, out):
    """{"items":[{"id","kind",...,"label":"A","content":"饱和食盐水","heat":"burner|bath|mantle|stirrer"}],
      "tubes":[["a.out","b.in"], {"from":"b.out","to":"c.in","h":高度}, {"from":"c.out","open":"right","text":"尾气处理"}],
      "notes":[{"at":[x,y]|"a.top","text":"…","to":[dx,dy]}]}
    位置：给 "on":"a.top" 则接在该端口上；给 "x"/"y" 则用绝对坐标；都不给则从左到右自动排列。"""
    spec = expand(spec); cv = Canvas(); ports, X, info = {}, None, []; gap = spec.get("gap", 22); fs = spec.get("fontsize", 10); foot = []
    def port(s):
        i, _, n = s.partition(".")
        if i not in ports or n not in ports[i]: raise ValueError(f"找不到端口 {s}；可用：" + "; ".join(f"{a}: {list(b)}" for a, b in ports.items()))
        return ports[i][n]
    for k, it in enumerate(spec["items"]):
        kind = it["kind"]; iid = it.get("id", chr(97 + k))
        if kind not in KINDS: raise ValueError(f"kind 可用：{list(KINDS)}")
        if "on" in it:
            (x, y), d = port(it["on"]); x += it.get("dx", 0); y += it.get("dy", 0); tilt = math.degrees(math.atan2(d[1], d[0])) - 90
            it.setdefault("_ang", tilt if abs(tilt) < 60 else 0)        # 随侧口倾斜
            it.setdefault("joint", abs(tilt) < 60 and it["on"].split(".")[1] in ("top", "left", "right"))
            if kind == "condenser" and "angle" not in it: it["angle"] = 90 + it["_ang"]
        else:
            hw = it.get("L", 92) / 2 + 20 if kind == "hard_tube" else HALF.get(kind, 20)
            if kind == "test_tube" and it.get("angle", 0) > 45: hw = 4
            if it.get("heat") == "bath": hw = 37
            elif it.get("heat"): hw = max(hw, 31)
            x = it["x"] if "x" in it else (0 if X is None else X + gap + hw + it.get("dx", 0)); y = it.get("y", 0); ht = it.get("heat")
            if kind == "hard_tube" and "y" not in it: y = 62
            if kind == "hard_tube" and ht == "burner":
                burner(cv, {}, x, y - 46); y - 46 > 2 and Pen(cv, x, 0, z=2).shape([(-20, 0), (-20, y - 46.5), (20, y - 46.5), (20, 0)], fill="#d6d6d6")
            elif ht == "burner":
                burner(cv, {}, x + it.get("heat_dx", 14 if kind == "test_tube" and it.get("angle", 0) > 45 else 0), y); y += 47
                if kind in ("round_flask", "conical_flask", "beaker"): ring_gauze(cv, x, y - 1)
                if kind == "test_tube" and it.get("angle", 0) > 45: y += 8
                if kind == "crucible":                                   # 泥三角 + 三脚架
                    y -= 5; t = Pen(cv, x, y); t.line([(-27, 9), (27, 9)], lw=1.5); [t.line([(s * 11, 9), (s * 19, 9)], lw=3.6) for s in (-1, 1)]; [t.line([(s * 27, 9), (s * 30, -42)], lw=1.4) for s in (-1, 1)]
                if kind == "dish":                                       # 三脚架托住蒸发皿
                    t = Pen(cv, x, y); [t.line([(s * 18.5, 8.5), (s * 27, 8.5), (s * 30, -47)], lw=1.4) for s in (-1, 1)]
            elif ht == "bath": bath(cv, {}, x, y); y += 6
            elif ht == "stirrer": stirrer(cv, {}, x, y); y += 16.5
            elif ht == "mantle": mantle(cv, {}, x, y); y += 6
            elif ht and ht != "none": raise ValueError("heat 可用：burner bath mantle stirrer")
        pr, half = KINDS[kind](cv, it, x, y); ports[iid] = pr
        if "on" not in it:
            r = x + (it.get("L", 66) + 18 if kind == "test_tube" and it.get("angle", 0) > 45 else max(half, 31 if it.get("heat") in ("mantle", "stirrer") else 37 if it.get("heat") == "bath" else 0)); X = r if X is None else max(X, r)
        if it.get("label") or it.get("content"): foot.append((x + it.get("label_dx", 0), it, y))
    for t in spec.get("tubes", []):
        t = {"from": t[0], "to": t[1]} if isinstance(t, list) else t; p, dp = port(t["from"])
        if t.get("to"): q, dq = port(t["to"]); q = q + np.array([0, -t.get("into", 0)]); draw_tube(cv, route(p, dp, q, dq, t.get("h")), 4.4, 6)
        else:
            s = {"right": 1, "left": -1}.get(t.get("open", "right"), 1); L = t.get("len", 26); P = [p, (p[0], p[1] + 5), (p[0] + s * L, p[1] + 5)] if dp[1] > .7 else [p, (p[0] + s * L, p[1])]; P = np.array([tuple(a) for a in P], float)
            if t.get("tube", True): draw_tube(cv, P, 4.4, 6)
            e = P[-1]; a, b = (e[0] + s * 3, e[1]), (e[0] + s * 18, e[1])
            if t.get("dir", "out") == "out": cv.arrow(a, b)
            else: cv.arrow(b, a)
            if t.get("text"): cv.text(b[0] + s * 3, e[1], t["text"], fs, ha="left" if s > 0 else "right")
    base = min([0] + [y for *_, y in foot]) - 7
    for x, it, _ in foot:
        yy = base
        if it.get("label"): cv.text(x, yy, it["label"], fs, va="top"); yy -= fs * 1.4
        if it.get("content"): cv.text(x, yy, it["content"], fs - 1, va="top")
    for n in spec.get("notes", []):
        a = np.array(port(n["at"])[0] if isinstance(n["at"], str) else n["at"], float) + np.array(n.get("off", [0, 0])); b = a + np.array(n.get("to", [28, 14])); cv.line([a[0], b[0]], [a[1], b[1]], lw=.7, zorder=12, deco=True); s = 1 if b[0] >= a[0] else -1
        cv.text(b[0] + s * 2, b[1], n["text"], n.get("size", fs - .5), ha="left" if s > 0 else "right")
    if spec.get("caption"): cv.text((cv.b[0] + cv.b[2]) / 2, cv.b[1] - 6, spec["caption"], fs, va="top")
    if spec.get("show_ports"): info = [f"{a}: " + ", ".join(f"{k}({v[0][0]:.0f},{v[0][1]:.0f})" for k, v in b.items()) for a, b in ports.items()]
    return cv.save(out, spec.get("dpi", 400)), info
