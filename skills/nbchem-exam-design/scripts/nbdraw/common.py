"""公共层：字体、化学式排版、以“磅”为单位的画布。"""
import re, sys, warnings
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.path import Path
from matplotlib.patches import PathPatch
from matplotlib.textpath import TextPath
from matplotlib.transforms import Affine2D, ScaledTranslation
from . import guard

CN_CANDIDATES = ["Songti SC", "STSong", "SimSun", "NSimSun", "Noto Serif CJK SC", "Source Han Serif SC",
                 "Source Han Serif CN", "Noto Serif SC", "FangSong", "AR PL UMing CN", "Noto Sans CJK SC",
                 "WenQuanYi Zen Hei", "Microsoft YaHei", "PingFang SC", "Heiti SC", "SimHei"]
EN_CANDIDATES = ["Times New Roman", "Times", "Liberation Serif", "Nimbus Roman", "STIX Two Text", "STIXGeneral", "DejaVu Serif"]


def _pick(cands):
    have = {f.name for f in fm.fontManager.ttflist}
    return next((c for c in cands if c in have), None)


CN, EN = _pick(CN_CANDIDATES), _pick(EN_CANDIDATES)
if CN is None:
    print("【警告】没有找到中文字体，图中汉字会缺失。Linux 可安装 fonts-noto-cjk 后重试。", file=sys.stderr)
plt.rcParams.update({"font.family": [f for f in (EN, CN) if f], "mathtext.fontset": "stix",
                     "axes.unicode_minus": True, "axes.linewidth": 0.8, "lines.linewidth": 1.1,
                     "xtick.direction": "in", "ytick.direction": "in", "svg.fonttype": "path"})

_fp, _cov = {}, {}


def _prop(name, italic=False, bold=False):
    k = (name, italic, bold)
    if k not in _fp:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            _fp[k] = fm.FontProperties(family=name, style="italic" if italic else "normal",
                                       weight="bold" if bold else "normal")
    return _fp[k]


def _covers(name, ch):
    k = (name, ch)
    if k not in _cov:
        path = fm.findfont(_prop(name))
        _cov[k] = fm.get_font(path).get_char_index(ord(ch)) != 0
    return _cov[k]


FALLBACK = [f for f in (EN, "STIX Two Text", "STIXGeneral", "STIX Two Math", "DejaVu Sans") if f]


def _font_for(ch):
    if CN and (ord(ch) >= 0x2E80 or 0x2460 <= ord(ch) <= 0x24FF or 0x2160 <= ord(ch) <= 0x217F or ch in "“”‘’…—") and _covers(CN, ch):
        return CN
    for f in FALLBACK:
        try:
            if _covers(f, ch):
                return f
        except Exception:
            pass
    if CN and _covers(CN, ch):
        return CN
    print(f"【警告】所有可用字体都没有字符 {ch!r}，图中会缺字。", file=sys.stderr)
    return FALLBACK[0]


def ce(s):
    """化学式速写 → 上下标标记。ce('[Cu(NH3)4]^2+') → '[Cu(NH_{3})_{4}]^{2+}'；系数、结晶水点后的数字不下标。"""
    s = re.sub(r"\^\{?([0-9]*[+\-−])\}?", lambda m: "^{" + m.group(1).replace("-", "−") + "}", s)
    s = re.sub(r"(?<=[A-Za-z\)\]])(\d+)", r"_{\1}", s)
    return s


def _expand_ce(s):
    """ce{…} 展开为上下标标记；其余没写标记的化学式、单位也自动补上。"""
    out, i = "", 0
    if s.startswith("\\raw"): return s[4:]
    while True:
        j = s.find("ce{", i)
        while j > 0 and s[j - 1].isascii() and s[j - 1].isalpha(): j = s.find("ce{", j + 1)      # 前面是英文字母的（如 force{）不算；汉字后面照常识别
        if j < 0: return out + guard.autofmt(s[i:])
        d, k = 1, j + 3
        while k < len(s) and d:
            d += {"{": 1, "}": -1}.get(s[k], 0)
            k += 1
        out += guard.autofmt(s[i:j]) + ce(s[j + 3:k - 1])
        i = k


TOK = re.compile(r"(_\{[^}]*\}|\^\{[^}]*\}|</?[ib]>)")


