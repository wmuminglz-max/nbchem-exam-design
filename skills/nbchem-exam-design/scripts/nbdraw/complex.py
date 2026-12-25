"""配合物：立体构型、异构体计数与画图。

type=complex 说明书：
{"type": "complex",
 "items": [{"metal": "Pt", "ligands": ["NH3", "NH3", "Cl", "Cl"], "geometry": "square", "label": "顺式"}],
 "isomers": "Pt(NH3)2Cl2", "geometry": "square",     写了 isomers 就自动列出这一构型下的全部异构体并逐个画出
 "charge": "2+", "arrow": true}                       arrow：配位键画成由配体指向中心原子的箭头（教材画法）

geometry：linear（直线形，2）、square（平面四边形，4）、tetra（正四面体，4）、octa（正八面体，6）。
ligands 按顶点顺序：square 依次为右、上、左、下；octa 依次为右、左、前、后、上、下；tetra 依次为上、左下、前、后。
双齿配体写成 {"name": "en", "at": [0, 2]}，两个顶点须相邻（八面体、平面四边形中为顺位）。
异构体计数的思路：顶点的全部排列在构型的转动群下归并；再用镜面变换判断是否有对映体。

教材口径（人教版选择性必修2 第三章第四节）：配位键是电子对给予—接受键，常用箭头表示；
配合物的空间构型、顺反异构不在教材正文，用到时题目要给出构型或给出异构体数目让学生推理。
"""
import itertools, re
import numpy as np
from . import guard
from .common import Canvas, text_size

GEOM = {"linear": [(1, 0, 0), (-1, 0, 0)],
        "square": [(1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0)],
        "tetra": [(0, 1, 0), (-.943, -.333, 0), (.471, -.333, .816), (.471, -.333, -.816)],
        "octa": [(1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0)]}
ZH = {"linear": "直线形", "square": "平面四边形", "tetra": "正四面体", "octa": "正八面体"}
CN = {2: ["linear"], 4: ["tetra", "square"], 6: ["octa"]}
# 配体：配位原子在左、在右的写法，齿数
LIG = {"NH3": ("H3N", "NH3", 1), "H2O": ("H2O", "OH2", 1), "Cl": ("Cl", "Cl", 1), "Br": ("Br", "Br", 1), "I": ("I", "I", 1), "F": ("F", "F", 1),
       "CN": ("NC", "CN", 1), "OH": ("HO", "OH", 1), "CO": ("OC", "CO", 1), "SCN": ("NCS", "SCN", 1), "NCS": ("SCN", "NCS", 1), "NO2": ("O2N", "NO2", 1),
       "py": ("py", "py", 1), "PPh3": ("Ph3P", "PPh3", 1), "en": ("en", "en", 2), "ox": ("ox", "ox", 2), "C2O4": ("ox", "ox", 2), "gly": ("gly", "gly", 2),
       "bpy": ("bpy", "bpy", 2), "bipy": ("bpy", "bpy", 2), "acac": ("acac", "acac", 2), "phen": ("phen", "phen", 2)}
ASYM = {"gly"}                                                            # 两端配位原子不同的双齿配体（N、O）


def ops(g):
    """把构型顶点映到自身的转动（det=+1）与反演类变换（det=−1），表示为顶点置换。"""
    V = np.array(GEOM[g], float); P, M = [], []
    if g == "tetra":                                                      # 正四面体：用顶点坐标重新生成 Td 群
        mats = []
        for perm in itertools.permutations(range(4)):
            A = V[list(perm)]; R, *_ = np.linalg.lstsq(V[:3], A[:3], rcond=None); R = R.T
            if np.allclose(R @ V.T, A.T, atol=1e-2) and np.allclose(R @ R.T, np.eye(3), atol=1e-2): mats.append(R)
    else:
        mats = [np.array(s)[:, None] * np.eye(3)[list(p)] for p in itertools.permutations(range(3)) for s in itertools.product((1, -1), repeat=3)]
    for R in mats:
        W = (R @ V.T).T; perm = []
        for w in W:
            j = [k for k, v in enumerate(V) if np.allclose(v, w, atol=1e-2)]
            if not j: break
            perm.append(j[0])
        else:
            (P if np.linalg.det(R) > 0 else M).append(tuple(perm))
    if g in ("square", "linear"): M = M or [tuple(range(len(V)))]
    return sorted(set(P)), sorted(set(M))


