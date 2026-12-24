"""原电池 / 电解池：容器、电极、隔膜、外电路、物质进出、离子迁移。"""
import numpy as np
import matplotlib.pyplot as plt
from .common import Canvas, text_size


def draw_cell(spec, out):
    """{"chambers":[{"text":"稀硫酸","w":80},{"text":"NaOH溶液"}],         # 1~4 个室，从左到右
      "membranes":["质子交换膜"],                                          # 比室数少 1；"盐桥" 画盐桥（两烧杯）
      "electrodes":[{"side":"left","text":"Pt"},{"side":"right","text":"石墨"}],
      "circuit":"source"|"load"|"meter"|null, "poles":["+","−"], "electron":"lr"|"rl"|null,
      "flows":[{"chamber":0,"in|out":"left|right|top|bottom","text":"ce{O2}"}],
      "ions":[{"m":0,"text":"ce{H^+}","dir":"lr","y":0.4}], "bubbles":[0]}"""
    cv = Canvas(); fs = spec.get("fontsize", 10); ch = spec["chambers"]; mem = spec.get("membranes", []); H = spec.get("h", 92); lv = spec.get("level", .8) * H; n = len(ch)
    ws = [c.get("w", 78) for c in ch]; salt = "盐桥" in mem; gap = 40 if salt else 0; X = [0]
    for w in ws: X.append(X[-1] + w)
    L = [(X[i] + i * gap, X[i + 1] + i * gap) for i in range(n)]; x0, x1 = L[0][0], L[-1][1]
    def pool(a, b):
        cv.ax.fill_between([a, b], 0, lv, color="#eef1f4", lw=0, zorder=1); cv.line([a, b], [lv, lv], lw=.8, zorder=1.5)
        y, k = lv - 6, 0
        while y > 2:
            x = a + 4 + (k % 3) * 6
            while x + 8 < b - 2: cv.line([x, x + 8], [y, y], lw=.45, color="#777", zorder=1.4); x += 18
            y -= 6; k += 1
    if salt:
        for a, b in L: pool(a, b); cv.line([a, a, b, b], [H + 4, 0, 0, H + 4], lw=1.1)
    else: pool(x0, x1); cv.line([x0, x0, x1, x1], [H + 4, 0, 0, H + 4], lw=1.1)
    for i, m in enumerate(mem):
        if m == "盐桥":
            a, b = L[i][1] - 13, L[i + 1][0] + 13; t = np.linspace(np.pi, 0, 40); r = 8; mid = lv + 22
            for off, z in ((0, 5),):
                P = [(a, lv - 16), (a, mid)] + [(b, mid), (b, lv - 16)]; xs, ys = zip(*P); cv.line(xs, ys, lw=9, zorder=z, cap="butt"); cv.line(xs, ys, lw=7.2, color="#e6e6e6", zorder=z + .1, cap="butt")
            cv.text((a + b) / 2, mid + 8, "盐桥", fs - .5, va="bottom")
        elif m is not None:
            x = L[i][1]; cv.line([x, x], [0, H + 4], lw=1.6, ls=(0, (3, 1.6)), zorder=5, cap="butt"); cv.text(x, -5, m, fs - .5, va="top")
    E = {}; Etop = H + 16
    for e in spec.get("electrodes", []):
        i = e.get("chamber", 0 if e["side"] == "left" else n - 1); a, b = L[i]; x = e.get("x", (a + 17) if e["side"] == "left" else (b - 17))
        if n == 1 or e.get("flush"): x = a + 17 if e["side"] == "left" else b - 17
        if e.get("flush"): x = a + 4 if e["side"] == "left" else b - 4                     # 气体扩散电极贴壁
        w = e.get("w", 7); y0 = 0.5 if e.get("flush") else 28; top = Etop
        cv.patch(plt.Rectangle((x - w / 2, y0), w, top - y0, fc={"gray": "#9a9a9a", "white": "white", "black": "#222"}.get(e.get("fill", "gray")), ec="k", lw=.9, zorder=4), [(x, y0), (x, top)]); E[e["side"]] = (x, top)
        if e.get("text"):
            s = -1 if e["side"] == "left" else 1; cv.text(x + s * (w / 2 + 4), top - 4, e["text"], fs, ha="right" if s < 0 else "left", bg="white")
    if spec.get("circuit") and len(E) == 2:
        (xl, yl), (xr, yr) = E["left"], E["right"]; yw = Etop + (32 if not salt else 44) + (26 if any("top" in (f.get("in"), f.get("out")) for f in spec.get("flows", [])) else 0); xm = (xl + xr) / 2; k = spec["circuit"]; g = 11 if k != "source" else 5
        cv.line([xl, xl, xm - g], [yl, yw, yw], lw=1); cv.line([xr, xr, xm + g], [yr, yw, yw], lw=1)
        if k == "source":
            pl = spec.get("poles", ["+", "−"]); big_left = pl[0] == "+"
            for sx, big in ((-1, big_left), (1, not big_left)): h = 11 if big else 6; cv.line([xm + sx * g * .55] * 2, [yw - h, yw + h], lw=1.1 if big else 2.4, cap="butt"); cv.line([xm + sx * g * .55, xm + sx * g], [yw, yw], lw=1)
            cv.text(xm - 15, yw + 8, pl[0], fs); cv.text(xm + 15, yw + 8, pl[1], fs)
        elif k == "meter": cv.patch(plt.Circle((xm, yw), 11, fc="white", ec="k", lw=1), [(xm - 11, yw - 11), (xm + 11, yw + 11)]); cv.text(xm, yw, spec.get("meter", "A"), fs)
        else: cv.patch(plt.Rectangle((xm - 16, yw - 6.5), 32, 13, fc="white", ec="k", lw=1), [(xm - 16, yw - 7), (xm + 16, yw + 7)]); cv.text(xm, yw, spec.get("load_text", "用电器"), fs - 2)
        if spec.get("electron"):
            a, b = xl + (xm - xl) * .2, xl + (xm - xl) * .2 + 20; p = ((a, yw + 6), (b, yw + 6)); p = p if spec["electron"] == "lr" else p[::-1]; cv.arrow(*p, lw=.9, ms=6); cv.text((a + b) / 2, yw + 10, "ce{e^-}", fs - .5, va="bottom")
    for i, c in enumerate(ch):
        a, b = L[i]
        if c.get("text"): cv.text((a + b) / 2 + c.get("dx", 0), c.get("y", 14), c["text"], fs - .5, bg="#eef1f4", zorder=8)
        if c.get("name"): cv.text((a + b) / 2, H + 1, c["name"], fs, va="bottom")
    for f in spec.get("flows", []):
        i = f.get("chamber", 0); a, b = L[i]; io = "in" if "in" in f else "out"; side = f[io]; Lh = 26; y = f.get("y", .35 if io == "in" else .7) * H; x = f.get("x", .5) * (b - a) + a
        p, q = {"left": ((a - Lh, y), (a - 1, y)), "right": ((b + Lh, y), (b + 1, y)), "top": ((x, H + 32), (x, H + 6)), "bottom": ((x, -Lh), (x, -1))}[side]
        if side == "top" and io == "out": q = (x, lv + 3)
        cv.arrow(p, q) if io == "in" else cv.arrow(q, p)
        ha = {"left": "right", "right": "left"}.get(side, "center"); cv.text(p[0] + {"left": -3, "right": 3}.get(side, 0), p[1] + {"top": 3, "bottom": -3}.get(side, 0), f["text"], fs, ha=ha, va={"top": "bottom", "bottom": "top"}.get(side, "center"))
    for o in spec.get("ions", []):
        x = L[o["m"]][1]; y = o.get("y", .5) * H; p, q = (x - 15, y), (x + 15, y); p, q = (p, q) if o.get("dir", "lr") == "lr" else (q, p); cv.arrow(p, q, lw=1, zorder=7); w, _ = text_size(o["text"], fs - .5); cv.text(x + (w / 2 + 4) * (-1 if o.get("dir", "lr") == "lr" else 1), y + 8, o["text"], fs - .5, bg="#eef1f4", zorder=8)
    for i in spec.get("bubbles", []):
        x = E["left"][0] + 8 if i == 0 else E["right"][0] - 8; rng = np.random.default_rng(i + 3)
        for k in range(9): cv.patch(plt.Circle((x + rng.uniform(-2.5, 4) * (1 if i == 0 else -1), 16 + k * (lv - 22) / 9), rng.uniform(1, 1.9), fc="white", ec="k", lw=.5, zorder=6))
    if spec.get("caption"): cv.text((x0 + x1) / 2, cv.b[1] - 6, spec["caption"], fs, va="top")
    return cv.save(out, spec.get("dpi", 400)), check(spec)


