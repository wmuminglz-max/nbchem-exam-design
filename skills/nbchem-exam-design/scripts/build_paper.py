#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["python-docx", "numpy", "matplotlib", "pillow", "rdkit"]
# ///
r"""把标记文本排成试卷，同一份源文件同时输出 Word 和 PDF。版式按浙江选考真卷实测网格制作。
  python build_paper.py 试卷.md -o 试卷.docx 试卷.pdf [--style zhejiang|nbchem] [--footer "化学(选考)试题"]
  zhejiang（默认）：10 磅字、行距 19.5 磅、版心 415 磅；nbchem：五号字、左右边距 1.7 cm 的宽版心，其余相同。
  PDF 由本机 Chrome/Edge 无界面打印，与成品一致，适合检查版面；Word 供后续编辑。
自动处理：ce{CO3^2-} 等离子的下标和电荷共用一列；英文数字用 Times New Roman；K_{sp}、ΔH、c(…)、N_{A} 等物理量符号变斜体；“（填…）（写…）”等作答说明变楷体；
  化学式之间的“ = ”“ ⇌ ”变成长等号、长可逆号；选项按长度自动排 4/2/1 列；说明与反应式优先同行，放不下时整式另起一行。
卷头：  %secret 绝密★启用前    %title 考试名称    %subject 化学    %id    %intro 本试题卷分……
        %note 1.答题前……（可多行）    %mass H 1  C 12  N 14 ……
正文：  # 练习标题    ## 选择题部分（居中）    ## 一、选择题（说明……）    1．题干    A．选项（连续四行）
        （1）小问    ① 小小问    > 楷体段    @ 方程式行（“｜”后的内容右移对齐，如 ΔH、K）    --- 分页
行内：  ce{SO4^2-} ce{CuSO4·5H2O} _{下标} ^{上标} <i>斜体</i> <b>粗体</b> <k>楷体</k> <em>着重号</em>；▲ 自动成带线的空
数学：  $r=75\sqrt{3}\,\mathrm{pm}$　$\frac{\sqrt{3}a}{2}$　$N_{A}=6.0\times10^{23}\,\mathrm{mol}^{-1}$，图上标注写入图题
        =[高温]=   →[催化剂|△]→（“|”前后分别在线上、线下）   ⇌[浓硫酸|△]⇌
图：    ![第16题图](a.png){cm=9}，一行可放多张；图文并排：“::: ![第13题图](a.png){cm=4}”起、“:::”止，图在右侧
表：    Markdown 管道表格，单元格可放图片；表头行全空则省略表头
学生版与教师版写在同一份源文件里：  python build_paper.py 专题.md -o 专题_学生版.pdf 专题_教师版.pdf
        [[答案]] 学生版变成 ▲ 空，教师版显示答案；[[答案||20]] 学生版留 20 字宽的横线
        %t 内容（一行）或 %t{ 到 %t}（多行）只进教师版；%s 内容 或 %s{ 到 %s} 只进学生版；%space 5 学生版留 5 行空白
        文件名含“教师”“答案”“teacher”的输出教师版，其余一律学生版；也可用 --edition student|teacher 指定"""
import argparse, base64, io, html, os, re, shutil, struct, subprocess, sys, tempfile
from pathlib import Path
import nbenv, stamp
from nbflow import option_equations as oe
from nbflow import math_expr as mathx

