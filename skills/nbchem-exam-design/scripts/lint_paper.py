#!/usr/bin/env python3
"""试卷机检：把规范性、一致性问题先交给脚本，人的精力留给科学性与思维价值。
  python lint_paper.py 试卷.docx [--pdf 同版成品.pdf] [--key 答案.docx] [--total 100]
检查：题号连续、选项齐全与长度均衡、答案分布、分值合计、单位与符号、化学式大小写与上下标、加着重号、方程式守恒；
  过于绝对的说法、过程分与设问是否对应、课堂用时是否排满；给 PDF 时另查图与设问是否同页。
结果分“应改 / 请核”两级；有“应改”时退出码为 1。脚本看不懂图，也判断不了化学事实是否成立。"""
import argparse, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from readdoc import read
from chemcheck import scan
from nbflow import math_check

OPT = re.compile(r"(?:^|[\s　])([A-D])\s*[．.、]\s*")
QN = re.compile(r"^\s*(\d{1,2})\s*[．.、]\s*(?!\d)(\S.*)")


def emphasized(path):
    """docx 中含下着重号(w:em underDot)且标在“不/错误”等字上的段落文本集合；非 docx 返回 None。"""
    if not str(path).lower().endswith(".docx"): return None
    import zipfile, xml.etree.ElementTree as ET
    from readdoc import W, _para
    R = set()
    with zipfile.ZipFile(path) as z:
        for p in ET.fromstring(z.read("word/document.xml")).iter(W + "p"):
            for r in p.iter(W + "r"):
                pr = r.find(W + "rPr")
                if pr is not None and pr.find(W + "em") is not None and pr.find(W + "em").get(W + "val") == "underDot" and re.search("[不错误]", "".join(t.text or "" for t in r.iter(W + "t"))):
                    R |= {re.sub(r"\s", "", x) for x in _para(p).split("\n")}
    return R


def option_breaks(tree):
    """只查单栏正文中明确写入的换行，给不同字体留足误差。边界情况留给逐页复核。"""
    from build_paper import option_width
    from nbflow import option_equations as oe
    from readdoc import W, _para
    body = tree.find(W + "body")
    if body is None or len(list(tree.iter(W + "sectPr"))) != 1: return []
    sec = body.find(W + "sectPr")
    if sec is None: return []
    def number(el, key, default=0):
        if el is None: return default
        token = el.get(W + key, "")
        return int(token) if re.fullmatch(r"-?\d+", token) else default
    if number(sec.find(W+"cols"),"num",1) != 1: return []
    mar = sec.find(W+"pgMar")
    width = (number(sec.find(W+"pgSz"),"w") - number(mar,"left") - number(mar,"right")) / 20
    if width < 100: return []
    errors = []
    for p in body.findall(W+"p"):
        if p.find(".//"+W+"br") is None or p.find(".//"+W+"drawing") is not None: continue
        if any(br.get(W+"type","textWrapping") != "textWrapping" for br in p.iter(W+"br")): continue
        lines = _para(p).strip().split("\n")
        if len(lines) != 2 or not oe.reaction(lines[1].strip()): continue
        line = lines[0].rstrip() + "　" + lines[1].lstrip()
        if not oe.split(line, stem=True): continue
        z = number(p.find(W+"r/"+W+"rPr/"+W+"sz"), "val") / 2
        if not 8 <= z <= 14: continue
        ind = p.find(W+"pPr/"+W+"ind")
        inset = number(ind,"left") + number(ind,"right") + number(ind,"firstLine") - number(ind,"hanging")
        if option_width(line,z) + 3*z < width - inset/20:
            kind = "选项" if oe.OPTION.match(lines[0]) else "正文"
            errors.append(kind+"“"+lines[0][:20]+"”的方程式被手动换行，行尾仍有空间。请放在说明后并重排。")
    return errors


