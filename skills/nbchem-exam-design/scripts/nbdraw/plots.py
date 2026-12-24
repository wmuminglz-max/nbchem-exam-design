"""能量台阶图、曲线图、分布系数/pC–pH 图、滴定曲线。"""
import re
import numpy as np
import matplotlib.pyplot as plt
from . import guard
from .common import rich, BW_STYLES, text_size

COLORS = ["k", "#c00000", "#1f4e9c", "#2e7d32", "#7b3fa0", "#b36b00"]


def _axes(spec, w=7.6, h=5.4):
    fig = plt.figure(figsize=(spec.get("width", w) / 2.54, spec.get("height", h) / 2.54))
    ax = fig.add_axes([0.14, 0.17, 0.82, 0.78])
    return fig, ax


def _deco(ax, spec, fs):
    """轴标题、刻度、网格、标注——全部走 rich，避免上下标与中文字体问题。"""
    if spec.get("xlim"): ax.set_xlim(*spec["xlim"])
    if spec.get("ylim"): ax.set_ylim(*spec["ylim"])
    if spec.get("xlog"): ax.set_xscale("log")
    if spec.get("ylog"): ax.set_yscale("log")
    if spec.get("xticks") is not None: ax.set_xticks(spec["xticks"])
    if spec.get("yticks") is not None: ax.set_yticks(spec["yticks"])
    ax.tick_params(labelsize=fs - 1, length=3, width=0.7, top=False, right=False)
    if spec.get("grid"):
        ax.grid(True, lw=0.35, color="#bbbbbb"); ax.set_axisbelow(True)
    if spec.get("open", False):
        for s in ("top", "right"): ax.spines[s].set_visible(False)
    ax.figure.canvas.draw()
    r = ax.figure.canvas.get_renderer()
    tl = [t.get_window_extent(r).width for t in ax.get_yticklabels() if t.get_text()]
    off = (max(tl) / ax.figure.dpi * 72 if tl else 0) + 12
    if spec.get("xlabel"):
        rich(ax, 0.5, 0, guard.axis_title(spec["xlabel"]), fs, va="top", fixed=True, transform=ax.transAxes, dy=-15 if len(ax.get_xticks()) else -5)
    if spec.get("ylabel"):
        rich(ax, 0, 0.5, guard.axis_title(spec["ylabel"]), fs, va="center", fixed=True, transform=ax.transAxes, dx=0, dy=off, rotation=90)
    for a in spec.get("annotations", []):
        _note(ax, a, fs)
    ax.set_xlim(ax.get_xlim()); ax.set_ylim(ax.get_ylim())          # 先固定范围，辅助线才能顶到边框
    for v in spec.get("vlines", []):
        v = v if isinstance(v, dict) else {"x": v}
        y0, y1 = ax.get_ylim()
        ax.plot([v["x"]] * 2, [v.get("y0", y0), v.get("y", y1)], color="#555", lw=0.7, ls=v.get("ls", "--"), zorder=1)
        if v.get("text"): rich(ax, v["x"], y1, v["text"], fs - 1, va="bottom", dy=2)
    for h in spec.get("hlines", []):
        h = h if isinstance(h, dict) else {"y": h}
        x0, x1 = ax.get_xlim()
        ax.plot([h.get("x0", x0), h.get("x", x1)], [h["y"]] * 2, color="#555", lw=0.7, ls=h.get("ls", "--"), zorder=1)
        if h.get("text"): rich(ax, x1, h["y"], h["text"], fs - 1, ha="left", dx=3)
    if spec.get("caption"):
        rich(ax, 0.5, 0, spec["caption"], fs, va="top", fixed=True, transform=ax.transAxes, dy=-(18 + fs * 1.4 if spec.get("xlabel") else 15))


def _note(ax, a, fs):
    """{"x":,"y":,"text":,"arrow":[x,y]可选,"dot":true可选,"ha":,"dx":磅,"dy":磅}"""
    if a.get("arrow"):
        ax.annotate("", xy=a["arrow"], xytext=(a["x"], a["y"]), arrowprops=dict(arrowstyle="-|>", lw=0.7, color="k", mutation_scale=7, shrinkA=6, shrinkB=1))
    if a.get("dot"):
        ax.plot([a["x"]], [a["y"]], "ko", ms=3.2, zorder=6)
    if a.get("text"):
        rich(ax, a["x"], a["y"], a["text"], a.get("size", fs - 0.5), ha=a.get("ha", "center"), va=a.get("va", "center"),
             dx=a.get("dx", 0), dy=a.get("dy", 0), inside=ax, bg="white" if a.get("bg", bool(a.get("arrow"))) else None)


