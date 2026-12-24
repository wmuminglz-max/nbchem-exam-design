"""出新用的图：组合与局部放大（panel）、自由拼装（scene）、去路图（fate）、转化关系（relation）、价类二维图（valence）。"""
import math, os, re, sys, tempfile
import numpy as np
import matplotlib.pyplot as plt
from . import guard
from .common import Canvas, text_size

FILL = {"白": "white", "灰": "#d9d9d9", "浅灰": "#efefef", "深灰": "#9a9a9a", "黑": "#222222", "水": "#eef1f4", "无": "none"}
HATCH = {"斜线": "////", "反斜线": "\\\\\\\\", "点": "....", "网格": "++++", "交叉": "xxxx"}


def _face(v):
    if v is None: return dict(fc="white")
    if v in FILL: return dict(fc=FILL[v])
    if v in HATCH: return dict(fc="white", hatch=HATCH[v])
    if str(v).startswith("#"): return dict(fc=v)
    raise ValueError(f"填充“{v}”不认识，可写：{'、'.join(list(FILL) + list(HATCH))}")


def _sub(spec, cv, cx, cy, scale=1.0):
    """把另一张图的说明书画出来贴到 (cx, cy)，返回外框（磅）。各图同一字号，拼起来大小一致。"""
    import draw
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "s.png"); q = guard.wrap(spec); had = q.get("dpi"); q["dpi"] = 600; size = draw.render(q, p)[0]; a = plt.imread(p)
        if had is None: dict.pop(q, "dpi")
        else: q["dpi"] = had
    w, h = size[0] / 2.54 * 72 * scale, size[1] / 2.54 * 72 * scale
    cv.ax.imshow(a, extent=(cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2), aspect="auto", zorder=1.2, interpolation="antialiased"); cv.grow((cx - w / 2, cy - h / 2), (cx + w / 2, cy + h / 2))
    return cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2


def _zoom(cv, x, y, r, b):
    """(x, y, r) 处画虚线圆，用两条切线连到方框 b。"""
    cv.patch(plt.Circle((x, y), r, fc="none", ec="k", lw=.9, ls=(0, (3, 1.8)), zorder=9), [(x - r, y - r), (x + r, y + r)])
    side = min((("l", b[0] - x), ("r", x - b[2]), ("b", b[1] - y), ("t", y - b[3])), key=lambda t: -t[1])[0]
    E = {"l": [(b[0], b[3]), (b[0], b[1])], "r": [(b[2], b[3]), (b[2], b[1])], "b": [(b[0], b[1]), (b[2], b[1])], "t": [(b[0], b[3]), (b[2], b[3])]}[side]
    for k, (ex, ey) in enumerate(E):
        d = math.hypot(ex - x, ey - y); base = math.atan2(ey - y, ex - x); off = math.acos(min(1, r / d)); c = [base + off, base - off]
        t = max(c, key=lambda t: (math.sin(t) if side in "lr" else -math.cos(t)) * (1 if k == 0 else -1)); cv.line([x + r * math.cos(t), ex], [y + r * math.sin(t), ey], lw=.7, ls=(0, (3, 1.8)), zorder=8, deco=True)


