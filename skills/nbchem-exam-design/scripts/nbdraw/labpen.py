"""实验线稿的几何基元。所有尺寸用磅，内壁、外壁、液面和颗粒各有独立的矢量轮廓。"""
import math
import numpy as np
from matplotlib.path import Path
from matplotlib.patches import PathPatch, Circle
from matplotlib.transforms import Affine2D

LW = .60
WALL = .56
TUBE = 3.05
RUBBER_LAYER = 20  # 单件内高于玻璃管和管芯，成组后由 labsvg 统一排层。


def clean_points(pts):
    out = []
    for q in np.array(pts, float):
        if q.shape != (2,) or not np.isfinite(q).all():
            raise ValueError("每个转折点要给两个有限数值 [x,y]")
        if not out or np.linalg.norm(out[-1] - q) > .001:
            out.append(q)
    if len(out) < 2:
        raise ValueError("两端口重合，无须再加导管")
    return np.array(out)


def smooth(pts, r):
    """折线转角倒圆。两段接续可以共用端点。"""
    pts = clean_points(pts)
    V, C = [pts[0]], [Path.MOVETO]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        u, v = a - b, c - b
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        k = min(r, lu / 2, lv / 2)
        V += [b + u / lu * k, b, b + v / lv * k]
        C += [Path.LINETO, Path.CURVE3, Path.CURVE3]
    return V + [pts[-1]], C + [Path.LINETO]


def draw_tube(cv, P, w=TUBE, z=5, radius=5, wall=WALL):
    """中心线两次描边，弯头内外同心。仅两端略延伸管腔，和接管口拼合。"""
    P = clean_points(P)
    if not 2 * wall < w <= 20 or radius < 0:
        raise ValueError("导管太窄或太宽，建议 w 为 3.05，弯曲半径 radius 应非负")
    v, c = smooth(P, radius) if radius else (P, None)
    v = np.array(v)
    # 中心线无宽度，玻璃管有。取最外壁和端口伸出量，旋转后也保留完整页边。
    pad = w / 2 + .21
    cv.grow(P.min(axis=0) - pad, P.max(axis=0) + pad)
    for a, width, color, delta in ((v.copy(), w, "k", 0), (v.copy(), w-2*wall, "white", .01)):
        for i, j in ((0, 1), (-1, -2)):
            d = P[i] - P[j]
            a[i] += d / np.linalg.norm(d) * (.38 if delta else .21)
        cv.patch(PathPatch(Path(a, c), ec=color, fc="none", lw=width, zorder=z+delta,
                           capstyle="butt", joinstyle="round"))


