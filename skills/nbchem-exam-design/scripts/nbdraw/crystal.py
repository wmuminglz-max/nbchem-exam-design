"""晶胞立体图、投影图、二维晶格；附均摊法计数与密度计算。"""
import itertools, math
import numpy as np
from matplotlib.patches import Circle
from .common import Canvas

NA = 6.02214076e23
F = lambda *t: [list(x) for x in t]
FCC = F((0, 0, 0), (.5, .5, 0), (.5, 0, .5), (0, .5, .5))
PRESETS = {
    "NaCl": dict(cell=[1], atoms=[dict(el="Cl", pos=FCC, r=.13, fill="white"), dict(el="Na", pos=F((.5, 0, 0), (0, .5, 0), (0, 0, .5), (.5, .5, .5)), r=.08, fill="black")], bonds=[["Na", "Cl", .51]]),
    "CsCl": dict(cell=[1], atoms=[dict(el="Cl", pos=F((0, 0, 0)), r=.12, fill="white"), dict(el="Cs", pos=F((.5, .5, .5)), r=.12, fill="gray")], bonds=[["Cs", "Cl", .88]]),
    "ZnS": dict(cell=[1], atoms=[dict(el="S", pos=FCC, r=.12, fill="white"), dict(el="Zn", pos=F((.25, .25, .25), (.75, .75, .25), (.75, .25, .75), (.25, .75, .75)), r=.08, fill="black")], bonds=[["Zn", "S", .44]]),
    "CaF2": dict(cell=[1], atoms=[dict(el="Ca", pos=FCC, r=.09, fill="black"), dict(el="F", pos=F(*itertools.product((.25, .75), repeat=3)), r=.11, fill="white")], bonds=[["Ca", "F", .44]]),
    "diamond": dict(cell=[1], atoms=[dict(el="C", pos=FCC + F((.25, .25, .25), (.75, .75, .25), (.75, .25, .75), (.25, .75, .75)), r=.085, fill="black")], bonds=[["C", "C", .44]]),
    "Cu": dict(cell=[1], atoms=[dict(el="Cu", pos=FCC, r=.12, fill="gray")]),
    "Fe": dict(cell=[1], atoms=[dict(el="Fe", pos=F((0, 0, 0), (.5, .5, .5)), r=.12, fill="gray")]),
    "Mg": dict(cell=[1, 1, 1.633, 90, 90, 120], atoms=[dict(el="Mg", pos=F((0, 0, 0), (1 / 3, 2 / 3, .5)), r=.12, fill="gray")]),
    "CaTiO3": dict(cell=[1], atoms=[dict(el="Ca", pos=F((.5, .5, .5)), r=.14, fill="gray"), dict(el="Ti", pos=F((0, 0, 0)), r=.08, fill="black"), dict(el="O", pos=F((.5, 0, 0), (0, .5, 0), (0, 0, .5)), r=.11, fill="white")], bonds=[["Ti", "O", .51]]),
}


def matrix(c):
    a, b, cc, al, be, ga = (c + [c[0]] * (3 - len(c)) if len(c) < 3 else c)[:3] + (c[3:6] if len(c) >= 6 else [90, 90, 90])
    al, be, ga = map(math.radians, (al, be, ga))
    cx = cc * math.cos(be); cy = cc * (math.cos(al) - math.cos(be) * math.cos(ga)) / math.sin(ga)
    return np.array([[a, 0, 0], [b * math.cos(ga), b * math.sin(ga), 0], [cx, cy, math.sqrt(max(cc**2 - cx**2 - cy**2, 0))]])


def images(p):
    """顶角/棱/面上的原子补全到晶胞所有等价位置。"""
    p = [round(x % 1, 6) for x in p]
    return [np.array(q) for q in itertools.product(*[(x, 1.0) if x == 0 else (x,) for x in p])]


def share(p):
    return 1 / 2 ** sum(1 for x in p if abs(x % 1) < 1e-6)