def draw_panel(spec, out):
    """多图组合：{"type":"panel","图":[{…},{…}],"编号":"ABCD|甲乙|(a)(b)|无","每行":2,"放大":{"从":0,"圆":[0.7,0.5,16],"到":1},"箭头":[{"从":0,"到":1,"文字":"高温"}]}
    每个子图就是一份普通说明书，可另写 "图名"。放大里的圆心用占子图宽、高的比例。"""
    F = spec["图"]; cv = Canvas(); fs = spec.get("fontsize", 10); lab = spec.get("编号", "ABCD"); G = spec.get("间距", 20)
    if not isinstance(F, list) or len(F) < 2: raise ValueError("“图”要写两份或两份以上的说明书")
    names = {"ABCD": [chr(65 + i) for i in range(26)], "甲乙": list("甲乙丙丁戊己庚辛"), "(a)(b)": [f"({chr(97 + i)})" for i in range(26)], "无": [""] * 26}.get(lab) or list(lab)
    import draw
    from matplotlib import image
    with tempfile.TemporaryDirectory() as d:
        im = []
        for i, f in enumerate(F):
            p = os.path.join(d, f"{i}.png"); had = dict.get(f, "dpi"); f["dpi"] = 600; sz = draw.render(f, p)[0]; im.append((image.imread(p), sz[0] / 2.54 * 72, sz[1] / 2.54 * 72))
            if had is None: dict.pop(f, "dpi")
    n = spec.get("每行")
    if not n:                                           # 能并排就并排，否则对半分行
        n = len(F) if sum(w for _, w, _ in im) + G * (len(F) - 1) <= 405 else max(1, math.ceil(len(F) / 2))
    rows = [list(range(i, min(i + n, len(F)))) for i in range(0, len(F), n)]; colw = [max(im[r[c]][1] for r in rows if c < len(r)) for c in range(n)]; B = {}; y = 0
    zm = spec.get("放大"); ars = spec.get("箭头", []); gaps = [G] * n
    for a in ars:
        if a["到"] == a["从"] + 1 and a["从"] % n != n - 1: gaps[a["从"] % n] = max(G, 34, text_size(a.get("文字", ""), fs - 1)[0] + 16)
    if zm: gaps[min(zm["从"], zm["到"]) % n] = max(gaps[min(zm["从"], zm["到"]) % n], 30)
    for r in rows:
        H = max(im[i][2] for i in r); x = 0; low = y - H
        for c, i in enumerate(r):
            a, w, h = im[i]; cx = x + colw[c] / 2; b = B[i] = (cx - w / 2, low + (H - h) / 2 if spec.get("对齐") == "中" else low, cx + w / 2, (low + (H - h) / 2 if spec.get("对齐") == "中" else low) + h)
            cv.ax.imshow(a, extent=(b[0], b[2], b[1], b[3]), aspect="auto", zorder=1.2, interpolation="antialiased"); cv.grow(b[:2], b[2:]); x += colw[c] + gaps[c]
            t = " ".join(s for s in (names[i], str(F[i].get("图名") or "")) if s)
            if t: cv.text(cx, low - (7 if zm else 3), t, fs, va="top", fixed=True)
        y = low - 14 - (18 if any(names[i] or F[i].get("图名") for i in r) else 0)
    if zm:
        a, b = B[zm["从"]], B[zm["到"]]; fx, fy, rr = zm["圆"]; b = (b[0] - 3, b[1] - 3, b[2] + 3, b[3] + 3)
        cv.patch(plt.Rectangle(b[:2], b[2] - b[0], b[3] - b[1], fc="none", ec="k", lw=.9, ls=(0, (3, 1.8)), zorder=8), [b[:2], b[2:]]); _zoom(cv, a[0] + fx * (a[2] - a[0]), a[1] + fy * (a[3] - a[1]), rr, b)
    for a in ars:
        p, q = B[a["从"]], B[a["到"]]; my = (max(p[1], q[1]) + min(p[3], q[3])) / 2; cv.arrow((p[2] + 4, my), (q[0] - 4, my), lw=1.1)
        if a.get("文字"): cv.text((p[2] + q[0]) / 2, my + 4, a["文字"], fs - 1, va="bottom")
    w, h = cv.save(out, spec.get("dpi", 400))
    return (w, h), None


# ---------- 自由拼装 ----------
def _anchor(R, s, toward=None):
    """"a" → 自动取边界点；"a.right" → 指定边；"a@0.3,0.7" → 外框内比例点；[x, y] → 坐标。"""
    if isinstance(s, (list, tuple)): return tuple(map(float, s))
    n, _, side = str(s).partition("."); m, _, fr = n.partition("@")
    if fr or "@" in str(s): m, _, fr = str(s).partition("@"); n = m
    if (m if fr else n) not in R: raise ValueError(f"箭头指向的“{s}”不存在，已有的 id：{'、'.join(R) or '无'}")
    x0, y0, x1, y1, round_ = R[m if fr else n]; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if fr: fx, fy = map(float, fr.split(",")); return x0 + fx * (x1 - x0), y0 + fy * (y1 - y0)
    if side: return {"left": (x0, cy), "右": (x1, cy), "right": (x1, cy), "左": (x0, cy), "top": (cx, y1), "上": (cx, y1), "bottom": (cx, y0), "下": (cx, y0), "center": (cx, cy), "中": (cx, cy)}[side]
    if toward is None: return cx, cy
    dx, dy = toward[0] - cx, toward[1] - cy; hw, hh = (x1 - x0) / 2, (y1 - y0) / 2
    if not (dx or dy): return cx, cy
    k = 1 / math.hypot(dx / hw, dy / hh) if round_ else min(hw / abs(dx) if dx else 9e9, hh / abs(dy) if dy else 9e9); return cx + dx * k, cy + dy * k