class Pen:
    """局部 y 轴沿仪器方向，旋转不会改变线宽或重力方向。"""
    def __init__(self, cv, x=0, y=0, ang=0, z=3):
        self.cv, self.o, self.z = cv, np.array([x, y], float), z
        a = math.radians(ang)
        self.R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])

    def g(self, p): return self.R @ np.array(p, float) + self.o
    def d(self, v): return self.R @ np.array(v, float)
    def port(self, x, y, direction=(0, 1)): return (self.g((x, y)), self.d(direction))

    def line(self, pts, lw=LW, dz=0, **k):
        P = np.array([self.g(p) for p in pts])
        self.cv.line(P[:, 0], P[:, 1], lw=lw, zorder=self.z + dz, **k)

    def shape(self, pts, fill="white", lw=LW, dz=0, open_top=False, ec="k", codes=None, capstyle="round"):
        P = [tuple(self.g(p)) for p in pts]
        pa = Path(P, codes) if codes is not None else Path(P + [P[0]], closed=True)
        if fill:
            self.cv.patch(PathPatch(pa, fc=fill, ec="none", zorder=self.z + dz), P)
        if lw:
            edge = Path(P, codes) if open_top else pa
            self.cv.patch(PathPatch(edge, fc="none", ec=ec, lw=lw, zorder=self.z + dz + .02,
                                    capstyle=capstyle, joinstyle="round"), P)
        return pa

    def path(self, commands, **style):
        """[端点, 端点, (控点x,控点y,终点x,终点y), (两控点和终点), …]。"""
        pts = [commands[0]]
        codes = [Path.MOVETO]
        for q in commands[1:]:
            n = len(q) // 2
            codes.extend([ {1: Path.LINETO, 2: Path.CURVE3, 3: Path.CURVE4}[n] ] * n)
            pts.extend(zip(q[::2], q[1::2]))
        return self.shape(pts, codes=codes, **style)

    def stroke(self, commands, **style):
        return self.path(commands, fill=None, **style)

    def circle(self, c, r, fill="white", lw=LW, dz=0, ec="k"):
        x, y = self.g(c)
        self.cv.patch(Circle((x, y), r, fc=fill or "none", ec=ec if lw else "none",
                             lw=lw, zorder=self.z + dz), [(x - r, y - r), (x + r, y + r)])

    def _clip(self, clip, marks, lw, dz, fill="none", ec="k"):
        """一批图元共用裁剪路径。保留 SVG clipPath，防止稠密颗粒越出器壁。"""
        if not marks: return
        ax = self.cv.ax
        art = PathPatch(Path.make_compound_path(*marks), fc=fill, ec=ec, lw=lw,
                        capstyle="butt", joinstyle="round", zorder=self.z+dz)
        art._deco = True
        ax.add_patch(art)
        art.set_clip_path(PathPatch(clip, transform=ax.transData))
        # 标记可能高于可见器壁（例如瓷舟内的粉末堆）。仅将裁剪后可能
        # 有墨迹的范围计入画布，避免裁掉颗粒或把远伸的剖线计入留白。
        vertices = art.get_path().vertices
        low = np.maximum(vertices.min(axis=0) - .5*lw, clip.get_extents().min)
        high = np.minimum(vertices.max(axis=0) + .5*lw, clip.get_extents().max)
        if np.all(low <= high):
            self.cv.grow(low, high)

    def hatch(self, pts, step=2.4, lw=.30, dz=0, edge=LW, reverse=False):
        """相对于本件仪器的斜线剖面，用线段而非设备相关的网纹图案。"""
        pa = self.shape(pts, dz=dz, lw=edge)
        x0, y0 = np.min(pts, axis=0)
        x1, y1 = np.max(pts, axis=0)
        s = -1 if reverse else 1
        marks = [Path([self.g((u, y0)), self.g((u+s*(y1-y0), y1))])
                 for u in np.arange(x0 - (y1-y0), x1+(y1-y0), step)]
        self._clip(pa, marks, lw, dz+.01)
        return pa

    def liquid(self, clip, level, x0=None, x1=None, y0=None, dz=.01, spacing=4.3, rows=True, surface=True):
        """液面始终水平。短横线在世界坐标系内按容器轮廓裁切。"""
        bx, by, ex, ey = clip.get_extents().extents
        x0, x1 = bx, ex
        y0 = max(by, y0) if y0 is not None else by
        if level <= y0: return
        if surface: self._clip(clip, [Path([(x0, level), (x1, level)])], .51, dz)
        if rows:
            marks = []
            for k, y in enumerate(np.arange(level-spacing, y0+.15, -spacing)):
                for a in np.arange(x0-3.5 + k % 2 * 2.35, x1, 4.7):
                    marks.append(Path([(a, y), (min(a+2.8, x1), y)]))
            self._clip(clip, marks, .33, dz)

    def dots(self, clip, box, n=70, seed=1, r=.9, dz=.015, fill="white", mound=False):
        """交错堆积的颗粒，在轮廓内裁剪。种子固定，学生和教师两版完全对应。"""
        rng = np.random.default_rng(seed)
        x0, y0, x1, y1 = box
        marks = []
        for j, y in enumerate(np.arange(y0 + .72*r, y1, 1.84*r)):
            for x in np.arange(x0 + (.85+j%2)*r, x1, 2.1*r):
                if mound and y > y0 + (y1-y0)*(1-((2*x-x0-x1)/(x1-x0))**2): continue
                cx, cy = self.g((x + rng.uniform(-.12, .12)*r, y + rng.uniform(-.15, .15)*r))
                rad = r * rng.uniform(.76, 1)
                marks.append(Path.unit_circle().transformed(Affine2D().scale(rad).translate(cx, cy)))
        self._clip(clip, marks, min(.36, .48*r), dz, fill)

    def tube(self, pts, w=TUBE, dz=1.2, radius=5):
        draw_tube(self.cv, [self.g(p) for p in pts], w, self.z + dz, radius)

    def rubber(self, outline, *, bores=(), dz=0, **style):
        """橡皮塞的白底、剖线、外缘为同一遮挡面。空孔才画剖面通道。"""
        level = RUBBER_LAYER + dz

        def face(taken):
            self.hatch(outline, dz=level, **style)
            for name, x, bottom, top in bores:
                if name not in taken:
                    self.tube([(x,bottom),(x,top)], w=3.6, dz=level+.1)

        # 装配时后插的接管会成为另一个 SVG 组。等接管画完再覆塞，
        # 不截短实际管道，不移动接口，旋转仍使用原来的局部坐标系。
        queue = getattr(self.cv, "stopper_faces", None)
        if queue is None:
            face(set())
        else:
            queue.append(face)
            self.cv.grow(*(self.g(p) for p in outline))

    def stopper(self, y, hw, h=9, dz=.8, *, holes=()):
        t = y + h - 3.5
        bores = [(name, x, y-3.55, t+.1) for name, x in holes]
        self.rubber([(-hw+1.2, y-3.5), (-hw-.6, t), (hw+.6, t), (hw-1.2, y-3.5)],
                    bores=bores, dz=dz, step=1.62, lw=.32)
        return t

    def rim(self, x, y, w, h=1.6, dz=.16):
        r = h/2
        self.path([(x-w,y-r),(x+w,y-r),(x+w+h,y,x+w,y+r),
                   (x-w,y+r),(x-w-h,y,x-w,y-r)], dz=dz, lw=.54)


def sleeve(cv, points, spec, width=TUBE):
    """直段上可放一截或多截套管。段编号从 0 起，位置为 0 到 1 的比例。"""
    if not spec: return
    P = clean_points(points)
    L = np.linalg.norm(np.diff(P, axis=0), axis=1)
    if spec is True:
        i = int(np.argmax(L))
        spec = [[i, .5, min(21, L[i] * .45)]]
    for row in spec:
        if not isinstance(row, list) or len(row) != 3:
            raise ValueError("套管 sleeve 写 true，或 [[直段序号,位置比例,长度],…]")
        i, t, length = row
        if not isinstance(i, int) or not 0 <= i < len(L) or not 0 < t < 1 or length <= 0:
            raise ValueError("套管的段号、位置或长度越界")
        margin = min(5, L[i]/2)
        if (L[i]*t-length/2 < (margin if i else 0) or
                L[i]*(1-t)-length/2 < (margin if i+1 < len(L) else 0)):
            raise ValueError("套管越过弯头，缩短长度或移到较长的直段")
        a, b = P[i], P[i+1]
        p = Pen(cv, *(a+(b-a)*t), ang=math.degrees(math.atan2(*(b-a)[::-1])), z=6.4)
        h, w = width/2+.68, length/2
        p.shape([(-w,-h), (w,-h), (w,h), (-w,h)], lw=.52)
