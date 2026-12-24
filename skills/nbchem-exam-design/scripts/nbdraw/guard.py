"""防错层：纯文本自动排上下标、说明书字段跟踪、出图前的重叠检查与自动避让。"""
import difflib, math, re
import numpy as np

ISSUES, NOTES = [], []          # ISSUES 必须处理；NOTES 供参考


def issue(s):
    if s not in ISSUES: ISSUES.append(s)


def note(s):
    if s not in NOTES: NOTES.append(s)


# ---------- 一、自动排版：调用者写 H2SO4、Fe3+、mol·L-1 也能得到规范上下标 ----------
ELS = set("H D He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Th U Pu".split())
PSEUDO = {"M", "X", "A", "R"}
SIMPLE = {"H2", "D2", "O2", "N2", "F2", "Cl2", "Br2", "I2", "O3", "S8", "S2", "P4", "C60", "C70", "Li2", "Na2", "K2"} - {"K2", "Li2", "Na2", "S2"}
ANIONS = {"OH", "Cl", "Br", "I", "F", "CN", "SCN", "HS", "H", "CH3COO", "HCOO"}
NOT_FORMULA = {"SN2", "SN1", "PC", "UV", "IR", "NO", "PS"} - {"NO"}
SUBS, SUPS = "₀₁₂₃₄₅₆₇₈₉₊₋ₙₓ", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿˣ"; PLAIN = "0123456789+−nx"
_PART = re.compile(r"([A-Z][a-z]?)(\d*)|([\(\[])|([\)\]])(\d*)")


def _formula(core):
    """化学式主体（不含系数、结晶水、电荷）→ (带下标文本, 元素集合, 是否含数字, 末尾数字)；不是化学式返回 None。"""
    i, out, els, digits, tail, depth, natom = 0, "", [], False, "", 0, 0
    while i < len(core):
        m = _PART.match(core, i)
        if not m: return None
        el, n, op, cl, n2 = m.groups()
        if el:
            if el not in ELS and el not in PSEUDO:
                if len(el) == 2 and el[0] in ELS | PSEUDO: el, n = el[0], ""; return None      # 小写字母不是元素的一部分
                return None
            els.append(el); natom += 1; out += el; tail = n
        elif op: depth += 1; out += op; i = m.end(); tail = ""; continue
        else: depth -= 1; out += cl; tail = n2
        d = n if el else n2
        if d:
            if d[0] == "0" or d == "1": return None
            digits = True; out += "_{%s}" % d
        i = m.end()
    return (out, els, digits, tail) if depth == 0 else None


def _token(t, nxt):
    """单个词 → 带标记文本；认不出就原样返回。nxt 是后面紧跟的字符。"""
    if re.fullmatch(r"\d*e[-−]", t): return t[:-1] + "^{−}"
    if t in NOT_FORMULA: return t
    m = re.fullmatch(r"(\d*)(.*?)((?:[·•]\d*[A-Z][A-Za-z0-9\(\)]*)*)(\d*)([+\-−]?)", t)
    co, core, hyd, dg, sg = m.groups()
    if not core: return t
    if not sg: core += dg; dg = ""
    cjk = bool(nxt) and ord(nxt) >= 0x2E80
    x = re.fullmatch(r"(NO|SO)x", core)
    if x: return f"{co}{x[1]}_{{<i>x</i>}}{sg}"
    f = _formula(core)
    if not f: return t
    out, els, digits, tail = f; kinds = set(els); mono = len(els) == 1 and core[-1] not in ")]"; charge = ""
    if sg:
        s = "−" if sg in "-−" else "+"
        if dg:
            if core[-1] in ")]": charge = dg + s if core[-1] == "]" or len(dg) == 1 and "[" in core else None
            elif mono: charge = dg + s
            elif len(dg) >= 2: out += "_{%s}" % dg[:-1]; charge = dg[-1] + s; digits = True
            else: out += "_{%s}" % dg; charge = s; digits = True
            if charge is None: out += "_{%s}" % dg; charge = s; digits = True
            if charge[:1] == "1": return t
        elif s == "−" and not (core in ANIONS or digits or kinds & {"X"} or len(kinds) >= 2 and not cjk): return t       # “Al-空气电池”的连字符不是负号
        else: charge = s
    elif not hyd and not (digits and (len(kinds - PSEUDO) >= 2 or core in SIMPLE or "H" in kinds and len(kinds) >= 2)): return t
    if kinds <= PSEUDO and not charge: return t
    if hyd:
        parts = [re.fullmatch(r"(\d*)(.+)", p).groups() for p in re.split("[·•]", hyd)[1:]]; fs = [_formula(p[1]) for p in parts]
        if not all(fs): return t
        out += "".join("·" + p[0] + g[0] for p, g in zip(parts, fs))
    return co + out + ("^{%s}" % charge if charge else "")