def check(spec):
    """电极名称、电子方向、离子迁移方向、膜类型的一致性核对。"""
    info, cathode = [], None; el = spec.get("electron")
    if spec.get("circuit") == "source":
        pl = spec.get("poles", ["+", "−"]); cathode = "right" if pl[0] == "+" else "left"; want = "lr" if cathode == "right" else "rl"
        info.append(f"电解池：{'左' if cathode == 'right' else '右'}为阳极，{'右' if cathode == 'right' else '左'}为阴极")
        if el and el != want: info.append("⚠ 电子应由阳极经导线流向阴极，electron 方向画反")
    elif el:
        cathode = "right" if el == "lr" else "left"; info.append(f"原电池：{'左' if el == 'lr' else '右'}为负极，{'右' if el == 'lr' else '左'}为正极")
    for o in spec.get("ions", []):
        t = o["text"].rstrip("}").strip(); sg = 1 if t.endswith("+") else -1 if t[-1] in "-−" else 0; m = spec["membranes"][o["m"]] or ""
        if cathode and sg:
            to_cathode = (o.get("dir", "lr") == "lr") == (cathode == "right")
            if (sg > 0) != to_cathode: info.append(f"⚠ {o['text']} 迁移方向与电场方向不符（阳离子应移向{'阴极' if spec.get('circuit') == 'source' else '正极'}，阴离子相反）")
        if ("阳离子" in m or "质子" in m) and sg < 0 or "阴离子" in m and sg > 0: info.append(f"⚠ {o['text']} 不能通过{m}")
    return info
