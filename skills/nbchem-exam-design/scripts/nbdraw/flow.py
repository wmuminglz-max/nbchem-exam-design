"""工艺/实验流程图、催化循环图。"""
import math
import numpy as np
import matplotlib.pyplot as plt
from .common import Canvas, text_size


def draw_flow(spec, out):
    """{"steps":[
        {"text":"钛铁矿"},                                # 物质：默认无框；box:true 加框
        {"arrow":"","above":"","below":"","len":40},        # 可省略：相邻两项之间自动补箭头
        {"text":"酸浸","box":true,"in":["浓硫酸"],"out":["滤渣1"]}, ...],
      "wrap":5 每行项数(可选，蛇形换行), "loops":[{"from":4,"to":1,"text":"循环使用","side":"below"}]}
    in/out 分别画在框上方（向下进）、下方（向下出）；用 {"text":..,"dir":"out"} 可让上方项向上逸出（气体）。loops 的序号按 steps 中非箭头项从 0 计。"""
    fs = spec.get("fontsize", 10); cv = Canvas(); nodes = []; pend = None
    for s in spec["steps"]:
        if "arrow" in s:
            pend = s; continue
        s["pre"] = pend; pend = None; nodes.append(s)
    wrap = spec.get("wrap", 99); padx, pady = 7, 5.5
    for n in nodes:
        w, h = text_size(n["text"], fs); n["w"], n["h"] = (w + 2 * padx, h + 2 * pady) if n.get("box") else (w + 4, h + 2)
        side = [text_size(t if isinstance(t, str) else t["text"], fs - .5)[0] for t in n.get("in", []) + n.get("out", [])]
        n["span"] = max(n["w"], *[sum(text_size(t if isinstance(t, str) else t["text"], fs - .5)[0] + 6 for t in n.get(k, [])) for k in ("in", "out")]) if side else n["w"]
    y, R = 0, [nodes[i:i + wrap] for i in range(0, len(nodes), wrap)]; vs = 26
    for r, row in enumerate(R):
        d = 1 if r % 2 == 0 else -1
        x = 0 if r == 0 else R[r - 1][-1]["x"]
        for k, n in enumerate(row):
            a = n["pre"] or {}
            if k == 0:
                n["x"] = x
                if r:
                    p = R[r - 1][-1]; q0 = (p["x"], p["y"] - p["h"] / 2 - 2); q1 = (x, y + n["h"] / 2 + 2); cv.arrow(q0, q1)
                    if a.get("above") or a.get("below"): cv.text(x + 5, (q0[1] + q1[1]) / 2, "\n".join(t for t in (a.get("above"), a.get("below")) if t), fs - .5, ha="left")
            else:
                p = row[k - 1]; tw = max([text_size(a[t], fs - .5)[0] for t in ("above", "below") if a.get(t)] + [0])
                L = max(a.get("len", spec.get("arrow_len", 30)), tw + 14, (p["span"] - p["w"]) / 2 + (n["span"] - n["w"]) / 2 + 8)
                n["x"] = p["x"] + d * (p["w"] / 2 + L + n["w"] / 2)
                q0, q1 = (p["x"] + d * (p["w"] / 2 + 1.5), y), (n["x"] - d * (n["w"] / 2 + 1.5), y); cv.arrow(q0, q1, dbl=bool(a.get("rev")))
                if a.get("above"): cv.text((q0[0] + q1[0]) / 2, y + 3.5, a["above"], fs - .5, va="bottom")
                if a.get("below"): cv.text((q0[0] + q1[0]) / 2, y - 4, a["below"], fs - .5, va="top")
            n["y"] = y
            if n.get("box"):
                cv.patch(plt.Rectangle((n["x"] - n["w"] / 2, y - n["h"] / 2), n["w"], n["h"], fc="white", ec="k", lw=0.9, zorder=3),
                         [(n["x"] - n["w"] / 2, y - n["h"] / 2), (n["x"] + n["w"] / 2, y + n["h"] / 2)])
            cv.text(n["x"], y, n["text"], fs)
            for key, sg in (("in", 1), ("out", -1)):
                L = n.get(key, []); ws = [text_size(t if isinstance(t, str) else t["text"], fs - .5)[0] + 6 for t in L]; m = len(L)
                for j, t in enumerate(L):
                    t = {"text": t} if isinstance(t, str) else t
                    tx = n["x"] - sum(ws) / 2 + sum(ws[:j]) + ws[j] / 2; bx = n["x"] + (tx - n["x"]) * min(1, (n["w"] * .7) / max(sum(ws), 1)) if m > 1 else n["x"]
                    p, q = (tx, y + sg * (n["h"] / 2 + vs)), (bx, y + sg * (n["h"] / 2 + 1.5))
                    outward = (t.get("dir") or ("in" if key == "in" else "out")) == "out"
                    cv.arrow(q, p) if outward else cv.arrow(p, q)
                    cv.text(tx, p[1] + sg * 3, t["text"], fs - .5, va="bottom" if sg > 0 else "top")
        nxt = R[r + 1] if r + 1 < len(R) else []
        y -= spec.get("row_gap", 34 + (vs + fs * 1.4) * (any(n.get("out") for n in row) + any(n.get("in") for n in nxt))) + max(n["h"] for n in row)
    for lp in spec.get("loops", []):
        a, b = nodes[lp["from"]], nodes[lp["to"]]; sg = -1 if lp.get("side", "below") == "below" else 1
        h = lp.get("h", (vs + 20 if any(n.get("out" if sg < 0 else "in") for n in nodes) else 18)); yy = a["y"] + sg * (max(a["h"], b["h"]) / 2 + h)
        xa, xb = a["x"] + lp.get("dxa", 0), b["x"] + lp.get("dxb", 0)
        cv.line([xa, xa, xb], [a["y"] + sg * (a["h"] / 2 + 1), yy, yy], lw=1.0)
        cv.arrow((xb, yy), (xb, b["y"] + sg * (b["h"] / 2 + 1.5)))
        lp.get("text") and cv.text((xa + xb) / 2, yy, lp["text"], fs - .5, bg="white", over=True)
    return cv.save(out, spec.get("dpi", 400)), None