_WORD = re.compile(r"[A-Za-z0-9\(\)\[\]·•+\-−]+")
_UNIT = re.compile(r"(?:(?<=[·./])|(?<![A-Za-z]))(mol|min|kPa|Pa|kJ|mA|cm|nm|dm|L|g|s|h|m|K|J|A|V|C|S)[-−]([123])(?![0-9A-Za-z])")
_CONST = re.compile(r"(?<![A-Za-z>])(p?)(K)(sp|w|p|c|a[123]?|b[123]?|h[123]?)(?![A-Za-z0-9])")


def _plain(s):
    s = re.sub(r"mol\.(?=L|K|g|c)", "mol·", s)
    s = _UNIT.sub(lambda m: m[0] if len(m[1]) == 1 and (m.start() == 0 or m.string[m.start() - 1] not in "·./") else m[1] + "^{−%s}" % m[2], s)
    s = re.sub(r"(?<![A-Za-z])(cm|dm|nm|mm)([23])(?![0-9A-Za-z])", r"\1^{\2}", s)
    s = _CONST.sub(lambda m: m[1] + "<i>K</i>_{%s}" % m[3], s)
    s = re.sub(r"(?<![A-Za-z>])(E)(a[12]?)(?![A-Za-z0-9])", r"<i>E</i>_{\2}", s); s = re.sub(r"Δ([HSGE])(?![A-Za-z<])", r"Δ<i>\1</i>", s)
    out, i = "", 0
    for seg in re.split(r"(ce\{(?:[^{}]|\{[^{}]*\})*\}|_\{[^}]*\}|\^\{[^}]*\}|</?[ib]>)", s):
        if not seg or seg[:2] in ("_{", "^{") or seg[0] == "<" or seg[:3] == "ce{": out += seg; i += len(seg); continue
        def word(m, seg=seg, base=i):
            w, tail = m[0], s[base + m.end():base + m.end() + 1]; lead = s[base + m.start() - 1:base + m.start()] if base + m.start() else ""
            if tail in ("_", "^") and re.search(r"[A-Za-z\)\]]$", w) and not re.search(r"\d", w): return w
            bits = re.split(r"((?<=[A-Za-z0-9\)\]])[+\-](?=\d*[A-Z\[\(]))", w)      # H2+O2、PbO2-Pb 里的符号是连接号
            if len(bits) > 1: return "".join(b if b in "+-" else _wrap(b, bits[k + 1][:1] if k + 1 < len(bits) else tail) for k, b in enumerate(bits))
            return _wrap(w, tail)
        out += _WORD.sub(word, seg); i += len(seg)
    return out


def _wrap(w, tail):
    """去掉词两端不成对的括号再识别。"""
    a = b = ""
    m = re.match(r"[+\-−](?=\d*e[-−]$|\d+[A-Z]|[A-Z])", w)
    if m: return ("−" if w[0] in "-−" else "+") + _wrap(w[1:], tail)      # 箭头上写 +e-、-2e-、+H2O
    while w and w[0] in "([" and w.count(w[0]) > w.count({"(": ")", "[": "]"}[w[0]]): a += w[0]; w = w[1:]
    while w and w[-1] in ")]" and w.count(w[-1]) > w.count({")": "(", "]": "["}[w[-1]]): b = w[-1] + b; w = w[:-1]
    m = re.fullmatch(r"(.+[A-Za-z0-9\)\]+\-−])\((g|l|s|aq)\)", w)
    if m: return a + _token(m[1], "(") + f"({m[2]})" + b
    if tail == "*" and w[-1:] == "+": return a + _token(w[:-1], "+") + "+" + b
    if len(w) > 2 and w[0] == "(" and w[-1] == ")" and w[1:-1].count("(") == 0: return a + "(" + _token(w[1:-1], ")") + ")" + b
    return a + (_token(w, (b or tail)[:1]) if w else "") + b


