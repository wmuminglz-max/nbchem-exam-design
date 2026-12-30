"""单个反应式优先跟在题干或选项说明后。保留独立数据列、多式和明确分段。"""
import re

OPTION = re.compile(r"^\s*([A-D])\s*[．.、]\s*(.*)$")
LINK = re.compile(r"([=→⇌])\[[^\]\n]*\]\1|══|(?<![<>=])=(?![>=])|[＝→⇌⟶]")
HAN = r"\u3400-\u9fff"
# 找左端化学式开始的位置。数字是化学计量数，不能只取加号之后的一段。
GAP = re.compile(r"(?<=[：:])[ \t　]*|[　\t]+| {2,}|(?<=[" + HAN + r"）)]) *"
                 r"(?=(?:\d+(?:/\d+)?\s*)?(?:ce\{|[A-Z\[(]|e\^))")


def reversible_span(upper, lower, size):
    """两条箭头与较长的条件等宽。很短的单字符条件留出可辨认的箭头尖。"""
    import unicodedata
    def span(text):
        def em(c):
            if unicodedata.east_asian_width(c) in "FW" or c in "△℃": return 1.
            if c in " .,:;ilI'": return .3
            if c in "()[]": return .36
            if c.isdigit(): return .5
            if c in "MWmw": return .9
            return .73 if c.isupper() else .54
        return sum(em(c) for c in text.strip())
    return max(1.5 * size, .5 * round(size * 1.5) * max(span(upper), span(lower)))


def reversible_scale(upper, lower, size):
    """原生公式水平缩放百分比。WPS 的条件文字约为正文 2/3，⇌ 的可见宽度约 0.75 em。"""
    label = .5 * round(size * 1.5)
    return max(100, min(600, round(88 * reversible_span(upper, lower, size) / label)))