def position_errors(path):
    """复核成品本身。新版排版器明确写出的属性必须保留，不根据源稿里有图就判定居中。"""
    if not str(path).lower().endswith(".docx"): return []
    from zipfile import ZipFile
    import xml.etree.ElementTree as ET
    from readdoc import W, M
    wp = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
    a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    rel = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    def val(el, key):
        v = el.find(key)
        return v.get(W + "val", "") if v is not None else ""
    out = []
    serial = []
    def mode(r):
        node = r.find(f"{W}rPr/{W}vertAlign")
        return node.get(W + "val") if node is not None else None
    with ZipFile(path) as z:
        tree = ET.fromstring(z.read("word/document.xml"))
        files = set(z.namelist())
        out.extend(option_breaks(tree))
        assets = {}
        if "word/_rels/document.xml.rels" in files:
            assets = {i.get("Id"): "word/" + i.get("Target", "") for i in ET.fromstring(z.read("word/_rels/document.xml.rels"))
                      if i.get("Target","").startswith("media/")}
        for i, p in enumerate(tree.iter(W + "p"), 1):
            label = f"第 {i} 段"
            visible = "".join(t.text or "" for t in p.iter(W + "t")).strip()
            if visible: label += "“" + visible[:16] + "”"
            # 仅检查直接混排的汉字。拼音指南内部的连接符、行内图和正常上下标不在此列。
            if p.find(M+"oMath") is not None:
                for r in p.findall(W+"r"):
                    shift = val(r, f"{W}rPr/{W}position")
                    if shift and shift != "0" and not mode(r) and re.search(r"[\u3400-\u9fff]",r.findtext(W+"t") or ""):
                        out.append(label + "的公式旁汉字有额外升降，Word / WPS 中可能错位")
                        break
            if any(node.tag.endswith("}AlternateContent") and
                   any(pr.get("name","").startswith("NBchem-Reversible-") for pr in node.iter(wp+"docPr"))
                   for node in p):
                out.append(label + "的可逆号和条件依赖兼容图形，WPS 可能不显示，请改用原生公式")
            # 只查同一基字后的相邻数字下标、离子电荷。不可跨过括号、空格、图或公式。
            children = list(p)
            for base_run, low, high in zip(children, children[1:], children[2:]):
                if any(x.tag != W + "r" for x in (base_run, low, high)): continue
                if mode(low) != "subscript" or mode(high) != "superscript": continue
                base_txt, n, q = ["".join(x.text or "" for x in r.findall(W + "t")) for r in (base_run, low, high)]
                base = re.search(r"[A-Za-z]+$|[)\]]$", base_txt)
                if base and n.isdigit() and re.fullmatch(r"\d*[+−-]", q):
                    serial.append(base.group() + "_{" + n + "}^{" + q + "}")
            # 横排中文使用原生下着重号。dot/circle 等都是上方标记。
            if any(em.get(W+"val") not in ("none","underDot") for em in p.iter(W+"em")):
                out.append(label + "的着重号在字上方，应逐字放在下方")
            elif re.search(r"(?:下列|以下)", visible) and not OPT.match(visible) and not visible.startswith(("解析","答案","答：")):
                glyphs, below = [], []
                for r in p.iter(W+"r"):
                    content = "".join(x.text or "" for x in r.findall(W+"t"))
                    glyphs.append(content)
                    below.extend([val(r, W+"rPr/"+W+"em") == "underDot"] * len(content))
                for m in re.finditer(r"(?:下列|以下)[^。！？；\n\[\]“”]{0,60}?(不正确|错误|不合理|不符合|不能达到)(?=的(?:是|有|一项))", "".join(glyphs)):
                    if not all(below[m.start(1):m.end(1)]):
                        out.append(label + "中「" + m.group(1) + "」的下着重号不完整")
            shapes = list(p.iter(wp + "inline"))
            if shapes and (visible or p.find(M+"oMath") is not None):
                if val(p, W+"pPr/"+W+"textAlignment") != "center":
                    out.append(label + "的行内图未按文字中线居中")
                spacing = p.find(W+"pPr/"+W+"spacing")
                if spacing is not None and spacing.get(W+"lineRule") == "exact":
                    h = spacing.get(W+"line", "")
                    if h.isdigit() and any(int(x.get("cy") or 0) > int(h) * 635 for c in shapes for x in c.findall(wp+"extent") if x.get("cy","").isdigit()):
                        out.append(label + "的固定行距小于行内图高度，图可能被截断")
                for c in shapes:
                    img = c.find(".//"+a+"blip")
                    file = assets.get(img.get(rel+"embed")) if img is not None else None
                    if not file or file not in files or not file.lower().endswith(".png"): continue
                    import stamp
                    if (stamp.read(z.read(file)) or {}).get("类型") == "orbital":
                        pad = c.find(".//"+a+"srcRect")
                        if pad is None or not pad.get("t","").startswith("-"):
                            out.append(label + "的轨道框未对准文字中线，注意框下方的能级标签")
                            break
            for ruby in p.iter(W+"ruby"):
                core = "".join(x.text or "" for x in ruby.findall(f"{W}rubyBase//{W}t"))
                if not re.fullmatch(r"[═⇌→⟶─]+",core): continue
                pr = ruby.find(W+"rubyPr")
                if pr is None: continue
                sz, rise = val(pr, W+"hpsBaseText"), val(pr, W+"hpsRaise")
                if (sz.isdigit() and int(sz)>17) or (rise.isdigit() and int(rise)>16):
                    out.append(label + "的反应条件可能过高，请用新版重排并查看等号上沿")
            for obj in p.iter(M+"sSubSup"):
                settings = obj.find(M+"sSubSupPr/"+M+"alnScr")
                if settings is not None and settings.get(M+"val") in ("0","false","off"):
                    out.append(label + "的上下角标未设同列对齐")
    if serial: out.append(f"发现 {len(serial)} 处离子下标和电荷分成前后两段，如 {serial[0]}。请核对两者是否同列，必要时用新版重新排版。")
    return list(dict.fromkeys(out))