def runs(s):
    """'H_{2}O <i>T</i>' → [(文本, 级别, 斜体, 粗体)]，级别 0 正文 / -1 下标 / 1 上标。"""
    it = bo = False
    for t in TOK.split(_expand_ce(s)):
        if not t:
            continue
        if t in ("<i>", "</i>"):
            it = t == "<i>"
        elif t in ("<b>", "</b>"):
            bo = t == "<b>"
        elif t.startswith("_{"):
            yield from ((x, -1, it or j % 2 == 1, bo) for j, x in enumerate(re.split(r"</?i>", t[2:-1])) if x)      # 上下标内也可用 <i>
        elif t.startswith("^{"):
            yield from ((x, 1, it or j % 2 == 1, bo) for j, x in enumerate(re.split(r"</?i>", t[2:-1])) if x)
        else:
            yield t, 0, it, bo


def text_path(s, size=10, regular=False):
    """把一行富文本排成矢量路径（单位：磅），返回 (Path, 宽度)。上下标紧跟时自动对齐成一列。"""
    x, verts, codes, prev, x0 = 0.0, [], [], 0, 0.0
    for txt, lv, it, bo in runs(s):
        sz = size * (0.68 if lv else 1)
        dy = {0: 0, -1: -0.18 * size, 1: 0.36 * size}[lv]
        if lv and prev and lv != prev:       # SO_{4}^{2−}：上下标叠排
            stack_end, x = x, x0
        else:
            stack_end = None
            x0 = x
        i = 0
        while i < len(txt):
            f = _font_for(txt[i]); j = i + 1
            while j < len(txt) and _font_for(txt[j]) == f:
                j += 1
            seg = txt[i:j]
            if regular and f==CN and not bo:
                from .labtype import regular_run
                result = regular_run(f, seg, sz)
                if result is not None:
                    tp,w = result
                    if tp is not None:
                        verts += [(vx + x, vy + dy) for vx, vy in tp.vertices]
                        codes += list(tp.codes)
                    x += w
                    i = j
                    continue
            p = _prop(f, it and f != CN, bo)
            tp = None if seg.isspace() else TextPath((0, 0), seg, size=sz, prop=p)   # 纯空格会触发 matplotlib 报错
            if tp is not None and len(tp.vertices):
                verts += [(vx + x, vy + dy) for vx, vy in tp.vertices]
                codes += list(tp.codes)
            # 用 “seg+|” 减 “|” 得到含空格的真实步进宽度
            w = TextPath((0, 0), seg + "|", size=sz, prop=p).get_extents().x1 - \
                TextPath((0, 0), "|", size=sz, prop=p).get_extents().x1
            x += w
            i = j
        if stack_end is not None:
            x = max(x, stack_end)
        prev = lv
    return (Path(verts, codes) if verts else None), x


def text_size(s, size=10, leading=1.35, regular=False):
    ls = str(s).split("\n")
    return max(text_path(l, size, regular)[1] for l in ls), size * leading * (len(ls) - 1) + size


def rich(ax, x, y, s, size=10, ha="center", va="center", color="k", transform=None, dx=0, dy=0,
         leading=1.35, zorder=10, rotation=0, bg=None, pad=1.2, fixed=False, over=None, inside=None, regular=False):
    """在 (x, y)（数据坐标，或 transform 指定的坐标系）处写富文本；dx/dy 为磅偏移。支持 \\n 多行。
    fixed：不参与自动避让；over：允许压住的线条（True 为全部）；inside：避让时不得移出的坐标框。"""
    fig = ax.figure
    lines = str(s).split("\n")
    W, H = text_size(s, size, leading, regular)
    top = {"center": H / 2, "top": 0, "bottom": H}[va]
    left = {"center": -W / 2, "left": 0, "right": -W}[ha]
    base = (transform or ax.transData)
    shift = Affine2D(); rec = dict(s=s, patches=[], shift=shift, fixed=fixed, over=over, inside=inside, bg=bg)
    tr0 = Affine2D().rotate_deg(rotation) + shift + Affine2D().scale(1 / 72) + fig.dpi_scale_trans
    tr = tr0 + ScaledTranslation(x, y, base)
    if bg:
        r = plt.Rectangle((left + dx - pad, top - H + dy - pad), W + 2 * pad, H + 2 * pad, fc=bg, ec="none",
                          transform=tr, clip_on=False, zorder=zorder - 0.1)
        r._txt = True; ax.add_patch(r)
    for i, l in enumerate(lines):
        p, w = text_path(l, size, regular)
        if p is None:
            continue
        lx = {"center": -w / 2, "left": left, "right": -w}[ha]
        ly = top - size * 0.86 - i * size * leading
        q = PathPatch(p, fc=color, ec="none", lw=0, clip_on=False, zorder=zorder, transform=Affine2D().translate(lx + dx, ly + dy) + tr)
        q._txt = True; ax.add_patch(q); rec["patches"].append(q)
    fig._texts_nb = getattr(fig, "_texts_nb", []) + [rec]
    return W, H


