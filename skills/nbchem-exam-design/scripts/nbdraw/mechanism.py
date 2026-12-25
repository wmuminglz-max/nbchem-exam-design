"""type=mechanism：反应机理（弯箭头）。

{"type": "mechanism",
 "states": [                                         每个状态是一排物质，状态之间画反应箭头
   {"mols": ["[CH3:1][C:2](=[O:3])[O:4][CH2:5][CH3:6]", "[OH-:7]"],
    "arrows": [{"from": 7, "to": 2}, {"from": [2, 3], "to": 3}],
    "lp": [7], "label": "酯"},
   {"mols": ["[CH3:1][C:2]([O-:3])([OH:7])[O:4][CH2:5][CH3:6]"], "label": "四面体中间体"}],
 "steps": [{"arrow": ["慢"], "rev": true}],          可省；第 i 项是第 i 个状态到下一状态的箭头
 "per_row": 3}

原子用 SMILES 中的原子映射号（[C:2] 的 2）指定，映射号在同一状态内不重复；图中不显示映射号。
要画出参与反应的氢，SMILES 里把它写成单独的原子：[H:9][C:1]…，或 [C:1]([H:9])…。
弯箭头：
  {"from": 7, "to": 2}            7 号原子的孤电子对进攻 2 号原子，生成 7—2 键
  {"from": 7, "to": [7, 8]}       7 号原子的孤电子对移到 7—8 之间，7—8 键级加 1
  {"from": [2, 3], "to": 3}       2—3 键的一对电子移到 3 号原子上，2—3 键级减 1
  {"from": [2, 3], "to": [3, 4]}  2—3 键的电子移到 3—4 之间
  {"from": [2, 3], "to": 9}       2—3 键的电子进攻 9 号原子，生成 3—9 键（键中写在后面的原子成键）
  "e": 1 画单电子的鱼钩箭头（自由基）；"bend": 1 或 -1 指定弯向哪一侧，"k" 调弯曲程度（默认 0.45）。
核对：相邻两状态原子种类和数目、总电荷是否守恒（状态写 "加"/"减" 补上省略的物质）；
弯箭头表示的成键、断键与下一状态的结构是否一致；箭头出发的原子有没有孤电子对；受进攻的原子是否超过八电子。

画法与核对规则参考 Google DeepMind Science Skills（Chemistry 1.1.0，Apache-2.0）的弯箭头约定：
进攻、断键、键到键、键到原子、孤电子对到键五类；环外的箭头不弯进环内。程序为本 Skill 自写，见 assets/licenses/NOTICE.md。
"""
import collections, re
import numpy as np
from rdkit import Chem
from . import guard
from .common import Canvas, text_size
from .structure import load, picture, put, smiles_of

VE = {"H": 1, "B": 3, "C": 4, "N": 5, "O": 6, "F": 7, "Si": 4, "P": 5, "S": 6, "Cl": 7, "Br": 7, "I": 7, "Li": 1, "Na": 1, "K": 1, "Mg": 2, "Al": 3}


def parse_mapped(s):
    """保留写出的氢原子和凯库勒式：写 C1=CC=CC=C1 就按所写的单双键位置画，便于表示电子转移。"""
    p = Chem.SmilesParserParams(); p.removeHs = False; p.sanitize = False
    m = Chem.MolFromSmiles(s, p)
    if m is None: raise ValueError(f"机理中的 SMILES 无法解析：{s}")
    try: Chem.SanitizeMol(m, Chem.SANITIZE_ALL ^ Chem.SANITIZE_SETAROMATICITY)
    except Exception as e: raise ValueError(f"机理中的 SMILES 价态或写法有误：{s}（{str(e).splitlines()[0]}）")
    if any(a.GetIsAromatic() for a in m.GetAtoms()): Chem.Kekulize(m, clearAromaticFlags=True)
    return m


def order(m, i, j):
    b = m.GetBondBetweenAtoms(i, j)
    if b is None: return 0
    return 1 if b.GetBondType() == Chem.BondType.DATIVE else int(round(b.GetBondTypeAsDouble()))


def lone_e(a):
    """非键电子数 = 价电子 − 形式电荷 − 成键电子（含隐式氢）。"""
    v = VE.get(a.GetSymbol())
    if v is None: return None
    used = sum(order(a.GetOwningMol(), a.GetIdx(), n.GetIdx()) for n in a.GetNeighbors()) + a.GetTotalNumHs()
    return v - a.GetFormalCharge() - used


def shell(a):
    """价层电子数（成键电子按 2 计）。"""
    le = lone_e(a)
    if le is None: return None
    return le + 2 * (sum(order(a.GetOwningMol(), a.GetIdx(), n.GetIdx()) for n in a.GetNeighbors()) + a.GetTotalNumHs())


