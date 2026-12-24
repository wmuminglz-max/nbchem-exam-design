"""原电池 / 电解池。推荐“简写”：只写两极、电解质、隔膜、通入与放出，位置、极性、电子和离子方向由程序推出。"""
import re
import numpy as np
import matplotlib.pyplot as plt
from . import guard
from .common import Canvas, text_size

GAS = re.compile(r"^(空气|富氧空气|氧气|氢气|氯气|甲烷|二氧化碳|CO_?\{?2|O_?\{?2|H_?\{?2\}?$|Cl_?\{?2|N_?\{?2|CH_?\{?4|NH_?\{?3|CO$|ce\{(O2|H2|Cl2|CO2|CO|CH4|N2|NH3)\})")
POROUS = ("空气电极", "气体扩散", "多孔", "透气")
SERIES = "Li K Ca Na Mg Al Zn Fe Sn Pb Cu Hg Ag Pt Au".split()
ROLE = {"负极": "neg", "正极": "pos", "阳极": "ano", "阴极": "cat"}
WATER = "#eef1f4"


def _aslist(v): return [] if v is None else list(v) if isinstance(v, (list, tuple)) else [v]
def _sign(t):
    t = re.sub(r"[{}^]|ce", "", str(t)).strip(); return 1 if t.endswith(("+", "⁺")) else -1 if t[-1:] in "-−⁻" and t else 0


def _wrap(s, maxw, fs):
    out = []
    for para in str(s).split("\n"):
        cur = ""
        for w in re.findall(r"ce\{(?:[^{}]|\{[^{}]*\})*\}|[^\s\u2e80-\uffff]+|[\u2e80-\uffff]|\s", para):
            if cur.strip() and text_size(cur + w, fs)[0] > maxw and not re.match(r"[，。、；：）)]", w): out.append(cur.strip()); cur = ""
            cur += w
        out.append(cur.strip())
    return [o for o in out if o]


def wrap_text(s, maxw, fs):
    """按空格、其次按汉字边界折行，每行不超过 maxw；在不增加行数的前提下把行宽收窄，使各行长短相近，末行不留单字。"""
    L = _wrap(s, maxw, fs)
    if len(L) > 1 and "\n" not in str(s):
        w = maxw
        while w > fs * 2 and len(M := _wrap(s, w - fs * .5, fs)) == len(L): w -= fs * .5; L = M
    return "\n".join(L)


