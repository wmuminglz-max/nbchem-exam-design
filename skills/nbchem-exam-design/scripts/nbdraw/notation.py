"""化学用语类小图：结构示意图、轨道表示式、电子式、球棍模型。"""
import re
import numpy as np
from matplotlib.patches import Arc, Circle, Rectangle
from .common import Canvas

EL = "H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr".split()
ORDER = [("1s", 2), ("2s", 2), ("2p", 6), ("3s", 2), ("3p", 6), ("4s", 2), ("3d", 10), ("4p", 6)]


def config(el, charge=0):
    """1–36 号元素基态电子排布，含 Cr、Cu 特例；离子先失最外层电子。"""
    z = EL.index(el) + 1; n, c = z, {}
    for o, m in ORDER:
        if n > 0: c[o] = min(n, m); n -= c[o]
    if el in ("Cr", "Cu"): c["4s"] -= 1; c["3d"] += 1
    for _ in range(max(0, charge)):
        o = max((k for k in c if c[k]), key=lambda k: (int(k[0]), "spd".index(k[1]))); c[o] -= 1
    for _ in range(max(0, -charge)):
        o = next(k for k, m in ORDER if c.get(k, 0) < m); c[o] = c.get(o, 0) + 1
    return z, {k: v for k, v in sorted(c.items(), key=lambda t: (int(t[0][0]), "spd".index(t[0][1]))) if v}


def draw_atom(spec, out):
    """{"type":"atom","items":[{"el":"O"},{"el":"Na","charge":1,"shells":[2,8](可省)}],"label":true}"""
    cv, x, info = Canvas(), 0, []
    for it in spec["items"]:
        z, c = config(it["el"], it.get("charge", 0)); sh = {}
        for o, n in c.items(): sh[int(o[0])] = sh.get(int(o[0]), 0) + n
        true = [sh[k] for k in sorted(sh)]; s = it.get("shells", true); R = 12
        cv.patch(Circle((x, 0), R, fc="white", ec="k", lw=.9), [(x - R, -R), (x + R, R)]); cv.text(x, 0, f"+{it.get('z', z)}", 10)
        for k, n in enumerate(s):
            r = R + 11 + 12 * k; a = np.degrees(np.arcsin(min(1, 15.5 / r))); t = np.radians(np.linspace(-a, a, 40)); g = np.abs(r * np.sin(t)) > 5.2
            for part in (t < 0, t > 0): q = t[part & g]; cv.line(x + r * np.cos(q), r * np.sin(q), .9)
            cv.text(x + r, 0, str(n), 10)
        name = it.get("label", it["el"] + (("^{" + (str(abs(it["charge"])) if abs(it["charge"]) > 1 else "") + ("+" if it["charge"] > 0 else "−") + "}") if it.get("charge") else ""))
        w = R + 11 + 12 * (len(s) - 1)
        if spec.get("label"): cv.text(x + (w - R) / 2, -26, name, 10)
        info.append(f"{name}：核电荷数 {z}，正确的各层电子数为 {' '.join(map(str, true))}" + ("" if s == true and it.get("z", z) == z else "　⚠ 图中画法与此不同（若为故意设错可忽略）")); x += w + R + spec.get("gap", 34)
    return cv.save(out), info


def draw_orbital(spec, out):
    """{"type":"orbital","el":"N","charge":0,"show":["2s","2p"](缺省为价层),"boxes":{"2p":["ud","u",""]}(故意设错时用),"noble":false}"""
    z, c = config(spec["el"], spec.get("charge", 0)); cv = Canvas(); cap = dict(s=1, p=3, d=5); top = max(int(o[0]) for o in config(spec["el"])[1])
    val = [o for o in config(spec["el"])[1] if int(o[0]) == top or (o[1] == "d" and int(o[0]) == top - 1 and (EL.index(spec["el"]) + 1 <= 30))]; show = spec.get("show", val); x, B, info = 0, 13, []
    if spec.get("noble"): core = "Ar" if z > 18 else "Ne" if z > 10 else "He"; cv.text(-4, 0, f"[{core}]", 10.5, ha="right")
    for o in show:
        n, k = c.get(o, 0), cap[o[1]]; right = ["ud" if i < n - k else "u" if i < n else "" for i in range(k)]; bx = spec.get("boxes", {}).get(o, right)
        for i, a in enumerate(bx):
            cv.patch(Rectangle((x + i * B, -B / 2), B, B, fc="white", ec="k", lw=.9), [(x + i * B, -B / 2), (x + i * B + B, B / 2)])
            m = x + i * B + B / 2; pos = {1: [0], 2: [-2.6, 2.6]}.get(len(a), [])
            for d, ch in zip(pos, a): y = 4.6 if ch == "u" else -4.6; cv.arrow((m + d, -y), (m + d, y), lw=.9, ms=5)
        cv.text(x + len(bx) * B / 2, -B / 2 - 8, o, 10); un = sum(len(a) == 1 for a in right)
        info.append(f"{o}^{n}：未成对电子 {un} 个" + ("" if bx == right else "　⚠ 图中画法与基态不同（若为故意设错可忽略）")); x += len(bx) * B + 7
    return cv.save(out), info + ["排布式：" + " ".join(f"{k}^{v}" for k, v in c.items())]