def cis(g, i, j):
    V = np.array(GEOM[g]); return np.dot(V[i], V[j]) > -.5


def key(lab, links, perm):
    """顶点 i 的配体移到 perm[i]；返回规范形式（双齿配体两端不同时，标签已区分两端，连线只记顶点对）。"""
    L = [None] * len(lab)
    for i, x in enumerate(lab): L[perm[i]] = x
    return tuple(L), tuple(sorted(tuple(sorted((perm[a], perm[b]))) for a, b in links))


def canon(lab, links, P): return min(key(lab, links, p) for p in P)


def parse_formula(f):
    """'Pt(NH3)2Cl2'、'[Co(en)2Cl2]+'、'Cr(H2O)3Cl3' → (中心原子, [配体…], 电荷)。"""
    f = f.strip(); q = ""
    m = re.fullmatch(r"\[(.+)\]\^?\{?(\d*[+\-−])?\}?", f)
    if m: f, q = m[1], (m[2] or "").replace("−", "-")
    m = re.match(r"([A-Z][a-z]?)", f)
    if not m: raise ValueError(f"看不懂配合物 {f}：中心原子写在最前，如 Pt(NH3)2Cl2")
    metal, rest, L = m[1], f[m.end():], []
    pat = re.compile(r"\(?(" + "|".join(map(re.escape, sorted(LIG, key=len, reverse=True))) + r")\)?(\d*)"); pos = 0
    for t in pat.finditer(rest):
        if t.start() != pos: break
        L += [t[1]] * int(t[2] or 1); pos = t.end()
    if pos != len(rest): raise ValueError(f"配合物 {f} 中“{rest[pos:]}”看不懂。配体可用：{'、'.join(LIG)}；多原子配体加括号，如 Co(NH3)4Cl2")
    return metal, L, q


def enumerate_isomers(ligs, g):
    """返回 [(规范形, 是否手性, 对映体规范形)]，每种几何异构体一条（对映体合并）。"""
    V = GEOM[g]; n = len(V); P, M = ops(g)
    mono = [x for x in ligs if LIG[x][2] == 1]; bi = [x for x in ligs if LIG[x][2] == 2]
    if len(mono) + 2 * len(bi) != n: raise ValueError(f"配位原子数 {len(mono) + 2 * len(bi)} 与{ZH[g]}的配位数 {n} 不符")
    pairs = [(i, j) for i in range(n) for j in range(n) if i != j and cis(g, i, j)]
    seen, out = set(), []
    def place(k, used, links):
        if k == len(bi):
            free = [i for i in range(n) if i not in used]
            for perm in sorted(set(itertools.permutations(mono))):
                lab = [None] * n
                for i, x in zip(free, perm): lab[i] = x
                for (a, b), x in zip(links, bi): lab[a] = x + ("·N" if x in ASYM else ""); lab[b] = x + ("·O" if x in ASYM else "")
                lk = list(links); c = canon(lab, lk, P)
                if c in seen: continue
                L2, K2 = key(lab, lk, M[0]); mir = canon(list(L2), list(K2), P)                 # 镜像：任取一个反演类变换
                seen.add(c); seen.add(mir); out.append((c, mir != c, mir, lab, lk))
            return
        for a, b in pairs:
            if a in used or b in used: continue
            if bi[k] not in ASYM and a > b: continue
            place(k + 1, used | {a, b}, links + [(a, b)])
    place(0, set(), [])
    return sorted(out, key=lambda r: (describe(r[3], g).count("反式") + describe(r[3], g).count("经式"), describe(r[3], g)), reverse=True)     # 反式、经式在前，顺序固定


def describe(lab, g):
    """顺反、面经式的名称。"""
    V = np.array(GEOM[g]); names = []
    kinds = sorted(set(x for x in lab if x and ("·" in x or LIG.get(x, (0, 0, 1))[2] == 1)))
    for x in kinds:
        I = [i for i, y in enumerate(lab) if y == x]
        if "·" in x: x = f"{x.split('·')[0]} 的 {x.split('·')[1]} 端"
        if g in ("square", "octa") and len(I) == 2 and len(lab) > 2: names.append(f"{x} 顺式" if np.dot(V[I[0]], V[I[1]]) > -.5 else f"{x} 反式")
        if g == "octa" and len(I) == 3: names.append(f"{x} 面式（fac）" if all(np.dot(V[a], V[b]) > -.5 for a, b in itertools.combinations(I, 2)) else f"{x} 经式（mer）")
    return "，".join(names)


