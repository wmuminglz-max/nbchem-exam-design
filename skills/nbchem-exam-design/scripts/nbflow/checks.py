"""题面、一致性、方程式、泄答、版面、撞题六类检查。每个函数返回 (应改, 请核)。"""
import os, re, subprocess, sys, zipfile
from . import text as T

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


SAY = r"下列[^。\n▲]{0,16}?(?:说法|叙述|推测|判断|操作|描述)[^。\n▲]{0,8}?(?:正确|不正确|合理|不合理|错误)的是"


def seat(text):
    """浙江卷大题的题位：20 有机合成，19 化学实验，18 反应原理，17 元素与结构；认不出返回 None。"""
    t = T.plain(text)
    if re.search(r"合成路线|按(?:以下|如下)路线|用流程图表示", t) and len(T.ORG.findall(t)) >= 2: return 20
    if re.search(r"(?:实验|操作)(?:流程|步骤|方案)|装置(?:示意)?图|仪器\s*[a-zA-Z]?\s*的名称|步骤\s*[ⅠⅡⅢⅣⅤ]", t) and re.search(r"制备|探究|测定|提纯|合成|配制|标定", t): return 19
    if re.search(r"平衡常数|反应速率|转化率|电极反应|ΔH|自发", t): return 18
    if re.search(r"晶胞|基态|电子排布|杂化|配位", t): return 17
    return None


def zhejiang(doc, need, kind="命题"):
    """浙江选考卷大题的小问习惯：第 19、20 题每年都有一问“下列说法正确（不正确）的是”。→ (应改, 请核)"""
    must, ask = [], []
    if "浙江" not in str(need.get("卷型") or "浙江"): return must, ask
    for it in doc.items:
        if it.kind != "大题": continue
        k = seat(it.text)
        if k is None: continue
        say = [T.plain(t) for t in it.parts.values() if re.search(SAY, T.plain(t)) and len(re.findall(r"(?m)^\s*[A-D]\s*[．.、]", t)) >= 4]
        if not say:
            what = {20: ("有机合成", "路线中的物质或步骤", "官能团性质、反应类型、试剂作用、手性碳、杂化方式、酸碱性、能否使溴水褪色"),
                    19: ("化学实验", "本实验的操作和条件", "试剂预处理、加料方式、控温方法、尾气处理、终点判断、换用溶剂的影响")}.get(k)
            if what and kind in ("命题", "组卷", "文献改题"):
                must.append(f"第 {it.no} 题是{what[0]}大题。浙江卷第 {k} 题在 2025 年 1 月、6 月和 2026 年 6 月三卷里都有一问“下列说法正确（或不正确）的是”，"
                            f"四个选项都落在{what[1]}上，常考{what[2]}。补上这一问，一般 2 分，选项写成 A．到 D．四行。见 references/zhejiang-papers.md")
            elif what: ask.append(f"第 {it.no} 题是{what[0]}大题，浙江卷第 {k} 题每年都有一问“下列说法正确（或不正确）的是”。改题时确认是否保留或补上")
            elif k == 17: ask.append(f"第 {it.no} 题像第 17 题。三卷第 17 题都有一问选择（原子结构说法正误，或选测定方法），确认是否需要")
            continue
        if k == 20 and sum(bool(re.search(r"化合物\s*[A-Z]|[A-Z]\s*[→＋+]\s*[A-Z]|[A-Z]\s*的", l)) for l in re.findall(r"(?m)^\s*[A-D]\s*[．.、]\s*(.*)$", say[0])) < 3:
            ask.append(f"第 {it.no} 题的说法题，选项大多没有落在路线上的物质或步骤（写成“化合物 B……”“C→D 的反应……”），真卷四个选项都要学生回到路线里找依据")
    return must, ask