TEACHER = False          # 正在排的是不是教师版
STYLES = {"zhejiang": dict(size=10, pitch=19.5, lr=90, top=72, bottom=74), "nbchem": dict(size=10.5, pitch=20.5, lr=48, top=62, bottom=62)}
IMG = mathx.IMAGE
TOK = re.compile(r"(!\[[^\]]*\]\([^)]+\)(?:\{cm=[\d.]+\})?|_\{[^}]*\}|\^\{[^}]*\}|[₀-₉]+|[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+|</?(?:i|b|k|em|u|h)>|=\[[^\]]*\]=|→\[[^\]]*\]→|⇌\[[^\]]*\]⇌|⇌|══|▲|⟦\d+⟧)")
SCRIPT_DIGITS = str.maketrans("₀₁₂₃₄₅₆₇₈₉⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "01234567890123456789+−")
NOTE = re.compile(r"[（(](?:填|写|选填|用|保留|将|部分|不考虑|忽略|任写|任选|无机试剂|主要成分|杂质|均|列出|电负性|以)[^（）()]*(?:[（(][^（）()]*[）)][^（）()]*)*[）)]")
CJKSYM = "“”‘’…—℃①②③④⑤⑥⑦⑧⑨⑩ⅠⅡⅢⅣⅤⅥⅦⅧ★▲△"
OPT = oe.OPTION
FM = r"(?:ce\{(?:[^{}]|\{[^}]*\})*\}|\d*[A-Z][A-Za-z]{0,3})"


# ---------------------------------------------------------------- 行内标记
def cells(line):
    """表格一行拆成单元格。方括号里的“|”（=[浓硫酸|△]=、[[答案||20]]）和写成 \\| 的不算分隔。"""
    s = re.sub(r"^\||\|$", "", line.strip()); out, cur, depth, i = [], "", 0, 0
    while i < len(s):
        c = s[i]
        if c == "\\" and s[i + 1:i + 2] == "|": cur += "|"; i += 2; continue
        if c == "[": depth += 1
        elif c == "]": depth = max(0, depth - 1)
        if c == "|" and depth == 0: out.append(cur.strip()); cur = ""
        else: cur += c
        i += 1
    return out + [cur.strip()]



def longcols(R):
    """需要左对齐的列：表头以外有一格较长，就整列左对齐，避免同列忽左忽中。"""
    return {j for r in R[1:] for j, c in enumerate(r) if width(c) > 16 and "![" not in c}


def ce(s):
    s = re.sub(r"\^\{?([0-9]*[+\-−])\}?", lambda m: "^{" + m.group(1).replace("-", "−") + "}", s)
    s = re.sub(r"\^(\d+)(?!\d)", r"^{\1}", s)                                     # kPa^2、sp^3
    return re.sub(r"(?<=[A-Za-z\)\]])(\d+)", r"_{\1}", s)


def expand(s):
    out, i = "", 0
    while (j := s.find("ce{", i)) >= 0:
        d, k = 1, j + 3
        while k < len(s) and d: d += {"{": 1, "}": -1}.get(s[k], 0); k += 1
        out += s[i:j] + ce(s[j + 3:k - 1]); i = k
    return out + s[i:]


def auto(s):
    # 模型漏写标记时，仅给明确的否定式设问补齐整词。保留原有显式标记和解析中的叙述。
    if "<em>" not in s and not OPT.match(s) and not s.lstrip().startswith(("解析", "答：", "答案")):
        s = re.sub(r"((?:下列|以下)[^。！？；\n\[\]“”]{0,60}?)(不正确|不合理|错误|不符合|不能达到)(?=的(?:是|有|一项))",
                   r"\1<em>\2</em>", s)
    s = re.sub(r"(?<![A-Za-z>])(p?)K(?=_\{(?:sp|[abwhpfxc]\d?|稳|总)\}|_\{\d\}(?![A-Z(\[]|ce\{))", r"\1<i>K</i>", s)
    s = re.sub(r"(?<![A-Za-z>])K(?=\s*(?:[=＝≈<>＞＜]|$))", "<i>K</i>", s)
    s = re.sub(r"(?<![A-Za-z>])E(?=_\{a\d?\})", "<i>E</i>", s); s = re.sub(r"(?<![A-Za-z>])N(?=_\{A\})", "<i>N</i>", s); s = re.sub(r"Δ([HSG])(?![a-z])", r"Δ<i>\1</i>", s)
    s = re.sub(r"(?<![A-Za-z>.])([cnVmpv])(?=[(（](?:[A-Z\[]|ce\{|总))", r"<i>\1</i>", s)
    s = re.sub(r"(" + FM + r"(?:\([a-z]+\)|（[a-z]+）)?[↑↓]?)\s=\s(?=\d*\s?(?:/\d\s?)?" + FM + ")", r"\1 ══ ", s)
    return s if "<k>" in s else NOTE.sub(lambda m: "<k>" + m.group() + "</k>", s)


def tokens(s, st0=None):
    """→ [(类型, 内容, 状态)]，两种输出格式共用。"""
    st, out = dict(st0 or {}), []
    protected, pieces = mathx.protect(s, IMG)
    for t in TOK.split(expand(auto(protected))):
        if not t: continue
        m = re.fullmatch(r"<(/?)(i|b|k|em|u|h)>", t)
        if m: st = {**st, m.group(2): not m.group(1)}
        elif t[:2] in ("_{", "^{"): out += [("sub" if t[0] == "_" else "sup", x, {**st, "si": j % 2 == 1}) for j, x in enumerate(re.split(r"</?i>", t[2:-1])) if x]
        elif ord(t[0]) in SCRIPT_DIGITS:
            out.append(("sub" if "₀" <= t[0] <= "₉" else "sup", t.translate(SCRIPT_DIGITS), {**st, "si": False}))
        elif t == "▲": out.append(("blank", "", st))
        elif t[0] == "⟦": out.append(("blank", int(t[1:-1]), st))
        elif t == "══": out.append(("eq", ("", ""), st))
        elif t == "⇌": out.append(("rev", ("", ""), st))
        elif t[0] in "=→⇌" and t[1:2] == "[": a, _, b = t[2:-2].partition("|"); out.append(({"=": "eq", "→": "arr", "⇌": "rev"}[t[0]], (a, b), st))
        elif t[:2] == "![": out.append(("img", IMG.fullmatch(t).groups(), st))
        else:
            for j, part in enumerate(re.split(mathx.PLACEHOLDER, t)):
                if j % 2: out.append((*pieces[int(part)], st))
                elif part: out.append(("text", part, st))
    for j, (k, v, st) in enumerate(out):          # 箭头两侧的空格交给版式统一处理
        if k in ("eq", "arr", "rev"):
            for q, f in ((j - 1, str.rstrip), (j + 1, str.lstrip)):
                if 0 <= q < len(out) and out[q][0] == "text": out[q] = ("text", f(out[q][1]), out[q][2])
    return out


def layout_tokens(s, st0=None):
    """同一基字的上下标按列分组。只在有基字、两标紧邻时合并，不跨括号、空格或连接符。"""
    items = tokens(s, st0)
    i = 0
    while i < len(items):
        k, v, st = items[i]
        i += 1
        base = re.search(r"[A-Za-z]+$|[Α-Ωα-ω)\]）]$", v) if k == "text" else None
        if base and i + 1 < len(items) and items[i][0] in ("sub", "sup"):
            # 一个角标可含多个片段，如 M_{2}^{<i>n</i>+}。各自的正、斜体必须保留。
            subs, sups, order = [], [], []
            j = i
            while j < len(items) and items[j][0] in ("sub", "sup"):
                mode, text, state = items[j]
                if not order or order[-1] != mode:
                    order.append(mode)
                if mode == "sup" and re.fullmatch(r"[0-9]*-", text):
                    text = text[:-1] + "−"
                (subs if mode == "sub" else sups).append((text, state))
                j += 1
            if len(order) == 2:
                if base.start():
                    yield "text", v[:base.start()], st
                yield "pair", (base.group(), subs, sups), st
                i = j
                continue
        yield k, v, st


def width(s):
    """以“字”为单位估算宽度。"""
    w = 0
    def units(txt):
        return sum(1 if ord(c) > 0x2E00 else .52 for c in txt)
    for k, v, _ in layout_tokens(s):
        if k == "img": w += float(v[2] or 3) * 28.35 / 10
        elif k == "math": w += v.width()
        elif k == "blank": w += v or 4
        elif k in ("eq", "arr", "rev"): w += max(2, .8 * max(map(lambda x: sum(1 if ord(c) > 0x2E00 else .5 for c in x), v)))
        elif k == "pair":
            base, sub, sup = v
            w += units(base) + .65 * max(sum(units(x) for x, _ in level) for level in (sub, sup))
        else: w += units(v) * (.65 if k in ("sub", "sup") else 1)
    return w


def edition(src, teacher, *, keep_answers=False):
    """从同一份源文件取出学生版或教师版。"""
    out, only = [], None
    before_paper=True
    for l in src.split("\n"):
        s = l.strip()
        if s in ("%t{", "%s{"):
            if only: sys.exit(f"分版区块不能嵌套，请先结束 %{only}{{")
            only = s[1]; continue
        if s in ("%t}", "%s}"):
            if s[1] != only: sys.exit(f"分版标记不成对：{s}")
            only = None; continue
        m = re.match(r"%([ts])\s+(.*)$", s); who = only or (m and m.group(1))
        if only and m and m[1] != only: sys.exit("同一行不能同时标为学生和教师专用")
        if who and (who == "t") != teacher: continue
        if m: l = m.group(2)
        if not teacher and before_paper:
            # 历史底稿偶有整行自动开工卡。只在卷首识别完整模板，教师版和源稿原样保留。
            if not who and re.fullmatch(r"按这些设定开工[：:].{5,}没说的按默认[：:][^\n]*",s) and not re.search(r"!\[|\[\[|(?:^|[。；])\s*\d+[．、]",s):
                continue
            if re.match(r"(?:#+\s*)?(?:第\s*\d+\s*题|\d+[．.、])",s): before_paper=False
        if teacher and re.match(r"%space\s", s): continue
        def f(m):
            a, n = m.group(1), m.group(2)
            if teacher and IMG.fullmatch(a): return a
            if teacher: return f"<b>{a}</b>" if width(a) > 14 or mathx.has_math(a) else f"<u>\u2002<b>{a}</b>\u2002</u>"
            return f"⟦{n}⟧" if n else "▲"
        out.append(l if keep_answers else re.sub(r"\[\[(.+?)(?:\|\|(\d+))?\]\](?!\])", f, l))
    if only: sys.exit(f"%{only}{{ 没有对应的 %{only}}}")
    return "\n".join(out)


# ---------------------------------------------------------------- 版面解析：源文本 → 块列表
def parse(L, W):
    """W：可用宽度（字）。"""
    L = oe.join_lines(L, stems=True)
    B, i, hang, known = [], 0, 1.0, False
    while i < len(L):
        s = L[i].strip()
        if not s: i += 1; continue
        if (m := re.fullmatch(r"%space\s+(\d+)", s)): B.append(dict(t="space", n=int(m.group(1)))); i += 1; continue
        if s[0] == "%" and re.match(r"%[a-z]+", s): k, _, v = s[1:].partition(" "); k in ("note", "mass") and not any(x.get("k") == "notice" for x in B) and B.append(dict(t="head", k="notice", s="考生注意：")); B.append(dict(t="head", k=k, s=v.strip(), n=sum(x["t"] == "head" and x["k"] == "note" for x in B) + 1)); i += 1; continue
        if s == "---": B.append(dict(t="page")); i += 1; continue
        if s.startswith(":::"):
            m = IMG.search(s); j = i + 1
            while j < len(L) and L[j].strip() != ":::": j += 1
            if not m or j >= len(L): sys.exit(f"图文并排块写法有误：{s}")
            w = float(m.group(3) or 4.5); sub, _ = parse(L[i + 1:j], W - w * 2.835 - 1.5); B.append(dict(t="side", img=m.groups(), w=w, body=sub)); i = j + 1; continue
        if s[0] == "|" and i + 1 < len(L) and re.match(r"^\s*\|[\s:|-]+\|\s*$", L[i + 1]):
            R = []
            while i < len(L) and L[i].lstrip().startswith("|"): R.append(cells(L[i])); i += 1
            R.pop(1); B.append(dict(t="table", rows=R[1:] if not any(R[0]) else R, header=any(R[0]))); continue
        O = [OPT.match(L[i + k]) if i + k < len(L) else None for k in range(4)]; n = 4 if all(O) and [m.group(1) for m in O] == list("ABCD") else 3 if all(O[:3]) and [m.group(1) for m in O[:3]] == list("ABC") else 0
        if n:
            ws = [width(m.group(2)) + 1.3 for m in O[:n]]; A = W - hang; pics = sum("![" in m.group(2) for m in O[:n]); c = 1 if 0 < pics < n else n if max(ws) <= A / n - .5 else 2 if n == 4 and max(ws) <= A / 2 - .5 else 1
            choices = [f"{m.group(1)}．{m.group(2)}" for m in O[:n]]
            if any(oe.split(x) for x in choices): c = 1
            B.append(dict(t="opts", items=choices, cols=c, ind=hang, W=W)); i += n; continue
        if OPT.match(s) and oe.split(s):
            B.append(dict(t="opts", items=[s], cols=1, ind=hang, W=W)); i += 1; continue
        i += 1
        if s.startswith("## "):
            m = re.match(r"^(.*?)([（(].*)?$", s[3:]); B.append(dict(t="part", s=s[3:]) if s.endswith("部分") else dict(t="big", a=m.group(1), b=m.group(2) or "")); hang = 1.0
        elif s.startswith("# "): B.append(dict(t="title", s=s[2:]))
        elif s.startswith("> "): B.append(dict(t="p", s=f"<k>{s[2:]}</k>", ind=hang, first=0))
        elif s.startswith("@ "): a, _, b = re.sub(r"[｜]", "|||", s[2:], count=1).partition("|||"); B.append(dict(t="eqn", a=a.strip(), b=[x.strip() for x in b.split("｜")] if b else [], ind=hang))
        elif IMG.search(s) and not IMG.sub("", s).strip(): B.append(dict(t="figs", imgs=[m.groups() for m in IMG.finditer(s)]))
        else:
            m = re.match(r"^(\d{1,2})\s*[．.、]\s*(.*)$", s); h = re.match(r"^[（(](\d+)[）)]\s*(.*)$", s); c = re.match(r"^([①②③④⑤⑥⑦⑧])\s*(.*)$", s)
            if m: q = 1.0 if len(m.group(1)) == 1 else 1.5; hang = q; B.append(dict(t="p", s=f"{m.group(1)}．{m.group(2)}", ind=q, first=-q, q=True))
            elif h: hang = 3.0; B.append(dict(t="p", s=f"（{h.group(1)}）{h.group(2)}", ind=3.0, first=-1.5))
            elif c and known: B.append(dict(t="p", s=f"{c.group(1)}{c.group(2)}", ind=known + 1, first=-1.0)); continue
            elif c: hang = 4.0; B.append(dict(t="p", s=f"{c.group(1)}{c.group(2)}", ind=4.0, first=-1.0))
            else:
                base = 1.5 if re.match(r"(请回答|已知|提示|下列|回答下列)", s) and hang >= 3 else hang; g = re.match(r"^((?:已知|提示)[：:])\s*(①.*)$", s)
                if g: known = base + 2.65; B.append(dict(t="p", s=g.group(1) + g.group(2), ind=known + 1, first=-3.65)); continue
                B.append(dict(t="p", s=s, ind=1.5 if re.match(r"(请回答|已知|下列|回答下列)", s) and hang >= 3 else hang, first=0))
            known = False
    k = 0
    while k < len(B):                                       # 相邻方程式行共用右侧列位
        j = k
        while j < len(B) and B[j]["t"] == "eqn": j += 1
        G = B[k:j]; n = max((len(b["b"]) for b in G), default=0)
        if n:
            cw = [max([4.2] + [width(b["b"][c]) + 1.4 for b in G if c < len(b["b"])]) for c in range(n)]
            at = max(max(width(b["a"]) for b in G) + 1, min(23.5, W - G[0]["ind"] - sum(cw)))
            for b in G: b["at"], b["cw"] = at, cw
        k = max(j, k + 1)
    if B and B[0].get("t")=="title" and B[0].get("s")=="审题单":
        _group_reviews(B, W)
    return B, hang


def _group_reviews(blocks, line_width):
    """审题单的短意见在 Word 与浏览器尽量同页，长意见仍可按段拆开。"""
    labels=("原文：","问题：","改为：","依据：")
    for i,b in enumerate(blocks):
        if b["t"]!="p" or not re.fullmatch(r"<b>\d+．.+（(?:必改|建议)）</b>",b["s"]): continue
        group=blocks[i:i+5]
        if len(group)!=5 or any(q["t"]!="p" or not q["s"].startswith(k) for q,k in zip(group[1:],labels)): continue
        # 若单条预计占到约半页，则只要求标题跟住引文。大段引文可以跨页。
        heights=[1+int(width(q["s"])/max(1,line_width-q["ind"]-2)) for q in group]
        end=4 if sum(heights)<=13 else 1
        if heights[1]<=5:
            group[0]["review_open"]=True
            group[end]["review_close"]=True
        for n,q in enumerate(group):
            if n<end: q["review_link"]=True
            if heights[n]<=5: q["review_keep"]=True


def find(f, base):
    f = f if os.path.isabs(f) else os.path.join(base, f)
    if not os.path.exists(f): sys.exit(f"找不到图片：{f}")
    if re.search(r"\.(?:待改|旧图|tmp)\.\w+$", f): sys.exit(f"{os.path.basename(f)} 不是正式图：“待改”说明画图时有 ⚠ 没处理，“旧图”说明说明书改过没重画。改好说明书重新画图，再排版。")
    if TEACHER is None and f.lower().endswith(".png") and (stamp.read(f) or {}).get("版本") == "教师版": sys.exit(f"学生版里放了教师版的图 {os.path.basename(f)}，会泄露答案。源文件里分两行写：%s ![题图](学生图.png) 与 %t ![答案图](教师图.png)。")
    return f


def png_cm(f):
    """图片自身的物理宽度(cm)；读不到 dpi 时返回 None。"""
    with open(f,"rb") as img: b=img.read(4096)
    if b[:8] != b"\x89PNG\r\n\x1a\n": return None
    w = struct.unpack(">I", b[16:20])[0]; k = b.find(b"pHYs"); return w / struct.unpack(">I", b[k + 4:k + 8])[0] * 100 if k > 0 else None


def picture_geometry(path):
    """返回主体中线、可收紧的纸面留白，各按原图高度归一化。外部图片只做居中。"""
    normal = (.5, 0.)
    if not str(path).lower().endswith(".png"): return normal
    with open(path, "rb") as f: data = f.read()
    kind = (stamp.read(data) or {}).get("类型")
    if kind not in ("orbital","lewis"): return normal
    chunks = {k: v for k, v, _, _ in stamp.chunks(data) if k in (b"IHDR", b"pHYs")}
    phys, head = chunks.get(b"pHYs", b""), chunks.get(b"IHDR", b"")
    if len(phys)!=9 or phys[8]!=1 or len(head)<8: return normal
    ppm = struct.unpack(">I", phys[4:8])[0]
    pixels = struct.unpack(">I", head[4:8])[0]
    if not ppm or not pixels: return normal
    # nbdraw.common.Canvas 外围各留 6 磅；轨道框边长 13 磅。只收回空白，原 PNG 完整嵌入。
    unit = .0254 * ppm / (72 * pixels)
    ratio = (6 + 13 / 2) * unit if kind == "orbital" else .5
    if .2 <= ratio <= .5: return ratio, min(3.5 * unit, .1)
    return normal


def picture_axis(path):
    return picture_geometry(path)[0]


def half(t, z):
    """真卷用半角括号和半角题号点。"""
    return re.sub(r"(?<=[A-D\d])．", ".\u2009", t.replace("（", "(").replace("）", ")")) if z == 10 else t


# ---------------------------------------------------------------- PDF（HTML → 无界面浏览器打印）
def tall(x):
    """含线上条件的行要多留高度。"""
    return "tall" if re.search(r'class="up">(?!</span>)', x) else ""


def _section(block,prior):
    if block["t"] not in ("title","part","big"): return prior
    title=block.get("a",block.get("s","")).strip()
    if title.startswith(("命题档案","命题说明")): return "archive"
    if re.match(r"(?:参考)?答案[及与](?:解析|核算|详解)|(?:试题|逐题|逐项)?解析",title): return "explanation"
    return ""


def _link(block,following):
    """只将相关的两块相连，不把几道题串成一次分页。"""
    if not following or following["t"] in ("page","title","part","big") or following.get("q"): return False
    if block.get("review_link"): return True
    if block["t"]=="figs": return following["t"]=="opts"
    if block["t"]!="p": return False
    if following["t"] in ("figs","table","side","opts"): return True
    return bool(re.search(r"(?:如下|见下图|请回答|回答下列问题|逐项分析|分析如下)[：:]?$",block["s"]))


def _table_lines(rows,widths,size):
    """超出半页的表格允许在行间分页。列宽扣除左右留白，图文行宁可高估。"""
    from math import ceil
    def lines(c,w):
        if "![" in c: return 10
        return sum(max(1,ceil(width(x)*size/max(size,w-12))) for x in c.split("<br>"))
    return sum(max((lines(c,w) for c,w in zip(row,widths)),default=1) for row in rows)


class Html:
    def __init__(s, st, base, footer): s.st, s.base, s.footer = st, base, footer; s.W = 595.3 - 2 * st["lr"]; s.z = st["size"]

    def img(s, g, maxcm=None, cls=""):
        f = find(g[1], s.base); cm = float(g[2]) if g[2] else png_cm(f) or 7; cm = min(cm, maxcm or s.W / 28.35); mt = {"svg": "svg+xml", "jpg": "jpeg"}.get(f.rsplit(".", 1)[-1].lower(), f.rsplit(".", 1)[-1].lower())
        extra = ""
        axis = picture_axis(f) if cls == "in" else .5
        if axis != .5:
            with open(f, "rb") as stream:
                stream.seek(16)
                w, h = struct.unpack(">II", stream.read(8))
            if w: extra = f";padding-top:{(1-2*axis)*cm*h/w:.4f}cm"
        if TEACHER is None:
            encoded=base64.b64encode(stamp.student_file(f)).decode()
            mt="png"
        else:
            with open(f,"rb") as stream: encoded=base64.b64encode(stream.read()).decode()
        return f'<img class="{cls}" style="width:{cm:.2f}cm{extra}" src="data:image/{mt};base64,{encoded}">'

    def rich(s, t, st0=None):
        o = ""
        def level(runs):
            return "".join("<i>" + html.escape(a) + "</i>" if style.get("si") else html.escape(a)
                           for a, style in runs)
        for k, v, st in layout_tokens(t, st0):
            if k == "text": x = re.sub(r"([，、；：])", r'<span class="hp">\1</span>', half(html.escape(v), s.z))
            elif k == "math": x = mathx.mathml(v)
            elif k in ("sub", "sup"): x = f"<{k}>{html.escape(v)}</{k}>" if not st.get("si") else f"<{k}><i>{html.escape(v)}</i></{k}>"
            elif k == "pair":
                base, sub, sup = v
                x = (f'<span class="nw">{html.escape(half(base, s.z))}<span class="scripts">'
                     f'<sub>{level(sub)}</sub><sup>{level(sup)}</sup></span></span>')
            elif k == "blank": x = '<span class="u1"></span>' * v if v else '<span class="bk">▲</span>'
            elif k == "img":
                x = s.img(v, cls="in")
                if mathx.has_math(v[0]): x += " " + s.rich(v[0])
            else:
                a, b = (s.rich(y) for y in v)
                w = (oe.reversible_span(*v, s.z) / s.z if k == "rev" and any(v)
                     else max(1.7, .72 * max(width(v[0]), width(v[1])) + .7))
                x = f'<span class="ar{(" rev" if k == "rev" and any(v) else "")}" style="width:{w:.2f}em"><span class="up">{a}</span>{ARROW[k](w * s.z)}<span class="dn">{b}</span></span>'
            for f, tag in (("em", "em"), ("k", 'span class="k"'), ("h", 'span class="h"'), ("i", "i"), ("b", "b"), ("u", "u")):
                if st.get(f): x = f"<{tag}>{x}</{tag.split()[0]}>"
            o += x
        # 空格线与紧跟的标点不拆开，避免“。”“，”单独落到下一行
        o = re.sub(r'(<math\b[^>]*>(?:(?!</math>).)*</math>)([。！？])',r'<span class="nw">\1\2</span>',o)
        return re.sub(r'(<span class="(?:bk">▲|u1">)</span>)((?:</u>)?)((?:<span class="hp">)?[，。；：、,;.)](?:</span>)?)', r'<span class="nw">\1\3</span>\2', o)

    def inline_reaction(s, text, *, stem=False):
        parts = oe.split(text, stem=stem)
        if not parts:
            tail = oe.final_prompt(text) if stem else None
            if tail:
                return s.rich(tail[0]) + '<wbr><span class="nw">' + s.rich(tail[2]) + '</span>'
            return s.rich(text)
        lead, gap, reaction = parts
        # 反应式作为一整块参与浏览器的实际断行。比整行还宽时，才允许在块内折行。
        sep = ('<span class="gap"> </span>' if "　" in gap else html.escape(gap))
        return s.rich(lead) + sep + '<wbr><span class="reaction">' + s.rich(reaction) + '</span>'

    def blocks(s, B, W):
        o = []; z = s.z
        section=""
        for index,b in enumerate(B):
            t = b["t"]
            section=_section(b,section)
            link="linked" if _link(b,B[index+1] if index+1<len(B) else None) else ""
            if b.get("review_open"): o.append('<div class="review-entry" style="break-inside:avoid">')
            if t == "p": x = s.inline_reaction(b["s"], stem=True); o.append(f'<p class="{tall(x)} {link} {section}" style="margin-left:{b["ind"]}em;text-indent:{b["first"]}em">{x}</p>')
            elif t == "opts":
                c = b["cols"]; o.append(f'<div class="op" style="margin-left:{b["ind"]}em;grid-template-columns:repeat({c},1fr)">' + "".join(f'<div>{s.inline_reaction(x)}</div>' for x in b["items"]) + "</div>")
            elif t == "eqn": x = s.rich(b["a"]); o.append(f'<p class="eqn {tall(x)}" style="margin-left:{b["ind"]}em"><span style="min-width:{b.get("at", 0):.2f}em">{x}</span>' + "".join(f'<span style="min-width:{w:.2f}em;white-space:nowrap">{s.rich(x)}</span>' for x, w in zip(b["b"], b.get("cw", []))) + "</p>")
            elif t == "figs": o.append(f'<div class="figs {link}">' + "".join(f'<figure>{s.img(g, W / 28.35 / len(b["imgs"]) - .2)}' + (f"<figcaption>{s.rich(g[0])}</figcaption>" if g[0] else "") + "</figure>" for g in b["imgs"]) + "</div>")
            elif t == "side": g = b["img"]; o.append(f'<div class="side"><div class="sb">{s.blocks(b["body"], W - b["w"] * 28.35)}</div><figure>{s.img((g[0], g[1], str(b["w"])))}' + (f"<figcaption>{s.rich(g[0])}</figcaption>" if g[0] else "") + "</figure></div>")
            elif t == "table":
                rows=b["rows"]
                left=longcols(rows)
                rendered=["<tr>"+"".join(f'<td class="{"l" if a and j in left else ""}{" nw" if width(c)<=4 else ""}">{s.rich(c)}</td>' for j,c in enumerate(r))+"</tr>" for a,r in enumerate(rows)]
                heading="<thead>"+rendered.pop(0)+"</thead>" if rendered and b.get("header",True) else ""
                o.append("<table>"+heading+"<tbody>"+"".join(rendered)+"</tbody></table>")
            elif t == "title": o.append(f'<h1 class="t">{s.rich(b["s"])}</h1>')
            elif t == "part": o.append(f'<h2 class="part">{s.rich(b["s"])}</h2>')
            elif t == "big": o.append(f'<p class="big"><span class="h">{s.rich(b["a"])}</span><span class="k">{s.rich(b["b"])}</span></p>')
            elif t == "space": o.append(f'<div style="height:{b["n"] * s.st["pitch"]}pt;break-before:avoid;break-inside:avoid"></div>')
            elif t == "page": o.append('<div style="break-after:page"></div>')
            elif t == "head": k, x = b["k"], b["s"]; o.append({"secret": f'<p class="h" style="font-size:12pt;margin-bottom:2pt">{x}</p>', "title": f'<h1 class="tt">{s.rich(x)}</h1>', "subject": f'<h1 class="sj">{("　　" if len(x) < 4 else "").join(x)}</h1>', "id": '<p style="margin-left:1em">姓名<u class="ln" style="width:7em"></u><span style="display:inline-block;width:12em"></span>准考证号<u class="ln" style="width:15.5em"></u></p>', "intro": f'<p style="margin-left:1em;margin-bottom:11pt;line-height:16pt">{s.rich(x)}</p>', "notice": f'<p class="h" style="font-size:10.5pt">{x}</p>', "note": f'<p class="k" style="text-indent:2em">{s.rich(x)}</p>', "mass": '<p style="text-indent:2em;text-align:left">' + s.rich(f"<k>{str(b['n']) + '.' if b.get('n', 0) > 1 else ''}可能用到的相对原子质量：</k>") + "　".join(f'<span style="white-space:nowrap">{html.escape(y)}</span>' for y in re.split(r"\s{2,}|　+", x)) + "</p>"}.get(k, ""))
            if b.get("review_close"): o.append('</div>')
        return "\n".join(o)

    def page(s, B):
        st = s.st; z, p = s.z, st["pitch"]
        name = next((b["s"] for b in B if b["t"] == "title" or b["t"] == "head" and b["k"] == "title"), "化学试题")
        name = html.escape(re.sub(r"<[^>]+>|[{}^_]|ce(?={)", "", name))
        return f'''<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><title>{name}</title><style>
@font-face{{font-family:Sym;src:local("Songti SC"),local("STSong"),local("SimSun"),local("Noto Serif CJK SC");unicode-range:U+2014,U+2018-201D,U+2026,U+2103,U+2160-217F,U+2460-24FF,U+25A0-25FF,U+2605}}
@font-face{{font-family:SymK;src:local("Kaiti SC"),local("STKaiti"),local("KaiTi");unicode-range:U+2014,U+2018-201D,U+2026}}
@page{{size:A4;margin:{st["top"]}pt {st["lr"]}pt {st["bottom"]}pt;@bottom-center{{content:"{s.footer}　　第 " counter(page) " 页（共 " counter(pages) " 页）";font:{z}pt "Times New Roman","Songti SC",SimSun;vertical-align:top;padding-top:10pt}}}}
*{{box-sizing:border-box}}body{{margin:0;font:{z}pt/{p}pt Sym,"Times New Roman","Songti SC","STSong",SimSun,"Noto Serif CJK SC";text-align:justify;text-autospace:normal;font-variant-ligatures:none;line-break:strict}}
p{{margin:0;orphans:2;widows:2}}.linked{{break-after:avoid}}.op>div{{break-inside:avoid}}thead{{display:table-header-group}}thead tr{{break-after:avoid}}
p.archive{{line-height:1.4;break-inside:avoid;margin-left:0!important}}p.explanation{{line-height:1.65}}p.archive.tall,p.explanation.tall{{line-height:2}}
sub,sup{{font-size:.66em;line-height:0;font-style:normal}}sub{{vertical-align:-.22em}}sup{{vertical-align:.42em}}
.scripts{{display:inline-grid;vertical-align:-.16em;line-height:0;text-align:left;text-indent:0;white-space:nowrap}}
.scripts>sub,.scripts>sup{{grid-area:1/1;justify-self:start;vertical-align:baseline;line-height:0}}
.scripts>sub{{margin:.25em 0 -.25em}}.scripts>sup{{margin:-.56em 0 .56em}}
.k{{font-family:SymK,"Times New Roman","Kaiti SC","STKaiti",KaiTi}}.h{{font-family:"Times New Roman","Heiti SC","STHeiti",SimHei,"Noto Sans CJK SC";font-weight:normal}}p.h,h1.sj,h2,h1.t,figcaption{{font-family:"Times New Roman","Heiti SC","STHeiti",SimHei,"Noto Sans CJK SC"}}
em{{font-style:normal;-webkit-text-emphasis:filled dot;-webkit-text-emphasis-position:under right;text-emphasis:filled dot;text-emphasis-position:under right}}
.hp{{margin-right:-.38em}}.bk{{display:inline-block;width:4em;text-align:center;border-bottom:.5pt solid #000;line-height:1.05;font-size:1em;text-indent:0}}.u1{{display:inline-block;width:1em;height:1.02em;border-bottom:.5pt solid #000;vertical-align:-.22em}}
h1.tt{{font-size:18pt;font-weight:normal;line-height:27pt;text-align:center;margin:0}}h1.sj{{font-size:20pt;font-weight:normal;line-height:32pt;text-align:center;margin:0}}h1.t{{font-size:14pt;font-weight:normal;text-align:center;margin:4pt 0 8pt}}h2.part{{font-size:14pt;font-weight:normal;text-align:center;margin:16pt 0 3pt;break-after:avoid}}.big{{margin-left:2em;text-indent:-2em;break-after:avoid}}
.nw{{white-space:nowrap}}.tall{{padding-top:5pt;break-inside:avoid}}.ln{{display:inline-block;border-bottom:.5pt solid #000;text-decoration:none;height:.9em}}.op{{display:grid;text-align:left;break-inside:avoid}}.op>div{{padding-left:1.25em;text-indent:-1.25em}}.op:has(img.in){{align-items:center}}.op>div:has(.up:not(:empty)){{padding-top:3pt}}.op>div:has(.dn:not(:empty)){{padding-bottom:4pt}}p:has(em):has(+ .figs,+ .side,+ table){{margin-bottom:4pt;break-after:avoid}}
p:has(> .reaction){{text-align:left}}p .gap{{word-spacing:.25em}}.op>div{{min-width:0}}.gap{{word-spacing:.75em}}.reaction{{display:inline-block;text-indent:0;vertical-align:baseline;width:max-content;max-width:100%;text-align:left}}
.eqn{{display:flex;text-align:left}}.eqn:has(.dn:not(:empty)){{padding-bottom:4pt}}
.figs{{display:flex;justify-content:space-evenly;align-items:flex-end;margin:4pt 0;break-inside:avoid}}figure{{margin:0;text-align:center;line-height:1}}figure img{{display:block;margin:0 auto}}figcaption{{font-size:9pt;font-weight:bold;line-height:16pt;padding-top:2pt}}img.in{{vertical-align:middle}}
.side{{display:flex;align-items:center;break-inside:avoid}}.sb{{flex:1;padding-right:1em}}
table{{border-collapse:collapse;margin:4pt auto;border-top:1.3pt solid #000;border-bottom:1.3pt solid #000;line-height:16pt;break-inside:avoid}}td{{border:.5pt solid #000;padding:1.5pt 6pt;text-align:center;text-indent:0}}td:first-child{{border-left:0}}td:last-child{{border-right:0}}td.l{{text-align:left}}
tr{{break-inside:avoid}}td:has(.scripts){{line-height:1.85em}}
math{{font-family:"Cambria Math","STIX Two Math","Latin Modern Math",math;math-style:normal;font-size:1em;font-style:normal;white-space:nowrap}}
math mtext{{font-family:"Times New Roman",serif;font-style:normal}}
td:has(math){{padding-block:3pt}}p:has(mfrac),figcaption:has(mfrac){{padding-block:2pt}}
td:has(.up:not(:empty)){{padding-top:.62em}}td:has(.dn:not(:empty)){{padding-bottom:.64em}}
.ar{{display:inline-block;position:relative;height:1em;vertical-align:-.12em;margin:0 .4em;text-indent:0}}.ar svg{{position:absolute;left:0;top:.28em;overflow:visible}}.up,.dn{{position:absolute;left:0;right:0;text-align:center;white-space:nowrap;font-size:.8em;line-height:1}}.up{{bottom:.80em}}.dn{{top:.98em}}
.ar.rev .up,.ar.rev .dn{{font-size:{.5*round(s.z*1.5)/s.z:.5f}em}}.ar.rev .up{{bottom:1.06em}}.ar.rev .dn{{top:1.28em}}.ar.rev .hp{{margin-right:0}}
</style><body>{s.blocks(B, s.W)}</body></html>'''


def _svg(w, body): return f'<svg width="{w:.1f}pt" height="5pt" viewBox="0 0 {w:.1f} 5" fill="none" stroke="#000" stroke-width=".55">{body}</svg>'
ARROW = {"eq": lambda w: _svg(w, f'<path d="M0 1.6H{w:.1f}M0 4H{w:.1f}"/>'),
         "arr": lambda w: _svg(w, f'<path d="M0 2.8H{w - 3:.1f}"/><path d="M{w:.1f} 2.8l-4.6 -1.5v3z" fill="#000" stroke="none"/>'),
         "rev": lambda w: _svg(w, f'<path d="M0 1.8H{w:.1f}l-4.4 -1.7M{w:.1f} 3.9H0l4.4 1.7"/>')}


def browser():
    C = [os.environ.get("NB_BROWSER", "")] + ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "/Applications/Chromium.app/Contents/MacOS/Chromium"] + [os.path.join(os.environ.get(v, ""), p) for v in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA") for p in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe")] + [shutil.which(x) or "" for x in ("google-chrome", "chromium", "chromium-browser", "chrome", "microsoft-edge")]
    return next((c for c in C if c and os.path.exists(c)), None)