def report(formula, geoms=None):
    """文字报告，供 complex.py 命令行使用。"""
    metal, L, q = parse_formula(formula); n = sum(LIG[x][2] for x in L)
    lines = [f"{formula}：中心原子 {metal}，配体 {'、'.join(f'{x}×{L.count(x)}' for x in dict.fromkeys(L))}，配位数 {n}" + ("（配位数指配位原子数，双齿配体算 2）" if any(LIG[x][2] == 2 for x in L) else "")]
    res = {}
    for g in geoms or CN.get(n, []):
        if len(GEOM[g]) != n: continue
        R = enumerate_isomers(L, g); res[g] = R; tot = sum(2 if r[1] else 1 for r in R)
        lines.append(f"  {ZH[g]}：几何异构体 {len(R)} 种" + (f"，计入对映体共 {tot} 种" if tot != len(R) else "，都没有对映体"))
        for i, r in enumerate(R, 1): lines.append(f"    {i}. {describe(r[3], g) or '只有一种排列'}" + ("，有手性，存在一对对映体" if r[1] else ""))
    if "tetra" in res and "square" in res and len(res["tetra"]) != len(res["square"]):
        lines.append(f"  推理点：若实验得到 {len(res['square'])} 种不同的 {formula}，说明它是平面四边形而不是正四面体（正四面体只有 {len(res['tetra'])} 种）")
    lines.append("  教材只讲配位键；构型与顺反异构要在题中给出，或给异构体数目让学生推出构型")
    return "\n".join(lines), res, (metal, L, q)


# ---------- 画图 ----------
# 画图用的投影坐标（x, y）与前后（z>0 楔形实线，z<0 虚楔线，0 为纸面内）。顶点顺序与 GEOM 一致，相邻关系不变。
DRAW = {"linear": [(1, 0, 0), (-1, 0, 0)],
        "square": [(1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0)],
        "tetra": [(0, 1, 0), (-.94, -.34, 0), (.42, -.66, 1), (.92, -.1, -1)],
        "octa": [(.74, -.3, 1), (-.74, .3, -1), (-.74, -.3, 1), (.74, .3, -1), (0, 1, 0), (0, -1, 0)]}


def wedge(cv, p, q, kind, w=3.2):
    from matplotlib.patches import Polygon
    p, q = np.array(p), np.array(q); d = q - p; L = np.hypot(*d); u = d / L; n = np.array([-u[1], u[0]])
    if kind == "front":
        P = [p, q + n * w / 2, q - n * w / 2]; cv.patch(Polygon(P, closed=True, color="k", lw=0, zorder=5), P); cv.log.append(("line", [p[0], q[0]], [p[1], q[1]], False))
    elif kind == "back":
        for t in np.linspace(.12, 1, 7):
            c = p + d * t; h = w / 2 * t; cv.line([c[0] - n[0] * h, c[0] + n[0] * h], [c[1] - n[1] * h, c[1] + n[1] * h], lw=.7, zorder=5); cv.log.pop()
        cv.log.append(("line", [p[0], q[0]], [p[1], q[1]], True))
    else: cv.line([p[0], q[0]], [p[1], q[1]], lw=.8, zorder=5)