def surface(doc, need, kind="命题"):
    """题面写法和分值。"""
    import itemcheck
    must, ask = [], []; whole = doc.src
    if doc.leak: must.append("“参考答案”没有包在 %t{ … %t} 里，会印到学生卷上")
    must += [f"还有没写完的地方：{x}" for x in T.holes(whole)] + T.sketch(whole)
    if len({x.no for x in doc.items})!=len(doc.items): must.append("题目编号重复，请同步重排题号、评分细则和解析")
    if not doc.items: return must + ["没有识别到题目。每题以“1．”开头，分问以“（1）”开头，各占一行"], ask
    if not doc.key.strip(): must.append("没有“## 参考答案与评分细则”")
    if not doc.ana.strip(): must.append("没有“## 解析”")
    for it in doc.items:
        if it.kind == "选择":
            miss = [x for x in "ABCD" if x not in it.options]
            if miss: must.append(f"第 {it.no} 题缺少选项 {'、'.join(miss)}")
            if not re.search(r"[（(][\s　]*[）)]|的是|正确|错误|合理", it.stem): ask.append(f"第 {it.no} 题的题干没有明确的设问")
            continue
        if not it.blanks: must.append(f"第 {it.no} 题没有空。要学生填的地方写成 [[答案]]，学生版会自动变成 ▲"); continue
        for n, t in it.parts.items():
            if not T.BLANK.search(t) and not re.search(r"画出|补画|在图|写出[^。]{0,20}路线|设计", t): must.append(f"第 {it.no} 题（{n}）没有空，也没有写明要学生画什么、设计什么")
        stu = re.sub(r"⟦\d+⟧", "▲", _edition(it.text)); rows = [r for r in doc.rows if r["no"] == it.no]
        k = "\n".join(f"{r['label']}{T.plain(r['ans'])}" for r in rows); m, a, _ = itemcheck.examine(stu + ("\n## 参考答案\n" + k if k else ""), say=lambda *_: None)
        must += [f"第 {it.no} 题：{x}" for x in m if not x.startswith("方程式")]; ask += [f"第 {it.no} 题：{x}" for x in a]
    m, a = zhejiang(doc, need, kind); must += m; ask += a
    return must, ask


def _edition(t):
    import build_paper
    return build_paper.edition(t, False)


def equal(a,b):
    """只自动认可相同写法或数值与单位精确相同。修约、精度和其他等价表述交逐空复核。"""
    x,y=T.norm(a),T.norm(b)
    if x==y and x and "[图]" not in x: return True
    from decimal import Decimal, InvalidOperation
    pat=r"([+\-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+\-]?\d+)?)([a-zA-Z%℃·/μ⁻¹²³]+)?"
    p,q=re.fullmatch(pat,x),re.fullmatch(pat,y)
    if not p or not q or p[2]!=q[2]: return False
    try: return Decimal(p[1])==Decimal(q[1])
    except InvalidOperation: return False