def to_pdf(doc, out):
    b = browser()
    if not b:
        h = os.path.splitext(out)[0] + ".html"
        with open(h, "w", encoding="utf-8") as stream:
            stream.write(doc)
        print(f"未找到 Chrome/Edge，已改为生成 {h}，请用浏览器打开后打印为 PDF（边距选“默认”，关闭页眉页脚）")
        return
    # 浏览器只写临时文件。失败时既不误认旧 PDF 已成功，也不覆盖用户此前的完整成品。
    target=Path(out).absolute()
    with tempfile.TemporaryDirectory(dir=str(target.parent)) as d:
        h=Path(d)/"p.html"
        h.write_text(doc,encoding="utf-8")
        result=Path(d)/"check.pdf"
        args=[b, "--headless=new", "--disable-gpu", "--disable-background-networking", "--disable-sync",
              "--no-first-run", "--no-pdf-header-footer", f"--user-data-dir={d}/u", f"--print-to-pdf={result}", h.resolve().as_uri()]
        try: r=subprocess.run(args,capture_output=True,text=True,errors="replace",timeout=120)
        except subprocess.TimeoutExpired: sys.exit("浏览器导出 PDF 超过 120 秒，请检查进程和临时目录，或使用本机 LibreOffice。原文件未替换。")
        except OSError as exc: sys.exit(f"无法启动 PDF 导出程序 {Path(b).name}，{exc}。原文件未替换。")
        blob=result.read_bytes() if result.is_file() else b""
        if r.returncode or not blob.startswith(b"%PDF-") or b"%%EOF" not in blob[-2048:]:
            hint=(r.stderr or r.stdout or "").strip()[-400:] or "未获得完整 PDF，请检查浏览器权限及本机导出环境"
            sys.exit(f"PDF 生成失败，{Path(b).name} 返回 {r.returncode}。{hint}。原文件未替换。")
        result.replace(target)
    print(f"已生成 {out}")


