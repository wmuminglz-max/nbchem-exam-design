#!/usr/bin/env python3
"""化学科学性核查工具（仅用标准库）。
  python chemcheck.py mass "CuSO4·5H2O" "K3[Fe(CN)6]"          # 摩尔质量（高考常用近似值；加 --precise 用精确值）
  python chemcheck.py eq "2H2+O2=2H2O2" "MnO4^-+5Fe^2++8H^+=Mn^2++5Fe^3++4H2O"   # 核对原子与电荷守恒，不平则给出配平
  python chemcheck.py scan 试卷.docx|.md|.txt                    # 扫描全文中的方程式逐个核对
  python chemcheck.py thermo --dH -571.6 --dS -326.7 [--T 298]   # ΔG、K、转折温度（ΔH: kJ/mol, ΔS: J/(mol·K)）
  python chemcheck.py ph '{"components":[{"c":0.1,"pKa":[1.25,4.27],"H":1}],"Na":0.1}'  # 任意弱酸(盐)混合溶液 pH 与型体分布
  python chemcheck.py dist --pKa 6.35 10.33 --pH 7.4             # 分布系数
  python chemcheck.py round "K1*K2/10**(-2*pH)" K1=6.9e-3 K2=6.2e-8 pH=4.69 --is 1
                                                                 # 双路复算：代入题给修约值，与精确结论（--is 可写数或式子）比，看等号、大小会不会变
ph 的约定：每个 component 是一族共轭酸碱，c 为总浓度，pKa 为逐级值，z0 为最高质子化型体的电荷（默认 0，铵根等填 1）；
Na/K/Cl/NO3 等强离子浓度直接写在顶层，电荷自动判断；其他强离子用 "strong":[[浓度,电荷],...]。"""
import argparse, json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nbenv
from fractions import Fraction
from functools import reduce

APPROX = dict(D=2, H=1, He=4, Li=7, Be=9, B=11, C=12, N=14, O=16, F=19, Ne=20, Na=23, Mg=24, Al=27, Si=28, P=31, S=32, Cl=35.5, Ar=40, K=39, Ca=40, Ti=48, V=51, Cr=52, Mn=55, Fe=56, Co=59, Ni=59, Cu=64, Zn=65, As=75, Se=79, Br=80, Rb=85.5, Sr=88, Zr=91, Mo=96, Pd=106, Ag=108, Cd=112, Sn=119, Sb=122, I=127, Cs=133, Ba=137, La=139, Ce=140, W=184, Pt=195, Au=197, Hg=201, Pb=207, Bi=209)
EXACT = dict(D=2.014102, H=1.008, He=4.0026, Li=6.94, Be=9.0122, B=10.81, C=12.011, N=14.007, O=15.999, F=18.998, Ne=20.180, Na=22.990, Mg=24.305, Al=26.982, Si=28.085, P=30.974, S=32.06, Cl=35.45, Ar=39.95, K=39.098, Ca=40.078, Sc=44.956, Ti=47.867, V=50.942, Cr=51.996, Mn=54.938, Fe=55.845, Co=58.933, Ni=58.693, Cu=63.546, Zn=65.38, Ga=69.723, Ge=72.630, As=74.922, Se=78.971, Br=79.904, Kr=83.798, Rb=85.468, Sr=87.62, Y=88.906, Zr=91.224, Nb=92.906, Mo=95.95, Tc=98, Ru=101.07, Rh=102.91, Pd=106.42, Ag=107.87, Cd=112.41, In=114.82, Sn=118.71, Sb=121.76, Te=127.60, I=126.90, Xe=131.29, Cs=132.91, Ba=137.33, La=138.91, Ce=140.12, Pr=140.91, Nd=144.24, Sm=150.36, Eu=151.96, Gd=157.25, Tb=158.93, Dy=162.50, Ho=164.93, Er=167.26, Tm=168.93, Yb=173.05, Lu=174.97, Hf=178.49, Ta=180.95, W=183.84, Re=186.21, Os=190.23, Ir=192.22, Pt=195.08, Au=196.97, Hg=200.59, Tl=204.38, Pb=207.2, Bi=208.98, Th=232.04, U=238.03)
SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉₊₋⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻−–", "0123456789+-0123456789+---")