def consistent(doc):
    """题面里的空、答案表、解析、分值四处要说同一件事。"""
    must, ask = [], []
    numbers={it.no for it in doc.items}
    orphan=(set(doc.letters)|{r["no"] for r in doc.rows})-numbers
    if orphan: must.append("答案表列出了不存在的题号 "+"、".join(sorted(orphan)))
    for it in doc.items:
        why = doc.why.get(it.no, ""); w = len(re.sub(r"\s|^\d+[．.、]", "", T.plain(why)))
        if not why.strip(): must.append(f"第 {it.no} 题没有解析")
        elif re.search(r"已?(?:逐[条项一]|全部|认真)?(?:检查|核对|核实|复核|审核)(?:过|完毕|完成)?[，,]?\s*(?:均|都|全部)?(?:没有|无|未发现)(?:任何)?(?:问题|错误)|(?:均|都|全部)(?:正确|无误|符合要求)", T.plain(why)): must.append(f"第 {it.no} 题的解析写的是检查结论，不是解析。逐问写出推理过程")
        elif w < (30 * max(1, len(it.parts)) if it.kind == "大题" else 40): must.append(f"第 {it.no} 题的解析只有 {w} 字，没有逐{'问' if it.kind == '大题' else '项'}说明")
        if it.kind == "选择":
            k = doc.letters.get(it.no)
            if not k: must.append(f"第 {it.no} 题没有答案。答案表写成“| 题号 | 1 | 2 |”“| 答案 | C | D |”两行"); continue
            tells = set(re.findall(r"故?(?:本题)?(?:应|答案)?选(?:择)?\s*([A-D])(?![A-Za-z])|答案\s*(?:为|是|[:：])\s*([A-D])(?![A-Za-z])", T.plain(why))); tells = {a or b for a, b in tells}
            if tells and tells != {k}: must.append(f"第 {it.no} 题答案表写 {k}，解析写的是 {'、'.join(sorted(tells))}")
            neg = bool(re.search(r"(?:不正确|错误|不合理|不能|不符合|不可能)[^。\n]{0,8}(?:是|有)", T.plain(it.stem)))
            for x, v in re.findall(r"(?<![A-Za-z])([A-D])\s*(?:项|选项)?\s*[，、:：]?\s*(不正确|正确|错误|合理|不合理)(?=[。；，,;\n]|$)", T.plain(why)):
                good = v in ("正确", "合理")
                if (x == k) == (good if neg else not good): must.append(f"第 {it.no} 题要选{'错误' if neg else '正确'}的，答案是 {k}，解析却说 {x} {v}")
            for x in "ABCD":
                if why.strip() and not re.search(rf"(?<![A-Za-z]){x}(?![A-Za-z])", T.plain(why)): ask.append(f"第 {it.no} 题的解析没有说到 {x} 项")
            continue
        rows = [r for r in doc.rows if r["no"] == it.no]
        if not rows: must.append(f"第 {it.no} 题在答案表里没有对应的行。表头写“| 空 | 答案 | 分 | 细则 |”，第一列写（1）①一类的空号"); continue
        G, H = {}, {}
        for b in it.blanks: G.setdefault(b["label"], []).append(b)
        for r in rows: H.setdefault(r["label"], []).append(r)
        for l, B in G.items():
            R = H.get(l) or [r for k, v in H.items() if k and l.startswith(k) for r in v]
            if not R: must.append(f"第 {it.no} 题{l or '的空'}在答案表里找不到"); continue
            key = "；".join(r["ans"] for r in R)
            for b in B:
                a, k = T.norm(b["ans"]), T.norm(key)
                if T.IMG.search(b["ans"]):
                    required={x.group(2) for x in T.IMG.finditer(b["ans"])}
                    actual={x.group(2) for x in T.IMG.finditer(key)}
                    if not required.issubset(actual): must.append(f"第 {it.no} 题{l}的答案图与细则图不一致")
                    continue
                refs=re.findall(r"见(?:答案)?图\s*(\d+)",b["ans"])
                if refs:
                    for ref in refs:
                        if ref not in re.findall(r"见(?:答案)?图\s*(\d+)",key) or not re.search(rf"!\[(?:答案)?图\s*{ref}\]",doc.tea):
                            must.append(f"第 {it.no} 题{l}引用的答案图 {ref} 缺失或不一致")
                    continue
                if equal(b["ans"],key) or (a and (len(B)>1 or len(R)>1) and a in k) or (len(a)>=4 and a in k and not re.fullmatch(r"[\d.+-]+",a)): continue
                if T.width(b["ans"]) <= 14: must.append(f"第 {it.no} 题{l}：题面标记的答案是“{T.plain(b['ans'])[:24]}”，答案表写的是“{T.plain(key)[:24]}”")
                else:
                    from .design import alike
                    n1, n2 = ({x.replace("−", "-") for x in re.findall(r"\d+(?:\.\d+)?", T.plain(s))} for s in (b["ans"], key)); r = alike(b["ans"], key)
                    if r < .35: must.append(f"第 {it.no} 题{l}：题面标记的答案和答案表说的不是一回事，请统一")
                    elif n1 and n2 and not (n1 & n2): ask.append(f"第 {it.no} 题{l}：两处答案里的数字不同，请核对")
        for l, R in H.items():
            if len(R)>1: must.append(f"第 {it.no} 题{l}的评分表空号重复。用圈号分别标注各空，或合并为一行")
            sub=re.match(r"（(\d+)）",l)
            if sub and int(sub[1]) not in it.parts: must.append(f"答案表第 {it.no} 题{l}的分问不存在")
            if l not in G and not any(g.startswith(l) for g in G) and not re.search(r"画|图|设计|路线", it.text): must.append(f"答案表有第 {it.no} 题{l}，题面没有这个空")
            for r in R:
                if not r["ans"].strip(): must.append(f"第 {it.no} 题{l}的答案表有空白答案")
                if r["score"] is None or r["score"]<=0: must.append(f"第 {it.no} 题{l}没有写分值"); continue
                P = [float(x) for x in re.findall(r"(?<![给得扣\d.])\s*(\d(?:\.\d)?)\s*分", re.split(r"。|只写|只答|仅写", T.plain(r["rule"]))[0]) if float(x) < r["score"] + .01]
                if P and abs(sum(P)-r["score"])>.01 and not re.search("各|任[答意]|每[个点项步空]", r["rule"]): must.append(f"第 {it.no} 题{l}共 {r['score']:g} 分，细则里的采分点加起来 {sum(P):g} 分")
                if r["score"] >= 2 and not re.search(r"\d\s*分|不给分|给分", r["rule"]): must.append(f"第 {it.no} 题{l}共 {r['score']:g} 分，细则没有写每一分给在哪里")
                elif r["score"] >= 2 and T.width(r["ans"]) > 16 and not re.search(r"\d\s*分", r["rule"]) and not re.search(r"══|=|⇌|→", r["ans"]): must.append(f"第 {it.no} 题{l}是说理，{r['score']:g} 分，细则没有写哪几点各得几分")
                if r["score"] % 1: must.append(f"第 {it.no} 题{l}写了 {r['score']:g} 分。选考按整分给，合并或重排采分点")
        s = sum(r["score"] or 0 for r in rows)
        if it.score and s and s != it.score: must.append(f"第 {it.no} 题标 {it.score} 分，答案表各空加起来 {s:g} 分")
        if not it.score: must.append(f"第 {it.no} 题题干开头没有写分值，写成“{it.no}．（{int(s) or 14} 分）…”")
        for m in re.finditer(r"图\s*(\d)", T.plain(it.text)):
            if not re.search(rf"!\[[^\]]*{m.group(1)}[^\]]*\]", it.text) and len(T.IMG.findall(it.text)) < int(m.group(1)): must.append(f"第 {it.no} 题提到图 {m.group(1)}，题里没有这张图"); break
    for ref in sorted(set(re.findall(r"见答案图\s*(\d+)",doc.key))):
        linked={m.group(2) for m in T.IMG.finditer(doc.tea) if re.fullmatch(rf"答案图\s*{ref}",m.group(1))}
        if not linked: must.append(f"找不到答案图 {ref}")
        elif len(linked)>1: must.append(f"答案图 {ref} 对应多个文件，编号不明确")
        if set(doc.images(False))&linked: must.append(f"答案图 {ref} 出现在学生版，请核对教师区")
    if len(doc.items) > 1:
        n = [int(x.no) for x in doc.items]; gap = [a for a, b in zip(n, n[1:]) if b != a + 1]
        if gap: must.append(f"题号在 {gap[0]} 之后不连续")
    return must, ask