def typography(path):
    """逐个 run 查西文字体、Unicode 上下标、物理量斜体。"""
    if not str(path).lower().endswith(".docx"): return []
    import zipfile, xml.etree.ElementTree as ET
    from collections import Counter
    from readdoc import W
    out, bad, uni, ital = [], Counter(), [], []; ex = {}
    with zipfile.ZipFile(path) as z:
        st = ET.fromstring(z.read("word/styles.xml")); fonts = {}
        g = st.find(f"{W}docDefaults/{W}rPrDefault/{W}rPr/{W}rFonts"); dflt = (g.get(W + "ascii") or g.get(W + "asciiTheme")) if g is not None else None
        for y in st.iter(W + "style"):
            f = y.find(f"{W}rPr/{W}rFonts"); b = y.find(W + "basedOn"); fonts[y.get(W + "styleId")] = (f.get(W + "ascii") if f is not None else None, b.get(W + "val") if b is not None else None)
        normal = next((y.get(W + "styleId") for y in st.iter(W + "style") if y.get(W + "default") == "1" and y.get(W + "type") == "paragraph"), None)
        def res(i):
            n = 0
            while i in fonts and n < 9:
                if fonts[i][0]: return fonts[i][0]
                i = fonts[i][1]; n += 1
        for p in ET.fromstring(z.read("word/document.xml")).iter(W + "p"):
            ps = p.find(f"{W}pPr/{W}pStyle"); base = res(ps.get(W + "val") if ps is not None else normal) or res(normal) or dflt; R = list(p.iter(W + "r"))
            for k, r in enumerate(R):
                t = "".join(x.text or "" for x in r.iter(W + "t")); f = r.find(f"{W}rPr/{W}rFonts"); a = (f.get(W + "ascii") if f is not None else None) or base
                if re.search(r"[A-Za-z0-9]", t) and a and a != "Times New Roman": bad[a] += len(re.findall(r"[A-Za-z0-9]", t)); ex.setdefault(a, t.strip()[:18])
                if re.search(r"[₀-₉⁰¹²³⁴-⁹⁺⁻]", t): uni.append(t.strip()[:20])
                if k + 1 < len(R) and re.search(r"(?<![A-Za-z])K$", t):
                    v = R[k + 1].find(f"{W}rPr/{W}vertAlign"); nx = "".join(x.text or "" for x in R[k + 1].iter(W + "t")).strip()
                    if v is not None and v.get(W + "val") == "subscript" and re.match(r"(sp|a|b|w|h|p|f|x|c)\d?$", nx) and r.find(f"{W}rPr/{W}i") is None: ital.append("K_" + nx)
    for a, n in bad.most_common(5): out.append(f"西文字体不是 Times New Roman：{a} 共 {n} 个字符，如 “{ex[a]}”")
    if uni: out.append(f"使用了 Unicode 上下标字符 {len(uni)} 处（字形与正文不一致，应改为格式上下标），如 “{uni[0]}”")
    if ital: out.append(f"平衡常数符号未用斜体 {len(ital)} 处，如 {', '.join(dict.fromkeys(ital))}（物理量符号用斜体，下标说明文字用正体）")
    return out + position_errors(path)