def _link(cv, R, a, b, text="", fs=9.5, bend=0, dash=False, both=False, rev=False, side=None, gap=3, lw=1.0, ms=8, under=None, slot=None):
    """从 a 到 b 画箭头并写字；字放在箭头旁边。"""
    pa, pb = _anchor(R, a), _anchor(R, b); p, q = np.array(_anchor(R, a, pb)), np.array(_anchor(R, b, pa)); d = q - p; L = math.hypot(*d) or 1; u = d / L; nrm = np.array([-u[1], u[0]])
    if slot: p, q = p + nrm * slot, q + nrm * slot
    p, q = p + u * gap, q - u * gap; cv.arrow(tuple(p), tuple(q), lw=lw, rad=bend, ls=(0, (3, 2)) if dash else "-", style="<|-|>" if both else "-|>", dbl=rev, ms=ms)
    mid = (p + q) / 2 + .5 * bend * np.array([d[1], -d[0]]); up = nrm if nrm[1] > 1e-6 or abs(nrm[1]) <= 1e-6 and nrm[0] > 0 else -nrm
    if bend: up = np.array([d[1], -d[0]]) * bend; up = up / math.hypot(*up)
    if slot: up = nrm
    if side: up = np.array({"上": (0, 1), "下": (0, -1), "左": (-1, 0), "右": (1, 0)}[side], float)
    for t, v in ((text, up), (under, -up)):
        if not t: continue
        w, h = text_size(t, fs); o = mid + v * (abs(v[0]) * w / 2 + abs(v[1]) * h / 2 + 3.5); cv.text(o[0], o[1], t, fs)


def _clear(R, O, e):
    """箭头若穿过别的元素，换一个弯度绕开；绕不开就报出来。"""
    a, b, want = e["从"], e["到"], e.get("弯", 0); pa, pb = _anchor(R, a), _anchor(R, b); p, q = np.array(_anchor(R, a, pb)), np.array(_anchor(R, b, pa)); own = {str(s).split(".")[0].split("@")[0] for s in (a, b) if isinstance(s, str)}; t = np.linspace(.04, .96, 60)[:, None]
    def inside(B): return any(B[0] < (o[0] + o[2]) / 2 < B[2] and B[1] < (o[1] + o[3]) / 2 < B[3] for i in own if (o := R.get(i)))   # 端点元素就在这个层里（膜中的离子），穿过它是应当的
    def hit(bend):
        d = q - p; c = (p + q) / 2 + bend * np.array([d[1], -d[0]]); C = (1 - t) ** 2 * p + 2 * t * (1 - t) * c + t ** 2 * q
        for (x0, y0, x1, y1, rd), i, nm in O:
            if i in own or not rd and inside((x0, y0, x1, y1)): continue
            if rd: m = np.hypot(C[:, 0] - (x0 + x1) / 2, C[:, 1] - (y0 + y1) / 2) < (x1 - x0) / 2 - 1
            else: m = (C[:, 0] > x0 + 1) & (C[:, 0] < x1 - 1) & (C[:, 1] > y0 + 1) & (C[:, 1] < y1 - 1)
            if m.any() and not m.all() and not (isinstance(a, list) and m[0] or isinstance(b, list) and m[-1]): return nm      # 端点写坐标时，落在图形内是有意的
    first = hit(want)
    if not first: return want
    for v in (-want, .2, -.2, .35, -.35, .5, -.5, .7, -.7):
        if not hit(v): return v
    guard.issue(f"从“{a}”到“{b}”的箭头穿过“{first}”，挪动元素或写明端点（如 \"{a}.top\"）"); return want