def equations(doc):
    from chemcheck import scan
    questions = "\n".join(T.join_lines(doc.q.split("\n")))
    must, ask = [], []; body = T.flat(re.sub(r"</?(?:i|b|k|em|u|h)>", "", "\n".join([questions, doc.key, doc.ana]))); body = re.sub(r"=\[[^\]]*\]=", " = ", body); body = re.sub(r"⇌\[[^\]]*\]⇌", " ⇌ ", body); body = re.sub(r"→\[[^\]]*\]→", " → ", body); L = body.split("\n")
    rows, skip = scan(body)
    for ln, s, ok, msg, sug in rows:
        if ok: continue
        opt = re.match(r"\s*[A-D]\s*[．.、]", L[ln - 1]) if 0 < ln <= len(L) else None
        (ask if opt else must).append(f"方程式 {s} {msg}" + (f"；可配平为 {sug}" if sug and "=" in sug else "") + ("。若是故意设错的选项，解析里要写明错在哪里" if opt else ""))
    if skip: ask.append(f"有 {len(skip)} 个含缩写、未知物或特殊符号的反应式不能自动核对，请按原式逐一检查")
    return must, ask, f"可核 {len(rows)} 个，守恒 {sum(r[2] for r in rows)} 个" + (f"；另 {len(skip)} 个含有机物缩写或未知物，程序没有核" if skip else "")