def teaching(path, T, K):
    """教师阅卷和上课时才会发现的问题：绝对化说法、过程分、用时、图文分页。"""
    out = []; body = "\n".join(l for l in T.split("\n") if not re.match(r"\s*[A-D]\s*[．.、]", l)); absx = r"只有[^。；\n]{2,45}?才(?:能|会|可以)|恰(?:好)?是[^，。；\n]{0,12}|(?<![无非不])必然|必定|绝对(?!温度|误差|值|零度|多数)|永远|任何(?:情况|条件)下|无论[^，。\n]{1,12}都"
    if path.lower().endswith(".pdf"): body, K = (re.sub(r"\n(?!=)", "", x or "") for x in (body, K))
    hits = [(w, m) for w, t in (("题面", body), ("答案与解析", K or "")) for m in re.finditer(absx, t)]
    for w, m in hits[:8]: s = m.string; out.append(f"{w}有绝对化说法“{s[max(0, m.start() - 6):m.end() + 8].strip()}”：确认没有反例，或补上成立条件（把“才能”改成“更灵敏”“误差较小”一类）".replace("\n", " "))
    if len(hits) > 8: out.append(f"另有 {len(hits) - 8} 处绝对化说法，请逐处看")
    if K and re.search(r"列式|算式|过程分|步骤分|关系式[^，。；]{0,6}\d\s*分", K) and not re.search(r"计算过程|列式|通过计算|推导|计算说明", T): out.append("答案给了过程分，题面却没有要求“写出计算过程”：补上要求并留作答空间，或取消过程分")
    head = [int(x) for x in re.findall(r"(?m)^[^\n]{0,24}约\s*(\d+)\s*分钟", T)]; m = re.search(r"(?:用时|一课时|一节课|时间)(?!.?课内任务)[^\d\n]{0,6}(\d+)\s*分钟", T); row = re.search(r"(?m)^\|?\s*(?:用时/?)?分钟\s*\|(.*)$", T); total, used = int(m.group(1)) if m else 0, sum(head) if len(head) >= 3 else 0
    if row:
        n = [int(x) for x in re.findall(r"\d+(?=\s*(?:（[^）]*）)?\s*(?:\||$))", row.group(1))]
        if len(n) >= 4 and sum(n[:-1]) == n[-1]: total, used = n[-1], n[-1] - (n[-2] if re.search("机动|讨论", T[max(0, row.start() - 300):row.start()]) else 0)
    if total and used > .9 * total: out.append(f"课内任务排了 {used} 分钟，全课 {total} 分钟：只剩 {total - used} 分钟，讨论和订正没有余地，任务以不超过 {int(total * .85)} 分钟为宜")
    if path.lower().endswith(".pdf"):
        pages = re.split(r"\n=== 第\d+页 ===\n", T)[1:]; cap, men, qn = {}, [], {}
        for i, p in enumerate(pages, 1):
            for l in p.split("\n"):
                t = re.sub(r"\s", "", l); c = re.match(r"^(第\d+题(?:答案)?图\w?)$|^(图\d+)$", t) or re.match(r"()^(图\d+)[　 ]+(?=\S{4})(?![中的是可所给])", l.strip()); q = re.match(r"^(\d{1,2})[．.](?!\d)", t)
                if c: cap.setdefault(c.group(1) or c.group(2), set()).add(i)
                else: men += [(x, i) for x in re.findall(r"第\d+题(?:答案)?图|(?<![题\d])图\d+", t)]
                if q: qn.setdefault(int(q.group(1)), []).append(i)
        for x, i in sorted(set(men)):
            if x in cap and i not in cap[x]: out.append(f"第{i}页用到“{x}”，图在第 {'、'.join(map(str, sorted(cap[x])))} 页：双面印时要来回翻，把图移到同页，或在该页再放一次")
        for x, s in cap.items():
            n = re.match(r"第(\d+)题图", x)
            if n and int(n.group(1)) in qn and not set(qn[int(n.group(1))]) & s: out.append(f"第{n.group(1)}题从第 {qn[int(n.group(1))][0]} 页开始，题图却在第 {min(s)} 页，请调整分页")
    return out