def bez(P, n=40):
    t = np.linspace(0, 1, n)[:, None]; P = [np.asarray(p, float) for p in P]
    return (1 - t) ** 3 * P[0] + 3 * (1 - t) ** 2 * t * P[1] + 3 * (1 - t) * t ** 2 * P[2] + t ** 3 * P[3]


def unit(v):
    v = np.asarray(v, float); n = np.hypot(*v); return v / n if n > 1e-9 else np.array([0., 1.])


def rot(v, deg):
    a = np.radians(deg); return np.array([v[0] * np.cos(a) - v[1] * np.sin(a), v[0] * np.sin(a) + v[1] * np.cos(a)])


class State:
    """一个状态：若干分子，原子映射号 → 全局位置。"""

    def __init__(self, st, k):
        self.st, self.k, self.items, self.drawn = st, k, [], []
        self.where = {}                                          # 映射号 → (分子序号, 原子序号)
        for j, it in enumerate(st["mols"]):
            it = {"smiles": it} if isinstance(it, str) else dict(it)
            m = parse_mapped(smiles_of(it))
            for a in m.GetAtoms():
                n = a.GetAtomMapNum()
                if n:
                    if n in self.where: guard.issue(f"第 {k + 1} 个状态里映射号 {n} 用了两次")
                    self.where[n] = (j, a.GetIdx())
            raw = Chem.Mol(m)
            for a in m.GetAtoms(): a.SetAtomMapNum(0)                         # 图中不显示映射号
            it.setdefault("abbr", [])
            mm = load(it, mol=m)
            p = picture(mm, it); self.items.append(dict(it=it, mol=raw, draw=mm, pic=p, w=p["w"], h=p["h"]))

    def atom(self, n):
        if n not in self.where: raise ValueError(f"第 {self.k + 1} 个状态的弯箭头用到映射号 {n}，但这个状态的 SMILES 里没有 [X:{n}]")
        j, i = self.where[n]; return self.items[j]["mol"].GetAtomWithIdx(i)

    def xy(self, n):
        j, i = self.where[n]; it = self.items[j]; return np.array(it["pic"]["xy"][i]) + it["c"]

    def name(self, n): return f"{self.atom(n).GetSymbol()}{n}"

    def all_xy(self):
        return [np.array(q) + it["c"] for it in self.items for q in it["pic"]["xy"]]

    def rings(self):
        out = []
        for it in self.items:
            P = np.array(it["pic"]["xy"]) + it["c"]
            for R in it["mol"].GetRingInfo().AtomRings(): out.append((P[list(R)].mean(0), np.mean([np.hypot(*(P[r] - P[list(R)].mean(0))) for r in R]), set(R), it["mol"]))
        return out


def nb_xy(S, n):
    """原子各邻居的位置（含没有映射号的原子）。"""
    j, i = S.where[n]; it = S.items[j]
    return [np.array(it["pic"]["xy"][x.GetIdx()]) + it["c"] for x in it["mol"].GetAtomWithIdx(i).GetNeighbors()]


def label_dirs(S, n):
    """原子符号旁已被占用的方向：隐式氢写在左或右，电荷在右上。"""
    a = S.atom(n); A = S.xy(n); B = [unit(q - A) for q in nb_xy(S, n)]; out = []
    if a.GetSymbol() != "C" or a.GetFormalCharge() or not B:
        if a.GetTotalNumHs():
            if B: out.append(np.array([-1., 0.]) if np.mean([b[0] for b in B]) > 0 else np.array([1., 0.]))
            else: out.append(np.array([-1., 0.]) if a.GetSymbol() in ("O", "S", "F", "Cl", "Br", "I") else np.array([1., 0.]))
        if a.GetFormalCharge(): out.append(unit([1, 1]))
    return out


def lp_dirs(S, n):
    """孤电子对可以画的方向：避开已有的键和原子符号旁的氢、电荷（各方向 35° 以内不画）。"""
    A = S.xy(n); B = [unit(q - A) for q in nb_xy(S, n)]; Lb = label_dirs(S, n)
    V = [np.array([np.cos(t), np.sin(t)]) for t in np.radians(np.arange(0, 360, 15))]
    ok = [v for v in V if all(np.dot(v, b) < np.cos(np.radians(35)) for b in B) and all(np.dot(v, b) < np.cos(np.radians(60)) for b in Lb)]
    return ok or V


