"""晶胞立体图、投影图、二维晶格；附均摊法计数与密度计算。"""
import difflib, itertools, math, re
import numpy as np
from matplotlib.patches import Circle
from . import guard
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
    "Po": dict(cell=[1], atoms=[dict(el="Po", pos=F((0, 0, 0)), r=.12, fill="gray")]),
    "Cu3Au": dict(cell=[1], atoms=[dict(el="Au", pos=F((0, 0, 0)), r=.12, fill="white"), dict(el="Cu", pos=FCC[1:], r=.11, fill="black")]),
    "Cu2O": dict(cell=[1], atoms=[dict(el="O", pos=F((0, 0, 0), (.5, .5, .5)), r=.11, fill="white"), dict(el="Cu", pos=F((.25, .25, .25), (.75, .75, .25), (.75, .25, .75), (.25, .75, .75)), r=.085, fill="black")], bonds=[["O", "Cu", .44]]),
    "TiO2": dict(cell=[1, 1, .644, 90, 90, 90], atoms=[dict(el="Ti", pos=F((0, 0, 0), (.5, .5, .5)), r=.08, fill="black"), dict(el="O", pos=F((.305, .305, 0), (.695, .695, 0), (.805, .195, .5), (.195, .805, .5)), r=.1, fill="white")], bonds=[["Ti", "O", .45]]),
    "ZnO": dict(cell=[1, 1, 1.602, 90, 90, 120], atoms=[dict(el="O", pos=F((1 / 3, 2 / 3, 0), (2 / 3, 1 / 3, .5)), r=.11, fill="white"), dict(el="Zn", pos=F((1 / 3, 2 / 3, .382), (2 / 3, 1 / 3, .882)), r=.08, fill="black")], bonds=[["Zn", "O", .63]]),
    "graphite": dict(cell=[1, 1, 2.724, 90, 90, 120], atoms=[dict(el="C", pos=F((0, 0, 0), (0, 0, .5), (1 / 3, 2 / 3, 0), (2 / 3, 1 / 3, .5)), r=.09, fill="black")], bonds=[["C", "C", .6]]),
    "SiO2": dict(cell=[1], atoms=[dict(el="Si", pos=FCC + F((.25, .25, .25), (.75, .75, .25), (.75, .25, .75), (.25, .75, .75)), r=.075, fill="black"),
                                  dict(el="O", pos=[[(t[k] + s[k] / 8) % 1 for k in range(3)] for t in F((.25, .25, .25), (.75, .75, .25), (.75, .25, .75), (.25, .75, .75)) for s in F((-1, -1, -1), (1, 1, -1), (1, -1, 1), (-1, 1, 1))], r=.06, fill="white")], bonds=[["Si", "O", .22]]),
    "CO2": dict(cell=[1], atoms=[dict(el="C", pos=FCC, r=.042, fill="black", arms=[["O", .056, "white", [s * .1185 * x for x in v]] for s in (1, -1) for v in F((1, 1, 1), (-1, -1, 1), (-1, 1, -1), (1, -1, -1))])]),
    "CaTiO3": dict(cell=[1], atoms=[dict(el="Ca", pos=F((.5, .5, .5)), r=.14, fill="gray"), dict(el="Ti", pos=F((0, 0, 0)), r=.08, fill="black"), dict(el="O", pos=F((.5, 0, 0), (0, .5, 0), (0, 0, .5)), r=.11, fill="white")], bonds=[["Ti", "O", .51]]),
}


# 名称或化学式 → (结构型, 替换)。只收中学教材和高考常见、结构型确定的晶体
ALIAS = {"氯化钠": "NaCl", "岩盐": "NaCl", "氯化铯": "CsCl", "硫化锌": "ZnS", "闪锌矿": "ZnS", "氟化钙": "CaF2", "萤石": "CaF2", "金刚石": "diamond", "铜": "Cu", "铁": "Fe", "镁": "Mg", "钋": "Po", "简单立方": "Po",
         "面心立方": "Cu", "体心立方": "Fe", "六方最密": "Mg", "六方最密堆积": "Mg", "钙钛矿": "CaTiO3", "氧化亚铜": "Cu2O", "金红石": "TiO2", "二氧化钛": "TiO2", "纤锌矿": "ZnO", "氧化锌": "ZnO", "石墨": "graphite", "二氧化硅": "SiO2", "方石英": "SiO2", "干冰": "CO2", "二氧化碳": "CO2", "铜金合金": "Cu3Au"}