def _finish(fig, out, spec):
    guard.settle(fig)
    fig.savefig(out, dpi=spec.get("dpi", 400), bbox_inches="tight", pad_inches=0.04, facecolor="white")
    bb = fig.get_tightbbox(); plt.close(fig)
    return bb.width * 2.54, bb.height * 2.54


def _style(i, s, color):
    st = dict(BW_STYLES[i % len(BW_STYLES)])
    if "ls" in s: st["ls"] = {"solid": "-", "dash": "--", "dot": ":", "dashdot": "-."}.get(s["ls"], s["ls"])
    if "lw" in s: st["lw"] = s["lw"]
    st["color"] = s.get("color") or (COLORS[i % len(COLORS)] if color else "k")
    return st


_SAFE = {k: getattr(np, k) for k in ("exp", "log", "log10", "sqrt", "sin", "cos", "tanh", "abs", "where", "minimum", "maximum", "pi", "clip")}


def draw_curve(spec, out):
    """双纵轴：系列里写 "axis":"y2"，顶层写 "y2":{"ylabel":"…","ylim":[0,1]}；误差线 "err":[…]；阴影区 "shade":[{"x":[a,b],"text":"…"}]；
    留给学生补画 "补画":[{"x":[a,b],"y":[c,d],"text":"…"}]；局部放大 "inset":{"xlim":[..],"ylim":[..],"at":[0.55,0.5,0.4,0.4]}。
    series: [{"x":[..],"y":[..]} 或 {"expr":"10**-x","range":[0,14]}, "label","label_at":[x,y] 或 比例0~1,"smooth":true,"marker":"o"]"""
    fig, ax = _axes(spec); fs = spec.get("fontsize", 9.5); labs = []; a2 = None; ins = spec.get("inset"); ia = None
    if spec.get("y2"):
        from .charts import second_axis
        a2 = second_axis(ax, spec["y2"], fs)
    elif any(s.get("axis") == "y2" for s in spec["series"]): raise ValueError("有系列写了 axis:y2，顶层还要写 y2，例如 {\"ylabel\":\"利用率/%\",\"ylim\":[0,100]}")
    if ins:
        ia = ax.inset_axes(ins["at"]); ia.set_xlim(*ins["xlim"]); ia.set_ylim(*ins["ylim"]); ia.tick_params(labelsize=fs - 2.5, length=2, width=.6)
        if ins.get("xticks") is not None: ia.set_xticks(ins["xticks"])
        if ins.get("yticks") is not None: ia.set_yticks(ins["yticks"])
    for i, s in enumerate(spec["series"]):
        if "expr" in s:
            x = np.linspace(*s["range"], 600)
            y = eval(compile(s["expr"], "<expr>", "eval"), {"__builtins__": {}}, dict(_SAFE, x=x)) * np.ones_like(x)
        else:
            x, y = np.array(s["x"], float), np.array(s["y"], float)
        px, py = x, y
        if s.get("smooth") and len(x) > 2:      # 保单调的 PCHIP，不会凭空造出极值
            px = np.linspace(x[0], x[-1], 400); py = _pchip(x, y, px)
        st = _style(i, s, spec.get("color"))
        A = a2 if s.get("axis") == "y2" else ax
        A.plot(px, py, **st, zorder=3)
        if ia is not None and A is ax: ia.plot(px, py, **st)
        if s.get("err"): A.errorbar(x, y, yerr=s["err"], fmt="none", ecolor=st["color"], elinewidth=.8, capsize=2.2, capthick=.8, zorder=3.5)
        if s.get("marker"):
            A.plot(x, y, s["marker"], ms=3.8, mfc=s.get("mfc", "k" if i % 2 == 0 else "white"), mec=st["color"], mew=0.8, zorder=4)
        if s.get("label"):
            labs.append((s, px, py, st["color"], A))
    for q in spec.get("shade", []):
        k = ax.axvspan(*q["x"], fc="#e4e4e4", ec="none", lw=0, zorder=.5)
    _deco(ax, spec, fs)
    for q in spec.get("shade", []):
        if q.get("text"): rich(ax, sum(q["x"]) / 2, ax.get_ylim()[1], q["text"], fs - 1, va="top", dy=-4, inside=ax)
    for q in spec.get("补画", []):
        ax.add_patch(plt.Rectangle((q["x"][0], q["y"][0]), q["x"][1] - q["x"][0], q["y"][1] - q["y"][0], fc="none", ec="k", lw=.8, ls=(0, (3, 2)), zorder=2)); rich(ax, sum(q["x"]) / 2, sum(q["y"]) / 2, q.get("text", "在此补画"), fs - 1, inside=ax)
    if ia is not None: ax.indicate_inset_zoom(ia, edgecolor="#555", lw=.7)
    auto = _spots(fig, ax, labs, fs, spec)
    for n, (s, x, y, c, A) in enumerate(labs):
        if n in auto:
            if auto[n]: rich(A, auto[n][0], auto[n][1], s["label"], fs, dy=auto[n][2], color=c if spec.get("color") else "k", inside=A)
            continue
        at = s.get("label_at", 0.85)
        if isinstance(at, (int, float)):
            k = int(at * (len(x) - 1)); p = (x[k], y[k])
        else:
            p = at
        rich(A, p[0], p[1], s["label"], fs, dx=s.get("dx", 0), dy=s.get("dy", 7), color=c if spec.get("color") else "k", ha=s.get("ha", "center"), inside=A)
    return _finish(fig, out, spec), None