def autofmt(s):
    """已带 _{}、^{}、ce{} 标记的部分不动，只补没写标记的。整串以 \\raw 开头则完全不处理。"""
    s = str(s)
    if s.startswith("\\raw"): return s[4:]
    s = re.sub("[%s]+" % SUBS, lambda m: "_{%s}" % "".join(PLAIN[SUBS.index(c)] for c in m[0]), s)
    s = re.sub("[%s]+" % SUPS, lambda m: "^{%s}" % "".join(PLAIN[SUPS.index(c)] for c in m[0]), s)
    s = re.sub(r"([_^])\{([^}]*)\}", lambda m: "%s{%s}" % (m[1], re.sub(r"(?<![A-Za-z])-|-(?=$)", "−", m[2])), s)
    return _plain(s)


def axis_title(s):
    """坐标轴标题：物理量单字母自动斜体，如 V/mL、t/min、c/(mol/L)。"""
    return re.sub(r"^([A-Za-zηφδαρλ])(?=\s*/)", r"<i>\1</i>", str(s))


# ---------- 二、字段跟踪：写错的字段名会被指出来 ----------
class Spec(dict):
    """记录哪些字段被读过；没被读过的字段就是没有起作用的字段。"""

    def __init__(self, d=(), path=""):
        super().__init__(); self.path, self.used, self.asked = path, set(), set()
        for k, v in dict(d).items(): super().__setitem__(k, wrap(v, f"{path}.{k}" if path else str(k)))

    def _hit(self, k): self.used.add(k); self.asked.add(k)
    def __getitem__(self, k): self._hit(k); return super().__getitem__(k)
    def get(self, k, d=None): self._hit(k); return super().get(k, d)
    def __contains__(self, k): self._hit(k); return super().__contains__(k)
    def setdefault(self, k, d=None): self._hit(k); return super().setdefault(k, d)
    def pop(self, k, *d): self._hit(k); return super().pop(k, *d)
    def __setitem__(self, k, v): self.used.add(k); super().__setitem__(k, v)      # 程序内部写入的字段不算用户写错
    def __iter__(self): return iter(list(super().keys()))          # 让 {**spec} 逐项读取
    def items(self): self.used |= set(super().keys()); return super().items()

    def merged(self, **base):
        """默认值 + 自身，且继续由原对象记账。"""
        n = Spec(); n.path, n.used, n.asked = self.path, self.used, self.asked
        for k, v in base.items(): dict.__setitem__(n, k, v)
        for k in super().keys(): dict.__setitem__(n, k, super().__getitem__(k))
        return n


def wrap(v, path=""):
    if isinstance(v, Spec): return v
    if isinstance(v, dict): return Spec(v, path)
    if isinstance(v, list): return [wrap(x, f"{path}[{i}]") for i, x in enumerate(v)]
    return v


COMMON_KEYS = {"type", "说明", "备注", "comment", "_", "caption", "dpi", "fontsize", "故意", "图名"}


def unused(v):
    """返回没起作用的字段及最像的正确字段。"""
    out = []
    if isinstance(v, list):
        for x in v: out += unused(x)
    elif isinstance(v, Spec):
        for k in dict.keys(v):
            if k not in v.used and k not in COMMON_KEYS:
                near = difflib.get_close_matches(str(k), [str(a) for a in v.asked - set(dict.keys(v))], 1, .55); w = f"字段“{k}”没有起作用（位置：{v.path or '最外层'}）"
                out.append(w + (f"，是不是想写“{near[0]}”？" if near else f"；这里能用的字段有：{'、'.join(sorted(str(a) for a in v.asked - set(dict.keys(v))))[:160]}"))
            elif k in v.used: out += unused(dict.__getitem__(v, k))
    return out