def examine(paper, key=None, total=None, say=print):
    """→ (应改, 请核)。过程中的概况用 say 输出。"""
    paper = str(paper)
    EM = emphasized(paper); T = read(paper); L = T.split("\n"); must, ask = [], []
    must.extend(math_check.errors(paper))
    if key: must.extend("教师版 "+s for s in math_check.errors(key))
    # 题块
    Q, cur = {}, None; exp = 1
    for i, l in enumerate(L, 1):
        m = QN.match(l)
        if m and exp <= int(m.group(1)) <= exp + 2:
            if int(m.group(1)) != exp: ask.append(f"第{i}行：题号从 {exp - 1} 跳到 {m.group(1)}（可能是中间题号格式不同或用了自动编号）")
            cur = int(m.group(1)); exp = cur + 1; Q[cur] = [i, l]
        elif cur: Q[cur].append(l)
    if not Q: must.append("没有识别到“1．”形式的题号（可能使用了自动编号，请人工核对题号）")
    say(f"识别题目 {len(Q)} 道" + (f"（1–{max(Q)}）" if Q else ""))
    choice = {}; mm = re.search(r"共\s*(\d+)\s*小?题[^）)]{0,12}每小?题\s*(\d+)\s*分", T); nmax = int(mm.group(1)) if mm else 25
    for q, (ln, *b) in Q.items():
        t = "\n".join(b); found = OPT.findall(t) or re.findall(r"(?m)^\s*\|?\s*([A-D])\s*\|", t)          # 后者：选项排在表格里
        if "ABCD" in "".join(found[:4]) or len(set(found)) >= 3 and re.search(r"（\s*）|的是|符合|正确", b[0] + "".join(b[1:3])) and q <= nmax and "▲" not in t:
            choice[q] = t; miss = [x for x in "ABCD" if x not in found]
            if miss: must.append(f"第{q}题缺少选项 {''.join(miss)}（或选项标号格式不统一）")
            P = OPT.split(t); D = {}
            for a, c in zip(P[1::2], P[2::2]): D.setdefault(a, c.strip().split("\n")[0])
            n = {k: len(re.sub(r"[_^{}\s]", "", v)) for k, v in D.items() if "[图]" not in v}
            if len(n) == 4 and max(n.values()) > 24 and max(n.values()) > 2.6 * sorted(n.values())[-2]: ask.append(f"第{q}题选项 {max(n, key=n.get)} 明显长于其他（{max(n.values())} 字），可能泄露答案或阅读负担失衡")
            stem = re.split(r"(?:^|\s)A\s*[．.、]", t)[0]
            if re.search(r"(?:不正确|错误|不合理|不能达到|不符合)的?(?:是|有)", stem):
                ln_neg = next((x for x in stem.split("\n") if re.search(r"不正确|错误|不合理|不能达到|不符合", x)), "")
                if EM is None: ask.append(f"第{q}题为否定式设问，确认否定词逐字加下着重号")
                elif re.sub(r"\s", "", ln_neg) not in EM: ask.append(f"第{q}题为否定式设问，否定词未使用下着重号")
    # 单位、符号
    pats = [(r"\d\s*(?:KJ|Kj|kj)\b|(?<![A-Za-z])K[Jj](?=\s*[/·•mM])", "能量单位应为 kJ", 1), (r"(?<![A-Za-z])CL(?![A-Za-z])|(?<=[a-z\d}])CL", "氯元素符号应为 Cl", 1), (r"(?<![A-Za-z])(?:NACL|HCL|AGCL|NAOH|BACL)", "元素符号大小写错误", 1),
            (r"\d\s*(?:Mol|MOL)(?![A-Za-z])|mol/l(?![A-Za-z])|mol·l", "物质的量浓度单位应写 mol/L 或 mol·L⁻¹", 1), (r"\d\s*ml(?![A-Za-z])", "体积单位建议统一写 mL", 0), (r"\d\s*(?:Pm|PM|NM)(?![A-Za-z])", "长度单位应为 pm、nm", 1), (r"(?<![\d.])\d+\s*[°º]\s*c(?![A-Za-z])", "温度单位应为 ℃", 1), (r"\d\s*[Kk][Pp]A|\d\s*KPa", "压强单位应为 kPa", 1),
            (r"SO_\{3\}\^\{2-?\}(?=\s*(?:的|基团).*?(?:膜|树脂))|[−-]SO_\{3\}\^\{2[-−]\}", "磺酸基应为 −SO₃⁻，写成了 SO₃²⁻", 0), (r"石棉网", "“石棉网”现行教材改称“陶土网”", 0)]
    for i, l in enumerate(L, 1):
        for p, msg, lv in pats:
            for m in re.finditer(p, l): (must if lv else ask).append(f"第{i}行 “{l[max(0, m.start() - 8):m.end() + 8].strip()}”：{msg}")
        for m in re.finditer(r"(?<![A-Za-z_^{\d.])((?:[A-Z][a-z]?|\((?:[A-Z][a-z]?)+\)){1,4}[2-9])(?![\d.}]|[A-Za-z]*\s*(?:mol|g|mL))", l):
            w = m.group(1)
            if paper.lower().endswith(".docx") and re.match(r"^(?:H|C|N|O|S|P|K|Na|Ca|Mg|Al|Fe|Cu|Ba|Ag|Zn|Mn|Cl|Br|I|F|Si|B|Ti|V|Li|Be|Sb|Sn|Pb|Hg|Co|Ni|Cr|\(|\)|[2-9])+$", w) and not re.match(r"^[A-Z]\d$", w): ask.append(f"第{i}行 “{l[max(0, m.start() - 6):m.end() + 8].strip()}”：{w} 中的数字疑似未设为下标")
        for m in re.finditer(r"(?<![A-Za-z^{])(?:Na|K|Li|Ca|Mg|Al|Fe|Cu|Ag|Zn|Mn|Ba|Cr|Co|Ni|Ti|H|Cl|OH|NH_\{4\}|SO_\{4\}|CO_\{3\}|NO_\{3\})\d?[+\-−](?=\s*(?:[、，。；的和与在]|$))", l): must.append(f"第{i}行 “{l[max(0, m.start() - 6):m.end() + 6].strip()}”：离子电荷未设为上标")
    ask += typography(paper)
    # 术语/写法统一
    for a, b in (("mol/L", "mol·L"), ("kJ/mol", "kJ·mol"), ("g/mol", "g·mol")):
        x, y = T.count(a), len(re.findall(re.escape(b) + r"\s*(?:\^|⁻)", T))
        if x and y: ask.append(f"单位写法不统一：{a} 出现 {x} 次，{b}⁻¹ 出现 {y} 次")
    blanks=re.sub(r"(?:班级|学校|年级|姓名|学号|考号|座位号|准考证号)[：:\s]*_{3,}","",T)
    if "▲" in blanks and re.search(r"_{4,}", blanks): ask.append("填空处同时使用了 ▲ 与下划线长空，请统一")
    # 分值
    big = [int(x) for x in re.findall(r"^\s*\d{1,2}\s*[．.、]\s*[（(]\s*(\d{1,2})\s*分", T, re.M)]
    if total is None: total = 100. if len(Q) >= 15 else sum(big) + (int(mm.group(1)) * int(mm.group(2)) if mm else 0)
    if big and mm: s = sum(big) + int(mm.group(1)) * int(mm.group(2)); (ask if s != total and len(Q) < max(Q) else must if s != total else []).append(f"分值合计 {s:g} ≠ {total:g}（选择 {int(mm.group(1)) * int(mm.group(2))} + 大题 {'+'.join(map(str, big))}）"); say(f"分值：选择题 {mm.group(1)}×{mm.group(2)} + 大题 {big} = {s:g}")
    # 卷面画像：与浙江选考真卷(2026年6月)对照，看阅读负担是否失控
    if len(Q) >= 15:
        h = re.split(r"\n[^\n]*非选择题(?:部分|（)", T, maxsplit=1); cnt = lambda x: len(re.sub(r"[\s_^{}|]|\[图\]", "", x)); a, b = cnt(h[0]), cnt(h[1]) if len(h) > 1 else 0; neg = sum(bool(re.search(r"不正确|错误|不合理|不能达到|无法达到|不相符", "\n".join(v[1:]).split("A．")[0])) for k, v in Q.items() if k <= nmax)
        say(f"卷面画像：选择题 {a} 字、非选择题 {b} 字，共 {a + b} 字；图 {T.count('[图]')} 处；否定式选择题 {neg} 道（参照：2026年6月浙江卷约 2700 + 2400 = 5100 字、8 页、否定式 11 道）")
        if a + b > 6300: ask.append(f"全卷约 {a + b} 字，比真卷多 {100 * (a + b) // 5100 - 100}%：压缩题干，把信息移进图表，删去不参与作答的背景")
    # 答案
    K = read(key) if key else ""; ask += teaching(paper, T, K)
    if key:
        r = re.findall(r"^答案\s*\|(.*)$", K, re.M); ans = [x for x in re.findall(r"(?<![A-Za-z])[A-D](?![A-Za-z])", " ".join(r))]
        if ans:
            c = {x: ans.count(x) for x in "ABCD"}; say("答案分布：" + "，".join(f"{k}×{v}" for k, v in c.items()))
            if max(c.values()) - min(c.values()) > 4 or min(c.values()) == 0: ask.append(f"答案分布偏斜：{c}")
            m3 = re.search(r"([A-D])\1{3,}", "".join(ans))
            if m3: ask.append(f"连续 {len(m3.group())} 题答案同为 {m3.group(1)}")
            if choice and len(ans) != len(choice): ask.append(f"答案 {len(ans)} 个，识别到选择题 {len(choice)} 道，请核对")
    rows, skip = scan(T); bad = [r for r in rows if not r[2]]; say(f"方程式：可核 {len(rows)} 个，守恒 {len(rows) - len(bad)} 个；另 {len(skip)} 个需人工看")
    for ln, s, ok, msg, sug in bad: must.append(f"第{ln}行 {s} {msg}" + (f"；可配平为 {sug}" if sug and "=" in sug else "") + "（若是故意设错的选项可忽略）")
    return list(dict.fromkeys(must)), list(dict.fromkeys(ask))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("paper"); ap.add_argument("--key"); ap.add_argument("--total", type=float, help="满分；不写时，15 题以上的整卷按 100 分核对")
    ap.add_argument("--pdf",help="与此 DOCX 对应的最终打印 PDF，同时检查可见根线、分数线、上下位置和图文")
    ap.add_argument("--teacher",help="教师详解 DOCX，与学生版逐题对照原题。单独的答案表请用 --key")
    o = ap.parse_args()
    if o.teacher and o.key: ap.error("--teacher 与 --key 选一项")
    must, ask = examine(o.paper, o.key or o.teacher, o.total)
    if o.teacher:
        if not all(f.lower().endswith(".docx") for f in (o.paper,o.teacher)): ap.error("两版对照需要 DOCX")
        from nbflow.editions import word_pair
        must.extend(word_pair(o.paper,o.teacher))
    if o.pdf:
        if not o.paper.lower().endswith(".docx"): ap.error("--pdf 需要先指定同版 DOCX")
        try: import pymupdf
        except ImportError: ap.error("缺少 PyMuPDF，无法核对成品页面")
        from nbflow.rendering import pdf_problem
        issue = pdf_problem(o.pdf, o.paper)
        if issue: must.append(issue)
        else: print("已比对 Word 和最终 PDF，请放大逐页复核公式范围和行内对齐。")
    for t, X in (("应改", must), ("请核", ask)): print(f"\n【{t}】{len(X)} 条"); [print(" -", x) for x in X]
    sys.exit(1 if must else 0)


if __name__ == "__main__": main()