def draw_one(cv, it, x0, fs, arrow=False, charge=None):
    """画一个配合物，返回右边界。"""
    g = it.get("geometry") or {2: "linear", 4: "square", 6: "octa"}[len(it["ligands"]) + sum(1 for l in it["ligands"] if isinstance(l, dict))]
    V = np.array(DRAW[g], float); L = it.get("len", 22 if g == "square" else 26)
    lab = [None] * len(V); bis = []
    for l in it["ligands"]:                                                  # 先放双齿配体，单齿配体按顶点顺序填入其余位置
        if isinstance(l, dict):
            a, b = l["at"]
            if not cis(g, a, b): raise ValueError(f"双齿配体 {l['name']} 的两个顶点 {a}、{b} 不相邻")
            lab[a] = lab[b] = l["name"]; bis.append((a, b, l["name"], l.get("ends")))
    free = iter([i for i in range(len(V)) if lab[i] is None])
    for l in it["ligands"]:
        if not isinstance(l, dict):
            i = next(free, None)
            if i is None: raise ValueError(f"配体数超过{ZH[g]}的顶点数 {len(V)}")
            lab[i] = l
    if None in lab: raise ValueError(f"配体数少于{ZH[g]}的顶点数 {len(V)}")
    P = [v[:2] * L for v in V]; M = np.zeros(2); box = [0, 0, 0, 0]
    def grow(l, r, t, b): box[:] = [min(box[0], l), max(box[1], r), max(box[2], t), min(box[3], b)]
    items = []
    for i, (p, v) in enumerate(zip(P, V)):
        kind = "front" if v[2] > .3 else "back" if v[2] < -.3 else "plain"; u = p / np.hypot(*p)
        bi = any(i in b[:2] for b in bis); items.append((i, p, u, kind, bi))
        if bi: continue
        name = lab[i]; side = "left" if u[0] < -.45 else "right" if u[0] > .45 else "mid"
        t = "ce{" + LIG.get(name, (name, name, 1))[0 if side == "left" else 1] + "}"; w, h = text_size(t, fs)
        if side == "mid": c = p + u * (h / 2 + 1.5); grow(c[0] - w / 2, c[0] + w / 2, c[1] + h / 2, c[1] - h / 2)
        else: c = p + np.array([-1.5 if side == "left" else 1.5, 0]); grow(c[0] - w if side == "left" else c[0], c[0] + w if side == "right" else c[0], c[1] + h / 2, c[1] - h / 2)
        items[-1] += (t, c, side)
    arcs = []
    for a, b, name, ends in bis:                                             # 双齿配体：两端（不对称的标出配位原子）之间画向外的弧
        A, B = P[a], P[b]
        if ends:
            for v, e in ((A, ends[0]), (B, ends[1])): u = v / np.hypot(*v); w, h = text_size(e, fs); grow(v[0] + u[0] * 5 - w / 2, v[0] + u[0] * 5 + w / 2, v[1] + u[1] * 5 + h / 2, v[1] + u[1] * 5 - h / 2)
            A, B = A + A / np.hypot(*A) * 10, B + B / np.hypot(*B) * 10
        mid = (A + B) / 2; out = mid / (np.hypot(*mid) or 1); C = mid + out * max(8, .32 * np.hypot(*(A - B)))
        tt = np.linspace(0, 1, 30)[:, None]; Q = (1 - tt) ** 2 * A + 2 * (1 - tt) * tt * C + tt ** 2 * B
        w, h = text_size(name, fs - 1); c = (Q[15] + out * (max(w, h) / 2 + 2.5))
        grow(Q[:, 0].min(), Q[:, 0].max(), Q[:, 1].max(), Q[:, 1].min()); grow(c[0] - w / 2, c[0] + w / 2, c[1] + h / 2, c[1] - h / 2)
        arcs.append((Q, c, name, ends, P[a], P[b]))
    mw = text_size(it.get("metal", "M"), fs + .5)[0]; grow(-mw / 2, mw / 2, 6, -6)
    q = charge or it.get("charge"); dx = x0 - box[0] + (6 if q else 0)
    M = M + [dx, 0]
    cv.text(M[0], M[1], it.get("metal", "M"), fs + .5)
    for i, p, u, kind, bi, *lb in items:
        p = p + [dx, 0]; q0 = M + u * 7.2
        if arrow and kind == "plain" and not bi: cv.arrow(tuple(p), tuple(q0), lw=.8, ms=6)
        else: wedge(cv, q0, p, kind)
        if lb: t, c, side = lb; cv.text(c[0] + dx, c[1], t, fs, ha={"left": "right", "right": "left"}.get(side, "center"))
    for Q, c, name, ends, A, B in arcs:
        cv.line(Q[:, 0] + dx, Q[:, 1], lw=.8, zorder=5); cv.text(c[0] + dx, c[1], name, fs - 1)
        if ends:
            for v, e in ((A, ends[0]), (B, ends[1])): u = v / np.hypot(*v); cv.text(v[0] + u[0] * 5 + dx, v[1] + u[1] * 5, e, fs)
    l, right, top, bot = box[0] + dx, box[1] + dx, box[2], box[3]; xs = [l, right]; ys = [top, bot]
    if q:
        top, bot = top + 3, bot - 3; l, r = l - 3, right + 3
        for x, s in ((l, 1), (r, -1)): cv.line([x + s * 3, x, x, x + s * 3], [top, top, bot, bot], lw=.8)
        cv.text(r + 1, top, "^{" + str(q).replace("-", "−") + "}", fs, ha="left", va="center"); right = r + 10
    if it.get("label"): cv.text((xs[0] + xs[1]) / 2, min(ys) - 5, it["label"], fs, va="top")
    return right