def _sphere(cv, x, y, r, fill, z, num=None):
    fc = {"white": "white", "black": "black", "gray": "#a8a8a8", "light": "#dcdcdc", "hatch": "white"}.get(fill, fill)
    c = Circle((x, y), r, fc=fc, ec="k", lw=0.8, zorder=z, hatch="/////" if fill == "hatch" else None)
    cv.patch(c, [(x - r, y - r), (x + r, y + r)])
    if fill not in ("white", "hatch"):           # 高光，增强立体感
        cv.patch(Circle((x - r * .32, y + r * .34), r * .2, fc="white", ec="none", zorder=z + .001, alpha=.95 if fill != "light" else .6))


def draw_crystal(spec, out):
    """{"preset":"NaCl"} 或 {"cell":[a,b,c,α,β,γ],"atoms":[{"el","pos":[[x,y,z]..],"r":相对半径,"fill":"white|black|gray|hatch","label"}],"bonds":[[el1,el2,最大键长(与 a 同单位)]]}
    可选："view":[方位角,仰角]；"projections":["z","x"]；"edge_labels":["a pm",..]；"marks":[{"pos":[..],"text":"1"}]；"formula_check":{"a_pm":564,"M":{"Na":23,"Cl":35.5}}"""
    if spec.get("preset"):
        if spec["preset"] not in PRESETS: raise ValueError(f"preset 可用：{list(PRESETS)}")
        base = {k: v for k, v in PRESETS[spec["preset"]].items()}; base.update({k: v for k, v in spec.items() if k != "preset"}); spec = base
    M = matrix(list(map(float, spec["cell"]))); size = spec.get("size", 105); scale = size / max(np.linalg.norm(M, axis=1))
    az, el = map(math.radians, spec.get("view", [18, 13]))
    # 视线从前方略偏右上看：屏幕 x、y 与深度
    ex = np.array([math.cos(az), math.sin(az), 0]); fwd = np.array([-math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), -math.sin(el)])
    ey = np.cross(ex, fwd)
    P = lambda f: (np.array(f) @ M @ np.array([ex, ey, fwd]).T) * scale
    cv = Canvas(); fs = spec.get("fontsize", 9.5)
    ctr = P([.5, .5, .5]); corners = list(itertools.product((0, 1), repeat=3))
    hid = max(corners, key=lambda c: P(c)[2])          # 最远顶角：与它相连的棱画虚线
    at = [(a, q) for a in spec["atoms"] for p in a["pos"] for q in images(p)]
    rad = lambda a: a.get("r", .1) * size

    def seg(p, q, rp, rq, **k):                          # 线段两端缩到球面，按中点深度排序
        u, v = P(p), P(q); L = np.linalg.norm(v - u)
        if L <= rp + rq: return
        u, v = u + (v - u) * rp * .92 / L, v - (v - u) * rq * .92 / L
        cv.line([u[0], v[0]], [u[1], v[1]], zorder=5 - 2 * ((u[2] + v[2]) / 2 - ctr[2]) / size, cap="butt", **k)

    edges = set()
    for c in corners:
        for k in range(3):
            if c[k] == 0:
                d = list(c); d[k] = 1; h = tuple(c) == hid or tuple(d) == hid
                on = sorted([(q[k], rad(a)) for a, q in at if all(abs(q[j] - c[j]) < 1e-6 for j in range(3) if j != k)])
                if not on or on[0][0] > 1e-6: on = [(0, 0)] + on
                if on[-1][0] < 1 - 1e-6: on.append((1, 0))
                for (t0, r0), (t1, r1) in zip(on, on[1:]):
                    p, q = np.array(c, float), np.array(c, float); p[k], q[k] = t0, t1
                    edges.add(tuple(sorted([tuple(np.round(p, 4)), tuple(np.round(q, 4))])))
                    seg(p, q, r0, r1, lw=0.7 if h else 1.0, ls=(0, (4, 3)) if h else "-")
    for b in spec.get("bonds", []):
        A = [(a, q) for a, q in at if a["el"] == b[0]]; B = [(a, q) for a, q in at if a["el"] == b[1]]; seen = set(edges)
        for a1, p in A:
            for a2, q in B:
                key = tuple(sorted([tuple(np.round(p, 4)), tuple(np.round(q, 4))]))
                if 1e-6 < np.linalg.norm((p - q) @ M) <= b[2] and key not in seen:      # 与棱重合的键不重复画
                    seen.add(key); seg(p, q, rad(a1), rad(a2), lw=b[3] if len(b) > 3 else 1.3, color="#555")
    for a, q in at:
        p = P(q); _sphere(cv, p[0], p[1], a.get("r", .1) * size, a.get("fill", "white"), 5.05 - 2 * (p[2] - ctr[2]) / size)
    for m in spec.get("marks", []):
        p = P(m["pos"]); cv.text(p[0] + m.get("dx", 0), p[1] + m.get("dy", 0), m["text"], fs, zorder=30, bg="white" if m.get("bg") else None)
    EL = spec.get("edge_labels", [])
    if len(EL) > 0 and EL[0]: p = (P([0, 0, 0]) + P([1, 0, 0])) / 2; cv.text(p[0], p[1] - 15, EL[0], fs)
    if len(EL) > 1 and EL[1]: p = (P([1, 0, 0]) + P([1, 1, 0])) / 2; cv.text(p[0] + 15, p[1] - 8, EL[1], fs)
    if len(EL) > 2 and EL[2]: p = (P([0, 0, 0]) + P([0, 0, 1])) / 2; cv.text(p[0] - 14, p[1], EL[2], fs, ha="right")
    x = cv.b[2] + 14
    if spec.get("axes", False):
        o = np.array([cv.b[0] - 30, cv.b[1] + 6])
        for k, n in enumerate("xyz"):
            v = P(np.eye(3)[k]) - P([0, 0, 0]); v = v[:2] / size * 26 * scale / scale
            cv.arrow(tuple(o), tuple(o + v), lw=0.8, ms=6); cv.text(*(o + v * 1.35), f"<i>{n}</i>", fs - 1)
    if spec.get("legend", True):
        y = P([.5, .5, 1])[1] - 4
        for a in spec["atoms"]:
            r = min(a.get("r", .1) * size, 7); _sphere(cv, x + 7, y, r, a.get("fill", "white"), 9); cv.text(x + 19, y, a.get("label", a["el"]), fs, ha="left"); y -= 19
        x = cv.b[2]
    mid = (P([.5, .5, 0])[1] + P([.5, .5, 1])[1]) / 2
    for ax in spec.get("projections", []):
        k = "xyz".index(ax); i, j = [(1, 2), (0, 2), (0, 1)][k]
        u, v = M[i], M[j]; e1 = u / np.linalg.norm(u); w = v - (v @ e1) * e1; e2 = w / np.linalg.norm(w)
        Q = lambda f: np.array([(np.array(f) @ M @ e1), (np.array(f) @ M @ e2)]) * scale * .82
        fr = [[0, 0, 0], np.eye(3)[i], np.eye(3)[i] + np.eye(3)[j], np.eye(3)[j]]
        pts = np.array([Q(f) for f in fr]); off = np.array([x + 34 - pts[:, 0].min(), mid - pts[:, 1].mean()]); pts = pts + off
        cv.line(list(pts[:, 0]) + [pts[0, 0]], list(pts[:, 1]) + [pts[0, 1]], lw=1)
        for a, q in sorted(at, key=lambda t: t[1][k]):
            p = Q(q) + off; _sphere(cv, p[0], p[1], a.get("r", .1) * size * .8, a.get("fill", "white"), 6 + q[k])
        cv.text(pts[:, 0].mean(), pts[:, 1].min() - 18, spec.get("proj_label", "沿 <i>{}</i> 轴投影").replace("{}", ax), fs, va="top"); x = cv.b[2]
    if spec.get("caption"): cv.text(ctr[0], cv.b[1] - 6, spec["caption"], fs, va="top")
    cnt = {}
    for a in spec["atoms"]:
        cnt[a["el"]] = cnt.get(a["el"], 0) + a.get("occ", 1) * len(a["pos"])
    info = {"均摊法计数": {k: round(v, 3) for k, v in cnt.items()},
            "各类位置": [f"{a['el']}：" + "、".join(f"{ {1: '体内', .5: '面上', .25: '棱上', .125: '顶角'}[share(p)] }×{len(images(p))}" for p in a["pos"]) for a in spec["atoms"]]}
    if spec["cell"] and len(spec["cell"]) >= 6 and spec["cell"][5] != 90:
        info["提醒"] = "非正交晶胞：顶角、棱的分摊份数因夹角而异（如 60°/120° 棱柱），上面的计数按等价位置去重得到，结果正确，但“顶角算 1/8”的表述需改写"
    fc = spec.get("formula_check")
    if fc:
        s = fc["a_pm"] / np.linalg.norm(M[0]); V = abs(np.linalg.det(M)) * (s * 1e-10)**3
        info["晶胞体积/cm³"] = f"{V:.4g}"; info["密度/(g·cm⁻³)"] = round(sum(n * fc["M"][e] for e, n in cnt.items()) / NA / V, 4)
    return cv.save(out, spec.get("dpi", 400)), info