def reversible_node(upper, lower, size, number, fallback):
    """仅供 LibreOffice 转 PDF 的临时矢量图形，条件与箭头一同缩放、换行。"""
    from lxml import etree as ET
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    wps = "http://schemas.microsoft.com/office/word/2010/wordprocessingShape"
    mc = "http://schemas.openxmlformats.org/markup-compatibility/2006"

    def put(parent, name, /, **attrs):
        if name.startswith("wps:"):
            elem = ET.SubElement(parent, "{"+wps+"}"+name[4:])
        else:
            elem = OxmlElement(name)
            parent.append(elem)
        for k, v in attrs.items():
            elem.set(qn("w:"+k) if name.startswith("w:") else k, str(v))
        return elem

    alt = ET.Element("{"+mc+"}AlternateContent", nsmap={"mc":mc, "wps":wps})
    choice = ET.SubElement(alt, "{"+mc+"}Choice", Requires="wps")
    ET.SubElement(alt, "{"+mc+"}Fallback").append(fallback)
    scale = size / 10
    def emu(value): return round(12700 * value)
    length = reversible_span(upper, lower, size)
    # 保护框左右各留一磅。箭头的可见宽度仍等于条件字宽。
    left = scale
    right = left + length
    width, height = length + 2 * left, 28.5 * scale
    cx, cy = emu(width), emu(height)
    drawing = put(put(choice, "w:r"), "w:drawing")
    inline = put(drawing, "wp:inline", distT=0, distB=0, distL=0, distR=0)
    put(inline, "wp:extent", cx=cx, cy=cy)
    put(inline, "wp:effectExtent", l=0, t=0, r=0, b=0)
    put(inline, "wp:docPr", id=number, name="NBchem-Reversible-"+str(number), descr="可逆反应")
    put(inline, "wp:cNvGraphicFramePr")
    data = put(put(inline, "a:graphic"), "a:graphicData", uri=wps)
    shape = put(data, "wps:wsp")
    put(shape, "wps:cNvSpPr", txBox=0)
    pr = put(shape, "wps:spPr")
    trans = put(pr, "a:xfrm")
    put(trans, "a:off", x=0, y=0)
    put(trans, "a:ext", cx=cx, cy=cy)
    geom = put(pr, "a:custGeom")
    for key in ("avLst", "gdLst", "ahLst", "cxnLst"): put(geom, "a:"+key)
    put(geom, "a:rect", l="l", t="t", r="r", b="b")
    path = put(put(geom, "a:pathLst"), "a:path", w=cx, h=cy, fill="none", stroke=1)
    mid = height / 2 + 2.05 * scale
    for sign, x0, x1 in ((1, left, right), (-1, right, left)):
        y = mid - sign * 1.05 * scale
        for k, (u, v) in enumerate(((x0, y), (x1, y), (x1-sign*4.4*scale, y-sign*1.65*scale))):
            put(put(path, "a:lnTo" if k else "a:moveTo"), "a:pt", x=emu(u), y=emu(v))
    put(pr, "a:noFill")
    stroke = put(pr, "a:ln", w=emu(.47*scale), cap="flat")
    put(put(stroke, "a:solidFill"), "a:srgbClr", val="000000")
    put(stroke, "a:prstDash", val="solid")
    put(stroke, "a:round")
    box = put(put(shape, "wps:txbx"), "w:txbxContent")
    for n, text in enumerate((upper, "", lower)):
        p = put(box, "w:p")
        pf = put(p, "w:pPr")
        for feature in ("autoSpaceDE","autoSpaceDN","snapToGrid"): put(pf, "w:"+feature, val=0)
        put(pf, "w:spacing", before=0, after=0, line=round((7.25 if n == 1 else 8.45)*20*scale), lineRule="exact")
        put(pf, "w:ind", left=0, right=0, firstLine=0)
        put(pf, "w:jc", val="center")
        put(pf, "w:textAlignment", val="center")
        r = put(p, "w:r")
        rp = put(r, "w:rPr")
        put(rp, "w:rFonts", ascii="Times New Roman", hAnsi="Times New Roman", eastAsia="宋体")
        put(rp, "w:sz", val=round(1.5*size) if n!=1 else 2)
        put(r, "w:t").text = text.strip() or "\u00a0"
    body = put(shape, "wps:bodyPr", rot=0, vert="horz", wrap="square",
               lIns=0, rIns=0, tIns=emu(3.75*scale), bIns=0, anchor="t", anchorCtr=1)
    put(body, "a:noAutofit")
    return alt