def draw_scene(spec, out):
    """自由拼装，用来画样例里没有的图（机理、界面、微观过程、多步耦合）。坐标单位为磅（1 cm≈28），x、y 都是中心。
    {"type":"scene","元素":[
      {"画":"框","id":"a","x":0,"y":0,"w":80,"h":40,"文字":"催化剂","填充":"灰","圆角":true},
      {"画":"圆","id":"b","x":150,"y":0,"r":14,"文字":"Li+"},
      {"画":"粒子","x":0,"y":60,"w":80,"h":40,"n":20,"r":4,"填充":"深灰"},
      {"画":"箭头","从":"a","到":"b","文字":"e-","弯":0.2,"虚线":false},
      {"画":"折线","点":[[0,0],[10,20]],"虚线":true},
      {"画":"文字","x":0,"y":90,"文字":"孔道"},
      {"画":"图","id":"c","x":0,"y":0,"图":{另一份说明书}},
      {"画":"放大","圆":[0,0,12],"到":"c"},
      {"画":"空","id":"k","x":0,"y":0,"w":60,"h":20,"文字":"①"}]}
    “空”画虚线框，留给学生填写或补画。"""
    cv = Canvas(); fs = spec.get("fontsize", 10); R = {}; O = []; late = []; plt.rcParams["hatch.linewidth"] = .5
    for k, e in enumerate(spec["元素"]):
        t = e["画"]; i = e.get("id"); z = 2 + k * .01
        if t in ("箭头", "放大"): late.append((t, e)); continue
        if t in ("框", "层", "空"):
            x, y = e["x"], e["y"]; tw, th = text_size(e["文字"], e.get("号", fs)) if e.get("文字") else (0, 0)
            if tw > e.get("w", 999) - 2 and e.get("字位", "中") == "中" and all("\u4e00" <= c <= "\u9fff" for c in e["文字"]) and len(e["文字"]) * e.get("号", fs) * 1.35 < e.get("h", 0): e["文字"] = "\n".join(e["文字"]); tw, th = text_size(e["文字"], e.get("号", fs))  # 窄而高的层，汉字竖排
            w, h = e.get("w", tw + 14), e.get("h", th + 10)
            if tw > w - 2 and e.get("字位", "中") == "中" : guard.issue(f"“{e['文字']}”比所在的框宽，把 w 加到 {tw + 10:.0f} 以上")
            kw = dict(_face(e.get("填充")), ec="k", lw=e.get("粗", 1), ls=(0, (3, 2)) if t == "空" or e.get("虚线") else "-", zorder=z)
            from matplotlib.patches import FancyBboxPatch
            cv.patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle=f"round,pad=0,rounding_size={min(w, h) * .22}", **kw) if e.get("圆角") else plt.Rectangle((x - w / 2, y - h / 2), w, h, **kw), [(x - w / 2, y - h / 2), (x + w / 2, y + h / 2)])
            if e.get("文字"):
                pos = e.get("字位", "中"); q = {"中": (x, y, "center", "center"), "上": (x, y + h / 2 + 3, "center", "bottom"), "下": (x, y - h / 2 - 3, "center", "top"), "左": (x - w / 2 - 4, y, "right", "center"), "右": (x + w / 2 + 4, y, "left", "center")}[pos]
                cv.text(q[0], q[1], e["文字"], e.get("号", fs), ha=q[2], va=q[3], bg="white" if e.get("填充") in HATCH and pos == "中" else None, fixed=pos == "中")
            box = (x - w / 2, y - h / 2, x + w / 2, y + h / 2, 0)
        elif t == "圆":
            x, y = e["x"], e["y"]; r = e.get("r") or max(text_size(e.get("文字", "") or "", fs)) / 2 + 4; cv.patch(plt.Circle((x, y), r, **_face(e.get("填充")), ec="k", lw=e.get("粗", 1), ls=(0, (3, 2)) if e.get("虚线") else "-", zorder=z), [(x - r, y - r), (x + r, y + r)])
            if e.get("文字"): cv.text(x, y, e["文字"], e.get("号", fs), fixed=True, bg="white" if not e.get("填充") or e["填充"] == "白" else None)
            box = (x - r, y - r, x + r, y + r, 1)
        elif t == "粒子":
            x, y, w, h, r = e["x"], e["y"], e["w"], e["h"], e.get("r", 4); rng = np.random.default_rng(e.get("seed", 7)); Q = []; n = e.get("n", 20)
            for _ in range(8000):
                if len(Q) >= n: break
                p = np.array([x + rng.uniform(-1, 1) * (w / 2 - r), y + rng.uniform(-1, 1) * (h / 2 - r)])
                if all(math.hypot(*(p - q)) >= 2 * r * e.get("松", 1.05) for q in Q): Q.append(p)
            if len(Q) < n: guard.note(f"粒子放不下 {n} 个，画了 {len(Q)} 个")
            for p in Q: cv.patch(plt.Circle(p, r, **_face(e.get("填充", "灰")), ec="k", lw=.7, zorder=z), [p - r, p + r]); e.get("符号") and cv.text(p[0], p[1], e["符号"], max(5.5, r * 1.3), fixed=True, over=True)
            box = (x - w / 2, y - h / 2, x + w / 2, y + h / 2, 0)
        elif t == "折线":
            P = e["点"]; xs, ys = zip(*P)
            if e.get("封闭"): cv.patch(plt.Polygon(P, closed=True, **_face(e.get("填充")), ec="k", lw=e.get("粗", 1), zorder=z), P)
            else: cv.line(xs, ys, lw=e.get("粗", 1), ls=(0, (3, 2)) if e.get("虚线") else "-", zorder=z)
            box = (min(xs), min(ys), max(xs), max(ys), 0)
        elif t == "文字":
            w, h = cv.text(e["x"], e["y"], e["文字"], e.get("号", fs), ha={"左": "left", "右": "right"}.get(e.get("对齐"), "center")); x = e["x"] + {"左": w / 2, "右": -w / 2}.get(e.get("对齐"), 0); box = (x - w / 2 - 2, e["y"] - h / 2 - 2, x + w / 2 + 2, e["y"] + h / 2 + 2, 0)
        elif t == "图": box = (*_sub(e["图"], cv, e["x"], e["y"], e.get("缩放", 1)), 0)
        else: raise ValueError(f"“画”写成了“{t}”，可写：框、空、圆、粒子、箭头、折线、文字、图、放大")
        if i: R[i] = box
        if t == "层":                        # 膜、层本来就让粒子穿过，箭头只需避开层里的字
            if e.get("文字") and e.get("字位", "中") == "中": O.append(((e["x"] - tw / 2 - 3, e["y"] - th / 2 - 2, e["x"] + tw / 2 + 3, e["y"] + th / 2 + 2, 0), i, e["文字"]))
        elif t not in ("折线", "粒子"): O.append((box, i, e.get("文字") or t))
    for t, e in late:
        if t == "放大":
            b = R.get(e["到"]) if isinstance(e["到"], str) else e["到"]
            if b is None: raise ValueError(f"放大的目标“{e['到']}”不存在")
            c = e["圆"]; _zoom(cv, *(c if isinstance(c, list) else (*_anchor(R, c), e.get("r", 14))), b[:4])
        else: _link(cv, R, e["从"], e["到"], e.get("文字", ""), e.get("号", fs - .5), _clear(R, O, e), e.get("虚线"), e.get("双向"), e.get("可逆"), e.get("字位"), e.get("空隙", 3), e.get("粗", 1.0), under=e.get("下文字"))
    if spec.get("caption"): cv.text((cv.b[0] + cv.b[2]) / 2, cv.b[1] - 7, spec["caption"], fs, va="top")
    return cv.save(out, spec.get("dpi", 400)), None