SAME = {"NaCl": "MgO CaO SrO BaO NiO FeO MnO KCl KBr KI NaF NaBr LiF LiCl AgCl AgBr TiN TiC", "CsCl": "CsBr CsI", "ZnS": "SiC GaAs GaP BN BP CuCl CdTe InSb AlP AlAs", "diamond": "Si Ge", "Cu": "Ag Au Al Ni Pt Pd Pb", "Fe": "Na K Cr W Mo V Ba Li", "Mg": "Zn Ti Co", "CaF2": "SrF2 BaF2 CeO2", "CaTiO3": "BaTiO3 SrTiO3", "ZnO": "GaN AlN", "TiO2": "SnO2"}
ANTI = {"Li2O": ("CaF2", {"Ca": "O", "F": "Li"}), "Na2O": ("CaF2", {"Ca": "O", "F": "Na"}), "K2O": ("CaF2", {"Ca": "O", "F": "K"})}


def resolve(name):
    """晶体名 → (结构型, {原元素: 新元素})。"""
    n = str(name).strip().replace("晶胞", "").replace("晶体", "")
    if n in PRESETS: return n, {}
    if n in ALIAS: return ALIAS[n], {}
    if n in ANTI: return ANTI[n]
    for k, v in SAME.items():
        if n in v.split():
            a, b = [re.findall(r"[A-Z][a-z]?", x) for x in ("C" if k == "diamond" else k, n)]
            return k, dict(zip(a, b))
    near = difflib.get_close_matches(n, [*PRESETS, *ALIAS, *ANTI, *" ".join(SAME.values()).split()], 3, .5)
    raise ValueError(f"内置晶胞里没有“{name}”" + (f"，相近的有：{'、'.join(near)}" if near else "") + f"。内置结构型：{'、'.join(PRESETS)}。其他晶体用 cell、atoms 写坐标，或写 \"cif\":\"文件.cif\"")


def read_cif(path):
    """读 CIF：晶胞参数、对称操作、原子坐标，展开成整个晶胞。→ (cell[Å], [(元素, [坐标…])])"""
    import shlex
    with open(path, encoding="utf-8", errors="replace") as stream:
        L = [l.rstrip() for l in stream]
    tag, loops, i = {}, [], 0
    num = lambda s: float(re.sub(r"\(.*?\)", "", s))
    def cut(l):
        try: return shlex.split(l)
        except ValueError: return l.split()
    while i < len(L):
        l = L[i].strip()
        if l.lower() == "loop_":
            i += 1; H, R = [], []
            while i < len(L) and L[i].strip().startswith("_"): H.append(L[i].strip().lower()); i += 1
            while i < len(L) and L[i].strip() and not L[i].strip().startswith(("_", "loop_", "data_", "#", ";")): R.append(cut(L[i])); i += 1
            loops.append((H, R)); continue
        if l.startswith("_"):
            w = cut(l)
            if len(w) > 1: tag[w[0].lower()] = w[1]
        i += 1
    try: cell = [num(tag[f"_cell_{k}"]) for k in ("length_a", "length_b", "length_c", "angle_alpha", "angle_beta", "angle_gamma")]
    except KeyError as e: raise ValueError(f"CIF 缺少晶胞参数 {e.args[0]}")
    ops = next((["".join(r[next(j for j, h in enumerate(H) if h.endswith(("_as_xyz", "operation_xyz")))]) if len(r) >= len(H) else r[-1] for r in R] for H, R in loops if any(h.endswith(("_as_xyz", "operation_xyz")) for h in H)), None)
    sg = tag.get("_symmetry_space_group_name_h-m") or tag.get("_space_group_name_h-m_alt") or "P 1"
    if not ops:
        if sg.replace(" ", "") != "P1": raise ValueError(f"CIF 的空间群是 {sg}，但没有列出对称操作，无法展开。请用 VESTA 等软件另存为带对称操作或 P1 的 CIF")
        ops = ["x,y,z"]
    def op(s):
        O = []
        for t in s.lower().replace(" ", "").split(","):
            v = [0, 0, 0, 0.0]
            for sg_, a, b, x in re.findall(r"([+-]?)(?:(\d*\.?\d+)(?:/(\d+))?)?\*?([xyz]?)", t):
                if not a and not x: continue
                q = (float(a) / float(b or 1) if a else 1) * (-1 if sg_ == "-" else 1); v["xyz".index(x) if x else 3] += q
            O.append(v)
        return np.array(O)
    ops = [op(s) for s in ops]; at = next(((H, R) for H, R in loops if "_atom_site_fract_x" in H), None)
    if not at: raise ValueError("CIF 里没有原子坐标")
    H, R = at; c = lambda r, k: r[H.index(k)] if k in H and H.index(k) < len(r) else None; G = {}
    for r in R:
        if len(r) < len(H): continue
        e = re.match(r"[A-Z][a-z]?", (c(r, "_atom_site_type_symbol") or c(r, "_atom_site_label")).capitalize() if c(r, "_atom_site_type_symbol") else c(r, "_atom_site_label"))[0]
        oc = c(r, "_atom_site_occupancy"); oc = num(oc) if oc and oc not in "?." else 1
        if oc < .999: guard.note(f"CIF 中 {e} 的占有率为 {oc:g}，属于无序或部分占位，图上按占满画，计数按占有率算")
        p = [num(c(r, f"_atom_site_fract_{k}")) for k in "xyz"]; P = G.setdefault((e, round(oc, 4)), [])
        for o in ops:
            q = [round(round(float(o[k] @ np.array(p + [1])), 5) % 1, 5) for k in range(3)]; q = [0.0 if abs(x - 1) < 2e-4 else x for x in q]
            if not any(all(min(abs(a - b), 1 - abs(a - b)) < 2e-3 for a, b in zip(q, z)) for z in P): P.append(q)
    return cell, [(e, oc, P) for (e, oc), P in G.items()]