# ---------- 三、重叠检查与避让 ----------
def _strokes(fig, r):
    """画面上所有可见线条（折线坐标，磅）。淡色装饰线（线宽 < 0.6）与标了 _deco 的不算。"""
    from matplotlib.patches import FancyArrowPatch
    k, S = 72 / fig.dpi, []
    def add(P, lw, closed=False, clip=None, owner=None):
        P = np.asarray(P, float) * k
        if len(P) > 1: S.append((P, lw, clip, owner))
    for ax in fig.axes:
        bb = ax.get_window_extent(r); clip = (bb.x0 * k, bb.y0 * k, bb.x1 * k, bb.y1 * k)
        for l in ax.lines:
            if l.get_visible() and l.get_linestyle() not in ("None", " ", "") and l.get_linewidth() >= .6 and not getattr(l, "_deco", 0):
                add(l.get_transform().transform(np.c_[l.get_xdata(), l.get_ydata()].astype(float)), l.get_linewidth(), clip=clip if l.get_clip_on() else None, owner=l)
        for l in ax.lines:  # 数据点标记与误差线的短横
            m, z = l.get_marker(), l.get_markersize() / 2 / k
            if l.get_visible() and m not in (None, "None", " ", "") and not getattr(l, "_deco", 0):
                for x, y in l.get_transform().transform(np.c_[l.get_xdata(), l.get_ydata()].astype(float)):
                    if np.isfinite((x, y)).all(): add([(x - z, y), (x + z, y)], 1, clip=clip, owner=l); m == "_" or add([(x, y - z), (x, y + z)], 1, clip=clip, owner=l)
        for c in ax.collections:  # 误差线的竖线
            if hasattr(c, "get_segments") and c.get_visible():
                for g in c.get_segments(): add(c.get_transform().transform(g), 1, clip=clip, owner=c)
        for p in list(ax.patches) + [t.arrow_patch for t in ax.texts if getattr(t, "arrow_patch", None)]:
            if getattr(p, "_txt", 0) or getattr(p, "_deco", 0) or not p.get_visible() or not p.get_linewidth() or p.get_linewidth() < .6: continue
            if isinstance(p, FancyArrowPatch):
                try: q = p._get_path_in_displaycoord()[0]
                except Exception: continue
                for q in (q if isinstance(q, (list, tuple)) else [q]):
                    for g in q.to_polygons(closed_only=False): add(g, p.get_linewidth(), owner=p)
            elif p.get_edgecolor()[3] > 0:
                for g in p.get_path().transformed(p.get_transform()).to_polygons(closed_only=False): add(g, p.get_linewidth(), owner=p)
        if ax.axison:
            for s in ax.spines.values():
                if s.get_visible():
                    for g in s.get_path().transformed(s.get_transform()).to_polygons(closed_only=False): add(g, s.get_linewidth(), owner=s)
    return S


def _hits(P, b):
    """折线 P 与矩形 b 是否相交（Liang–Barsky，向量化）。"""
    a, d = P[:-1], P[1:] - P[:-1]; t0, t1 = np.zeros(len(a)), np.ones(len(a)); ok = np.ones(len(a), bool)
    for p, q in ((-d[:, 0], a[:, 0] - b[0]), (d[:, 0], b[2] - a[:, 0]), (-d[:, 1], a[:, 1] - b[1]), (d[:, 1], b[3] - a[:, 1])):
        with np.errstate(divide="ignore", invalid="ignore"): t = q / p
        ok &= ~((np.abs(p) < 1e-9) & (q < 0)); t0 = np.where(p < -1e-9, np.maximum(t0, t), t0); t1 = np.where(p > 1e-9, np.minimum(t1, t), t1)
    return bool(np.any(ok & (t0 <= t1)))