def office_layout(doc, *, measuring=False):
    """仅排 LibreOffice 的临时输入。交付给 Word / WPS 的文件始终保留原生公式。"""
    from copy import deepcopy
    from docx.enum.text import WD_LINE_SPACING as LS
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
    from docx.shared import Pt

    def math_text(node, path):
        part = node.find(path)
        return "" if part is None else "".join(t.text or "" for t in part.iter(qn("m:t"))).strip()

    def connection(obj):
        # 只转换本程序生成的可逆反应，保留普通数学公式、离子、等号和单向箭头。
        high = obj.find(qn("m:limUpp"))
        if high is None: return None
        low = high.find(qn("m:e") + "/" + qn("m:limLow"))
        if low is None or math_text(low, qn("m:e")) != "⇌": return None
        pr = low.find("/".join(qn(k) for k in ("m:e", "m:r", "w:rPr")))
        if pr is None or pr.find(qn("w:w")) is None: return None
        upper, lower = math_text(high, qn("m:lim")), math_text(low, qn("m:lim"))
        sz = pr.find(qn("w:sz"))
        if not (upper or lower) or sz is None: return None
        size = int(sz.get(qn("w:val"))) / 2
        return reversible_node(upper, lower, size, doc.part.next_id, deepcopy(obj))

    normal = doc.styles["Normal"].paragraph_format.line_spacing
    pitch = normal if hasattr(normal, "pt") else Pt(19.5)
    cjk = re.compile(r" *[\u3400-\u9fff\uf900-\ufaff\u3001-\u303f\uff01-\uff60“”‘’]+ *")
    for par in list(doc._element.body.iter(qn("w:p"))):
        formulas = par.findall(qn("m:oMath"))
        if not formulas: continue
        for obj in formulas:
            drawn = connection(obj)
            if drawn is not None: par.replace(obj, drawn)
            elif obj.find(".//"+qn("m:sty")) is not None:
                # Writer 在行尾的数学对象后允许单独换行打印句号。只在导出副本里
                # 把紧随公式的句末点号放在同一个对象末尾，保持在根式和分式以外。
                tail=obj.getnext()
                if tail is None or tail.tag!=qn("w:r"): continue
                text=tail.find(qn("w:t"))
                if text is None or not re.fullmatch(r"[。！？；，、][）】”’]*",text.text or ""): continue
                run=OxmlElement("m:r")
                props=OxmlElement("m:rPr")
                props.append(OxmlElement("m:nor"))
                run.append(props)
                mark=OxmlElement("m:t")
                mark.text=text.text
                run.append(mark)
                obj.append(run)
                tail.remove(text)
        align = par.find(qn("w:pPr") + "/" + qn("w:textAlignment"))
        if (align is None or align.get(qn("w:val")) != "center" or
                par.find(".//" + qn("pic:pic")) is not None):
            continue
        # 试排时每行使用同一行距，以行数判断换行。正式转换按行内容留出下着重号的空间。
        pf = Paragraph(par, doc).paragraph_format
        if not measuring and pf.line_spacing_rule != LS.AT_LEAST:
            height = pf.line_spacing if pf.line_spacing_rule == LS.EXACTLY else None
            pf.line_spacing_rule = LS.AT_LEAST
            pf.line_spacing = height or pitch
        for old in par.findall(qn("w:r")):
            pr = old.find(qn("w:rPr"))
            if (pr is None or len(old) != 2 or old[-1].tag != qn("w:t")
                    or pr.find(qn("w:vertAlign")) is not None or pr.find(qn("w:position")) is not None):
                continue
            text = old[-1].text or ""
            if not cjk.search(text): continue
            # LibreOffice 独有的行中线偏差。字下加点后另有下缘，普通汉字与带点字分开补偿。
            em = pr.find(qn("w:em"))
            shift = -2 if em is not None and em.get(qn("w:val")) == "underDot" else 3
            for part in re.split("(" + cjk.pattern + ")", text):
                if not part: continue
                obj = deepcopy(old)
                obj[-1].text = part
                if part != part.strip(): obj[-1].set(qn("xml:space"), "preserve")
                if cjk.fullmatch(part):
                    pos = OxmlElement("w:position")
                    pos.set(qn("w:val"), str(shift))
                    obj[0].insert_element_before(pos, "w:sz", "w:szCs", "w:u", "w:em")
                old.addprevious(obj)
            par.remove(old)


def office_source(source, temp):
    """在独立子目录写同名临时文件，转换成功与否都不会把临时格式写回交付稿。"""
    from pathlib import Path
    from docx import Document
    source = Path(source)
    target = Path(temp) / "pdf-input" / source.name
    if target.resolve() == source.resolve(): raise ValueError("临时转换目录与原文档冲突")
    doc = Document(source)
    if not any(True for _ in doc._element.body.iter("{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath")):
        return source
    office_layout(doc)
    target.parent.mkdir(parents=True, exist_ok=True)
    doc.save(target)
    return target


