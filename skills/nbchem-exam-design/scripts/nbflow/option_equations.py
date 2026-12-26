"""单个反应式优先跟在题干或选项说明后。保留独立数据列、多式和明确分段。"""
import re

OPTION = re.compile(r"^\s*([A-D])\s*[．.、]\s*(.*)$")
LINK = re.compile(r"([=→⇌])\[[^\]\n]*\]\1|══|(?<![<>=])=(?![>=])|[＝→⇌⟶]")
HAN = r"\u3400-\u9fff"
# 找左端化学式开始的位置。数字是化学计量数，不能只取加号之后的一段。
GAP = re.compile(r"(?<=[：:])[ \t　]*|[　\t]+| {2,}|(?<=[" + HAN + r"）)]) *"
                 r"(?=(?:\d+(?:/\d+)?\s*)?(?:ce\{|[A-Z\[(]|e\^))")


def reaction(text):
    """只接收单个反应。条件中的中文和半角竖线允许保留，热化学表列、说明、计算式除外。"""
    if not text or any(c in text for c in ("｜", "![", "[[", "▲", "⟦", "\n", "\t")):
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


def needs_breaks(samples, style):
    """题干与选项一起试排。对照同一段有、无反应式时的行数，不在成品中插入测量文字。"""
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