def _box(t, fig, r):
    k = 72 / fig.dpi; e = [p.get_transform().transform_path(p.get_path()).get_extents() for p in t["patches"]]
    return (min(b.x0 for b in e) * k, min(b.y0 for b in e) * k, max(b.x1 for b in e) * k, max(b.y1 for b in e) * k)


def _name(s): return re.sub(r"</?[ib]>|[_^]\{|ce\{|\}|\\raw", "", str(s)).replace("\n", "")[:18]


def settle(fig, where=""):
    """检查文字压线、文字相叠；能挪开的小幅挪开，挪不开的记入 ISSUES。"""
    T = [t for t in getattr(fig, "_texts_nb", []) if t["patches"]]
    if not T: return
    fig.canvas.draw(); r = fig.canvas.get_renderer(); S = _strokes(fig, r); B = [_box(t, fig, r) for t in T]
    def lines(i, b, m=.5):
        q = (b[0] + m, b[1] + m, b[2] - m, b[3] - m)
        for P, lw, clip, owner in S:
            if T[i]["over"] is True or T[i]["over"] is not None and owner is T[i]["over"]: continue
            c = q if clip is None else (max(q[0], clip[0]), max(q[1], clip[1]), min(q[2], clip[2]), min(q[3], clip[3]))
            if c[0] < c[2] and c[1] < c[3] and P[:, 0].min() < c[2] and P[:, 0].max() > c[0] and P[:, 1].min() < c[3] and P[:, 1].max() > c[1] and _hits(P, c): return True
        return False
    def texts(i, b, m=.4): return [j for j, a in enumerate(B) if j != i and min(a[2], b[2]) - max(a[0], b[0]) > m and min(a[3], b[3]) - max(a[1], b[1]) > m]
    k0 = 72 / fig.dpi; H = [p.get_window_extent(r) for ax in fig.axes for p in ax.patches if p.get_hatch() and not getattr(p, "_txt", 0) and not getattr(p, "_deco", 0)]; H = [(h.x0 * k0, h.y0 * k0, h.x1 * k0, h.y1 * k0) for h in H]; plain = lines
    def lines(i, b, m=.5): return plain(i, b, m) or not T[i]["bg"] and any(min(h[2], b[2]) - max(h[0], b[0]) > 1 and min(h[3], b[3]) - max(h[1], b[1]) > 1 for h in H)
    order = sorted(range(len(T)), key=lambda i: (B[i][2] - B[i][0]) * (B[i][3] - B[i][1]))
    for i in order:
        if not (lines(i, B[i]) or texts(i, B[i])): continue
        done = False
        if not T[i]["fixed"]:
            # 先找四周留出 1.5 磅空白的位置；实在没有，再退到“刚好不压”
            for gap, d in [(-1.5, d) for d in (2, 3, 4.5, 6, 8, 10, 12.5, 15)] + [(None, d) for d in (2, 3, 4.5, 6, 8, 10, 12.5, 15, 18, 22)]:
                for a in (90, 270, 0, 180, 45, 135, 225, 315, 67.5, 112.5, 247.5, 292.5):
                    dx, dy = d * math.cos(math.radians(a)), d * math.sin(math.radians(a)); b = (B[i][0] + dx, B[i][1] + dy, B[i][2] + dx, B[i][3] + dy); c = T[i]["inside"]
                    if c is not None:
                        e = c.get_window_extent(r); k = 72 / fig.dpi; o = B[i]
                        if any((o0 - e0 * k) * s >= 0 > (b0 - e0 * k - 1.5 * s) * s for o0, b0, e0, s in ((o[0], b[0], e.x0, 1), (o[1], b[1], e.y0, 1), (o[2], b[2], e.x1, -1), (o[3], b[3], e.y1, -1))): continue
                    if not lines(i, b, .5 if gap is None else gap) and not texts(i, b, .4 if gap is None else gap): done = True; break
                if done: break
        if done: T[i]["shift"].translate(dx, dy); B[i] = b
        else:
            j = texts(i, B[i]); issue(f"文字“{_name(T[i]['s'])}”" + (f"与文字“{_name(T[j[0]]['s'])}”重叠" if j else "压在线条上") + "，请缩短文字、换位置或加大图幅")
    return B