def reaction(text):
    """只接收单个反应。条件中的中文和半角竖线允许保留，热化学表列、说明、计算式除外。"""
    if not text or any(c in text for c in ("｜", "![", "[[", "▲", "⟦", "\n", "\t", "$", "\\(")):
        return False
    parts = list(LINK.finditer(text))
    if len(parts) != 1:
        return False
    op = parts[0]
    a, b = text[:op.start()].strip(), text[op.end():].strip().rstrip("。；")
    if re.search(f"[{HAN}，。；：|]", a + b):
        return False
    # 浓度、物质的量、平衡常数等算式不是单个反应。条件中的压强和温度不受影响。
    if re.search(r"(?<![A-Za-z])(?:[cnmVpwx]\s*\(|K_\{?[a-z]|pH\b|Δ[HGS])|[×÷≈]", a+" "+b):
        return False
    if not re.search(r"[A-Z]", a) or not re.search(r"[A-Z]", b):
        return False
    return bool(re.search(r"ce\{|[+⁺⁻↑↓]|[_^]\{|[₀-₉]|[A-Z][a-z]?[A-Z0-9]|[→⇌⟶]", text))


# 正文只在引出反应的明确位置试排。遇到未标 @ 的独立式，要求上文确实有引导词。
CUE = re.compile(r"(?:(?:反应|方程式|反应式|电极式)(?:可|可以)?(?:如下(?:所示)?|为|是|表示为|写作|写成)?"
                 r"|已知|发生如下反应|可用下式表示|可表示为|如下所示)[：:]?$")


def lead_in(s, marked=False):
    if (not s or s.startswith(("#", "%", ">", "@", ":", "|", "｜", "---"))
            or s.endswith(("。", "？", "！", "；", "的有", "的是", "?", "!", ";"))
            or any(x in s for x in ("![", "[[", "⟦", "▲", "｜", "\t"))
            or LINK.search(s) or not re.search(f"[{HAN}]", s)):
        return False
    return marked or bool(CUE.search(s)) or s.endswith(("：", ":"))


def plain_formula(row):
    # 不能把下一个题号、选项或小问吞进正文，即使后面只有方程式。
    return (not re.match(r"(?:[A-D]|\d{1,2})\s*[．.、]|[（(]\d+[）)]|[①-⑩#%>|@]", row)
            and reaction(row))


def join_lines(lines, *, stems=False):
    """源稿审题仅还原跨行选项。排版时也接上题干的单式，不改原稿和守恒检查的行号。"""
    out = []
    for i, raw in enumerate(lines):
        row = raw.strip()
        marked = row.startswith("@ ")
        eq = row[2:].strip() if marked else row
        if out and ((marked and reaction(eq)) or (stems and not marked and plain_formula(row))):
            previous = out[-1].strip()
            m = OPTION.match(previous)
            lead = m[2].strip() if m else previous
            following = lines[i+1].strip() if i+1 < len(lines) else ""
            group = following.startswith("@ ") or plain_formula(following)
            if m:
                eligible = (marked and lead and not lead.endswith(("。", "？", "；", "！"))
                            and "![" not in lead and not LINK.search(lead))
            else:
                eligible = stems and not reaction(lead) and lead_in(lead, marked)
            if eligible and not group:
                out[-1] = out[-1].rstrip() + ("" if lead.endswith(("：", ":")) else "　") + eq
                continue
        out.append(raw)
    return out


def split(text, *, stem=False):
    """返回（带编号的说明、原间隔、完整方程式）。题干不套用选项缩进。"""
    m = OPTION.match(text)
    if (not m and not stem) or "![" in text or "\n" in text or "\t" in text:
        return None
    op = LINK.search(text)
    if not op:
        return None
    start = m.start(2) if m else 0
    # 说明可能包含化学式。先看作者指定的全角间隔、冒号，再看中西文交界。
    matches = GAP.finditer(text, start, op.start())
    for g in sorted(matches, key=lambda g: not ("　" in g.group() or text[g.start()-1] in "：:" or len(g.group()) > 1)):
        if g.start() <= start:
            continue
        lead, gap, part = text[:g.start()], g.group(), text[g.end():]
        if not m and not lead_in(lead, "　" in gap or len(gap) > 1):
            continue
        if reaction(part):
            return lead, gap, part
    return None


