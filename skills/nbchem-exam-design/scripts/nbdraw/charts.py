"""柱状图（可叠折线）与热重曲线。"""
import os, sys
import numpy as np
from . import guard
from .common import rich, text_size
from .plots import _axes, _deco, _finish

HAT = [("#bdbdbd", None), ("white", "////"), ("white", "...."), ("#6f6f6f", None), ("white", "xxxx")]


def legend(ax, L, fs, y=1.0):
    """图例排在图框上方一行。L: [(文字, 画法)]，画法为 ("bar",底色,花纹) 或 ("line",线型,标记)"""
    from matplotlib.patches import Rectangle
    from matplotlib.lines import Line2D
    from matplotlib.transforms import Affine2D, ScaledTranslation
    ws = [text_size(t, fs)[0] + 30 for t, _ in L]; x = -sum(ws) / 2 + 3; f = ax.figure
    for (t, k), w in zip(L, ws):
        base = Affine2D().translate(x, 9).scale(1 / 72) + f.dpi_scale_trans + ScaledTranslation(.5, y, ax.transAxes)
        if k[0] == "bar": ax.add_patch(Rectangle((0, -3.5), 14, 7, fc=k[1], hatch=k[2], ec="k", lw=.8, transform=base, clip_on=False))
        else: ax.add_line(Line2D([0, 16], [0, 0], color="k", lw=1, ls=k[1], transform=base, clip_on=False)); ax.add_line(Line2D([8], [0], color="k", marker=k[2], ms=3.8, mfc=k[3] if len(k) > 3 else "k", lw=0, transform=base, clip_on=False))
        rich(ax, .5, y, t, fs, ha="left", transform=ax.transAxes, dx=x + 19, dy=9, fixed=True); x += w


def second_axis(ax, spec, fs):
    """右侧纵轴。"""
    b = ax.twinx(); b.tick_params(labelsize=fs - 1, length=3, width=.7)
    if spec.get("ylim"): b.set_ylim(*spec["ylim"])
    if spec.get("yticks") is not None: b.set_yticks(spec["yticks"])
    ax.figure.canvas.draw(); r = ax.figure.canvas.get_renderer(); tl = [t.get_window_extent(r).width for t in b.get_yticklabels() if t.get_text()]; off = (max(tl) / ax.figure.dpi * 72 if tl else 0) + 12
    if spec.get("ylabel"): rich(b, 1, .5, guard.axis_title(spec["ylabel"]), fs, fixed=True, transform=b.transAxes, dy=-off, rotation=90)
    return b


def draw_bar(spec, out):
    """{"type":"bar","类别":["Cu","Cu/ZnO"],"系列":[{"名称":"甲醇","值":[62,null]}],"ylabel":"选择性/%","ylim":[0,100],"堆积":false,
     "折线":{"名称":"转化率","值":[12,25],"ylabel":"转化率/%","ylim":[0,40]},"标数值":true}
    值写 null 的柱画成虚线框，留给学生补画。"""
    import matplotlib.pyplot as plt
    fig, ax = _axes(spec); fs = spec.get("fontsize", 9.5); C = spec["类别"]; S = spec["系列"]; n = len(C); st = spec.get("堆积"); W = spec.get("柱宽", .62); plt.rcParams["hatch.linewidth"] = .5; L = []; base = np.zeros(n)
    for s in S:
        if len(s["值"]) != n: raise ValueError(f"系列“{s.get('名称', '')}”有 {len(s['值'])} 个值，类别有 {n} 个，数目要一致")
    hi = spec["ylim"][1] if spec.get("ylim") else max([sum(s["值"][i] or 0 for s in S) if st else max((s["值"][i] or 0) for s in S) for i in range(n)]) * 1.18
    ax.set_ylim(spec["ylim"][0] if spec.get("ylim") else 0, hi)
    if spec.get("ylim") and spec["ylim"][0] > 0: guard.issue("柱状图的纵轴应从 0 开始，否则柱高比例会误导学生")
    for k, s in enumerate(S):
        fc, h = HAT[k % len(HAT)]; w = W if st else W / len(S)
        for i, v in enumerate(s["值"]):
            x = i if st else i - W / 2 + w * (k + .5); b = base[i] if st else 0
            if v is None: ax.bar(x, hi * .82 - b, w, bottom=b, fc="none", ec="k", lw=.8, ls=(0, (3, 2)), zorder=3); rich(ax, x, b + (hi * .82 - b) / 2, "?", fs, fixed=True); continue
            ax.bar(x, v, w, bottom=b, fc=fc, hatch=h, ec="k", lw=.8, zorder=3)
            if spec.get("标数值") and not st: rich(ax, x, v, f"{v:g}", fs - 1.5, va="bottom", dy=2)
            if st: base[i] += v
        L.append((s.get("名称", ""), ("bar", fc, h)))
    if st and "%" in str(spec.get("ylabel", "")) and max(base) > 100.5: guard.issue(f"堆积后达到 {max(base):g}%，超过 100%")
    ax.set_xlim(-.6, n - .4); ax.set_xticks(range(n)); ax.set_xticklabels([""] * n); wmax = fig.get_size_inches()[0] * 72 * .82 / n
    for i, c in enumerate(C):
        if text_size(c, fs - .5)[0] > wmax: guard.issue(f"类别名“{c}”太长，换成短名或加大 width")
        rich(ax, i, ax.get_ylim()[0], c, fs - .5, va="top", dy=-5, fixed=True)
    q = guard.Spec({k: dict.get(spec, k) for k in dict.keys(spec) if k not in ("ylim", "xticks")}); [spec.get(k) for k in ("xlabel", "ylabel", "yticks", "grid", "open", "annotations", "hlines", "vlines", "caption")]; q["xticks"] = list(range(n)); _deco(ax, q, fs)
    z = spec.get("折线")
    if z:
        if len(z["值"]) != n: raise ValueError("折线的值要与类别数目一致")
        b = second_axis(ax, z, fs); v = np.array([np.nan if t is None else t for t in z["值"]], float); b.plot(range(n), v, "-o", color="k", lw=1, ms=4, mfc="white", mew=.9, zorder=6); L.append((z.get("名称", ""), ("line", "-", "o", "white")))
    if len(L) > 1 or spec.get("图例"): legend(ax, L, fs - 1)
    return _finish(fig, out, spec), None