def _spots(fig, ax, labs, fs, spec):
    """没有指定位置的曲线标签：放在离自己那条线最近、不压别的线的地方；有一个放不下，就全部改用图例。→ {序号: (x, y, dy) 或 None}"""
    todo = [n for n, l in enumerate(labs) if "label_at" not in l[0] and "dy" not in l[0] and "dx" not in l[0]]
    if len(labs) < 2 or not todo: return {}
    fig.canvas.draw(); k = 72 / fig.dpi; e = ax.get_window_extent(); X0, Y0, X1, Y1 = e.x0 * k, e.y0 * k, e.x1 * k, e.y1 * k; C = []
    for s, x, y, c, A in labs:
        q = np.c_[np.asarray(x, float), np.asarray(y, float)]; q = q[np.isfinite(q).all(1)]; p = A.transData.transform(q) * k; t = np.linspace(0, len(p) - 1, 700); i = np.arange(len(p)); C.append((np.c_[np.interp(t, i, p[:, 0]), np.interp(t, i, p[:, 1])], np.c_[np.interp(t, i, q[:, 0]), np.interp(t, i, q[:, 1])]))
    def gap(b, P): return float(np.hypot(np.maximum(np.maximum(b[0] - P[:, 0], P[:, 0] - b[2]), 0), np.maximum(np.maximum(b[1] - P[:, 1], P[:, 1] - b[3]), 0)).min())
    out, used = {}, []; Z = [sorted(ax.transData.transform([(q, 0) for q in z["x"]])[:, 0] * k) for z in spec.get("shade", [])]      # 标签不跨在阴影区边界上
    for n in todo:
        w, h = text_size(labs[n][0]["label"], fs); P, Q = C[n]; best = None
        for at in (.85, .78, .7, .92, .6, .5, .4, .3, .2, .1):
            i = int(at * (len(P) - 1))
            for up in (1, -1):
                for d in (7, 10, 13):
                    x, y = P[i][0], P[i][1] + up * d; b = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
                    if b[0] < X0 + 2 or b[2] > X1 - 2 or b[1] < Y0 + 2 or b[3] > Y1 - 2 or any(min(b[2], u[2]) > max(b[0], u[0]) - 3 and min(b[3], u[3]) > max(b[1], u[1]) - 1 for u in used) or any(b[0] < q[1] + 2 and b[2] > q[0] - 2 for q in Z): continue
                    own = gap(b, P); oth = min((gap(b, C[m][0]) for m in range(len(C)) if m != n), default=99)
                    if own > .8 and oth > own + 3.5: best = (b, (Q[i][0], Q[i][1], up * d)); break
                if best: break
            if best: break
        if not best: break
        used.append(best[0]); out[n] = best[1]
    if len(out) == len(todo) or len(todo) < len(labs): return out if len(out) == len(todo) else {}
    # 图例：在四角里找一块空地；都不空就放到坐标框右侧
    W = max(text_size(l[0]["label"], fs)[0] for l in labs) + 34; H = len(labs) * (fs * 1.45); m = 6; best = None
    for x0, y1 in ((X1 - m - W, Y1 - m), (X0 + m, Y1 - m), (X1 - m - W, Y0 + m + H), (X0 + m, Y0 + m + H)):
        if min(gap((x0, y1 - H, x0 + W, y1), c[0]) for c in C) > 3: best = (x0, y1); break
    x0, y1 = best or (X1 + (46 if spec.get("y2") else 10), Y1 - 4); inv = ax.transData.inverted()
    for n, (s, x, y, c, A) in enumerate(labs):
        yy = y1 - (n + .5) * fs * 1.45; (a, b), (a2_, _) = inv.transform(((x0 / k, yy / k), ((x0 + 24) / k, yy / k))); st = _style(spec["series"].index(s), s, spec.get("color"))
        ax.plot([a, a2_], [b, b], **st, clip_on=False, zorder=5)
        if s.get("marker"): ax.plot([(a + a2_) / 2], [b], s["marker"], ms=3.8, mfc=s.get("mfc", "k" if spec["series"].index(s) % 2 == 0 else "white"), mec=st["color"], mew=.8, clip_on=False, zorder=6)
        rich(ax, a2_, b, s["label"], fs, ha="left", dx=5, fixed=True); out[n] = None
    return out