ENEG = {"F": 3.98, "O": 3.44, "Cl": 3.16, "N": 3.04, "Br": 2.96, "I": 2.66, "S": 2.58, "C": 2.55, "Se": 2.55, "H": 2.2, "P": 2.19, "As": 2.18, "B": 2.04, "Si": 1.9, "Cu": 1.9, "Ag": 1.93, "Au": 2.54, "Pt": 2.28, "Pb": 2.33, "Sn": 1.96, "Ni": 1.91, "Co": 1.88, "Fe": 1.83,
        "Ge": 2.01, "Ga": 1.81, "Mo": 2.16, "W": 2.36, "Zn": 1.65, "Cd": 1.69, "Mn": 1.55, "Cr": 1.66, "V": 1.63, "Ti": 1.54, "Al": 1.61, "Be": 1.57, "Mg": 1.31, "Zr": 1.33, "Sc": 1.36, "Y": 1.22, "La": 1.1, "Ca": 1.0, "Sr": .95, "Ba": .89, "Li": .98, "Na": .93, "K": .82, "Rb": .82, "Cs": .79}
LOOK = [dict(r=.11, fill="white"), dict(r=.085, fill="black"), dict(r=.095, fill="gray"), dict(r=.075, fill="hatch"), dict(r=.07, fill="light")]