def norm(f):
    """把各种写法统一：H_{2}O、H₂O、SO_{4}^{2-}、SO4²⁻、Fe3+（仅当含 ^ 或上标时视为电荷）。"""
    f = re.sub(r"([⁰¹²³⁴⁵⁶⁷⁸⁹]*[⁺⁻])", r"^\1", f).translate(SUB)
    f = re.sub(r"</?[a-z]+>", "", f)
    f = re.sub(r"_\{([^}]*)\}|_(\d+)", lambda m: m.group(1) or m.group(2), f)
    f = re.sub(r"\^\{([^}]*)\}", lambda m: "^" + m.group(1).strip(), f)
    f = re.sub(r"(?<=[\s}\])A-Za-z0-9])\s*(?<!\^)(?<!\^\d)-\s*(\d*)\s*e(?:\^-|-)?(?![a-z])", r"+~\1e^-", f)      # “−2e⁻” 写在左边
    f = re.sub(r"\((?:s|l|g|aq|ads|红褐色|蓝色)\)|（(?:s|l|g|aq)）|[↑↓]", "", f)
    return f.replace("（", "(").replace("）", ")").replace("【", "[").replace("】", "]").replace("•", "·").replace("∙", "·").replace("⋅", "·").replace(" ", "").strip("*")


def parse(f):
    """→ (原子计数, 电荷)；解析失败抛 ValueError。"""
    s = norm(f); q = 0
    m = re.search(r"\^(\d*)([+-])(\d*)$", s)
    if m: q = int(m.group(1) or m.group(3) or 1) * (1 if m.group(2) == "+" else -1); s = s[:m.start()]
    elif re.fullmatch(r"(.+?)([+-])", s) and not re.search(r"\d[+-]$", s): q = 1 if s[-1] == "+" else -1; s = s[:-1]
    elif re.search(r"\d[+-]$", s): raise ValueError(f"{f}：电荷写法有歧义，请用 ^ 标明，如 SO4^2-")
    if s == "e": return {}, q or -1
    tot = {}
    for part in s.split("·"):
        k = re.match(r"^(\d+)(?=[A-Z\[(])", part); mul = int(k.group(1)) if k else 1; part = part[k.end():] if k else part
        if not part or not mul: raise ValueError(f"{f}：化学式片段为空或系数为零")
        st = [{}]; brackets=[]; i = 0
        while i < len(part):
            c = part[i]
            if c in "([{": brackets.append(c); st.append({}); i += 1; continue
            if c in ")]}":
                m = re.match(r"\d+(\.\d+)?", part[i + 1:]); n = Fraction(m.group()) if m else 1; i += 1 + (m.end() if m else 0)
                if not brackets or brackets.pop() != {"}":"{","]":"[",")":"("}[c]:
                    raise ValueError(f"{f}：括号不匹配，检查 {c}")
                if not st[-1] or n<=0: raise ValueError(f"{f}：空括号或下标为零")
                top = st.pop()
                for e, v in top.items(): st[-1][e] = st[-1].get(e, 0) + v * n
                continue
            m = re.match(r"([A-Z][a-z]?)(\d+(?:\.\d+)?)?", part[i:])
            if m and m.group(1) not in EXACT and m.group(1) != "D" and len(m.group(1)) == 2: m = re.match(r"([A-Z])(\d+(?:\.\d+)?)?", part[i:])
            if not m or (m.group(1) not in EXACT and m.group(1) != "D"): raise ValueError(f"{f}：无法识别 “{part[i:]}”")
            if m.group(2) and not Fraction(m.group(2)): raise ValueError(f"{f}：下标为零")
            st[-1][m.group(1)] = st[-1].get(m.group(1), 0) + (Fraction(m.group(2)) if m.group(2) else 1); i += m.end()
        if len(st) != 1: raise ValueError(f"{f}：括号不匹配，缺少闭括号")
        for e, v in st[0].items(): tot[e] = tot.get(e, 0) + v * mul
    if not tot: raise ValueError(f"{f}：空化学式")
    return tot, q