class Canvas:
    """1 单位 = 1 磅 的画布，纵轴向上；save 时按内容裁切。"""

    def __init__(self):
        self.fig = plt.figure(figsize=(6, 4))
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_axis_off()
        self.b = [1e9, 1e9, -1e9, -1e9]
        self.log = []; Canvas.LAST = self            # 绘图记录，供导出可编辑文件

    def grow(self, *pts):
        for x, y in pts:
            self.b = [min(self.b[0], x), min(self.b[1], y), max(self.b[2], x), max(self.b[3], y)]

    def text(self, x, y, s, size=10, ha="center", va="center", **k):
        w, h = rich(self.ax, x, y, s, size, ha, va, **k); self.log.append(("text", x, y, s, size, ha, va))
        l = {"center": x - w / 2, "left": x, "right": x - w}[ha]
        b = {"center": y - h / 2, "top": y - h, "bottom": y}[va]
        self.grow((l, b), (l + w, b + h))
        return w, h

    def line(self, xs, ys, lw=1.0, color="k", ls="-", zorder=2, **k):
        deco = k.pop("deco", False)
        l, = self.ax.plot(xs, ys, lw=lw, color=color, ls=ls, zorder=zorder, clip_on=False, solid_capstyle=k.pop("cap", "round"),
                          solid_joinstyle="round", **k)
        l._deco = deco; self.log.append(("line", list(xs), list(ys), ls != "-"))
        self.grow(*zip(xs, ys))

    def patch(self, p, pts=()):
        p.set_clip_on(False)
        self.ax.add_patch(p)
        self.grow(*pts)

    def arrow(self, p, q, lw=1.0, style="-|>", color="k", ls="-", rad=0, ms=8, zorder=3, dbl=False):
        from matplotlib.patches import FancyArrowPatch
        if self.log is not None: self.log.append(("arrow", p, q, dbl, style == "<|-|>"))
        if dbl:     # 可逆号
            import numpy as np
            d = np.subtract(q, p); n = np.array([-d[1], d[0]]) / (np.hypot(*d) or 1) * 1.7
            if abs(d[0]) >= abs(d[1]) and n[1] < 0: n = -n          # 横排时正反应箭头总在上方，从右往左的行也一样
            for a, b, s in ((np.add(p, n), np.add(q, n), 1), (np.subtract(q, n), np.subtract(p, n), 1)):
                self.arrow(tuple(a), tuple(b), lw=lw, ms=ms * .8, color=color); self.log.pop()
            return
        self.ax.add_patch(FancyArrowPatch(p, q, arrowstyle=f"{style},head_width=0.28,head_length=0.62" if style in ("-|>", "<|-|>", "->") else style,
                                          mutation_scale=ms, lw=lw, color=color, ls=ls, shrinkA=0, shrinkB=0,
                                          connectionstyle=f"arc3,rad={rad}", clip_on=False, zorder=zorder,
                                          joinstyle="miter", capstyle="butt"))
        self.grow(p, q)

    def save(self, out, dpi=400, pad=6):
        x0, y0, x1, y1 = self.b
        x0 -= pad; y0 -= pad; x1 += pad; y1 += pad
        self.ax.set_xlim(x0, x1); self.ax.set_ylim(y0, y1)
        self.fig.set_size_inches((x1 - x0) / 72, (y1 - y0) / 72)
        for b in guard.settle(self.fig) or []:                # 避让后文字可能移到边缘外，重新算边界
            self.grow((b[0] + x0, b[1] + y0), (b[2] + x0, b[3] + y0))
        x0, y0, x1, y1 = self.b[0] - pad, self.b[1] - pad, self.b[2] + pad, self.b[3] + pad
        self.ax.set_xlim(x0, x1); self.ax.set_ylim(y0, y1); self.fig.set_size_inches((x1 - x0) / 72, (y1 - y0) / 72)
        if str(out).lower().endswith((".svg", ".pdf")):     # 矢量输出时原样嵌入结构式图片，避免边缘出现灰线
            for im in self.ax.images: im.set_interpolation("none")
        self.fig.savefig(out, dpi=dpi, facecolor="white")
        plt.close(self.fig)
        return (x1 - x0) / 72 * 2.54, (y1 - y0) / 72 * 2.54


BW_STYLES = [dict(ls="-"), dict(ls="--"), dict(ls=(0, (1, 1.2)), lw=1.5), dict(ls="-."), dict(ls=(0, (6, 1.5, 1, 1.5, 1, 1.5))),
             dict(ls="-", lw=2.0), dict(ls=(0, (8, 3)))]