# ---------- 去路图 ----------
def draw_fate(spec, out):
    """物质、电子、能量的去路图，带宽与数量成正比，自动核对守恒。
    {"type":"fate","来源":"Al失去的电子","总量":100,"单位":"%","去路":[{"名称":"外电路做功","量":75.7},{"名称":"析氢腐蚀","量":"?","去路":[…]}]}
    量写 "?" 的支路画虚线，留给学生求。"""
    fs = spec.get("fontsize", 10); unit = spec.get("单位", ""); cv = Canvas(); total = spec["总量"]; show = spec.get("标数值", True)
    root = {"名称": spec["来源"], "量": total, "去路": spec["去路"]}; num = lambda v: isinstance(v, (int, float)); unk = []; txt = {}; bare = []
    def digits(nd):
        """量写成 "0.50" 时按数值计算、按原样印出，保住有效数字。"""
        if isinstance(nd["量"], str) and re.fullmatch(r"\d+(\.\d+)?", nd["量"].strip()): txt[id(nd)] = nd["量"].strip(); nd["量"] = float(nd["量"])
        for k in nd.get("去路") or []: digits(k)
    digits(root); total = root["量"]
    def amount(nd, a):
        """给每个节点定画图用的数量；未知支路平分剩余量，不泄露答案。"""
        nd["_a"] = a; K = nd.get("去路") or []; nd["_k"] = K
        if not K: return
        known = sum(k["量"] for k in K if num(k["量"])); bad = [k for k in K if not num(k["量"])]; unk.extend(bad); base = nd["量"] if num(nd["量"]) else None
        if base is not None and not bad and abs(known - base) > .012 * abs(base): guard.issue(f"“{nd['名称']}”的各去路之和为 {known:g}{unit}，与总量 {base:g}{unit} 不守恒")
        if base is not None and bad and known >= base: guard.issue(f"“{nd['名称']}”已知去路之和 {known:g}{unit} 不小于总量，未知支路没有剩余")
        f = a / base if base else 1; rest = max(a - known * f, .12 * a) if bad else 0
        if base is None and bad: rest = known / max(len(K) - len(bad), 1) * len(bad) or a; bare.append(1)      # 总量也未知：未知支路按已知支路的平均宽度画
        W = [(k["量"] * f if num(k["量"]) else rest / len(bad)) for k in K]; s = a / (sum(W) or 1)
        for k, w in zip(K, W): amount(k, w * s)
    amount(root, float(total) if num(total) else 100.0); sc = spec.get("高", 96) / root["_a"]; dx = spec.get("列距", 118); y = [0]; depth = [0]
    val = lambda nd: "" if not show else f"{txt.get(id(nd)) or format(nd['量'], 'g')}{'' if unit in ('%', '') else ' '}{unit}" if num(nd["量"]) else str(nd["量"])
    def place(nd, d):
        depth[0] = max(depth[0], d); nd["_x"] = d * dx; nd["_h"] = nd["_a"] * sc
        if nd["_k"]:
            for k in nd["_k"]: place(k, d + 1)
            nd["_y"] = (nd["_k"][0]["_y"] + nd["_k"][-1]["_y"]) / 2
        else:
            nd["_t"] = nd["名称"] + ("\n" + val(nd) if val(nd) else ""); h = max(nd["_h"], text_size(nd["_t"], fs)[1]) + 12; nd["_y"] = y[0] - h / 2; y[0] -= h
    place(root, 0); from matplotlib.path import Path; from matplotlib.patches import PathPatch
    shade = ["#c9c9c9", "white", "#e6e6e6", "white"]; hat = [None, "////", None, "...."]; plt.rcParams["hatch.linewidth"] = .45
    def paint(nd, d, up=0):
        x, yy, h = nd["_x"], nd["_y"], nd["_h"]; cv.patch(plt.Rectangle((x - 3, yy - h / 2), 6, h, fc="#444444", ec="k", lw=.8, zorder=4), [(x - 3, yy - h / 2), (x + 3, yy + h / 2)]); top = yy + h / 2
        for i, k in enumerate(nd["_k"]):
            a, b, kx = top, top - k["_h"], k["_x"]; c, e = k["_y"] + k["_h"] / 2, k["_y"] - k["_h"] / 2; m = (x + 3 + kx - 3) / 2; top = b; q = not num(k["量"])
            P = Path([(x + 3, a), (m, a), (m, c), (kx - 3, c), (kx - 3, e), (m, e), (m, b), (x + 3, b), (x + 3, a)], [1, 4, 4, 4, 2, 4, 4, 4, 79]); pp = PathPatch(P, fc="white" if q else shade[i % 4], ec="k" if q else "#777777", hatch=None if q else hat[i % 4], lw=.9, ls=(0, (3, 2)) if q else "-", zorder=2); pp._deco = True; cv.patch(pp, [(x, max(a, c)), (kx, min(b, e))])
            if k.get("条件"): cv.text(m, (a + b + c + e) / 4, k["条件"], fs - 1, bg="white", over=True)
            paint(k, d + 1, a)
        if d == 0: cv.text(x - 9, yy, nd["名称"] + ("\n" + val(nd) if val(nd) else ""), fs, ha="right")
        elif nd["_k"]:                                    # 中间节点的名称放在带子不往上拐的那一侧
            k0 = nd["_k"][0]; rise = k0["_y"] + k0["_h"] / 2 > yy + h / 2 + 3; fall = up > yy + h / 2 + 3; ha = "right" if rise and not fall else "left" if fall and not rise else "center"
            cv.text(x + {"right": 3, "left": -3, "center": 0}[ha], yy + h / 2 + 4, nd["名称"] + (" " + val(nd) if val(nd) else ""), fs, ha=ha, va="bottom")
        else: cv.text(x + 9, yy, nd["_t"], fs, ha="left")
    paint(root, 0)
    if len(unk) > 1 or bare: guard.note("虚线支路的宽度不是按数量画的，题面要写明“虚线部分的宽度不代表数量”")
    if spec.get("caption"): cv.text((cv.b[0] + cv.b[2]) / 2, cv.b[1] - 7, spec["caption"], fs, va="top")
    return cv.save(out, spec.get("dpi", 400)), None