LAT = {"graphene": dict(a=[1, 0], b=[-.5, .8660254], atoms=[dict(el="C", pos=[[1 / 3, 2 / 3], [2 / 3, 1 / 3]], fill="black", r=.07)], bond=.6),
       "BN": dict(a=[1, 0], b=[-.5, .8660254], atoms=[dict(el="B", pos=[[1 / 3, 2 / 3]], fill="white", r=.085), dict(el="N", pos=[[2 / 3, 1 / 3]], fill="black", r=.085)], bond=.6)}


def draw_lattice2d(spec, out):
    """{"preset":"graphene","n":[5,4],"cells":[{"origin":[1,1],"a":[1,0],"b":[0,1],"text":"①"}]}；cells 的 origin/a/b 用晶格基矢坐标，框不必是正确晶胞（可作干扰项）。"""
    if spec.get("preset"): spec = {**LAT[spec["preset"]], **spec}
    u = spec.get("size", 40); a, b = np.array(spec["a"], float) * u, np.array(spec["b"], float) * u; cv = Canvas(); n1, n2 = spec.get("n", [5, 4])
    W, H = n1 * u, n2 * abs(b[1]); pts = []
    for i in range(-n2 - 2, n1 + n2 + 3):
        for j in range(-1, n2 + 2):
            for t in spec["atoms"]:
                for p in t["pos"]:
                    q = (i + p[0]) * a + (j + p[1]) * b
                    if -1 <= q[0] <= W + 1 and -1 <= q[1] <= H + 1: pts.append((q, t))
    for i, (p, s) in enumerate(pts):
        for q, t in pts[i + 1:]:
            if np.linalg.norm(p - q) <= spec["bond"] * u: cv.line([p[0], q[0]], [p[1], q[1]], lw=1.3, zorder=2)
    for p, t in pts: _sphere(cv, *p, t["r"] * u, t["fill"], 4)
    info = []
    for c in spec.get("cells", []):
        o = np.array(c["origin"], float); A, B = np.array(c.get("a", [1, 0]), float), np.array(c.get("b", [0, 1]), float)
        P4 = np.array([x[0] * a + x[1] * b for x in (o, o + A, o + A + B, o + B, o)])
        cv.line(P4[:, 0], P4[:, 1], lw=1.4, ls=c.get("ls", "--"), color=c.get("color", "#c00000"), zorder=6)
        if c.get("text"): cv.text(*P4[:4].mean(0), c["text"], 10, zorder=9, bg="white")
        ar = abs(np.linalg.det([A, B])); ok = all(abs(x - round(x)) < 1e-6 for x in (*A, *B))
        info.append(f"框 {c.get('text', '')}：" + (f"是合法平移重复单元，面积为最小晶胞的 {ar:.3g} 倍，含 " + "、".join(f"{t['el']}×{ar * len(t['pos']):.3g}" for t in spec["atoms"]) if ok else "两边不是平移矢量，不能作晶胞"))
    if spec.get("legend"):
        x = cv.b[2] + 14; y = H - 6
        for t in spec["atoms"]: _sphere(cv, x + 6, y, 5, t["fill"], 9); cv.text(x + 16, y, t["el"], 9.5, ha="left"); y -= 18
    return cv.save(out, spec.get("dpi", 400)), info