def mass(f, precise=False):
    T = EXACT if precise else {**EXACT, **APPROX}
    return float(sum(T[e] * v for e, v in parse(f)[0].items()))


ARROW = r"(?:=+(?:\[[^\]]*\])?=*|⇌|⇋|→|⟶|⟷|➝|⇄|═+|-->|->)"


def split_side(s):
    s = norm(s); s = re.sub(r"\++", lambda m: m.group(), s)
    # “+” 是电荷还是分隔：紧跟在 ^数字 之后的第一个 +/- 是电荷
    out, cur, i = [], "", 0
    while i < len(s):
        if s[i] == "^":
            m = re.match(r"\^(\d*)([+-])(\d*)(?=\+|$|[^0-9])", s[i:])
            if m: cur += m.group(); i += m.end(); continue
        if s[i] == "+":
            if i + 1 == len(s) and cur: cur += "+"          # 末尾的 +：电荷
            elif i + 1 < len(s) and s[i + 1] == "+" and "^" not in cur: cur += "+"; out.append(cur); cur = ""; i += 2; continue
            else: out.append(cur); cur = ""
            i += 1; continue
        cur += s[i]; i += 1
    if cur: out.append(cur)
    res = []
    for t in out:
        t = t.strip()
        if not t: raise ValueError("存在空项")
        sg = -1 if t[0] == "~" else 1; t = t.lstrip("~")
        m = re.match(r"^(\d+/\d+|\d+\.\d+|\d+)(?=[A-Z\[(e])", t)
        if m and re.search(r"/0+$",m[1]): raise ValueError("计量系数分母不能为零")
        res.append((sg * (Fraction(m.group(1)) if m else Fraction(1)), t[m.end():] if m else t))
    return res


def check(eq):
    """返回 (是否守恒, 说明, 建议配平)"""
    P = re.split(ARROW, eq.replace("＝","=").replace("＋","+"))
    if len(P) != 2 or not all(p.strip() for p in P): raise ValueError("需要恰好一个等号/箭头")
    sides = [split_side(p) for p in P]; tot = []; sp = []
    for k, sd in enumerate(sides):
        t = {}
        for n, f in sd:
            if not n: raise ValueError("计量系数不能为零")
            a, q = parse(f); sp.append((f, a, q, 1 if k == 0 else -1))
            for e, v in list(a.items()) + [("电荷", q)]: t[e] = t.get(e, 0) + n * v
        tot.append(t)
    diff = {e: (tot[0].get(e, 0), tot[1].get(e, 0)) for e in {**tot[0], **tot[1]} if tot[0].get(e, 0) != tot[1].get(e, 0)}
    if not diff: return True, "守恒", None
    msg = "不守恒：" + "，".join(f"{e} 左{float(a):g}/右{float(b):g}" for e, (a, b) in diff.items())
    return False, msg, balance(sp, sides)