MIR = {"octa": [2, 3, 0, 1, 4, 5], "square": [2, 1, 0, 3], "tetra": [0, 1, 3, 2], "linear": [1, 0]}     # 画面上的镜面（八面体为 x=z 面，四面体交换前后两个顶点）


def pretty(lab, lk, g):
    """同一异构体可以转到不同方向。挑双齿配体的弧离中心最远、最不压线的方向来画。"""
    D = np.array(DRAW[g], float)[:, :2]; best = None
    for p in ops(g)[0]:
        L2, K2 = key(lab, lk, p); K3 = [(p[a], p[b]) for a, b in lk]
        sc = sum(np.hypot(*((D[a] + D[b]) / 2)) for a, b in K3) + .01 * sum(i for i, x in enumerate(L2) if x == L2[0])
        if g == "octa" and L2[4] == L2[5] and not any(4 in k or 5 in k for k in K3) and L2.count(L2[4]) == 2: sc += .6         # 一对反位的单齿配体放在上下，最易看出“反式”
        if best is None or sc > best[0] + 1e-9: best = (sc, list(L2), K3)
    return best[1], best[2]


def short(lab, g, R, i):
    """图下的简短标注：只有一种配体决定顺反时写“顺式”“反式”“面式”“经式”，否则写序号。"""
    D = [describe(r[3], g) for r in R]; d = describe(lab, g)
    words = re.findall(r"(顺式|反式|面式|经式)", d)
    if len(set(D)) == len(D) and words and len({tuple(re.findall(r"(顺式|反式|面式|经式)", x)) for x in D}) == len(D) and len(set(words)) == 1: return words[0]
    return f"（{i}）"


def draw_complex(spec, out):
    cv = Canvas(); fs = spec.get("fontsize", 10); info = []; items = list(spec.get("items", []))
    if spec.get("isomers"):
        txt, res, (metal, L, q) = report(spec["isomers"], [spec["geometry"]] if spec.get("geometry") else None)
        g = spec.get("geometry") or next(iter(res))
        for i, r in enumerate(res[g], 1):
            lab, lk = pretty(r[3], r[4], g); ligs = []; used = set()
            for a, b in lk: ligs.append({"name": lab[a].split("·")[0], "at": [a, b], **({"ends": [lab[a].split("·")[1], lab[b].split("·")[1]]} if "·" in lab[a] else {})}); used |= {a, b}
            ligs = [lab[k] for k in range(len(lab)) if k not in used] + ligs
            items.append({"metal": metal, "ligands": ligs, "geometry": g, "label": spec["labels"][i - 1] if spec.get("labels") and i - 1 < len(spec["labels"]) else short(r[3], g, res[g], i)})
            if r[1]:                                                                    # 对映体画成左右镜像，并排时一眼可见
                Pm = MIR[g]; lab2 = [None] * len(lab)
                for k2, x in enumerate(lab): lab2[Pm[k2]] = x
                lk2 = [(Pm[a], Pm[b]) for a, b in lk]
                ligs2 = [{"name": lab2[a].split("·")[0], "at": [a, b], **({"ends": [lab2[a].split("·")[1], lab2[b].split("·")[1]]} if "·" in lab2[a] else {})} for a, b in lk2]; u2 = {x for l in lk2 for x in l}
                items.append({"metal": metal, "ligands": [lab2[k] for k in range(len(lab2)) if k not in u2] + ligs2, "geometry": g, "label": short(r[3], g, res[g], i) + "的对映体"})
        info.append(txt)
    x = 0
    for it in items: x = draw_one(cv, it, x, fs, spec.get("arrow"), spec.get("charge")) + spec.get("gap", 22)
    if not items: raise ValueError("写 items（逐个给出配合物）或 isomers（给化学式，自动列出异构体）")
    return cv.save(out), info