def geometry(S, a):
    """弯箭头的四个控制点。两侧各试一次，取经过原子少、不进环的一侧。返回 (控制点, 弯向, 孤电子对方向)。"""
    f, t = a["from"], a["to"]; k = a.get("k", .45)
    src = (S.xy(f[0]) + S.xy(f[1])) / 2 if isinstance(f, (list, tuple)) else S.xy(f)
    dst = (S.xy(t[0]) + S.xy(t[1])) / 2 if isinstance(t, (list, tuple)) else S.xy(t)
    d0 = dst - src; n0 = unit([-d0[1], d0[0]]); best = None
    ends = (list(f) if isinstance(f, (list, tuple)) else [f]) + (list(t) if isinstance(t, (list, tuple)) else [t])
    for sg in ((a["bend"],) if a.get("bend") in (1, -1) else (1, -1)):
        w = n0 * sg; v = None
        if isinstance(f, (list, tuple)): s0 = src + w * 2.5
        else:
            want = unit(w + .6 * unit(d0)); v = max(lp_dirs(S, f), key=lambda x: np.dot(x, want))
            s0 = src + v * (9.4 if f in S.st.get("lp", []) else 7.2)
        if isinstance(t, (list, tuple)): e0 = dst + w * 2.5
        elif isinstance(f, (list, tuple)) and t in f:                                     # 键上的电子移到本键原子：落在原子侧面
            o = S.xy(f[1] if t == f[0] else f[0]); e0 = dst + unit(unit(dst - o) * .45 + w) * 7
        else: e0 = dst + unit(unit(s0 - dst) + .45 * w) * 7.2                              # 进攻：停在被进攻原子前
        d = e0 - s0; L = max(np.hypot(*d), 1); h = max(k * L, 10 if L < 16 else 7.5)
        P = [s0, s0 + (v if v is not None else w) * h + d * .12, e0 + w * h * .9 - d * .12, e0]
        mid = bez(P, 12)[2:-2]
        score = sum(np.exp(-np.hypot(*(q - p)) ** 2 / 50) for q in S.all_xy() for p in mid)
        score += sum(np.exp(-np.hypot(*(q - p)) ** 2 / 40) for q in S.drawn for p in bez(P, 12)) * .6          # 避开同一状态里已画的箭头
        for c, r, R, m in S.rings():
            inside = sum(np.hypot(*(p - c)) < r * .9 for p in mid)
            if inside and len({S.where[x][1] for x in ends if x in S.where} & R) < 2: score += 50 * inside      # 环外的箭头不弯进环
        if best is None or score < best[0]: best = (score, P, sg, v)
    return best[1], best[2], best[3]


def draw_curve(cv, P, e=2, sg=1):
    Q = bez(P, 60); L, W = 4.2, 1.6
    t = unit(Q[-1] - Q[-4]); nrm = np.array([-t[1], t[0]])
    cut = Q[np.hypot(*(Q - Q[-1]).T) > L * .75]
    cv.line(cut[:, 0], cut[:, 1], lw=.75, zorder=7, cap="butt"); cv.log.pop()
    from matplotlib.patches import Polygon
    tip = Q[-1]; base = tip - t * L
    pts = [tip, base + nrm * W, tip - t * L * .72, base - nrm * W] if e == 2 else [tip, base + nrm * W * sg * 1.15, tip - t * L * .8]
    cv.patch(Polygon(pts, closed=True, color="k", lw=0, zorder=8), pts)
    cv.log.append(("curve", [tuple(p) for p in P], e, sg))


def dots(cv, S, n, u=None):
    A = S.xy(n); nb = nb_xy(S, n)
    if u is None: u = max(lp_dirs(S, n), key=lambda v: np.dot(v, unit(-sum(unit(q - A) for q in nb)) if nb else np.array([0., 1.])))
    from matplotlib.patches import Circle
    for s in (-1, 1):
        c = A + u * (6.3 if S.atom(n).GetSymbol() != "C" or S.atom(n).GetFormalCharge() else 4) + np.array([-u[1], u[0]]) * 1.7 * s; cv.patch(Circle(c, .62, color="k", zorder=8), [c])


def implied(S, arrows):
    """弯箭头表示的键级变化 {(i,j): Δ}（i<j 为映射号）。"""
    D = collections.Counter(); key = lambda x, y: tuple(sorted((x, y)))
    for a in arrows:
        f, t = a["from"], a["to"]
        if a.get("e", 2) == 1: continue                                       # 单电子箭头成对出现，不逐根推断
        if isinstance(f, (list, tuple)):
            D[key(*f)] -= 1
            if isinstance(t, (list, tuple)): D[key(*t)] += 1
            elif t not in f: D[key(f[1], t)] += 1
        else:
            if isinstance(t, (list, tuple)):
                o = t[1] if t[0] == f else t[0] if t[1] == f else None
                if o is None: guard.issue(f"弯箭头从 {S.name(f)} 指向 {t[0]}—{t[1]} 键，但 {f} 不在这根键上"); continue
                D[key(f, o)] += 1
            else: D[key(f, t)] += 1
    return {k: v for k, v in D.items() if v}