def draw_tg(spec, out):
    """热重曲线，残留质量由化学式算出：{"type":"tg","起始":"CaC2O4·H2O","过程":[{"T":[100,226],"产物":"CaC2O4"},{"T":[346,420],"产物":"CaCO3"}],"xlim":[0,1000],"样品质量":14.60,"隐藏":[1]}
    写“样品质量”（mg）则纵轴为质量，否则为残留质量分数。隐藏里的平台不标数值。"""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    from chemcheck import parse, mass
    from .plots import _pchip
    f0, P = spec["起始"], spec["过程"]; pl = lambda f: guard.re.sub(r"[_{}]", "", str(f)); A = [parse(pl(f))[0] for f in [f0] + [p["产物"] for p in P]]
    el = spec.get("守恒") or next((e for e in A[0] if e not in ("H", "O", "C", "N", "S", "Cl") and all(e in a for a in A)), None)
    if not el or not all(el in a for a in A): raise ValueError("找不到各步都保留的元素，请写“守恒”，例如 \"守恒\":\"Ca\"")
    m = [mass(pl(f)) / float(a[el]) for f, a in zip([f0] + [p["产物"] for p in P], A)]; m0 = spec.get("样品质量"); Y = [v / m[0] * (m0 or 100) for v in m]
    for a, b, p in zip(Y, Y[1:], P):
        if b >= a: guard.note(f"生成 {p['产物']} 时固体质量增加，说明有气体参与反应，题面要交代气氛")
    x0, x1 = spec.get("xlim", [0, P[-1]["T"][1] + 150]); xs, ys = [x0], [Y[0]]; last = x0
    for k, p in enumerate(P):
        a, b = p["T"]
        if a < last or b <= a: raise ValueError("各步的温度范围要依次增大，互不重叠")
        t = np.linspace(0, 1, 60); xs += list(a + t * (b - a)); ys += list(Y[k] + (Y[k + 1] - Y[k]) * (t ** 2 * (3 - 2 * t))); last = b
    xs.append(x1); ys.append(Y[-1]); spec["xlim"] = [x0, x1]; rg = max(Y) - min(Y)
    if not spec.get("ylim"): spec["ylim"] = [max(0, min(Y) - .22 * rg), max(Y) + .16 * rg]
    spec.setdefault("xlabel", "T/℃"); spec.setdefault("ylabel", "固体质量/mg" if m0 else "残留质量分数/%"); fig, ax = _axes(spec); fs = spec.get("fontsize", 9.5); ax.plot(xs, ys, "k-", lw=1.1, zorder=3); _deco(ax, spec, fs); E = [(x0, P[0]["T"][0])] + [(p["T"][1], q["T"][0]) for p, q in zip(P, P[1:])] + [(P[-1]["T"][1], x1)]; dg = spec.get("小数", 2 if m0 else 1)
    for i, ((a, b), v) in enumerate(zip(E, Y)):
        t = [] if i in spec.get("隐藏", []) else [f"{v:.{dg}f}"]; nm = spec.get("标记"); t = ([nm[i]] if nm else []) + t
        px = ax.get_window_extent().width / fig.dpi * 72 / (x1 - x0); half = text_size(" ".join(t), fs - 1)[0] / 2 + 4; c = min(max((a + b) / 2, x0 + half / px), x1 - half / px)
        if t: rich(ax, c, v, " ".join(t), fs - 1, va="bottom", dy=3)
    return _finish(fig, out, spec), [f"守恒元素 {el}；各平台：" + "，".join(f"{f} {v:.{dg}f}" for f, v in zip([f0] + [p["产物"] for p in P], Y))]