def balance(sp, sides):
    els = sorted({e for _, a, _, _ in sp for e in a}); M = [[Fraction(a.get(e, 0)) * s for _, a, _, s in sp] for e in els] + [[Fraction(q * s) for _, _, q, s in sp]]; n = len(sp); piv = []; r = 0
    for c in range(n):
        p = next((i for i in range(r, len(M)) if M[i][c] != 0), None)
        if p is None: continue
        M[r], M[p] = M[p], M[r]; M[r] = [x / M[r][c] for x in M[r]]
        for i in range(len(M)):
            if i != r and M[i][c] != 0: M[i] = [x - M[i][c] * y for x, y in zip(M[i], M[r])]
        piv.append(c); r += 1
    free = [c for c in range(n) if c not in piv]
    if len(free) == 0: return "按现有物种无法配平：可能漏写物质，或化学式/电荷有误"
    if len(free) > 1: return f"有 {len(free)} 个自由度（配平不唯一），请由电子转移关系确定"
    v = [Fraction(0)] * n; v[free[0]] = Fraction(1)
    for i, c in enumerate(piv): v[c] = -M[i][free[0]]
    if any(x <= 0 for x in v): return "按现有物种无法得到正系数：物质可能写反了一侧或有缺漏"
    L = reduce(lambda a, b: a * b // math.gcd(a, b), [x.denominator for x in v]); v = [int(x * L) for x in v]; g = reduce(math.gcd, v); v = [x // g for x in v]; k = len(sides[0])
    j = lambda idx: " + ".join((str(v[i]) if v[i] != 1 else "") + sp[i][0] for i in idx)
    return j(range(k)) + " = " + j(range(k, n))


SPECIES = r"(?:\d+(?:/\d+)?\s*)?(?:[\[(]*[A-Z][A-Za-z0-9\[\]()·•_{}^+\-−₀-₉⁰¹²³⁴-⁹⁺⁻⁰.]*|(?:\d*e(?:\^\{?[-−]\}?|⁻|-)))(?:\((?:s|l|g|aq)\)|（(?:s|l|g|aq)）)?[↑↓]?"
JOIN = r"(?:\s*(?:[+＋]|[-–−](?=\s*\d*\s*e))\s*"
EQ_RE = re.compile(SPECIES + JOIN + SPECIES + r")*\s*" + ARROW + r"\s*" + SPECIES + JOIN + SPECIES + r")*")
BOND = re.compile(r"((?:C(?:H(?:_\{[123]\}|[123])?)?|(?<![A-Za-z])O|(?<![A-Za-z])(?:HO)?N|(?<![A-Za-z])S|(?<![A-Za-z])Se|(?<![A-Za-z])Te|(?<![A-Za-z])P))\s*[=＝]\s*(?=(?:C|O|N|S)(?![a-z]))")


def scan(text):
    """→ (可核对的方程式, 无法解析的)。C=O 等双键、A→B 之类的转化关系会被略过。"""
    rows, skip = [], []
    text = re.sub(r"([_^]\{)\s*([^{}]*?)\s*\}", r"\1\2}", text)
    for ln, line in enumerate(text.split("\n"), 1):
        line = re.sub(r"[(（]\s*\d+(?:\.\d)?\s*分[^)）]*[)）]|(?<![A-Za-z\d}\])])\(\d{1,2}\)|(?:反应|步骤|方程式|过程)\s*\d+(?=\s)", "，", line)      # 去掉“(4分)”和小题号“(1)”
        line = re.sub(r"([=→⇌])\[[^\]]*\]\1",r"\1",re.sub(r"ce\{((?:[^{}]|\{[^}]*\})*)\}", r"\1", line.replace("＋","+").replace("＝","=")))
        # C=O、CH2=CH2 属于结构。CO2+C=CO 中的等号是唯一的反应分隔符。
        def bond(m):
            left=re.split(r"[，。；,;：:|]",line[:m.start()])[-1]
            right=re.split(r"[，。；,;：:|]",line[m.end():])[0]
            if ("+" in left+right and not re.search(ARROW,left+right)
                    and re.search(r"(?:^|[+\s])\d*$",left)
                    and re.match(r"(?:CO2?|O2?|N2?|SO[23])(?:\s|[+↑↓]|$|[^a-zA-Z0-9])",right)):
                return m.group()
            return m.group(1)
        line=BOND.sub(bond,line)
        found=False
        for m in EQ_RE.finditer(line):
            s = m.group().strip().rstrip("，。；,;.")
            if "···" in s or line[:m.start()].endswith("p") or re.search(r"(?<![A-Za-z])(pH|K[aspwbh]?|Ka|Kb|Ksp|T|V|M|N_\{?A|ΔH|ΔS|ΔG)\s*=", s) or not re.search(r"[A-Z].*" + ARROW + ".*[A-Z]", s): continue
            sides = [x.strip() for x in re.split(ARROW, s) if x.strip()]
            if len(sides) == 2 and all(re.fullmatch(r"[A-Z](_\{?\d+\}?|\d)?", x) for x in sides): continue      # 路线代号 A→B
            found=True
            if re.search(r"[+\-–−·)\]]\s*$", line[:m.start()]) or re.match(r"\s*[+]\s*\S", line[m.end():]): skip.append((ln, s, "前后还有未能识别的项")); continue
            try:
                ok, msg, sug = check(s)
                single = all("+" not in re.sub(r"\^\{?\d*\+\}?", "", x) for x in sides)
                if not ok and single and re.search("→|⟶|->", s) and "按现有物种" in (sug or ""): skip.append((ln, s, "只写了主要物种的转化关系")); continue
                rows.append((ln, s, ok, msg, sug))
            except (ValueError,ZeroDivisionError) as e: skip.append((ln, s, str(e)))
        # 从剩余文字中剔除孤立的路线代号。不可吞掉有反应物加号的式子，也不跳过同一行的其他异常。
        rest=re.sub(r"(?<![A-Za-z0-9+])([A-Z])\s*(?:→|⟶|->)\s*([A-Z])(?![A-Za-z0-9+])","路线代号",re.sub(r"\s*([+])\s*",r"\1",line))
        if not found and re.search(ARROW,rest) and re.search(r"[A-Z].*[+⇌→]|[+⇌→].*[A-Z]",rest):
            if not re.search(r"(?:pH|Δ[HSG]|[KTV]|K[a-z]+)\s*=",rest):
                skip.append((ln,line.strip()[:150],"反应式不完整或含未知符号"))
    return rows, skip


# ---------- 溶液平衡 ----------
def alphas(pH, pKa):
    h = 10 ** -pH; K = [1.0]
    for p in pKa: K.append(K[-1] * 10 ** -p)
    n = len(pKa); t = [K[i] * h ** (n - i) for i in range(n + 1)]; s = sum(t); return [x / s for x in t]


POS = {"Na", "K", "Li"}; NEG = {"Cl", "NO3", "ClO4", "Br", "I"}


def solve_ph(sys_, pKw=14.0):
    def charge(pH):
        q = 10 ** -pH - 10 ** (pH - pKw)
        for k, v in sys_.items():
            if k in POS: q += v
            elif k in NEG: q -= v
        q += sum(c * z for c, z in sys_.get("strong", []))
        for a in sys_["components"]: q += a["c"] * sum((a.get("z0", 0) - i) * d for i, d in enumerate(alphas(pH, a["pKa"])))
        return q
    lo, hi = -2.0, 16.0
    for _ in range(100):
        m = (lo + hi) / 2
        if charge(m) > 0: lo = m
        else: hi = m
    pH = (lo + hi) / 2
    return pH, [[a["c"] * d for d in alphas(pH, a["pKa"])] for a in sys_["components"]]


def rounding(expr, given, target=None):
    """返回代入值、区间算术估计的上下界、目标值。整数视为准确值。"""
    import ast, operator as op
    F = {"lg": math.log10, "log10": math.log10, "ln": math.log, "sqrt": math.sqrt, "exp": math.exp, "abs": abs}; B = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv, ast.Pow: op.pow}
    def ev(n, v):
        if isinstance(n, ast.Expression): return ev(n.body, v)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return n.value
        if isinstance(n, ast.Name) and n.id in v: return v[n.id]
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)): return -ev(n.operand, v) if isinstance(n.op, ast.USub) else ev(n.operand, v)
        if isinstance(n, ast.BinOp) and type(n.op) in B: return B[type(n.op)](ev(n.left, v), ev(n.right, v))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in F and len(n.args) == 1: return F[n.func.id](ev(n.args[0], v))
        raise ValueError("式子里有不认识的部分：" + (n.id if isinstance(n, ast.Name) else type(n).__name__) + "（可用 + - * / **、lg ln sqrt exp，变量要给出数值）")
    val, half = {}, {}
    for g in given:
        k, t = (i.strip() for i in g.split("=", 1))
        if k in val or not k.isidentifier(): raise ValueError("变量名重复或不合法")
        if not math.isfinite(float(t)): raise ValueError("不能使用非有限数")
        val[k] = float(t); m = re.match(r"[+-]?\d*(?:\.(\d*))?(?:[eE]([+-]?\d+))?$", t.strip()); d = m.group(1) if m else None
        half[k] = 0 if d is None else .5 * 10 ** (int(m.group(2) or 0) - len(d))
    def tree(expression):
        return ast.parse(expression.replace("^","**").replace("−","-").replace("²","**2"), mode="eval")
    T=tree(expr)
    # 逐节点做区间运算。变量重复出现时可能高估范围，不把端点采样当极值。
    def span(node):
        if isinstance(node,ast.Expression): return span(node.body)
        if isinstance(node,ast.Constant) and type(node.value) in (int,float):
            v=float(node.value)
            return v,v
        if isinstance(node,ast.Name) and node.id in val:
            v,h=val[node.id],half[node.id]
            return v-h,v+h
        if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.UAdd,ast.USub)):
            a,b=span(node.operand)
            return (-b,-a) if isinstance(node.op,ast.USub) else (a,b)
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id in F and len(node.args)==1 and not node.keywords:
            a,b=span(node.args[0])
            func=F[node.func.id]
            if func is abs: return (0.0 if a<=0<=b else min(abs(a),abs(b)),max(abs(a),abs(b)))
            return func(a),func(b)
        if isinstance(node,ast.BinOp) and type(node.op) in B:
            a,b=span(node.left)
            c,d=span(node.right)
            if isinstance(node.op,ast.Div) and c<=0<=d: raise ValueError("分母区间包含零，不能给出有限界限")
            if isinstance(node.op,ast.Pow):
                if a<=0 and (c!=d or not float(c).is_integer()): raise ValueError("非正底数的变指数无法作实数区间估计")
                if a<=0<=b and c<=0: raise ValueError("底数区间含零，非正指数无可靠界限")
            fun=B[type(node.op)]
            vals=[fun(p,q) for p in (a,b) for q in (c,d)]
            if isinstance(node.op,ast.Pow) and a<=0<=b and c>0: vals.append(0.)
            if not all(math.isfinite(z) for z in vals): raise ValueError("计算结果超出有限范围")
            return min(vals),max(vals)
        raise ValueError("无法估计该表达式的修约范围")
    lo,hi=span(T)
    x=ev(T,val)
    return x,min(x,lo),max(x,hi),ev(tree(target),val) if target else None