def final_prompt(text):
    """末尾独立的短设问。前面只接受中文标点，不截断选项、公式或长段落。"""
    m = re.search(r"(?<=[，。；：？！])((?:下列|以下)[\u3400-\u9fff]{0,7}?(?:<em>)?"
                  r"(?:不正确|正确|错误|不合理|合理|不符合|符合|不能达到)(?:</em>)?的(?:是|有|一项)[：:。？]?)$",text)
    if m and not OPTION.match(text) and "![" not in text and "[[" not in text and "⟦" not in text:
        return text[:m.start()], "", m[1]
    return None


def needs_breaks(samples, style):
    """题干与选项一起试排。对照同一段有、无反应式或末尾短设问时的行数，不在成品中插入测量文字。"""
    if not samples:
        return {}
    from . import rendering
    import os
    from pathlib import Path
    import subprocess
    import tempfile
    from copy import deepcopy
    from docx import Document
    from docx.enum.text import WD_LINE_SPACING
    from docx.shared import Pt
    from docx.text.paragraph import Paragraph

    program = rendering.office()
    if not program:
        return {}
    try:
        import pymupdf
    except ImportError:
        return {}
    # 测量副本只含待测段落的字和公式，不复制原卷、图片、页眉或其他附件。
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Pt(595.3), Pt(841.9)
    sec.left_margin = sec.right_margin = Pt(style["lr"])
    doc.styles['Normal'].font.name = "Times New Roman"
    doc.styles['Normal'].font.size = Pt(style["size"])
    available = 595.3 - 2 * style["lr"]
    def marker(new_page=False):
        p = doc.add_paragraph("NBmeasure")
        pf = p.paragraph_format
        pf.page_break_before = new_page
        pf.space_before = pf.space_after = Pt(0)
        pf.line_spacing = Pt(16)
    compact = set()
    for i, (key, (p, gap, frame)) in enumerate(samples.items()):
        marker(i > 0)
        index = p._p.index(gap._r)
        if gap.text == "　":
            compact.add(key)
        # 用正常间隔、窄间隔、只有说明三种样本对照。只调分隔空白，不压字形。
        for variant in (("normal", "compact", "lead") if key in compact else ("normal", "lead")):
            node = deepcopy(p._p)
            if variant == "lead":
                for child in list(node)[index:]:
                    node.remove(child)
            elif variant == "compact":
                node[index].text = " "
            doc._element.body.insert_element_before(node, "w:sectPr")
            clone = Paragraph(node, doc)
            pf = clone.paragraph_format
            pf.page_break_before = False
            pf.space_before = pf.space_after = Pt(0)
            pf.right_indent = Pt(max(0, available - frame))
            pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            pf.line_spacing = Pt(style["pitch"] + 10)
            marker()
    found = {}
    try:
        with tempfile.TemporaryDirectory(prefix="nbchem-fit-") as tmp:
            d = Path(tmp).resolve()
            src = d / "fit.docx"
            office_layout(doc, measuring=True)
            doc.save(src)
            proc = subprocess.run([program, "-env:UserInstallation=" + rendering.paper_profile(d).as_uri(),
                    "--headless", "--invisible", "--norestore", "--convert-to", "pdf", "--outdir", str(d), str(src)],
                    env={**os.environ, **rendering.font_env(d)}, capture_output=True, timeout=35)
            if proc.returncode or not src.with_suffix(".pdf").is_file():
                return {}
            with pymupdf.open(src.with_suffix(".pdf")) as pdf:
                if len(pdf) != len(samples):
                    return {}
                for key, page in zip(samples, pdf):
                    pos = [r.y0 for r in page.search_for("NBmeasure")]
                    if len(pos) == (4 if key in compact else 3):
                        heights = [end-start for start, end in zip(pos, pos[1:])]
                        threshold = heights[-1] + style["pitch"] / 2
                        found[key] = heights[0] > threshold
                        if found[key] and key in compact and heights[1] <= threshold:
                            found[key] = "compact"
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
        return {}
    return found