# ---------- 转化关系 ----------
def draw_relation(spec, out):
    """{"type":"relation","物质":{"A":[0,0],"B":[1,0],"C":[1,1]},"转化":[["A","B","O2","点燃"],{"从":"B","到":"C","文字":"H2O","可逆":true}],"框":["A"]}
    位置写 [列, 行]，行数往下增大。物质名前加编号可写 {"A":{"位":[0,0],"文字":"淡黄色固体"}}。"""
    cv = Canvas(); fs = spec.get("fontsize", 10); N = {}; box = spec.get("框", True)
    for k, v in spec["物质"].items(): N[k] = (v["位"], v.get("文字", k)) if isinstance(v, dict) else (v, k)
    E = [dict(zip(("从", "到", "文字", "下文字"), e)) if isinstance(e, list) else e for e in spec["转化"]]
    for e in E:
        for s in ("从", "到"):
            if e[s] not in N: raise ValueError(f"转化里的“{e[s]}”不在“物质”中")
    cols = sorted({p[0] for p, _ in N.values()}); wid = {c: max(text_size(t, fs)[0] for p, t in N.values() if p[0] == c) + 14 for c in cols}; X = {cols[0]: 0.0}
    for a, b in zip(cols, cols[1:]):
        t = [max(text_size(e.get(q) or "", fs - 1)[0] for q in ("文字", "下文字")) for e in E if {N[e["从"]][0][0], N[e["到"]][0][0]} == {a, b}]; X[b] = X[a] + wid[a] / 2 + wid[b] / 2 + max(t + [24]) + 20
    dy = spec.get("行距", 52); R = {}
    for k, (p, t) in N.items():
        w, h = text_size(t, fs); w += 12; h = max(h + 8, 18); x, y = X[p[0]], -p[1] * dy; b = box is True or isinstance(box, list) and k in box
        if b: cv.patch(plt.Rectangle((x - w / 2, y - h / 2), w, h, fc="white", ec="k", lw=1, zorder=3), [(x - w / 2, y - h / 2), (x + w / 2, y + h / 2)])
        cv.text(x, y, t, fs, fixed=True); R[k] = (x - w / 2, y - h / 2, x + w / 2, y + h / 2, 0) if b else (x - w / 2 + 4, y - h / 2 + 2, x + w / 2 - 4, y + h / 2 - 2, 0)
    pair = {(e["从"], e["到"]) for e in E}
    for e in E: _link(cv, R, e["从"], e["到"], e.get("文字") or "", fs - 1, e.get("弯", 0), e.get("虚线"), False, e.get("可逆"), e.get("字位"), 1.5, slot=4 if (e["到"], e["从"]) in pair else None, under=e.get("下文字"))
    if spec.get("caption"): cv.text((cv.b[0] + cv.b[2]) / 2, cv.b[1] - 7, spec["caption"], fs, va="top")
    return cv.save(out, spec.get("dpi", 400)), None