def prepare(spec):
    """补全说明书：晶体名、替换、CIF、默认球样、自动连线、a_pm。"""
    if spec.get("cif"):
        cell, A = read_cif(spec["cif"]); a = cell[0]
        A = sorted(A, key=lambda t: -ENEG.get(t[0], 1.6))                          # 电负性大的（阴离子）在前：白色大球；阳离子黑色小球，与预设晶体一致
        spec = spec.merged(cell=[1, cell[1] / a, cell[2] / a] + cell[3:], atoms=[guard.wrap({"el": e, "pos": P, "occ": oc, "fill": LOOK[k % 5]["fill"]}) for k, (e, oc, P) in enumerate(A)], a_pm=round(a * 100, 3)) if isinstance(spec, guard.Spec) else {**spec, "cell": [1, cell[1] / a, cell[2] / a] + cell[3:], "atoms": [{"el": e, "pos": P, "occ": oc, "fill": LOOK[k % 5]["fill"]} for k, (e, oc, P) in enumerate(A)], "a_pm": spec.get("a_pm", round(a * 100, 3))}
    n = spec.get("晶体") or spec.get("preset")
    if n:
        k, sw = resolve(n); sw = {**sw, **dict(spec.get("替换") or {})}; b = PRESETS[k]; el = lambda e: sw.get(e, e)
        bad = [x for x in sw if x not in {a["el"] for a in b["atoms"]} | {r[0] for a in b["atoms"] for r in a.get("arms", [])}]
        if bad: raise ValueError(f"“替换”里的 {'、'.join(bad)} 不在 {k} 型晶胞中，能替换的是：{'、'.join(a['el'] for a in b['atoms'])}")
        base = {**b, "atoms": [{**a, "el": el(a["el"])} for a in b["atoms"]], "bonds": [[el(x[0]), el(x[1]), *x[2:]] for x in b.get("bonds", [])]}
        spec = spec.merged(**base) if isinstance(spec, guard.Spec) else {**base, **spec}
        if k == "Mg": guard.note("六方最密堆积画的是最小平行六面体晶胞（2 个原子），教材中的六棱柱含 3 个这样的晶胞")
    if not spec.get("cell") or not spec.get("atoms"): raise ValueError("要写“晶体”（如 \"NaCl\"、\"干冰\"），或写 cell 与 atoms，或写 cif 文件")
    return spec


def place(P):
    """各类位置的原子个数（画在晶胞上的个数）：{"顶角": 8, "面上": 6, …}，按顶角、棱上、面上、体内排列。"""
    out = {}
    for p in P:
        k = {1: "体内", .5: "面上", .25: "棱上", .125: "顶角"}[share(p)]; out[k] = out.get(k, 0) + len(images(p))
    return {k: out[k] for k in ("顶角", "棱上", "面上", "体内") if k in out}


def neighbours(M, atoms):
    """每种原子周围最近的各种原子：[(中心, 邻居, 个数, 距离)]，距离与 a 同单位；以及最短原子间距。"""
    R = []; short = 9e9; sh = np.array(list(itertools.product((-1, 0, 1), repeat=3)))
    if min(np.linalg.norm(M, axis=1)) < .5 * max(np.linalg.norm(M, axis=1)): sh = np.array(list(itertools.product((-2, -1, 0, 1, 2), repeat=3)))
    for a in atoms:
        for b in atoms:
            S_ = {}
            for p in a["pos"]:
                d = np.linalg.norm(((np.array([b["pos"]], float).reshape(-1, 1, 3) + sh) - np.array(p, float)) @ M, axis=2).ravel(); d = d[d > 1e-4]
                if not len(d): continue
                m = d.min(); short = min(short, m); f = d[(d >= m * 1.02) & (d < m * 1.08)] if a["el"] != b["el"] else d[:0]      # 异种原子略远一层（畸变配位，如锐钛矿 4+2）；同种原子不算配位
                k = (int((d < m * 1.02).sum()), round(m, 3), len(f), round(float(f.max()), 3) if len(f) else 0); S_[k] = S_.get(k, 0) + 1
            for k, _ in sorted(S_.items(), key=lambda x: x[0][1]): R.append((a["el"], b["el"], *k))
    return R, short