def counts(S):
    c = collections.Counter(); q = 0
    for it in S.items:
        for a in Chem.AddHs(it["mol"]).GetAtoms(): c[a.GetSymbol()] += 1
        q += Chem.GetFormalCharge(it["mol"])
    return c, q


def fm(c): return "".join(f"{e}{n if n > 1 else ''}" for e, n in sorted(c.items(), key=lambda x: (x[0] != "C", x[0] != "H", x[0])) if n)


def check(S, T, k, extra):
    """S → T：守恒与弯箭头一致性。"""
    out = []; arrows = S.st.get("arrows", [])
    for a in arrows:                                                           # 出发点要有电子，受进攻的原子不能超过八电子
        f, t = a["from"], a["to"]
        if not isinstance(f, (list, tuple)):
            le = lone_e(S.atom(f)); rad = S.atom(f).GetNumRadicalElectrons()
            if a.get("e", 2) == 2 and le is not None and le < 2: guard.issue(f"第 {k + 1} 步：弯箭头从 {S.name(f)} 出发，但 {S.name(f)} 没有孤电子对。电子应从键出发，写 \"from\": [{f}, 邻原子]")
            if a.get("e", 2) == 1 and not rad and (le or 0) < 1: guard.issue(f"第 {k + 1} 步：鱼钩箭头从 {S.name(f)} 出发，但它没有未成对电子")
        if isinstance(f, (list, tuple)) and order(S.items[S.where[f[0]][0]]["mol"], S.where[f[0]][1], S.where[f[1]][1]) == 0: guard.issue(f"第 {k + 1} 步：弯箭头从 {f[0]}—{f[1]} 键出发，但这两个原子之间没有键")
        tgt = t if not isinstance(t, (list, tuple)) else None
        if tgt is not None and not (isinstance(f, (list, tuple)) and tgt in f):
            at = S.atom(tgt); sh = shell(at); full = 2 if at.GetSymbol() == "H" else 8
            freed = any(isinstance(b["from"], (list, tuple)) and tgt in b["from"] for b in arrows)
            if sh is not None and sh >= full and not freed and at.GetSymbol() in ("H", "C", "N", "O", "B", "F"):
                guard.issue(f"第 {k + 1} 步：{S.name(tgt)} 已满{'两' if full == 2 else '八'}电子，受进攻时须同时有一根箭头把 {S.name(tgt)} 的一对成键电子移走（如 \"from\": [{tgt}, 邻原子]）")
    if T is None: return out
    (c1, q1), (c2, q2) = counts(S), counts(T)
    from chemcheck import parse as P, norm
    for w, sgn in (("加", 1), ("减", -1)):
        for x in (extra.get(w) or []):
            d, ch = P(norm(str(x)))[0], 0
            for e, n in d.items(): (c1 if sgn == 1 else c2)[e] += int(n)
            m = re.search(r"\^\{?(\d*)([+−-])", str(x)) or re.search(r"(\d*)([+−-])$", str(x))
            if m: ch = int(m[1] or 1) * (1 if m[2] == "+" else -1); q1, q2 = (q1 + ch, q2) if sgn == 1 else (q1, q2 + ch)
    if c1 != c2: guard.issue(f"第 {k + 1} 步原子不守恒：左边 {fm(c1)}，右边 {fm(c2)}。省略的物质在这一步写 \"加\":[…] 或 \"减\":[…]")
    if q1 != q2: guard.issue(f"第 {k + 1} 步电荷不守恒：左边 {q1:+d}，右边 {q2:+d}")
    want = implied(S, arrows); both = [n for n in S.where if n in T.where]
    got = {}
    for i, x in enumerate(both):
        for y in both[i + 1:]:
            ox = order(S.items[S.where[x][0]]["mol"], S.where[x][1], S.where[y][1]) if S.where[x][0] == S.where[y][0] else 0
            oy = order(T.items[T.where[x][0]]["mol"], T.where[x][1], T.where[y][1]) if T.where[x][0] == T.where[y][0] else 0
            if ox != oy: got[tuple(sorted((x, y)))] = oy - ox
    KIND = {1: "单键", 2: "双键", 3: "三键"}
    def say(p, d):
        o = order_of(S, p); n = o + d; w = f"{S.name(p[0])}—{S.name(p[1])}"
        return f"{w} 成键" if o == 0 else f"{w} 断开" if n == 0 else f"{w} 由{KIND.get(o, o)}变为{KIND.get(n, n)}"
    for p in sorted(set(want) | set(got)):
        if any(x not in both for x in p): continue
        if want.get(p, 0) != got.get(p, 0):
            if p in want and p not in got: guard.issue(f"第 {k + 1} 步：弯箭头表示 {say(p, want[p])}，下一状态里这根键没有变化")
            elif p in got and p not in want: guard.issue(f"第 {k + 1} 步：下一状态里 {say(p, got[p])}，但没有对应的弯箭头")
            else: guard.issue(f"第 {k + 1} 步：{S.name(p[0])}—{S.name(p[1])} 按弯箭头键级变化 {want[p]:+d}，下一状态里变化 {got[p]:+d}")
        else: out.append(say(p, want[p]))
    return out