def draw_lewis(spec, out):
    """电子式。{"type":"lewis","items":[{"name","atoms","bonds","bracket","pre","post"}]}，详见 references/drawing.md：
    atoms:[{"el":"O","x":1,"y":0,"lone":["t","b"],"dots":{"r":1}}]，bonds:[[0,1,2]]（电子对数），bracket:"-"（方括号及电荷），pre/post：括号外离子，如 "Na^{+}"。"""
    cv, X, info = Canvas(), 0, []; U = spec.get("unit", 22); D = 1.05; F = 12
    dot = lambda x, y, open_=False: cv.patch(Circle((x, y), D, fc="white" if open_ else "k", ec="k", lw=.5, zorder=5), [(x - D, y - D), (x + D, y + D)])
    for it in spec["items"]:
        A = it["atoms"]; left = X; x0 = min(a["x"] for a in A); x1 = max(a["x"] for a in A); y0 = min(a.get("y", 0) for a in A); y1 = max(a.get("y", 0) for a in A)
        if it.get("pre"): w, _ = cv.text(X, 0, it["pre"], F, ha="left"); X += w + 4
        if it.get("bracket"): X += 17
        P = [(X + (a["x"] - x0) * U, a.get("y", 0) * U) for a in A]; ne = [0] * len(A); own = 0
        for a, p in zip(A, P): cv.text(*p, a["el"], F)
        def pairs(p, d, n, single=False):
            u = np.array(dict(r=(1, 0), l=(-1, 0), t=(0, 1), b=(0, -1))[d]); v = np.array([-u[1], u[0]]); c = np.array(p) + u * 10.2; off = [0] if single else (-2.2, 2.2)
            for o in off: dot(*(c + v * o))
        for i, a in enumerate(A):
            for d in a.get("lone", []): pairs(P[i], d, 1); ne[i] += 2; own += 2
            for d in a.get("dots", []): pairs(P[i], d, 1, True); ne[i] += 1; own += 1
        for i, j, n in it.get("bonds", []):
            p, q = map(np.array, (P[i], P[j])); c = (p + q) / 2; u = (q - p) / np.hypot(*(q - p)); v = np.array([-u[1], u[0]]); ne[i] += 2 * n; ne[j] += 2 * n; own += 2 * n
            for k in range(n): m = c + u * (k - (n - 1) / 2) * 3.6; [dot(*(m + v * s)) for s in (-2.2, 2.2)]
        e = X + (x1 - x0) * U
        if it.get("bracket"):
            t, b = y1 * U + 17, y0 * U - 17
            for x, s in ((X - 17, 4), (e + 17, -4)): cv.line([x + s, x, x, x + s], [t, t, b, b], .9)
            cv.text(e + 20, t - 2, it["bracket"], 9, ha="left"); e += 26
        if it.get("post"): w, _ = cv.text(e + 5, 0, it["post"], F, ha="left"); e += w + 5
        if it.get("name"): cv.text((left + e) / 2, y0 * U - 30, it["name"], 10)
        VE = dict(H=1, B=3, C=4, N=5, O=6, F=7, P=5, S=6, Cl=7, Br=7, I=7, Na=1, Al=3, Si=4); q = it.get("bracket", ""); m = re.match(r"(\d*)([+−-])", q); ch = (int(m.group(1) or 1) * (1 if m.group(2) == "+" else -1)) if m else 0
        tip = f"{it.get('name') or ''}价电子 {own} 个"
        if all(a["el"] in VE for a in A): need = sum(VE[a["el"]] for a in A) - ch; tip += f"（应为 {need}" + ("）" if need == own else "）⚠ 总数不符")
        info.append(tip + "；周围电子数 " + " ".join(f"{a['el']}:{n}" for a, n in zip(A, ne))); X = e + spec.get("gap", 40)
    return cv.save(out), info


GRAY = dict(H=("white", .62), C=("#3a3a3a", 1), N=("#8a8a8a", .96), O=("#c4c4c4", .94), S=("#eeeeee", 1.2), Cl=("#111111", 1.12), F=("#dddddd", .85), P=("#6a6a6a", 1.2), Br=("#555555", 1.25), Si=("#777777", 1.25), B=("#a8a8a8", 1), I=("#444444", 1.4))