def thermo(h,s,t):
    if t<=0 or not all(map(math.isfinite,(h,s,t))): raise ValueError("请给出有限的焓、熵和正的绝对温度")
    from decimal import Decimal
    g=float(Decimal(str(h))-Decimal(str(t))*Decimal(str(s))/1000)
    state="正向自发" if g<0 else "正向不自发" if g>0 else "平衡临界，正逆向均无净驱动力"
    if h*s>0: detail=f"ΔG=0 的温度约 {h*1000/s:.6g} K，{'低于' if h<0 else '高于'}此温度正向自发"
    elif h==s==0: detail="任意正温度下 ΔG=0"
    else: detail="任意正温度下"+state+"，没有正的转折温度"
    return g,state,detail


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("mass"); a.add_argument("f", nargs="+"); a.add_argument("--precise", action="store_true")
    a = sp.add_parser("eq"); a.add_argument("e", nargs="+")
    a = sp.add_parser("scan"); a.add_argument("file"); a.add_argument("--all", action="store_true", help="同时列出已守恒的方程式")
    a = sp.add_parser("thermo"); a.add_argument("--dH", type=float, required=True); a.add_argument("--dS", type=float, required=True); a.add_argument("--T", type=float, default=298.15)
    a = sp.add_parser("ph"); a.add_argument("json")
    a = sp.add_parser("dist"); a.add_argument("--pKa", type=float, nargs="+", required=True); a.add_argument("--pH", type=float, nargs="+", required=True)
    a = sp.add_parser("round"); a.add_argument("expr"); a.add_argument("given", nargs="*", metavar="量=题给数值"); a.add_argument("--is", dest="target", help="精确关系给出的值或式子")
    o = ap.parse_args(); bad = 0
    if o.cmd == "mass":
        for f in o.f:
            try:
                print(f"{f}: {mass(f,o.precise):.8g} g/mol" + ("（D 按 2.014102）" if o.precise else "（D 取 2，教学近似）") * ("D" in f))
            except ValueError as e: print(e); bad=1
    elif o.cmd == "eq":
        for e in o.e:
            try: ok, msg, sug = check(e)
            except (ValueError,ZeroDivisionError) as x: print(f"？ {e}\n   无法解析：{x}"); bad = 1; continue
            print(("✓ " if ok else "✗ ") + e + ("" if ok else f"\n   {msg}\n   建议：{sug}")); bad |= not ok
    elif o.cmd == "scan":
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readdoc import read
        rows, skip = scan(read(o.file)); n = sum(r[2] for r in rows); print(f"识别到 {len(rows)} 个可解析方程式，{n} 个守恒，{len(rows) - n} 个待核；另有 {len(skip)} 个含缩写/未知物等无法自动解析，需人工核对。")
        for ln, s, ok, msg, sug in rows:
            if not ok: print(f"✗ 第{ln}行 {s}\n   {msg}\n   建议：{sug}")
            elif o.all: print(f"✓ 第{ln}行 {s}")
        for ln, s, e in skip: print(f"？ 第{ln}行 {s}  （{e}）")
        print("说明：选项中的“错误方程式”本就应不守恒或不符合事实；守恒≠正确，产物与条件仍需人工判断。")
    elif o.cmd == "thermo":
        try: G,state,detail=thermo(o.dH,o.dS,o.T)
        except ValueError as e: sys.exit(str(e))
        ln=-G*1000/8.314/o.T
        print(f"T={o.T} K，ΔG = {G:.8g} kJ/mol，{state}。按标准态估算 ln K = {ln:.5g}，lg K = {ln/math.log(10):.5g}")
        print(detail+"（假定 ΔH、ΔS 不随温度变化）")
    elif o.cmd == "ph":
        s = json.loads(o.json); pH, C = solve_ph(s); print(f"pH = {pH:.3f}")
        for a, c in zip(s["components"], C): print(f"  {a.get('name', 'pKa=' + str(a['pKa']))}：由高到低质子化型体浓度 " + "、".join(f"{x:.3e}" for x in c))
    elif o.cmd == "round":
        try: x, lo, hi, t = rounding(o.expr, o.given, o.target)
        except (ValueError, SyntaxError, ZeroDivisionError, OverflowError) as e: sys.exit(f"算不出来：{e}")
        print(f"代入题给数值：{x:.5g}\n区间算术估计：{lo:.9g} ~ {hi:.9g}（浮点近似，重复变量可能放宽区间，不代表精确极值）")
        if t is not None:
            sig = lambda v: float(f"{v:.3g}"); same = sig(x) == sig(t); print(f"精确关系：{t:.5g}")
            if same: print("✓ 两条路得到同一结果（三位有效数字）")
            elif lo <= t <= hi or hi <= t <= lo: bad = 1; print(f"✗ 直接代入得到“{'大于' if x > t else '小于'}”，精确关系得到“等于”，修约可能影响判断，须复核变量关联。可把这个数改成字母，或删去其中一个条件，或把设问改成不受修约影响的问法。")
            else: bad = 1; print("✗ 两条路结果不同，目标落在当前估计区间外，请核实数据与关系式。")
    else:
        for p in o.pH: print(f"pH={p}: " + "、".join(f"δ{i}={x:.4g}" for i, x in enumerate(alphas(p, o.pKa))))
    sys.exit(int(bool(bad)))


if __name__ == "__main__": main()