def order_of(S, p):
    if S.where[p[0]][0] != S.where[p[1]][0]: return 0
    return order(S.items[S.where[p[0]][0]]["mol"], S.where[p[0]][1], S.where[p[1]][1])


def draw_mechanism(spec, out):
    cv = Canvas(); fs = spec.get("fontsize", 9.5); gap = spec.get("gap", 8); info = []
    states = [State(st, k) for k, st in enumerate(spec["states"])]
    steps = spec.get("steps", []); per = spec.get("per_row", len(states))
    x, y, rowh = 0, 0, 0; rows = []
    for k, S in enumerate(states):
        if k and k % per == 0: rows.append(rowh); y -= rowh + 26; x = 0; rowh = 0
        if k:                                                                      # 状态之间的反应箭头
            st = steps[k - 1] if k - 1 < len(steps) else {}
            L = st.get("arrow", []); L = L if isinstance(L, list) else [L]; B = st.get("below", []); B = B if isinstance(B, list) else [B]
            w = max([text_size(s, fs)[0] for s in L + B if s] + [0]) + 14; w = max(w, st.get("len", 34))
            cv.arrow((x, y), (x + w, y), dbl=bool(st.get("rev")))
            for i, s in enumerate(reversed(L)): cv.text(x + w / 2, y + 3.5 + i * fs * 1.3, s, fs, va="bottom")
            for i, s in enumerate(B): cv.text(x + w / 2, y - 4 - i * fs * 1.3, s, fs, va="top")
            x += w + gap
        top = 0; bot = 0
        for j, it in enumerate(S.items):
            if j:
                pw = text_size("+", fs + 3)[0]; cv.text(x + pw / 2, y, "+", fs + 3); x += pw + gap
            it["c"] = np.array([x + it["w"] / 2, y]); put(cv, it["pic"]["a"], x + it["w"] / 2, y, it["w"], it["h"], it["pic"])
            if it["it"].get("label"): cv.text(x + it["w"] / 2, y - it["h"] / 2 - 4, it["it"]["label"], fs, va="top")
            x += it["w"] + gap; top = max(top, it["h"] / 2); bot = max(bot, it["h"] / 2 + (fs * 1.4 + 4 if it["it"].get("label") else 0))
        if S.st.get("label"):
            xs = [it["c"][0] - it["w"] / 2 for it in S.items] + [it["c"][0] + it["w"] / 2 for it in S.items]
            cv.text((min(xs) + max(xs)) / 2, y - bot - 4, S.st["label"], fs, va="top"); bot += fs * 1.4 + 4
        rowh = max(rowh, top + bot + 12)
        lpd = {}
        for a in S.st.get("arrows", []):
            if "from" not in a or "to" not in a: raise ValueError(f"第 {k + 1} 个状态的弯箭头要写 from 和 to")
            for v in ([a["from"]] if not isinstance(a["from"], (list, tuple)) else a["from"]) + ([a["to"]] if not isinstance(a["to"], (list, tuple)) else a["to"]): S.atom(v)
            P, sg, v = geometry(S, a)
            if v is not None: lpd.setdefault(a["from"], v)
            draw_curve(cv, P, a.get("e", 2), sg); S.drawn += list(bez(P, 16))
        for n in S.st.get("lp", []): S.atom(n); dots(cv, S, n, lpd.get(n))
    for k, S in enumerate(states):
        T = states[k + 1] if k + 1 < len(states) else None
        ch = check(S, T, k, steps[k] if k < len(steps) else {})
        if T is not None: info.append(f"第 {k + 1} 步：" + ("；".join(ch) if ch else "没有画弯箭头" if not S.st.get("arrows") else "—"))
    return cv.save(out), info