# ---------------------------------------------------------------- Word
def option_width(s, z):
    """没有本地转换器时，按宋体汉字和 Times 常用字形的字宽换算，单位为磅。"""
    def advance(v):
        def char(c):
            if c in "  .,:;": return .25
            if c == " ": return .2
            if c in "()[]ilItfr": return .33 if c not in "il" else .28
            if c in "mwMW": return .78 if c not in "MW" else .91
            if c in "+−=↑↓": return .58
            if c in "CGHNOUADQ": return .71
            if c in "BLFPTZSE": return .60
            if c in "aceos": return .45
            return 1 if ord(c) > 0x2e00 else .5
        return sum(char(c) for c in half(v, z))
    w = 0.
    for k, v, state in layout_tokens(s):
        if k == "pair":
            base, sub, sup = v
            w += advance(base) + .65 * max(sum(advance(t) for t,_ in row) for row in (sub,sup)) + .3
        elif k == "rev" and any(v):
            w += .7 + oe.reversible_span(*v, z) / z
        elif k in ("eq","arr","rev"):
            w += .5 + max(1.6 if k == "arr" else 1.5, .8 * max(width(t) for t in v))
        elif k == "blank": w += v or 4
        elif k == "img": w += float(v[2] or 3) * 28.35 / z
        elif k == "math": w += v.width()
        else: w += advance(v) * (.61 if k in ("sub","sup") else 1.)
    return w * z