def draw_cycle(spec, out):
    """催化循环：{"species":[{"text":"M"} 或 {"smiles":"..."}, ...]（从正上方起顺时针），
      "steps":[{"in":["H_{2}"],"out":["H_{2}O"],"label":"Ⅰ"}, ...]（第 i 步：第 i 个物种→下一个），"R":半径,"center":"文字","ccw":false}"""
    sp, st = spec["species"], spec.get("steps", []); n = len(sp); fs = spec.get("fontsize", 10); R = spec.get("R", 34 + 13 * n); cv = Canvas(); sgn = 1 if spec.get("ccw") else -1
    rx = spec.get("rx", 1.0); ang = lambda t: math.pi / 2 + sgn * 2 * math.pi * t / n
    pos = lambda t, r=R: np.array([r * rx * math.cos(ang(t)), r * math.sin(ang(t))]); half = []
    for i, s in enumerate(sp):
        s = {"text": s} if isinstance(s, str) else s; p = pos(i)
        if "smiles" in s:
            from .structure import load, image, put
            a, w, h = image(load(s), s); put(cv, a, *p, w, h)
            if s.get("label"): cv.text(p[0], p[1] - h / 2 - 4, f"<b>{s['label']}</b>", fs, va="top"); h += 2 * fs
        else:
            w, h = text_size(s["text"], fs); cv.text(*p, s["text"], fs)
            if s.get("box"): cv.patch(plt.Rectangle((p[0] - w / 2 - 5, p[1] - h / 2 - 4), w + 10, h + 8, fill=False, lw=.9)); w += 10; h += 8
        half.append((w / 2 + 5, h / 2 + 5))
    for i in range(n):
        T = np.linspace(i, i + 1, 240); C = np.array([pos(t) for t in T]); a, b = pos(i), pos(i + 1); ha, hb = half[i], half[(i + 1) % n]
        keep = [k for k, c in enumerate(C) if not (abs(c[0] - a[0]) < ha[0] and abs(c[1] - a[1]) < ha[1]) and not (abs(c[0] - b[0]) < hb[0] and abs(c[1] - b[1]) < hb[1])]
        if len(keep) < 12: raise ValueError(f"第 {i} 步的弧太短，请增大 R（当前 {R}）")
        K = C[keep]; cv.line(K[:-6, 0], K[:-6, 1], lw=1.1); cv.arrow(tuple(K[-10]), tuple(K[-1]), lw=1.1)
        s = st[i] if i < len(st) else {}; m = (T[keep[0]] + T[keep[-1]]) / 2; span = T[keep[-1]] - T[keep[0]]; c = pos(m); nrm = c / np.linalg.norm(c)
        if s.get("label"): q = c - nrm * 13; cv.text(*q, s["label"], fs)
        I, O = s.get("in", []), s.get("out", []); D = spec.get("branch", 24)
        for L, off, inward in ((I, -.2, True), (O, .2, False)):
            if not L: continue
            tip = pos(m + off * span, R + D); base = pos(m + (.02 if inward else -.02) * span); u = tip / np.linalg.norm(tip)
            rad = .32 * (1 if spec.get("ccw") else -1)
            cv.arrow(tuple(tip), tuple(base), rad=-rad, lw=.9, style="-") if inward else cv.arrow(tuple(base), tuple(tip), rad=-rad, lw=.9)
            t = "\n".join(L); w, h = text_size(t, fs); q = tip + u * 3 + np.array([u[0] * w / 2, u[1] * h / 2]); cv.text(*q, t, fs)
    if spec.get("center"): cv.text(0, 0, spec["center"], fs)
    return cv.save(out, spec.get("dpi", 400)), None