def export(spec, root):
    """导出 CIF（P1，全部原子），可用 VESTA、CrystalMaker、Mercury 打开。"""
    spec = prepare(spec); M = matrix(list(map(float, spec["cell"]))); c = list(map(float, spec["cell"])); c = c + [c[0]] * (3 - len(c)) if len(c) < 3 else c; c = c[:3] + (c[3:6] if len(c) >= 6 else [90.0] * 3)
    pm = spec.get("a_pm") or (spec.get("formula_check") or {}).get("a_pm")
    if not pm: guard.note("没有写 a_pm，CIF 中 a 暂按 500 pm 写，只有相对位置可信")
    k = (pm or 500) / 100 / c[0]; inv = np.linalg.inv(M); A = []
    for a in spec["atoms"]:
        for j, p in enumerate(a["pos"]):
            A.append((a["el"], p, a.get("occ", 1)))
            for e, v in arms(a, j): A.append((e, [(x + y) % 1 for x, y in zip(p, np.array(v) @ inv)], 1))
    T = ["data_NBchem", "_symmetry_space_group_name_H-M   'P 1'", *(f"_cell_length_{n}   {x * k:.5f}" for n, x in zip("abc", c)), *(f"_cell_angle_{n}   {x:g}" for n, x in zip(("alpha", "beta", "gamma"), c[3:])),
         "loop_", "_symmetry_equiv_pos_as_xyz", "  'x, y, z'", "loop_", "_atom_site_label", "_atom_site_type_symbol", "_atom_site_fract_x", "_atom_site_fract_y", "_atom_site_fract_z", "_atom_site_occupancy"]
    cnt = {}
    for e, p, oc in A: cnt[e] = cnt.get(e, 0) + 1; T.append(f"  {e}{cnt[e]} {e} " + " ".join(f"{x % 1:.5f}" for x in p) + f" {oc:g}")
    with open(root + ".cif", "w", encoding="utf-8") as stream:
        stream.write("\n".join(T) + "\n")
    return [root + ".cif"]