def simple(spec):
    """简写 → 完整说明书。
    {"type":"cell","负极":"Al","正极":"空气电极","电解质":"4 mol/L KOH溶液","通入":{"正极":"O2"},"气泡":"负极"}
    {"type":"cell","阳极":"石墨","阴极":"Ti","电解质":["饱和NaCl溶液","稀NaOH溶液"],"隔膜":"阳离子交换膜","离子":"Na+","放出":{"阳极":"Cl2","阴极":"H2"}}
    其他：外电路（用电器、灯泡、电流表、电压表、电源）、电子（true 画方向）、离子（自动定向）、左（哪一极画左边）、电极标注（{"负极":"a"}）、标极性。"""
    keys = [k for k in ROLE if k in spec]
    if not keys: return spec
    if len(keys) != 2 or {ROLE[k] for k in keys} not in ({"neg", "pos"}, {"ano", "cat"}):
        raise ValueError("原电池写“负极”和“正极”，电解池写“阳极”和“阴极”，两个都要写，不要混用。")
    elec = "阳极" in keys; first, second = ("阳极", "阴极") if elec else ("负极", "正极"); left = spec.get("左", first)
    if left not in (first, second): raise ValueError(f"“左”应写“{first}”或“{second}”")
    right = second if left == first else first; side = {left: "left", right: "right"}
    def pick(d, what):
        """通入/放出/气泡：允许写 {"正极":"O2"}，也允许写 {"左室":…}、{"中室":…}。"""
        if d is None: return []
        if not isinstance(d, dict): raise ValueError(f"“{what}”要写明在哪一极，例如 {{\"{second}\":\"O2\"}}")
        for k in d:
            if k not in side and k not in ("左室", "中室", "右室"): raise ValueError(f"“{what}”里的“{k}”不认识，可写：{first}、{second}、左室、中室、右室")
        return [(k, t) for k in d for t in _aslist(d[k])]
    el = _aslist(spec.get("电解质")); mem = _aslist(spec.get("隔膜")); salt = spec.get("盐桥")
    if salt: mem = ["盐桥"]
    n = max(len(el), len(mem) + 1, 1)
    if len(mem) != n - 1: raise ValueError(f"写了 {len(el)} 份电解质，应有 {n - 1} 个隔膜，现在有 {len(mem)} 个。中间没有隔膜时只写一份电解质；用盐桥写 \"盐桥\": true")
    if mem and len(el) == 1 and not salt: guard.note("只写了一份电解质，另一侧没有标注。两侧溶液不同时写成列表，如 [\"饱和NaCl溶液\",\"稀NaOH溶液\"]")
    el += [None] * (n - len(el)); lab = spec.get("电极标注") or {}
    out = guard.Spec({"type": "cell", "chambers": [{"text": t} if t else {} for t in el], "membranes": mem})
    E, bub = [], [k for b in _aslist(spec.get("气泡")) for k in [b]]
    for b in bub:
        if b not in side: raise ValueError(f"“气泡”应写“{first}”或“{second}”")
    fl, inn, outg = [], pick(spec.get("通入"), "通入"), pick(spec.get("放出"), "放出")
    for k in (left, right):
        m = spec.get(k); s = side[k]; name = str(lab.get(k, m)) if isinstance(lab, dict) else str(m); mat = re.sub(r"[_{}^]|ce", "", str(m))
        gas = [t for a, t in inn if a == k and GAS.match(str(t))]
        porous = any(p in str(m) for p in POROUS) or bool(gas) and spec.get("电极形式", "自动") != "浸入"
        E.append({"side": s, "text": name + (f"（{k}）" if spec.get("标极性") else ""), "flush": porous, "porous": porous, "fill": "white" if mat in SERIES[:10] else "gray"})
        i = 0 if s == "left" else n - 1; a = [t for q, t in inn if q == k]; b = [t for q, t in outg if q == k]
        side_out = [t for t in b if porous or not (GAS.match(str(t)))]; top_out = [t for t in b if t not in side_out]
        ys = np.linspace(.3, .72, max(len(a) + len(side_out), 1)) if len(a) + len(side_out) > 1 else [.5]
        for y, (io, t) in zip(ys, [("in", t) for t in a] + [("out", t) for t in side_out]): fl.append({"chamber": i, io: s, "y": float(y), "text": t})
        for t in top_out:
            fl.append({"chamber": i, "out": "top", "text": t})
            if k not in bub: bub.append(k)
    for name, i in (("左室", 0), ("中室", n // 2), ("右室", n - 1)):
        if name == "中室" and n < 3 and any(a == name for a, _ in inn + outg): raise ValueError("只有两室或一室，没有“中室”")
        for a, t in inn:
            if a == name: fl.append({"chamber": i, "in": "top", "text": t})
        for a, t in outg:
            if a == name: fl.append({"chamber": i, "out": "bottom", "text": t})
    out["electrodes"] = [guard.wrap(e) for e in E]; out["flows"] = [guard.wrap(f) for f in fl]; out["bubbles"] = [0 if side[b] == "left" else 1 for b in bub]
    toward = {"left": "rl", "right": "lr"}; ions = []; plus_to = side[second]              # 阳离子移向正极（原电池）或阴极（电解池）
    for t in _aslist(spec.get("离子")):
        t, where = (t.get("名称"), t.get("膜")) if isinstance(t, dict) else (t, None); sg = _sign(t)
        if not sg: raise ValueError(f"“离子”要带电荷，例如 Na+、OH-，现在是“{t}”")
        for m in ([where - 1] if where else range(max(n - 1, 1))):
            q = mem[m] if m < len(mem) else ""
            if not where and (sg > 0 and "阴离子" in q or sg < 0 and ("阳离子" in q or "质子" in q)): continue       # 只画在能通过的膜上
            ions.append(guard.wrap({"m": m if mem else None, "text": t, "dir": toward[plus_to] if sg > 0 else toward["left" if plus_to == "right" else "right"]}))
        if not any(o["text"] == t for o in ions): guard.issue(f"{t} 不能通过所给的膜，检查膜的类型或离子")
    out["ions"] = ions; c = str(spec.get("外电路", "电源" if elec else "用电器"))
    if elec and c != "电源": guard.issue("电解池的外电路应是电源")
    if not elec and c in ("电源", "直流电源", "外接电源"): guard.issue("原电池不接外加电源；若是充电过程，请改写“阳极”和“阴极”")
    out["circuit"] = {"电源": "source", "电流表": "meter", "电压表": "meter", "灯泡": "lamp", "导线": "wire", "直接相连": "wire"}.get(c, "load")
    if out["circuit"] == "meter": out["meter"] = "V" if c == "电压表" else "A"
    if out["circuit"] == "load": out["load_text"] = c
    if elec: out["poles"] = ["+", "−"] if side["阳极"] == "left" else ["−", "+"]
    if spec.get("电子"): out["electron"] = "lr" if side[first] == "left" else "rl"
    else: guard.note("没有画电子方向（画出来等于告诉学生正负极）。需要时写 \"电子\": true")
    out["_cath"] = side[second]; out["_mat"] = {k: str(spec.get(k)) for k in (first, second)}; out["_io"] = {"in": inn, "out": outg}
    for k in ("caption", "fontsize", "dpi", "h", "level", "图题"):
        if k in spec: out[{"图题": "caption"}.get(k, k)] = spec.get(k)
    return out


def draw_cell(spec, out):
    """完整写法（简写不够用时）：
    {"chambers":[{"text":"稀硫酸"},{"text":"NaOH溶液"}], "membranes":["质子交换膜"],
      "electrodes":[{"side":"left","text":"Pt"},{"side":"right","text":"石墨","flush":true}],
      "circuit":"source|load|meter|lamp", "poles":["+","−"], "electron":"lr|rl",
      "flows":[{"chamber":0,"in|out":"left|right|top|bottom","text":"O2"}],
      "ions":[{"m":0,"text":"H+","dir":"lr"}], "bubbles":[0]}
    宽度、文字位置、箭头落点自动计算；写了 w、y、x 时以所写为准。"""
    spec = simple(spec); cv = Canvas(); fs = spec.get("fontsize", 10); ch = spec["chambers"]; mem = spec.get("membranes", []); n = len(ch); salt = "盐桥" in mem
    if len(mem) != n - 1: raise ValueError(f"{n} 个室应有 {n - 1} 个隔膜（membranes），现在有 {len(mem)} 个")
    el = spec.get("electrodes", []); flows = spec.get("flows", []); ions = spec.get("ions", []); EW = 8
    if len(el) != 2: raise ValueError("electrodes 要写两个，side 分别为 left 和 right")
    el = {e["side"]: e for e in el}; cham = {s: el[s].get("chamber", 0 if s == "left" else n - 1) for s in el}
    flush = {s: bool(el[s].get("flush")) or any(p in str(el[s].get("text", "")) for p in POROUS) for s in el}
    # ---- 1 各室宽度：放得下文字、电极、箭头 ----
    pad = {s: 0 if flush[s] else 20 for s in el}; W = []; T = []
    memw = [0 if m in (None, "盐桥") else text_size(m, fs - .5)[0] for m in mem]
    for i, c in enumerate(ch):
        occ = sum(pad[s] + EW + 14 for s in el if cham[s] == i); w = max(78, occ + (54 if n == 1 else 34), c.get("w", 0))
        if n == 1: w = max(w, 132)
        if c.get("text"): w = max(w, min(text_size(c["text"], fs - .5)[0], 104) + 14)
        near = [memw[j] for j in (i - 1, i) if 0 <= j < n - 1]
        if len(near) == 2: w = max(w, sum(min(m, 66) for m in near) / 2 + 8 + (46 if any("bottom" in (f.get("in"), f.get("out")) and f.get("chamber", 0) == i for f in flows) else 0))
        top = [f for f in flows if "top" in (f.get("in"), f.get("out")) and f.get("chamber", 0) == i]
        if top: w = max(w, occ + sum(text_size(f["text"], fs)[0] + 12 for f in top) + 10)
        W.append(w); T.append(wrap_text(c["text"], w - 12, fs - .5) if c.get("text") else "")
    kind = spec.get("circuit")
    if isinstance(kind, dict) or kind not in (None, "source", "load", "meter", "lamp", "wire"): raise ValueError("circuit 只写一个词：source（电源）、load（用电器，文字写在 load_text）、meter（电表）、lamp、wire。用中文简写更省事，见 --new cell")
    if spec.get("poles") is not None and (not isinstance(spec["poles"], (list, tuple)) or len(spec["poles"]) != 2): raise ValueError("poles 从左到右写两个，例如 [\"−\",\"+\"]")
    load = spec.get("load_text", "用电器"); lw = text_size(load, fs - 1)[0] + 14; g = {"source": 5, "meter": 11, "lamp": 9, "wire": 0}.get(kind, lw / 2)
    gap = 40 if salt else 0; need = 2 * (g + (40 if spec.get("electron") else 22)); xl = lambda: (EW / 2 if flush["left"] else pad["left"] + EW / 2)
    run = sum(W) + gap * (n - 1) - xl() - (EW / 2 if flush["right"] else pad["right"] + EW / 2)
    if kind and run < need: W = [w + (need - run) / n for w in W]
    X = [0]
    for w in W: X.append(X[-1] + w)
    L = [(X[i] + i * gap, X[i + 1] + i * gap) for i in range(n)]; x0, x1 = L[0][0], L[-1][1]
    # ---- 2 高度：文字在最下面，电极底端在文字之上 ----
    th = max([text_size(t, fs - .5)[1] for t in T if t] + [0]); base = 7 + th + 7 if th else 12
    H = max(spec.get("h", 94), base + 74); lv = spec.get("level", .8) * H; rim = H + 4; Etop = H + 18
    if lv - base < 40: guard.issue("液面太低，电极浸入不足，请调高 level 或 h")
    ex = {s: spec_x if (spec_x := el[s].get("x")) is not None else (L[cham[s]][0] + pad[s] + EW / 2 if s == "left" else L[cham[s]][1] - pad[s] - EW / 2) for s in el}
    # ---- 3 容器与溶液 ----
    def pool(a, b):
        cv.ax.fill_between([a, b], 0, lv, color=WATER, lw=0, zorder=1); cv.line([a, b], [lv, lv], lw=.8, zorder=1.5); y, k = lv - 6, 0
        while y > 2:
            x = a + 4 + (k % 3) * 6
            while x + 8 < b - 2: cv.line([x, x + 8], [y, y], lw=.4, color="#8a8a8a", zorder=1.4, deco=True); x += 18
            y -= 6; k += 1
    def wall(a, b, li=True, ri=True):
        """li/ri 为 False 时该侧由多孔电极充当器壁。"""
        P = ([(a, rim), (a, 0)] if li else [(a + EW, 0)]) + ([(b, 0), (b, rim)] if ri else [(b - EW, 0)]); cv.line(*zip(*P), lw=1.2)
    if salt:
        for i, (a, b) in enumerate(L): pool(a, b); wall(a, b, not (flush["left"] and cham["left"] == i), not (flush["right"] and cham["right"] == i))
    else: pool(x0, x1); wall(x0, x1, not (flush["left"] and cham["left"] == 0), not (flush["right"] and cham["right"] == n - 1))
    # ---- 4 隔膜 / 盐桥 ----
    bridge = 0
    for i, m in enumerate(mem):
        if m == "盐桥":
            a, b = L[i][1] - 13, L[i + 1][0] + 13; mid = lv + 24; P = [(a, lv - 18), (a, mid), (b, mid), (b, lv - 18)]; xs, ys = zip(*P); bridge = mid + 8
            cv.line(xs, ys, lw=9.4, zorder=5, cap="butt", deco=True); cv.line(xs, ys, lw=7.4, color="#e6e6e6", zorder=5.1, cap="butt", deco=True); cv.text((a + b) / 2, mid + 8, "盐桥", fs - .5, va="bottom")
        elif m:
            x = L[i][1]; cv.line([x, x], [0, rim], lw=1.7, ls=(0, (3, 1.6)), zorder=5, cap="butt"); room = min([W[i], W[i + 1]] + [1e9]) - (24 if any("bottom" in (f.get("in"), f.get("out")) for f in flows) else 6)
            cv.text(x, -6, wrap_text(m, max(room, 34), fs - .5) if memw[i] > room else m, fs - .5, va="top")
    # ---- 5 电极与标注 ----
    for s, e in el.items():
        x, y0 = ex[s], 0 if flush[s] else base; fc = {"gray": "#9a9a9a", "white": "white", "black": "#222"}.get(e.get("fill", "gray"), e.get("fill"))
        cv.patch(plt.Rectangle((x - EW / 2, y0), EW, Etop - y0, fc="#d5d5d5" if flush[s] else fc, ec="k", lw=1, zorder=4), [(x - EW / 2, y0), (x + EW / 2, Etop)])
        if flush[s]:                                    # 多孔电极：点状填充，表示透气
            rng = np.random.default_rng(5)
            for k in range(int((Etop - y0) / 5)):
                for q in (-1.9, 1.9): cv.patch(plt.Circle((x + q + rng.uniform(-.5, .5), y0 + 3.2 + k * 5 + rng.uniform(-.9, .9)), .75, fc="k", ec="none", lw=0, zorder=4.2))
        if e.get("text"):
            t = wrap_text(e["text"], 62, fs); sg = -1 if s == "left" else 1; cv.text(x + sg * (EW / 2 + 4), Etop - (0 if "\n" not in t else -2), t, fs, ha="right" if sg < 0 else "left", va="top")
    # ---- 6 物质进出 ----
    tops = {}
    for f in flows: tops.setdefault(f.get("chamber", 0), []).append(f) if "top" in (f.get("in"), f.get("out")) else None
    ytop = 0
    for i, F in tops.items():
        a = max([L[i][0] + 4] + [ex[s] + EW / 2 + 5 for s in el if cham[s] == i and s == "left"]); b = min([L[i][1] - 4] + [ex[s] - EW / 2 - 5 for s in el if cham[s] == i and s == "right"])
        ws = [text_size(f["text"], fs)[0] + 10 for f in F]; x = (a + b - sum(ws)) / 2
        for f, w in zip(F, ws):
            c = x + w / 2 if "x" not in f else L[i][0] + f["x"] * (L[i][1] - L[i][0]); x += w; hi, lo = rim + 20, lv + 5; ytop = max(ytop, hi + 16)
            cv.arrow(*(((c, hi), (c, lo)) if "in" in f else ((c, lo), (c, hi)))); cv.text(c, hi + 3, f["text"], fs, va="bottom")
    for f in flows:
        i = f.get("chamber", 0); a, b = L[i]; io = "in" if "in" in f else "out"; sd = f[io]
        if sd == "top": continue
        if sd not in ("left", "right", "bottom"): raise ValueError("flows 的 in/out 只能写 left、right、top、bottom")
        if sd == "bottom": c = (a + b) / 2 if "x" not in f else a + f["x"] * (b - a); p, q = (c, -28), (c, -2); cv.arrow(*((p, q) if io == "in" else (q, p))); cv.text(c, -31, f["text"], fs, va="top"); continue
        if n > 1 and i != (0 if sd == "left" else n - 1): raise ValueError(f"第 {i} 室不靠{'左' if sd == 'left' else '右'}侧，物质从 top 或 bottom 进出")
        sg = -1 if sd == "left" else 1; wx = a if sd == "left" else b; y = f.get("y", .35 if io == "in" else .65); y = y * H if y <= 1 else y; y = min(max(y, 9), lv - 7)
        if flush.get(sd) and cham[sd] == i: tip = wx + sg * .8                     # 箭头直接落在多孔电极外表面
        else:                                                                   # 器壁上开一个进出口
            cv.patch(plt.Rectangle((wx - 1.4, y - 3.2), 2.8, 6.4, fc=WATER, ec="none", lw=0, zorder=2.5)); [cv.line([wx, wx + sg * 9], [y + d, y + d], lw=1.1, zorder=2.6) for d in (-3.6, 3.6)]; tip = wx - sg * (5 if pad[sd] else 3)
        far = wx + sg * 32; cv.arrow(*(((far, y), (tip, y)) if io == "in" else ((tip, y), (far, y)))); cv.text(far + sg * 3, y, f["text"], fs, ha="left" if sg > 0 else "right")
    # ---- 7 离子迁移 ----
    groups = {}
    for o in ions: groups.setdefault(o.get("m"), []).append(o)
    for m, O in groups.items():
        if salt:
            c = (L[m or 0][1] + L[(m or 0) + 1][0]) / 2
            for k, o in enumerate(O):
                y = bridge + 22 + 15 * k; d = 1 if o.get("dir", "lr") == "lr" else -1; w = text_size(o["text"], fs - .5)[0]; cv.arrow((c - d * 14, y), (c + d * 14, y), lw=1); cv.text(c - d * 17, y, o["text"], fs - .5, ha="right" if d > 0 else "left"); ytop = max(ytop, y + 9)
            continue
        c = L[m][1] if m is not None and n > 1 else (L[0][0] + L[0][1]) / 2; lo, hi = base + 4, lv - 17; ys = [lo + (hi - lo) * t for t in ([.5] if len(O) == 1 else np.linspace(.85, .1, len(O)))]
        for y, o in zip(ys, O):
            y = o["y"] * H if "y" in o else y; d = 1 if o.get("dir", "lr") == "lr" else -1; w, h = text_size(o["text"], fs - .5); r = 17 if m is not None and n > 1 else 20
            cv.arrow((c - d * r, y), (c + d * r, y), lw=1.1, zorder=7); cv.text(c - d * (max(w / 2, 5) + 6) if m is not None and n > 1 else c, y + 3.5, o["text"], fs - .5, va="bottom", bg=WATER, zorder=8)
    # ---- 8 溶液名称、室名 ----
    for i, c in enumerate(ch):
        a, b = L[i]; cx = (a + b) / 2 + c.get("dx", 0)
        if T[i]: cv.text(cx, c.get("y", 7 + th / 2), T[i], fs - .5, bg=WATER, zorder=8)
        if c.get("name"): cv.text(cx, rim + 1, c["name"], fs, va="bottom")
    # ---- 9 气泡：贴着电极浸没段，左右都有，不出电极范围 ----
    for i in spec.get("bubbles", []):
        s = "left" if i == 0 else "right"; x = ex[s]; rng = np.random.default_rng(i + 3); lo = (base if not flush[s] else 14) + 4; sides = (1, -1) if not flush[s] else ((1,) if s == "left" else (-1,))
        for d in sides:
            y, k = lo + rng.uniform(0, 3), 0
            while y < lv - 4:
                r = 1.1 + .9 * (y - lo) / max(lv - lo, 1) + rng.uniform(-.15, .25); cv.patch(plt.Circle((x + d * (EW / 2 + r + .8 + rng.uniform(0, 3.2)), y), r, fc="white", ec="k", lw=.55, zorder=6)); y += rng.uniform(6.2, 9.5); k += 1
    # ---- 10 外电路 ----
    if kind:
        a, b = ex["left"], ex["right"]; yw = max(Etop + 26, ytop + 10, bridge + 26); xm = (a + b) / 2; cv.line([a, a, xm - g], [Etop, yw, yw], lw=1); cv.line([b, b, xm + g], [Etop, yw, yw], lw=1)
        if kind == "source":
            pl = [str(p).replace("-", "−") for p in spec.get("poles", ["+", "−"])]; big = pl[0] == "+"
            for sx, B in ((-1, big), (1, not big)): h = 11 if B else 6; cv.line([xm + sx * 2.6] * 2, [yw - h, yw + h], lw=1.1 if B else 2.4, cap="butt"); cv.line([xm + sx * 2.6, xm + sx * g], [yw, yw], lw=1)
            cv.text(xm - 14, yw + 9, pl[0], fs); cv.text(xm + 14, yw + 9, pl[1], fs)
        elif kind == "meter": cv.patch(plt.Circle((xm, yw), 11, fc="white", ec="k", lw=1, zorder=3), [(xm - 11, yw - 11), (xm + 11, yw + 11)]); cv.text(xm, yw, spec.get("meter", "A"), fs)
        elif kind == "wire": pass
        elif kind == "lamp":
            cv.patch(plt.Circle((xm, yw), 9, fc="white", ec="k", lw=1, zorder=3), [(xm - 9, yw - 9), (xm + 9, yw + 9)]); q = 9 * .707; [cv.line([xm - q, xm + q], [yw - q * t, yw + q * t], lw=.9, zorder=3.2) for t in (1, -1)]
        else: cv.patch(plt.Rectangle((xm - g, yw - 8), 2 * g, 16, fc="white", ec="k", lw=1, zorder=3), [(xm - g, yw - 8), (xm + g, yw + 8)]); cv.text(xm, yw, load, fs - 1)
        if spec.get("electron"):                        # 箭头放在导线水平段中央，与用电器不相碰
            c = (a + xm - g) / 2; d = 1 if spec["electron"] == "lr" else -1; cv.arrow((c - d * 11, yw + 6), (c + d * 11, yw + 6), lw=.9, ms=6); cv.text(c, yw + 10, "e^{−}", fs - .5, va="bottom")
    if spec.get("caption"): cv.text((x0 + x1) / 2, cv.b[1] - 7, spec["caption"], fs, va="top")
    return cv.save(out, spec.get("dpi", 400)), check(spec)


def check(spec):
    """电极、电子方向、离子迁移、膜类型、物质进出的化学一致性核对。"""
    info, cathode = [], None; el = spec.get("electron"); src = spec.get("circuit") == "source"
    if src:
        pl = spec.get("poles", ["+", "−"]); cathode = "right" if pl[0] == "+" else "left"; want = "lr" if cathode == "right" else "rl"
        info.append(f"电解池：{'左' if cathode == 'right' else '右'}为阳极，{'右' if cathode == 'right' else '左'}为阴极")
        if el and el != want: info.append("⚠ 电子应由阳极经导线流向阴极，electron 方向画反")
    elif el or spec.get("_cath"):
        cathode = spec.get("_cath") or ("right" if el == "lr" else "left"); info.append(f"原电池：{'左' if cathode == 'right' else '右'}为负极，{'右' if cathode == 'right' else '左'}为正极")
    for o in spec.get("ions", []):
        sg = _sign(o["text"]); m = (spec.get("membranes") or [""])[o["m"]] if o.get("m") is not None and spec.get("membranes") else ""; m = m or ""
        if cathode and sg and (sg > 0) != ((o.get("dir", "lr") == "lr") == (cathode == "right")): info.append(f"⚠ {o['text']} 迁移方向不对：阳离子移向{'阴极' if src else '正极'}，阴离子移向{'阳极' if src else '负极'}")
        if ("阳离子" in m or "质子" in m) and sg < 0 or "阴离子" in m and sg > 0: info.append(f"⚠ {o['text']} 不能通过{m}")
        if "质子" in m and sg > 0 and "H" not in str(o["text"]): info.append(f"⚠ 质子交换膜只让 H⁺ 通过，不应画 {o['text']}")
    sol = " ".join(str(c.get("text", "")) for c in spec["chambers"])
    acid, base = bool(re.search(r"硫酸|盐酸|硝酸|酸性|H_?2SO_?4|HCl", sol)), bool(re.search(r"KOH|NaOH|碱性|氨水", sol))
    if len(spec["chambers"]) == 1:
        for o in spec.get("ions", []):
            t = re.sub(r"[{}^_]|ce", "", str(o["text"])).replace("−", "-")
            if acid and t == "OH-": info.append("⚠ 酸性电解质中不应由 OH⁻ 导电")
            if base and t == "H+": info.append("⚠ 碱性电解质中不应由 H⁺ 导电")
    mat = spec.get("_mat")
    if mat:
        first, second = list(mat); clean = lambda t: re.sub(r"[_{}^]|ce", "", str(t)); a, b = clean(mat[first]), clean(mat[second]); io = spec.get("_io")
        if not src and a in SERIES and b in SERIES and SERIES.index(a) > SERIES.index(b) and not base and "浓硝酸" not in sol: info.append(f"⚠ {b} 比 {a} 活泼，通常 {b} 作负极。若因电解质特殊而相反（如 Mg–Al–NaOH、Fe–Cu–浓硝酸），写 \"故意\" 说明")
        for k, t in io["in"]:
            t = clean(t)
            if not src and k == first and re.match(r"(O2|空气|氧气|Cl2)", t): info.append(f"⚠ {t} 是氧化剂，应通入正极")
            if not src and k == second and re.match(r"(H2$|氢气|CH4|甲烷|CO$|N2H4)", t): info.append(f"⚠ {t} 是还原剂，应通入负极")
        for k, t in io["out"]:
            t = clean(t)
            if src and k == second and re.match(r"(O2|Cl2|氧气|氯气)", t): info.append(f"⚠ {t} 是氧化产物，应在阳极放出")
            if src and k == first and re.match(r"(H2$|氢气)", t): info.append(f"⚠ {t} 是还原产物，应在阴极放出")
        info.append(("电解池：" if src else "原电池：") + f"{first} {mat[first]}，{second} {mat[second]}")
    return info