def _pchip(x, y, q):
    h = np.diff(x); d = np.diff(y) / h; m = np.zeros_like(y)
    for i in range(1, len(x) - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    m[0], m[-1] = d[0], d[-1]
    k = np.clip(np.searchsorted(x, q) - 1, 0, len(h) - 1); t = (q - x[k]) / h[k]
    return ((2 * t**3 - 3 * t**2 + 1) * y[k] + (t**3 - 2 * t**2 + t) * h[k] * m[k] + (-2 * t**3 + 3 * t**2) * y[k + 1] + (t**3 - t**2) * h[k] * m[k + 1])


def draw_energy(spec, out):
    """series:[{"name","levels":[{"E":0,"label":"反应物","ts":false,"value":"0.00"} | null(留白给考生画), ...]}]
    style: "step"(台阶+虚线，默认) 或 "smooth"(光滑势能曲线)；arrows:[{"x":序号,"from":E,"to":E,"text":"E_{a}"}]"""
    fig, ax = _axes(spec, 9, 5.6); fs = spec.get("fontsize", 9.5)
    S = spec["series"]; n = max(len(s["levels"]) for s in S); hw = spec.get("bar", 0.27)
    allE = [l["E"] for s in S for l in s["levels"] if l]; lo, hi = min(allE), max(allE); rg = (hi - lo) or 1
    ax.set_xlim(-0.6, n - 0.4 + spec.get("right_pad", 0)); ax.set_ylim(*(spec.get("ylim") or (lo - 0.24 * rg, hi + 0.3 * rg)))
    spec.setdefault("xticks", []); used = {}
    for i, s in enumerate(S):
        st = _style(i, s, spec.get("color")); c = st["color"]; L = s["levels"]
        if spec.get("style") == "smooth":
            xs = [k for k, l in enumerate(L) if l]; ys = [L[k]["E"] for k in xs]
            q = np.linspace(xs[0], xs[-1], 600); y = np.zeros_like(q)
            for a, b, ya, yb in zip(xs, xs[1:], ys, ys[1:]):
                m = (q >= a) & (q <= b); t = (q[m] - a) / (b - a)
                y[m] = ya + (yb - ya) * (1 - np.cos(np.pi * t)) / 2
            ax.plot([xs[0] - .4, xs[0]], [ys[0]] * 2, **st); ax.plot(q, y, **st); ax.plot([xs[-1], xs[-1] + .4], [ys[-1]] * 2, **st)
        else:
            for k, l in enumerate(L):
                if not l: continue
                ax.plot([k - hw, k + hw], [l["E"]] * 2, color=c, lw=2.0, solid_capstyle="butt", zorder=4)
                if k + 1 < len(L) and L[k + 1]:
                    ax.plot([k + hw, k + 1 - hw], [l["E"], L[k + 1]["E"]], color=c, lw=0.8, ls="--" if i == 0 else st["ls"], zorder=3)
        for k, l in enumerate(L):
            if not l: continue
            if l.get("value") is not False and spec.get("values", True) and spec.get("style") != "smooth":
                up = l.get("value_pos", "up") == "up"
                rich(ax, k, l["E"], str(l.get("value", f"{l['E']:g}")).replace("-", "−"), fs - 1, dy=3 if up else -3, va="bottom" if up else "top", color=c, inside=ax)
            if l.get("label"):
                up = l.get("label_pos", "up" if l.get("ts") or spec.get("style") == "smooth" and l.get("ts") else "down") == "up"
                extra = (fs + 1.5) if (up and l.get("value") is not False and spec.get("values", True) and spec.get("style") != "smooth" and l.get("value_pos", "up") == "up") else 0
                rich(ax, k, l["E"], l["label"], fs - 0.5, dy=(4 + extra) if up else -4, va="bottom" if up else "top", dx=l.get("dx", 0), color=c, inside=ax)
        if s.get("name"):
            at = s.get("name_at") or [len(L) - 1 + hw, [l for l in L if l][-1]["E"]]
            rich(ax, at[0], at[1], s["name"], fs, ha="left", dx=4, color=c)
    for a in spec.get("arrows", []):
        for e in ("from", "to"):
            x0 = a.get("ref_" + e)
            if x0 is not None: ax.plot([x0, a["x"] + .08], [a[e]] * 2, color="#444", lw=0.6, ls=":", zorder=2)
        ax.annotate("", xy=(a["x"], a["to"]), xytext=(a["x"], a["from"]), arrowprops=dict(arrowstyle="<|-|>" if a.get("both") else "-|>", lw=0.8, color="k", mutation_scale=7, shrinkA=0, shrinkB=0))
        rich(ax, a["x"], (a["from"] + a["to"]) / 2, a["text"], fs - 0.5, ha=a.get("ha", "left"), dx=3 if a.get("ha", "left") == "left" else -3, bg="white")
    spec.setdefault("xlabel", "反应进程"); spec.setdefault("ylabel", "相对能量/(kJ·mol^{−1})")
    if spec.get("hide_yticks"): spec["yticks"] = []
    _deco(ax, {k: v for k, v in spec.items() if k != "ylim"}, fs)
    info = []
    for s in S:
        L = s["levels"]
        rows = [(k, L[k]["E"] - L[k - 1]["E"]) for k in range(1, len(L)) if L[k] and L[k - 1] and L[k].get("ts")]
        if rows:
            m = max(rows, key=lambda t: t[1])
            info.append(f"{s.get('name', '曲线')}：各步能垒 " + "、".join(f"第{k}级→{v:.3g}" for k, v in rows) + f"；最大能垒 {m[1]:.3g}（对应级 {m[0]}，仅按相邻级差计算，如存在更低的前置中间体请按能量跨度另行判断）")
        if L[0] and L[-1]:
            info.append(f"{s.get('name', '曲线')}：总能量变化 {L[-1]['E'] - L[0]['E']:.4g}")
    return _finish(fig, out, spec), info


def _place(ax, curves, i, text, fs, put):
    """给第 i 条曲线找标签位置：贴着本曲线、不压任何曲线和已放标签、不出框。返回数据坐标。"""
    k = 72 / ax.figure.dpi; P = [ax.transData.transform(np.c_[x, y]) * k for x, y in curves]; b = ax.get_window_extent(); X0, X1, Y0, Y1 = b.x0 * k, b.x1 * k, b.y0 * k, b.y1 * k
    t = re.sub(r"<[^>]+>|ce\{|[_^{}]", "", text); w = sum(1.0 if ord(c) > 0x2E80 else .6 for c in t) * fs; h = fs * 1.25; best = None
    def gap(Q, c): return float(np.min(np.hypot(np.maximum(np.abs(Q[:, 0] - c[0]) - w / 2, 0), np.maximum(np.abs(Q[:, 1] - c[1]) - h / 2, 0))))
    q = P[i]; q = q[(q[:, 0] > X0) & (q[:, 0] < X1) & (q[:, 1] > Y0) & (q[:, 1] < Y1)]
    for x, y in q[::max(1, len(q) // 60)]:
        for dx, dy in ((0, h / 2 + 3), (w / 2 + 4, h / 2), (-w / 2 - 4, h / 2), (0, -h / 2 - 3), (w / 2 + 4, -h / 2), (-w / 2 - 4, -h / 2)):
            c = (x + dx, y + dy)
            if c[0] - w / 2 < X0 + 3 or c[0] + w / 2 > X1 - 3 or c[1] - h / 2 < Y0 + 3 or c[1] + h / 2 > Y1 - 3: continue
            o = min([gap(P[j], c) for j in range(len(P)) if j != i] + [max(abs(c[0] - a) - (w + u) / 2, abs(c[1] - d) - h) for a, d, u in put] + [16.0])
            v = o + 2 * min(gap(q, c), 2.5)
            if best is None or v > best[0] + 1e-6: best = (v, c)
    c = best[1] if best else tuple(P[i][len(P[i]) // 2]); put.append((c[0], c[1], w))
    return tuple(ax.transData.inverted().transform((c[0] / k, c[1] / k)))


def alphas(pH, pKa):
    """多元弱酸 HnA 各型体分布系数，返回 [δ(HnA), δ(Hn-1A-), ...]。"""
    h = 10.0 ** (-np.asarray(pH, float)); K = [1.0]
    for p in pKa: K.append(K[-1] * 10.0 ** (-p))
    n = len(pKa); t = [K[i] * h ** (n - i) for i in range(n + 1)]; s = sum(t)
    return [x / s for x in t]


def draw_distribution(spec, out):
    """{"pKa":[1.25,4.27],"species":["H_{2}A","HA^{−}","A^{2−}"],"mode":"alpha"|"pC"|"lgC","c":0.1,"labels":["Ⅰ","Ⅱ","Ⅲ"]}"""
    pH = np.linspace(*spec.get("pH", [0, 14]), 1401); A = alphas(pH, spec["pKa"]); mode = spec.get("mode", "alpha"); c = spec.get("c", 0.1)
    names = spec.get("labels") or spec["species"]; ser = []
    for i, a in enumerate(A):
        y = a if mode == "alpha" else (-np.log10(a * c) if mode == "pC" else np.log10(a * c))
        ser.append((y, names[i]))
    if mode != "alpha" and spec.get("water", True):
        ser += [(pH if mode == "pC" else -pH, spec.get("hname", "H^{+}")), (14 - pH if mode == "pC" else pH - 14, spec.get("ohname", "OH^{−}"))]
    fig, ax = _axes(spec); fs = spec.get("fontsize", 9.5)
    for i, (y, nm) in enumerate(ser):
        ax.plot(pH, y, **_style(i, {}, spec.get("color")))
    spec.setdefault("xlim", spec.get("pH", [0, 14])); spec.setdefault("xticks", list(range(int(spec["xlim"][0]), int(spec["xlim"][1]) + 1, 2)))
    spec.setdefault("ylim", [0, 1.12] if mode == "alpha" else ([0, 14] if mode == "pC" else [-14, 0]))
    if mode == "alpha": spec.setdefault("yticks", [0, .2, .4, .6, .8, 1.0])
    spec.setdefault("xlabel", "pH"); spec.setdefault("ylabel", {"alpha": "分布系数 <i>δ</i>", "pC": "−lg[<i>c</i>/(mol·L^{−1})]", "lgC": "lg[<i>c</i>/(mol·L^{−1})]"}[mode])
    _deco(ax, spec, fs)
    pos = spec.get("label_at", {}); put = []
    for i, (y, nm) in enumerate(ser):
        if str(i) in pos: p = pos[str(i)]
        elif mode == "alpha":
            m = (pH > spec["xlim"][0] + .4) & (pH < spec["xlim"][1] - .4); k = np.where(m)[0][np.argmax(y[m])]
            p = (float(np.mean(pH[m][y[m] > y[k] - .01])), y[k] + 0.055)
        else:
            p = _place(ax, [(pH, q) for q, _ in ser], i, nm, fs, put)
        rich(ax, p[0], p[1], nm, fs, inside=ax)
    info = {f"交点 pH（δ相等）第{i + 1}级": p for i, p in enumerate(spec["pKa"])}
    if len(A) > 2:
        for i in range(1, len(A) - 1):
            k = int(np.argmax(A[i])); info[f"{spec['species'][i]} 最大分布系数"] = f"{A[i][k]:.3f} @ pH {pH[k]:.2f}"
    return _finish(fig, out, spec), info


def titration_pH(kind, ca, va, cb, vb, pKa=None, pKb=None):
    """用电荷守恒数值求解 pH。kind: 'acid'(碱滴酸) / 'base'(酸滴碱)。pKa 为 None 表示强酸/强碱；可给列表表示多元酸。"""
    Kw = 1e-14
    def charge(pH):
        h = 10.0 ** -pH; V = va + vb; q = h - Kw / h
        if kind == "acid":
            q += cb * vb / V
            C = ca * va / V
            q -= C if pKa is None else C * sum(i * a for i, a in enumerate(alphas(pH, pKa)))
        else:
            q -= cb * vb / V
            C = ca * va / V
            if pKb is None: q += C
            else:                                                       # 多元弱碱：换成共轭酸逐级电离，求平均结合的 H⁺ 数
                ka = sorted(14 - b for b in (pKb if isinstance(pKb, (list, tuple)) else [pKb])); n = len(ka)
                q += C * sum((n - i) * a for i, a in enumerate(alphas(pH, ka)))
        return q
    lo, hi = -1.0, 15.0
    for _ in range(80):
        m = (lo + hi) / 2
        if charge(m) > 0: lo = m
        else: hi = m
    return (lo + hi) / 2


def draw_titration(spec, out):
    """{"kind":"acid","c":0.1,"V":20,"titrant":0.1,"curves":[{"pKa":null,"label":"HCl"},{"pKa":[4.76],"label":"CH_{3}COOH"}],"Vmax":40,"indicators":[{"name":"酚酞","range":[8.2,10.0]}]}"""
    fig, ax = _axes(spec); fs = spec.get("fontsize", 9.5); info = []; V = np.linspace(0, spec.get("Vmax", 2 * spec["V"]), 801); labs = []
    for i, c in enumerate(spec["curves"]):
        k = dict(pKa=c.get("pKa"), pKb=c.get("pKb"))
        y = [titration_pH(spec["kind"], c.get("c", spec["c"]), spec["V"], spec["titrant"], v, **k) for v in V]
        ax.plot(V, y, **_style(i, c, spec.get("color"))); labs.append((c, y))
        Ve = c.get("c", spec["c"]) * spec["V"] / spec["titrant"]
        kk = c.get("pKa") or c.get("pKb"); n = len(kk) if isinstance(kk, (list, tuple)) else 1
        info.append({"曲线": c.get("label", i), "起始pH": round(y[0], 2), "半中和点pH": round(titration_pH(spec["kind"], c.get("c", spec["c"]), spec["V"], spec["titrant"], Ve / 2, **k), 2),
                     **{f"第{j}化学计量点(V={j * Ve:g} mL) pH": round(titration_pH(spec["kind"], c.get("c", spec["c"]), spec["V"], spec["titrant"], j * Ve, **k), 2) for j in range(1, n + 1)}})
    spec.setdefault("xlim", [0, V[-1]]); spec.setdefault("ylim", [0, 14]); spec.setdefault("yticks", list(range(0, 15, 2)))
    spec.setdefault("xlabel", "<i>V</i>(标准溶液)/mL"); spec.setdefault("ylabel", "pH"); _deco(ax, spec, fs)
    for d in spec.get("indicators", []):
        ax.axhspan(*d["range"], color="#dddddd", zorder=0, lw=0); rich(ax, V[-1], sum(d["range"]) / 2, d["name"], fs - 1, ha="right", dx=-3)
    put = [(ax.get_window_extent().x1 * 72 / ax.figure.dpi - 25, ax.transData.transform((0, sum(d["range"]) / 2))[1] * 72 / ax.figure.dpi, 60) for d in spec.get("indicators", [])]
    for i, (c, y) in enumerate(labs):
        if c.get("label"):
            p = c.get("label_at") or _place(ax, [(V, q) for _, q in labs], i, c["label"], fs, put)
            rich(ax, p[0], p[1], c["label"], fs, dy=c.get("dy", 0), dx=c.get("dx", 0), inside=ax)
    return _finish(fig, out, spec), info