def arms(a, j):
    """第 j 个位置上附着的原子（如干冰中 C 两端的 O）：[(元素, 位移)]。"""
    R = a.get("arms") or []; n = len(a["pos"])
    return [(r[0], r[3]) for i, r in enumerate(R) if i % n == j]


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
    spec = prepare(spec)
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
    NB, short = neighbours(M, spec["atoms"]); unit = np.linalg.norm(M[0])
    k0 = short * scale / size; AUTO = {a["el"]: min(LOOK[i % 5]["r"], LOOK[i % 5]["r"] / .11 * .36 * k0) for i, a in enumerate(spec["atoms"])}   # 没写 r 的球按最近原子间距定大小，球不相互挤占
    R = lambda a: a.get("r", AUTO.get(a["el"], .1)); rad = lambda a: R(a) * size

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
    bonds = spec.get("bonds")
    if bonds is None and len({a["el"] for a in spec["atoms"]}) > 1:             # 没写连线：每种原子连到最近的异种原子
        bonds = []
        for a in spec["atoms"]:
            t = [(m, y) for x, y, n, m, *_ in NB if x == a["el"] and y != x]
            if t and not any({a["el"], min(t)[1]} == set(q[:2]) for q in bonds): bonds.append([a["el"], min(t)[1], max(m for m, y in t if y == min(t)[1]) * 1.03])
        guard.note("没有写 bonds，已自动连接最近的异种原子：" + "、".join(f"{x[0]}—{x[1]}" for x in bonds) + "。不需要连线时写 \"bonds\": []")
    for b in bonds or []:
        A = [(a, q) for a, q in at if a["el"] == b[0]]; B = [(a, q) for a, q in at if a["el"] == b[1]]; seen = set(edges)
        for a1, p in A:
            for a2, q in B:
                key = tuple(sorted([tuple(np.round(p, 4)), tuple(np.round(q, 4))]))
                if 1e-6 < np.linalg.norm((p - q) @ M) <= b[2] and key not in seen:      # 与棱重合的键不重复画
                    seen.add(key); seg(p, q, rad(a1), rad(a2), lw=b[3] if len(b) > 3 else 1.3, color="#555")
    for a, q in at:
        p = P(q); _sphere(cv, p[0], p[1], rad(a), a.get("fill", "white"), 5.05 - 2 * (p[2] - ctr[2]) / size)
    inv = np.linalg.inv(M); extra = {}
    for a in spec["atoms"]:                              # 分子晶体：每个显示出来的中心原子都带着整个分子
        for j, p0 in enumerate(a["pos"]):
            for i, r in enumerate(a.get("arms") or []):
                if i % len(a["pos"]) != j: continue
                extra[r[0]] = extra.get(r[0], 0) + 1
                for q in images(p0):
                    t = q + np.array(r[3]) @ inv; u = P(t); v = P(q); z = 5.05 - 2 * (u[2] - ctr[2]) / size
                    cv.line([v[0], u[0]], [v[1], u[1]], lw=2.2, color="#555", zorder=z - .01, cap="butt"); _sphere(cv, u[0], u[1], r[1] * size, r[2], z)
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
        for a in [*spec["atoms"], *({"el": e, "r": r, "fill": f} for e, r, f in dict.fromkeys((r[0], r[1], r[2]) for a in spec["atoms"] for r in a.get("arms") or []))]:
            r = min((rad(a) if "pos" in a else a.get("r", .1) * size), 7); _sphere(cv, x + 7, y, r, a.get("fill", "white"), 9); cv.text(x + 19, y, a.get("label", a["el"]), fs, ha="left"); y -= 19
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
            p = Q(q) + off; _sphere(cv, p[0], p[1], rad(a) * .8, a.get("fill", "white"), 6 + q[k])
        cv.text(pts[:, 0].mean(), pts[:, 1].min() - 18, spec.get("proj_label", "沿 <i>{}</i> 轴投影").replace("{}", ax), fs, va="top"); x = cv.b[2]
    if spec.get("caption"): cv.text(ctr[0], cv.b[1] - 6, spec["caption"], fs, va="top")
    cnt = {}
    for a in spec["atoms"]:
        cnt[a["el"]] = cnt.get(a["el"], 0) + a.get("occ", 1) * len(a["pos"])
    for e, n in extra.items(): cnt[e] = cnt.get(e, 0) + n
    info = {"均摊法计数": {k: round(v, 3) for k, v in cnt.items()},
            "各类位置": [f"{a['el']}：" + "、".join(f"{k}×{n}" for k, n in place(a["pos"]).items()) for a in spec["atoms"]]}
    if spec["cell"] and len(spec["cell"]) >= 6 and spec["cell"][5] != 90:
        info["提醒"] = "非正交晶胞：顶角、棱的分摊份数因夹角而异（如 60°/120° 棱柱），上面的计数按等价位置去重得到，结果正确，但“顶角算 1/8”的表述需改写"
    pm = spec.get("a_pm") or (spec.get("formula_check") or {}).get("a_pm"); sc = pm / unit if pm else None; one = lambda m: f"{m / unit:.3g}a" + (f"（{m * sc:.4g} pm）" if sc else "")
    info["最近邻"] = [f"{x} 周围最近的 {y} 有 {n} 个，相距 {one(m)}" + (f"；另有 {n2} 个相距 {one(m2)}，只远 {(m2 / m - 1) * 100:.0f}%，配位数通常按 {n + n2} 计" if n2 else "") for x, y, n, m, n2, m2 in NB]
    if not extra and short * (sc or 0) > 0 and short * sc < 70 or short / unit < .08: guard.issue(f"有两个原子只相距 {one(short)}，几乎重合，检查坐标" + ("或 a_pm" if sc else ""))
    f = spec.get("化学式")
    if f:
        from chemcheck import parse, norm
        w = {k: float(v) for k, v in parse(norm(str(f)))[0].items()}; z = {k: cnt.get(k, 0) / v for k, v in w.items()}
        if set(w) != set(cnt) or max(z.values()) - min(z.values()) > .01: guard.issue(f"晶胞里的原子数是 {'、'.join(f'{k} {v:.3g}' for k, v in cnt.items())}，与所写化学式 {f} 的比例不符")
        else: info["每个晶胞含"] = f"{min(z.values()):.3g} 个 {f}"
    elif all(abs(v - round(v)) < .01 for v in cnt.values()) and cnt:
        from math import gcd
        from functools import reduce
        N = {k: int(round(v)) for k, v in cnt.items()}; g = reduce(gcd, N.values()); order = sorted(N, key=lambda e: ("CHO".find(e) if e in "CHO" and "C" in N else 9, e) if False else (e in ("O", "F", "Cl", "Br", "I", "S", "N"), e))
        info["每个晶胞含"] = f"{g} 个 " + "".join(f"{e}{N[e] // g if N[e] // g > 1 else ''}" for e in order) + "（按计数推出；分子晶体、离子晶体的写法以题目为准，可写“化学式”让程序核对）"
    fc = spec.get("formula_check")
    if pm and not fc:
        from chemcheck import mass
        fc = {"a_pm": pm, "M": {e: mass(e) for e in cnt}}; info["所用相对原子质量"] = {e: round(v, 2) for e, v in fc["M"].items()}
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