WORDS = r"参考答案|标准答案|采分点|评分细则|命题意图|命题档案|预估难度|故选\s*[A-D]|教师版|教师用"
def leaks(doc, path):
    """学生版 Word 里有没有露出答案：正文、批注、修订、隐藏文字、文件属性、图片名。"""
    from readdoc import read
    if not os.path.exists(path): return ["还没有学生版 Word"], []
    must, ask = [], []; raw = read(path); t = T.norm(raw)
    m = re.search(WORDS, T.plain(raw))
    if m: must.append(f"学生版里有“{m.group()}”")
    for it in doc.items:
        for b in it.blanks:
            a = T.norm(b["ans"])
            if "[图]" in a: continue
            if len(a) >= 10 and a in t: must.append(f"第 {it.no} 题{b['label']}的答案“{T.plain(b['ans'])[:24]}”在学生版里能直接找到")
            elif 4 <= len(a) < 10 and not a.replace(".", "").isdigit() and a in t: ask.append(f"第 {it.no} 题{b['label']}的答案“{T.plain(b['ans'])}”也出现在题面别处，确认没有提示过头")
    with zipfile.ZipFile(path) as z:
        N = z.namelist(); body = z.read("word/document.xml").decode("utf-8", "replace")
        if any(n.startswith("word/comments") for n in N): must.append("学生版带有批注")
        if re.search(r"<w:(?:ins|del) ", body): must.append("学生版带有修订痕迹")
        if "<w:vanish/>" in body: must.append("学生版带有隐藏文字")
        for n in ("docProps/core.xml", "docProps/app.xml", "docProps/custom.xml"):
            if n in N and re.search(WORDS, z.read(n).decode("utf-8", "replace")): must.append("学生版的文件属性里写着教师版或答案")
        for m in re.finditer(r'<(?:wp:docPr|pic:cNvPr)[^>]*(?:name|descr)="([^"]*(?:答案|教师)[^"]*)"', body): must.append(f"学生版图片的名称是“{m.group(1)}”，提示了答案版本"); break
    return must, ask


def layout(paper, pdf=None, total=None):
    import lint_paper
    if not os.path.exists(paper): return ["还没有学生版 Word"], []
    must, ask = lint_paper.examine(paper, None, total, say=lambda *_: None)
    if pdf and os.path.exists(pdf):
        try:
            import pymupdf  # noqa: F401
            m, a = lint_paper.examine(pdf, None, total, say=lambda *_: None); ask += [x for x in a if "页" in x and x not in ask]
        except (ImportError, SystemExit): ask.append("没有读 PDF 的库，图与设问是否同页没有检查。运行 setup_env.py 可装")
    skip = r"若是故意设错的选项|没有识别到“1．”形式的题号|题号从 \d+ 跳到"          # 方程式和题号已在源文件上核对
    return [x for x in must if not re.search(skip, x)], [x for x in ask if not re.search(skip, x)]


def novel(path, old=()):
    """与自带材料、老师旧卷比对。"""
    c = [sys.executable, "-B", os.path.join(HERE, "novelty.py"), path] + (["--with", *old] if old else [])
    r = subprocess.run(c, capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=300)
    if r.returncode not in (0, 1) or "结论" not in r.stdout: return [f"撞题比对没有跑成：{(r.stderr or r.stdout).strip()[-120:]}"], []
    L = [l.strip() for l in r.stdout.split("\n")]; f = lambda k: [re.sub(r"^[⚠·]\s*", "", l)[:150] for l in L if k in l and "｜" in l]
    return f("⚠ 疑似照搬"), f("· 题材相近")[:4]