def column_widths(rows, size, frame):
    """表格按内容定列宽。化学方程式还要计入公式边距、上下角标和较长的条件。"""
    def measure(text):
        if "![" in text: return 14 * size * 1.04
        plain = width(text) * size * 1.04
        if oe.reaction(text):
            return max(plain, option_width(text, size) + .85 * size)
        return plain

    n = max(map(len, rows))
    widths = [max([measure(part) for row in rows if j < len(row)
                   for part in row[j].split("<br>")] + [2 * size * 1.04]) + 13 for j in range(n)]
    if sum(widths) <= frame: return widths
    keep = [x if x <= frame / n * .8 else 0 for x in widths]
    rest = sum(x for x, k in zip(widths, keep) if not k)
    return [k or x * (frame - sum(keep)) / rest for x, k in zip(widths, keep)]


def to_docx(B, out, st, base, footer, fit_cache=None):
    try:
        from docx import Document
        from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT as VA, WD_TABLE_ALIGNMENT as TA
        from docx.enum.text import WD_ALIGN_PARAGRAPH as AL, WD_BREAK, WD_LINE_SPACING as LS
        from docx.oxml import OxmlElement as OE
        from docx.oxml.ns import qn
        from docx.shared import Cm, Pt
    except ImportError: nbenv.need("docx"); raise
    z, pitch = st["size"], st["pitch"]; FW = 595.3 - 2 * st["lr"]

    def el(tag, **k):
        e = OE("w:" + tag); [e.set(qn("w:" + a), str(v)) for a, v in k.items()]; return e

    def run(p, t, s=None, size=None):
        s = s or {}; t = half(t, z); r = None
        for x in re.split(f"([{CJKSYM}]+)", t):
            if not x: continue
            r = p.add_run(x); r.font.size = Pt(size or z); r.font.name = "Times New Roman"; f = r._r.get_or_add_rPr().get_or_add_rFonts(); f.set(qn("w:hAnsi"), "Times New Roman"); f.set(qn("w:cs"), "Times New Roman"); f.set(qn("w:eastAsia"), "黑体" if s.get("h") else "楷体" if s.get("k") else "宋体")
            if x[0] in CJKSYM: f.set(qn("w:hint"), "eastAsia")
            r.italic = s.get("i") or None; r.bold = s.get("b") or None; r.underline = s.get("u") or None
            if s.get("em"): r._r.get_or_add_rPr().append(el("em", val="underDot"))
        return r

    def pair(p, base, sub, sup, st, size):
        """一个原生行内公式。显式对齐上下两行，字宽由编辑器按较宽的一行决定。"""
        def child(parent, name, **attrs):
            elem = OE("m:" + name)
            for key, value in attrs.items():
                elem.set(qn("m:" + key), str(value))
            parent.append(elem)
            return elem

        def props(state, italic=False):
            q = OE("w:rPr")
            q.append(el("rFonts", ascii="Times New Roman", hAnsi="Times New Roman", eastAsia="宋体"))
            if state.get("b"): q.append(el("b"))
            if italic: q.append(el("i"))
            q.append(el("sz", val=round(2 * (size or z))))
            if state.get("u"): q.append(el("u", val="single"))
            if state.get("em"): q.append(el("em", val="underDot"))
            return q

        math = child(p._p, "oMath")
        obj = child(math, "sSubSup")
        pr = child(obj, "sSubSupPr")
        child(pr, "alnScr", val=1)
        child(pr, "ctrlPr").append(props(st))
        for key, pieces in (("e", [(half(base, z), st)]), ("sub", sub), ("sup", sup)):
            part = child(obj, key)
            for text, state in pieces:
                r = child(part, "r")
                child(child(r, "rPr"), "nor")
                r.append(props(state, state.get("i" if key == "e" else "si")))
                child(r, "t").text = text
        center_line(p)

    def center_line(p):
        """行内对象随正文居中，不改变段落本身的左右对齐和悬挂缩进。"""
        pp = p._p.get_or_add_pPr()
        if pp.find(qn("w:textAlignment")) is None:
            pp.insert_element_before(el("textAlignment", val="center"), "w:textboxTightWrap", "w:outlineLvl",
                                     "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr", "w:pPrChange")

    inline = {}
    marked_paragraphs = set()

    def align_pictures():
        """对齐同一段的图文，包括用制表位并排的多个选项。保持原有图像和纵横比。"""
        for p, images in inline.items():
            # 独占一格的图、图题、整幅题图仍按原规则，不为它们加文字留白。
            if not p.text.strip() and p._p.find(qn("m:oMath")) is None: continue
            center_line(p)
            # 各图共用等高版框。先去掉画布内部分留白，再按正文与图框的中线展开版框。
            half = max(max(a, h - a) - pad for pc, h, a, pad in images)
            offset = min(.60 * z, .45 * half)
            for pc, h, a, _ in images:
                top, bottom = half - a + offset, half - (h - a)
                if h <= 0 or max(abs(top),abs(bottom)) < .01: continue
                fill = pc._inline.find(".//" + qn("pic:blipFill"))
                rect = OE("a:srcRect")
                rect.set("t", str(-round(100000 * top / h)))
                rect.set("b", str(-round(100000 * bottom / h)))
                fill.insert_element_before(rect, "a:stretch", "a:tile")
                pc.height = Pt(h + top + bottom)

    connections = {}

    def conn(p, kind, a, b, s):
        # 同一段后面还可能有角标、行内图或下方条件。等这些信息齐全，再决定连接符的写法。
        run(p, " ", s)
        pos = p.add_run()._r
        connections.setdefault(p, []).append((pos, kind, a, b))
        run(p, " ", s)

    def add_connection(pos, kind, a, b, centered):
        """单上注使用可编辑拼音指南，压小基字符的字框并横向展开。双注用原生上下限。"""
        label = round(1.5 * z)
        n = max(2, round(max(width(a), width(b)) + .15))
        core = {"eq": "═" * n, "arr": "⟶", "rev": "⇌"}[kind]

        base_size = round(z * (1.0 if kind == "eq" else 1.3))

        def word(txt, base, compact=False):
            e = OE("w:r")
            q = OE("w:rPr")
            font = "Cambria Math" if base and kind != "eq" else "Times New Roman"
            q.append(el("rFonts", ascii=font, hAnsi=font, eastAsia=font if base else "宋体"))
            sz = base_size if compact else round(z * 2) if base else label
            if base:
                # 只改变带条件连接符的字框。普通等号、正文字号和离子电荷不受影响。
                scale = (120 if compact else 100) if kind == "eq" else 75 * n if kind == "arr" else 97 * n
                q.append(el("w", val=min(600, round(scale * 2 * z / sz))))
                if compact: q.append(el("position", val=round(.30 * z if kind == "eq" else .17 * z)))
            q.append(el("sz", val=sz))
            e.append(q)
            t = OE("w:t"); t.text = txt; e.append(t)
            return e

        def limit(parent, op, top, bottom):
            if top or bottom:
                h = OE("m:limUpp" if top else "m:limLow")
                parent.append(h)
                x = OE("m:e"); h.append(x)
                limit(x, op, "", bottom if top else "")
                v = OE("m:lim"); h.append(v)
                label_run(v, top or bottom, False)
            else:
                label_run(parent, op, True)

        def label_run(parent, txt, base):
            m = OE("m:r"); parent.append(m)
            q = OE("m:rPr"); q.append(OE("m:nor")); m.append(q)
            pr = OE("w:rPr")
            font = "Cambria Math" if base and kind != "eq" else "Times New Roman"
            pr.append(el("rFonts", ascii=font, hAnsi=font, eastAsia="宋体"))
            # WPS 将段落级兼容图形整组跳过。直接用原生上下限，只伸展中间的可逆号。
            # 上下限会由公式引擎缩小一档，条件按正文字号写入，避免再缩小一次。
            if base and kind == "rev":
                pr.append(el("w", val=oe.reversible_scale(a, b, z)))
            pr.append(el("sz", val=round(z * 2) if base or kind == "rev" else label))
            m.append(pr)
            t = OE("m:t"); t.text = txt; m.append(t)

        if centered and (a or b):
            obj = OE("m:oMath")
            # 公式和图使用上下居中。缺少一侧条件时用不换行空格平衡上下两侧的高度。
            limit(obj, core, a or "\u00a0", b or "\u00a0")
            pos.getparent().replace(pos, obj)
        elif a:
            # hpsRaise 以半磅为单位；部分转换器忽略它，按基字符字号算批注高度。
            outer, ruby, prop = OE("w:r"), OE("w:ruby"), OE("w:rubyPr")
            for k, val in (("rubyAlign", "center"), ("hps", label), ("hpsRaise", round(z * 1.3)),
                           ("hpsBaseText", base_size), ("lid", "zh-CN")):
                prop.append(el(k, val=val))
            ruby.append(prop)
            rt = OE("w:rt"); rt.append(word(a, False)); ruby.append(rt)
            rb = OE("w:rubyBase"); rb.append(word(core, True, True)); ruby.append(rb)
            outer.append(ruby); pos.getparent().replace(pos, outer)
        else:
            pos.getparent().replace(pos, word(core, True))

    def align_connections():
        for p, items in connections.items():
            annotated = any(a or b for _, _, a, b in items)
            reversible = any(k == "rev" and (a or b) for _, k, a, b in items)
            center = reversible or p in inline or p._p.find(qn("m:oMath")) is not None or any(b for _, _, _, b in items)
            if center and annotated: center_line(p)
            for pos, kind, a, b in items:
                add_connection(pos, kind, a, b, center)
            if annotated:
                pf = p.paragraph_format
                height = pitch + (9 if center else 3)
                if pf.line_spacing_rule != LS.AT_LEAST:
                    pf.line_spacing_rule = LS.EXACTLY
                pf.line_spacing = Pt(max((pf.line_spacing or Pt(0)).pt, height))

    def pic(p, g, maxcm, in_text=False):
        f=find(g[1],base)
        # 流对象让 Word 使用中性内部文件名，不把答案、结构或本地路径写成替代文字。
        data=io.BytesIO(stamp.student_file(f)) if TEACHER is None else f
        r=p.add_run()
        pc=r.add_picture(data,width=Cm(float(g[2]))) if g[2] else r.add_picture(data)
        if pc.width > Cm(maxcm): k = Cm(maxcm) / pc.width; pc.width = int(pc.width * k); pc.height = int(pc.height * k)
        if in_text and pc.height:
            h = pc.height.pt
            axis, margin = picture_geometry(f)
            inline.setdefault(p, []).append((pc, h, h * axis, h * margin))

    def rich(p, t, s0=None, size=None, maxcm=14.):
        tall = marked = False
        for k, v, s in layout_tokens(t, s0):
            marked |= bool(s.get("em"))
            if k == "text": run(p, v, s, size)
            elif k == "math":
                mathx.omml(p._p, v, size or z, s)
                tall = True
                center_line(p)
            elif k == "pair": pair(p, *v, s, size)
            elif k == "sub": run(p, v, {**s, "i": s.get("si", False)}, size).font.subscript = True
            elif k == "sup": run(p, v, {**s, "i": s.get("si", False)}, size).font.superscript = True
            elif k=="blank":
                if v:
                    run(p, "\u3000"*v, {**s,"u":True},size)
                    # 末尾仅有全角空格的答题线会被部分排版器折叠。分开写入零宽分隔符，
                    # 使打印时保留全长，读回 Word 时仍能用单个带下划线的 run 计空。
                    run(p, "\u200b",s,size)
                    p.alignment=AL.LEFT
                else:
                    for x in ("\u00a0"*6,"▲","\u00a0"*6): run(p,x,{**s,"u":True},size)


            elif k == "img":
                pic(p, v, maxcm, True)
                if mathx.has_math(v[0]): rich(p, " "+v[0], s, size, maxcm)
                tall = True
            else: conn(p, k, *v, s)
        if tall:
            p.paragraph_format.line_spacing_rule = LS.AT_LEAST
            p.paragraph_format.line_spacing = Pt(pitch)
        if marked: marked_paragraphs.add(p._p)
        return p

    d = Document(); sec = d.sections[0]; sec.page_width, sec.page_height = Pt(595.3), Pt(841.9); sec.left_margin = sec.right_margin = Pt(st["lr"]); sec.top_margin, sec.bottom_margin = Pt(st["top"]), Pt(st["bottom"]); sec.footer_distance = Pt(48)
    N = d.styles["Normal"]; N.font.name = "Times New Roman"; N.font.size = Pt(z); N.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体"); N.paragraph_format.space_after = Pt(0); N.paragraph_format.line_spacing_rule = LS.EXACTLY; N.paragraph_format.line_spacing = Pt(pitch)
    fp = sec.footer.paragraphs[0]; fp.alignment = AL.CENTER; run(fp, (footer + "    " if footer else "") + "第 ")
    for code, tail in (("PAGE", " 页（共 "), ("NUMPAGES", " 页）")):
        for typ in ("begin", None, "end"):
            r = p_r = fp.add_run(); r.font.size = Pt(z); r.font.name = "Times New Roman"
            if typ: r._r.append(el("fldChar", fldCharType=typ))
            else: e = OE("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = f" {code} "; r._r.append(e)
        run(fp, tail)

    def table(box, r, c, W):
        t = box.add_table(rows=r, cols=c) if not hasattr(box, "_tc") else box.add_table(r, c); t.alignment = WD_TABLE_ALIGNMENT.CENTER; return t

    def border(t):
        pr = t._tbl.tblPr; e = OE("w:tblBorders"); [e.append(el(k, val="single" if w else "nil", sz=w, space=0, color="000000")) for k, w in (("top", 12), ("left", 0), ("bottom", 12), ("right", 0), ("insideH", 4), ("insideV", 4))]
        nx = next((x for x in pr if x.tag in {qn("w:" + k) for k in ("shd", "tblLayout", "tblCellMar", "tblLook")}), None); pr.append(e) if nx is None else nx.addprevious(e)

    def cap(p, t): p.alignment = AL.CENTER; rich(p, t, {"h": True}, 9)

    def loose(p): p.paragraph_format.line_spacing_rule = LS.SINGLE; return p

    pending = []
    def inline_reaction(p, x, frame, available, *, stem=False):
        parts = oe.split(x, stem=stem)
        # 整行放得下时保留连续文字。末尾仅多出一两个字时，完整设问一起进下一行。
        if not parts and stem:
            tail = oe.final_prompt(x)
            if tail and available - 2*z < option_width(x,z) < available + 4*z:
                parts = tail
        if not parts:
            rich(p, x)
            return
        lead, gap, reaction = parts
        rich(p, lead)
        sep = run(p, gap) if gap else p.add_run()
        rich(p, reaction)
        p.paragraph_format.keep_together = True
        pending.append(((x, round(available, 3), z, st["lr"], frame, p.paragraph_format.first_line_indent), p, sep, frame))

    def fit_reactions():
        # 两套卷相同的题干与选项只测一次。没有转换器时，仍可直接写出可编辑的 Word。
        cache = fit_cache if fit_cache is not None else {}
        samples = {key:(p, gap, frame) for key, p, gap, frame in pending if key not in cache}
        if samples:
            cache.update(oe.needs_breaks(samples, st))
            if not all(key in cache for key in samples):
                print("部分段落按字宽估算换行，请在本机查看版面。")
                for key in samples:
                    if key not in cache:
                        x, available = key[:2]
                        lead, gap, eq = oe.split(x, stem=True) or oe.final_prompt(x)
                        # 极长说明已占满若干行时，利用最后一行的余量。
                        width_lead = option_width(lead, z)
                        if width_lead > available:
                            para = samples[key][0].paragraph_format
                            hanging = (para.first_line_indent or Pt(0)).pt
                            rest = max(z, available + hanging)
                            used = (width_lead - available) % rest
                            available = (rest - used) if used else 0
                        else:
                            available -= width_lead
                        cache[key] = option_width(gap + eq, z) > available
                        if cache[key] and gap == "　" and option_width(" " + eq, z) <= available:
                            cache[key] = "compact"
        for key, p, gap, _ in pending:
            if cache[key] == "compact":
                gap.text = " "
            elif cache[key]:
                gap.clear()
                gap.add_break()
                # 两端对齐会把手动断行前的说明拉满整行。
                p.alignment = AL.LEFT

    def render(B, box, W):
        first = [box.paragraphs[0]] if hasattr(box, "_tc") else []
        new_page = False
        def para(al=AL.JUSTIFY):
            nonlocal new_page
            p = first.pop() if first else box.add_paragraph()
            p.alignment = al
            if new_page:
                p.paragraph_format.page_break_before = True
                new_page = False
            return p
        section=""
        for n, b in enumerate(B):
            t = b["t"]
            section=_section(b,section)
            following=B[n+1] if n+1<len(B) else None
            link=_link(b,following)
            if t == "page":
                # 分页附在下一段，不让一个空的分页段落被挤到新页。表格前保留极小的分页段。
                if n + 1 < len(B):
                    follow = B[n+1]
                    if follow["t"] in ("table", "side", "page") or (follow["t"] == "figs" and len(follow["imgs"]) > 1):
                        q = para(); q.paragraph_format.line_spacing = Pt(1)
                        q.add_run().add_break(WD_BREAK.PAGE)
                    else:
                        new_page = True
                continue
            if t in ("figs", "side", "table") and box.paragraphs:
                previous = box.paragraphs[-1]
                if previous._p in marked_paragraphs:
                    previous.paragraph_format.space_after = Pt(4)
                    previous.paragraph_format.keep_with_next = True
            if t == "p":
                p = para()
                p.paragraph_format.left_indent = Pt(b["ind"] * z)
                p.paragraph_format.first_line_indent = Pt(b["first"] * z)
                inline_reaction(p, b["s"], W, W - (b["ind"] + b["first"]) * z, stem=True)
                pf=p.paragraph_format
                pf.widow_control=True
                if b.get("review_keep"): pf.keep_together=True
                if link:
                    pf.keep_with_next=True
                    if width(b["s"])<=W/z*4: pf.keep_together=True
                if section and not IMG.search(b["s"]) and not oe.reaction(b["s"]) and "<em>" not in b["s"]:
                    if section=="archive" and not b.get("q") and b.get("first")==0:
                        pf.left_indent=Pt(0)
                    complex_line=p._p.find(qn("m:oMath")) is not None or bool(re.search(r"ce\{|\^|_\{|[↑↓]|<sup|<sub|▲",b["s"]))
                    # 末尾保留一小组完整的命题档案，化学排式仍按实际内容增高。
                    if section=="archive":
                        if width(b["s"])<W/z*7: pf.keep_together=True
                        tail=B[n:]
                        if 1<len(tail)<=4 and all(q["t"]=="p" for q in tail) and sum(width(q["s"]) for q in tail)<W/z*13:
                            pf.keep_with_next=True
                    pf.line_spacing=Pt(z*((1.5 if complex_line else 1.4) if section=="archive" else 1.65))
                    pf.line_spacing_rule=LS.AT_LEAST if complex_line else LS.EXACTLY
            elif t == "opts":
                c = b["cols"]; A = W - b["ind"] * z
                total=len(b["items"])
                compact=not any("![" in x for x in b["items"]) and sum(width(x) for x in b["items"]) < 3*A/z and (not n or B[n-1]["t"]!="figs")
                for k in range(0, total, c):
                    p = para(AL.LEFT); pf = p.paragraph_format; pf.left_indent = Pt((b["ind"] + (0 if c > 1 else 1.25)) * z); pf.first_line_indent = Pt(0 if c > 1 else -1.25 * z); [pf.tab_stops.add_tab_stop(Pt(b["ind"] * z + A / c * (j + 1))) for j in range(c - 1)]
                    pf.keep_together=True
                    if k+c<total and (compact or k==0 or k+2*c==total):
                        pf.keep_with_next=True
                    for j, x in enumerate(b["items"][k:k + c]):
                        if j: p.add_run("\t")
                        if c == 1: inline_reaction(p, x, W, A)
                        else: rich(p, x)
            elif t == "eqn":
                p = para(AL.LEFT); p.paragraph_format.left_indent = Pt(b["ind"] * z); [p.paragraph_format.tab_stops.add_tab_stop(Pt((b["ind"] + b["at"] + sum(b["cw"][:j])) * z)) for j in range(len(b["b"]))]; rich(p, b["a"])
                for x in b["b"]: p.add_run("\t"); rich(p, x)
            elif t == "figs":
                g = b["imgs"]; mx = W / 28.35 / len(g) - .3
                if len(g) == 1:
                    p = loose(para(AL.CENTER)); pic(p, g[0], mx)
                    if g[0][0]:
                        p.paragraph_format.keep_with_next=True
                        p=para()
                        cap(p,g[0][0])
                    if link: p.paragraph_format.keep_with_next=True
                else:
                    T = table(box, 2, len(g), W)
                    for k, x in enumerate(g): p = loose(T.cell(0, k).paragraphs[0]); p.alignment = AL.CENTER; T.cell(0, k).vertical_alignment = VA.BOTTOM; pic(p, x, mx); cap(T.cell(1, k).paragraphs[0], x[0])
                    for row_index,tr in enumerate(T.rows):
                        tr._tr.get_or_add_trPr().append(el("cantSplit"))
                        for cell in tr.cells:
                            cell.paragraphs[0].paragraph_format.keep_with_next=(row_index==0 or link)
            elif t == "side":
                w = b["w"] * 28.35; T = table(box, 1, 2, W)
                # 侧图、图题及对应选项成组放置，避免图题独占下一页。
                T.rows[0]._tr.get_or_add_trPr().append(el("cantSplit"))
                T.autofit = False; l, r = T.rows[0].cells; l.width, r.width = Pt(W - w - 14), Pt(w + 14); T.columns[0].width, T.columns[1].width = l.width, r.width; l.vertical_alignment = r.vertical_alignment = VA.CENTER; pr = T._tbl.tblPr; m = OE("w:tblCellMar"); [m.append(el(k, w=0, type="dxa")) for k in ("left", "right")]
                nx = pr.find(qn("w:tblLook")); pr.append(m) if nx is None else nx.addprevious(m); render(b["body"], l, W - w - 14); p = loose(r.paragraphs[0]); p.alignment = AL.CENTER; pic(p, b["img"], b["w"])
                if b["img"][0]:
                    p.paragraph_format.keep_with_next = True
                    cap(r.add_paragraph(), b["img"][0])
            elif t == "table":
                R = b["rows"]; n = max(map(len, R)); T = table(box, len(R), n, W); border(T); T.autofit = False; T.alignment = TA.CENTER
                w = column_widths(R, z, W)
                for c in range(n):
                    T.columns[c].width = Pt(w[c])
                    for q in T.columns[c].cells: q.width = Pt(w[c])
                long = longcols(R)
                together=_table_lines(R,w,z)<=17
                for a, r in enumerate(R):
                    pr=T.rows[a]._tr.get_or_add_trPr()
                    if _table_lines([r],w,z)*max(16,z*1.6)<620: pr.append(el("cantSplit"))
                    if a==0 and b.get("header",True): pr.append(el("tblHeader"))
                    for c in range(n):
                        x = r[c] if c < len(r) else ""
                        q = T.cell(a, c)
                        q.vertical_alignment = VA.CENTER
                        p = q.paragraphs[0]
                        if a+1<len(R) and (together or a==0 or a==len(R)-2):
                            p.paragraph_format.keep_with_next=True
                        p.paragraph_format.line_spacing_rule = LS.AT_LEAST
                        paired = any(k in ("pair", "math") for k, _, _ in layout_tokens(x))
                        p.paragraph_format.line_spacing = Pt(max(pitch, 18) if paired else 16)
                        if paired or oe.reaction(x):
                            # 只给含公式的单元格留白，防止下标、向下箭头挨到横线。
                            mar = OE("w:tcMar")
                            for side, space in (("top", 20), ("bottom", 48)):
                                mar.append(el(side, w=space, type="dxa"))
                            q._tc.get_or_add_tcPr().insert_element_before(mar, "w:textDirection", "w:vAlign")
                        p.alignment = AL.LEFT if a and c in long else AL.CENTER
                        rich(p, x, None, None, W / 28.35 / n - .4)
            elif t in ("title", "part"): p = para(AL.CENTER); p.paragraph_format.space_before = Pt(14 if t == "part" else 4); p.paragraph_format.space_after = Pt(4); p.paragraph_format.keep_with_next = True; rich(p, b["s"], {"h": True}, 14)
            elif t == "big": p = para(); p.paragraph_format.left_indent = Pt(2 * z); p.paragraph_format.first_line_indent = Pt(-2 * z); p.paragraph_format.keep_with_next = True; rich(p, b["a"], {"h": True}); rich(p, f'<k>{b["b"]}</k>')
            elif t == "space":
                if getattr(box, "paragraphs", None): box.paragraphs[-1].paragraph_format.keep_with_next = True      # 设问与作答空白不分页
                for q in [para() for _ in range(b["n"])][:-1]: q.paragraph_format.keep_with_next = True
            elif t == "head":
                k, x = b["k"], b["s"]; p = para(); pf = p.paragraph_format
                if k == "secret": rich(p, x, {"h": True}, 12)
                elif k == "title": p.alignment = AL.CENTER; pf.line_spacing = Pt(27); rich(p, x, None, 18)
                elif k == "subject": p.alignment = AL.CENTER; pf.line_spacing = Pt(32); run(p, ("　　" if len(x) < 4 else "").join(x), {"h": True}, 20)
                elif k == "id": pf.left_indent = Pt(z); run(p, "姓名"); run(p, "\u00a0" * 28, {"u": True}); run(p, "\u00a0" * 48); run(p, "准考证号"); run(p, "\u00a0" * 60, {"u": True})
                elif k == "intro": pf.left_indent = Pt(z); pf.space_after = Pt(11); rich(p, x)
                elif k == "notice": rich(p, x, {"h": True}, 10.5)
                elif k == "note": pf.first_line_indent = Pt(2 * z); rich(p, f"<k>{x}</k>")
                elif k == "mass": pf.first_line_indent = Pt(2 * z); p.alignment = AL.LEFT; rich(p, f"<k>{str(b['n']) + '.' if b.get('n', 0) > 1 else ''}可能用到的相对原子质量：</k>"); run(p, "　".join(re.sub(r"\s", "\u00a0", y) for y in re.split(r"\s{2,}|　+", x)))
    render(B, d, FW); align_pictures(); align_connections(); fit_reactions(); d.save(out); print(f"已生成 {out}")


def main():
    from nbflow import editions
    from nbflow.store import Stop
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("src"); ap.add_argument("-o", "--out", nargs="+", required=True); ap.add_argument("--style", choices=list(STYLES), default="zhejiang"); ap.add_argument("--footer", default="化学试题"); ap.add_argument("--edition", choices=["student", "teacher"])
    ap.add_argument("--teacher-mode", choices=("full","answers","source"), default="full",
                    help="默认教师详解。仅明确要求只给答案用 answers，原稿只排版用 source")
    a = ap.parse_args()
    st = STYLES[a.style]
    base = os.path.dirname(os.path.abspath(a.src))
    with open(a.src, encoding="utf-8") as stream:
        src = stream.read()
    two = bool(re.search(r"(?m)^\s*%[ts](?:\{|\s)|\[\[.+?\]\]", src))
    fit_cache = {}
    def for_teacher(o):
        if a.edition: return a.edition == "teacher"
        name = os.path.splitext(os.path.basename(o))[0]
        if re.search(r"(?:学生版?|student)$",name,re.I): return False
        return bool(re.search(r"教师|答案|teacher", name, re.I))
    if two and a.teacher_mode=="full" and any(map(for_teacher,a.out)):
        issues = editions.missing(edition(src,False),edition(src,True))
        if issues: sys.exit("\n".join(issues[:6]))
    for o in a.out:
        t = for_teacher(o)
        foot = a.footer + ("" if not two or re.search(r"[学教][生师]版", a.footer) else "　教师版" if t else "　学生版")
        global TEACHER; TEACHER = True if t or not two and not a.edition and not re.search("学生|student",os.path.basename(o),re.I) else None          # None：学生版，不许出现教师版的图
        visible = edition(src, t) if two else src
        if t and a.teacher_mode=="answers":
            try: visible = editions.answers(visible)
            except Stop as exc: sys.exit(str(exc))
        for note in mathx.warnings(visible): print("公式请核：" + note, file=sys.stderr)
        B, _ = parse(visible.split("\n"), (595.3 - 2 * st["lr"]) / st["size"])
        if two: print("教师版（含答案）：" if t else "学生版（不含答案）：", end="")
        if o.lower().endswith(".pdf"): to_pdf(Html(st, base, foot).page(B), o)
        elif o.lower().endswith(".docx"): to_docx(B, o, st, base, foot, fit_cache)
        elif o.lower().endswith(".html"):
            with open(o, "w", encoding="utf-8") as stream:
                stream.write(Html(st, base, foot).page(B))
            print(f"已生成 {o}")
        else: sys.exit(f"不支持的输出格式：{o}")


if __name__ == "__main__":
    try: main()
    except mathx.FormulaError as exc: sys.exit("公式请核：" + str(exc))