def draw_ballstick(spec, out):
    """球棍/空间填充模型。{"type":"ballstick","items":[{"smiles":"CO","name":"甲醇","mode":"ball|fill","rot":[x,y,z]}],"legend":true,"colors":{"S":"white"},"size":22}"""
    from .structure import Chem, AllChem
    from .crystal import _sphere
    from .common import text_size
    cv, X, info, seen = Canvas(), 0, [], []; L = spec.get("size", 24)
    for it in spec["items"]:
        m = Chem.AddHs(Chem.MolFromSmiles(it["smiles"])) if it.get("hs", True) else Chem.MolFromSmiles(it["smiles"])
        if AllChem.EmbedMolecule(m, randomSeed=it.get("seed", 7)) < 0: raise ValueError(f"无法生成三维构象：{it['smiles']}")
        try: AllChem.MMFFOptimizeMolecule(m)
        except Exception: pass
        Q = m.GetConformer().GetPositions(); Q -= Q.mean(0); _, _, V = np.linalg.svd(Q); Q = Q @ V.T; a, b, c = np.radians(it.get("rot", [22, -18, 0])); Rx = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]]); Ry = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]]); Rz = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]]); Q = Q @ (Rz @ Ry @ Rx).T
        fill = it.get("mode") == "fill"; k = L / 1.4; el = [t.GetSymbol() for t in m.GetAtoms()]; pt = Chem.GetPeriodicTable(); rad = [(pt.GetRvdw(e) * k * .92 if fill else GRAY.get(e, ("#999", 1.1))[1] * L * .24) for e in el]; x0 = min(q[0] * k - r for q, r in zip(Q, rad)); P = [(X - x0 + q[0] * k, q[1] * k, q[2]) for q in Q]; zr = max(abs(Q[:, 2]).max(), 1)
        col = {**{e: GRAY.get(e, ("#999", 1))[0] for e in el}, **spec.get("colors", {})}
        if fill:                                                   # 空间填充：逐像素比较深度，得到正确的相贯线
            ps = .25; xs = np.arange(min(p[0] - r for p, r in zip(P, rad)), max(p[0] + r for p, r in zip(P, rad)), ps); ys = np.arange(min(p[1] - r for p, r in zip(P, rad)), max(p[1] + r for p, r in zip(P, rad)), ps); gx, gy = np.meshgrid(xs, ys); Z = np.full(gx.shape, -1e9); I = np.ones(gx.shape + (4,)); I[..., 3] = 0
            from matplotlib.colors import to_rgb
            for p, r, e in zip(P, rad, el):
                h = r * r - (gx - p[0]) ** 2 - (gy - p[1]) ** 2; w = np.where(h > 0, np.sqrt(np.maximum(h, 0)), 0); z = p[2] * k + w; g = (h > 0) & (z > Z); nx, ny, nz = (gx - p[0]) / r, (gy - p[1]) / r, w / r; s = np.clip(-.45 * nx + .55 * ny + .7 * nz, 0, 1); base = np.array(to_rgb(col[e])); I[g, :3] = np.clip(base * (.45 + .55 * s[g, None]) + .55 * s[g, None] ** 14, 0, 1); I[g, 3] = 1; Z[g] = z[g]; edge = g & (nz < .16); I[edge, :3] = .1
            cv.ax.imshow(I, extent=(xs[0], xs[-1], ys[0], ys[-1]), origin="lower", zorder=4, interpolation="bilinear", aspect="auto"); cv.grow((xs[0], ys[0]), (xs[-1], ys[-1]))
        else:
            for t in m.GetBonds():
                i, j = t.GetBeginAtomIdx(), t.GetEndAtomIdx(); p, q = np.array(P[i][:2]), np.array(P[j][:2]); d3 = np.append(q - p, (P[j][2] - P[i][2]) * k); d3 = d3 / np.linalg.norm(d3); p = p + d3[:2] * rad[i] * .97; q = q - d3[:2] * rad[j] * .97; d = q - p; u = d / (np.hypot(*d) or 1); v = np.array([-u[1], u[0]]); n = int(round(t.GetBondTypeAsDouble() + .01)) if not t.GetIsAromatic() else 1; z = 5 + (P[i][2] + P[j][2]) / 2 / zr
                for s in {1: [0], 2: [-2.2, 2.2], 3: [-3.4, 0, 3.4]}[n]:
                    a_, b_ = p + v * s, q + v * s; w = 3.6 if n == 1 else 2.2; cv.line(*zip(a_, b_), lw=w, zorder=z - .02, cap="butt"); cv.line(*zip(a_, b_), lw=w - 1.3, color="white", zorder=z - .01, cap="butt")
            for p, r, e in zip(P, rad, el): _sphere(cv, p[0], p[1], r, col[e], 5 + p[2] / zr)
        e = max(p[0] + r for p, r in zip(P, rad)); bot = min(p[1] - r for p, r in zip(P, rad))
        if it.get("name"): cv.text((X + e) / 2, bot - 11, it["name"], 10)
        info.append({"名称": it.get("name", it["smiles"]), "分子式": Chem.rdMolDescriptors.CalcMolFormula(m), "提示": "构象由力场优化得到，键角与教材近似值可能差 1–3°"}); seen = list(dict.fromkeys(seen + el)); X = max(e, X + (text_size(it["name"], 10)[0] if it.get("name") else 0)) + spec.get("gap", 30)
    if spec.get("legend"):
        y = (len(seen) - 1) * 8
        for x in seen: _sphere(cv, X, y, GRAY.get(x, ("", 1))[1] * L * .2, spec.get("colors", {}).get(x, GRAY.get(x, ("#999", 1))[0]), 9); cv.text(X + 11, y, x, 10, ha="left"); y -= 16
    return cv.save(out), info