# ---------- 价类二维图 ----------
_FIX = dict(H=1, O=-2, F=-1, Li=1, Na=1, K=1, Rb=1, Cs=1, Ag=1, Be=2, Mg=2, Ca=2, Sr=2, Ba=2, Zn=2, Al=3, Si=4)


def oxidation(f, el):
    """元素 el 在 f 中的平均化合价；其他元素化合价不确定时返回 None。"""
    import re
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    from chemcheck import parse, norm
    s = guard.autofmt(f)
    try: A, q = parse(s)
    except ValueError: return None
    if el not in A: return None
    if len(A) == 1: return q / A[el]
    fx = dict(_FIX); t = norm(s)
    if el != "N": fx["N"] = -3 if "NH4" in t else 5 if "NO3" in t else None
    if el != "Cl" and "ClO" not in t: fx["Cl"] = -1
    if el != "S": fx["S"] = 6 if "SO4" in t else 4 if "SO3" in t else -2 if "O" not in A else None
    if el != "C": fx["C"] = 4 if "CO3" in t else None
    fx.pop(el, None); tot = 0
    for a, n in A.items():
        if a == el: continue
        if fx.get(a) is None: return None
        tot += fx[a] * n
    return float((q - tot) / A[el])


def draw_valence(spec, out):
    """{"type":"valence","元素":"S","类别":["氢化物","单质","氧化物","酸","盐"],"物质":[["H2S","氢化物",-2],["X","酸",4]],"转化":[["H2S","S"]]}
    化合价会自动核对；用字母代替物质时不核对。"""
    cv = Canvas(); fs = spec.get("fontsize", 10); el = spec["元素"]; C = spec["类别"]; M = spec["物质"]; vs = sorted({m[2] for m in M} | set(spec.get("化合价", []))); G = {}
    for m in M:
        if m[1] not in C: raise ValueError(f"“{m[0]}”的类别“{m[1]}”不在“类别”里")
        o = oxidation(m[0], el); G.setdefault((m[1], m[2]), []).append(m[0])
        if o is not None and abs(o - m[2]) > 1e-6: guard.issue(f"{m[0]} 中 {el} 的化合价算得 {o:+g}，图中写成 {m[2]:+g}")
    X, x = {}, 26
    for c in C:
        w = max([text_size(c, fs)[0]] + [sum(text_size(t, fs)[0] + 14 for t in v) for (a, _), v in G.items() if a == c]) + 20; X[c] = x + w / 2; x += w
    dy = spec.get("行距", 30); Y = {v: 24 + i * dy for i, v in enumerate(vs)}; W, H = x + 12, 24 + (len(vs) - 1) * dy + 26; cv.arrow((0, 0), (W, 0), lw=1); cv.arrow((0, 0), (0, H), lw=1)
    cv.text(W + 4, 0, spec.get("xlabel", "物质类别"), fs, ha="left"); cv.text(0, H + 4, f"{el}元素的化合价", fs, va="bottom")
    for c in C: cv.line([X[c]] * 2, [0, H - 14], lw=.5, ls=(0, (2, 3)), color="#999", deco=True); cv.text(X[c], -5, c, fs, va="top")
    for v, yy in Y.items(): cv.line([0, W - 12], [yy, yy], lw=.5, ls=(0, (2, 3)), color="#999", deco=True); cv.text(-5, yy, "0" if v == 0 else f"{'+' if v > 0 else '−'}{abs(v):g}", fs, ha="right")
    R = {}
    for (c, v), T in G.items():
        ws = [text_size(t, fs)[0] + 14 for t in T]; q = X[c] - sum(ws) / 2
        for t, w in zip(T, ws): cv.text(q + w / 2, Y[v], t, fs, bg="white", fixed=True); R[t] = (q + 4, Y[v] - 8, q + w - 4, Y[v] + 8, 0); q += w
    for e in spec.get("转化", []): e = dict(zip(("从", "到", "文字"), e)) if isinstance(e, list) else e; _link(cv, R, e["从"], e["到"], e.get("文字") or "", fs - 1, e.get("弯", 0), gap=1)
    if spec.get("caption"): cv.text(W / 2, cv.b[1] - 7, spec["caption"], fs, va="top")
    return cv.save(out, spec.get("dpi", 400)), None
