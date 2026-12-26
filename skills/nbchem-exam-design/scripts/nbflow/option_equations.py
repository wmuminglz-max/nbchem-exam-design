"""把选择项的说明和紧随它的一条反应式一起排。题干、数据列及多行方程式不合并。"""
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
    if not re.search(r"[A-Z]", a) or not re.search(r"[A-Z]", b):
        return False
    return bool(re.search(r"ce\{|[+⁺⁻↑↓]|[_^]\{|[₀-₉]|[A-Z][a-z]?[A-Z0-9]|[→⇌⟶]", text))


def join_lines(lines):
    """旧稿 A．说明 + 下一行 @ 单个反应。空行隔开时保留作者指定的独立行。"""
    out = []
    for i, raw in enumerate(lines):
        row = raw.strip()
        if row.startswith("@ ") and out and (m := OPTION.match(out[-1])):
            lead = m[2].strip()
            eq = row[2:].strip()
            next_eq = i + 1 < len(lines) and lines[i + 1].lstrip().startswith("@ ")
            if (not next_eq and lead and not lead.endswith(("。","？","；","！"))
                    and "![" not in lead and not LINK.search(lead) and reaction(eq)):
                out[-1] = out[-1].rstrip() + ("" if lead.endswith(("：",":")) else "　") + eq
                continue
        out.append(raw)
    return out


def split(text):
    """返回（含标号的说明、原间隔、完整方程式）。其余选项不变。"""
    m = OPTION.match(text)
    if not m or "![" in text or "\n" in text or "\t" in text:
        return None
    op = LINK.search(text)
    if not op:
        return None
    # 说明本身也可能以物质名结束。全角间隔、冒号优先于中西文之间的普通空格。
    matches = GAP.finditer(text, m.start(2), op.start())
    for g in sorted(matches, key=lambda g: not ("　" in g.group() or text[g.start()-1] in "：:" or len(g.group()) > 1)):
        if g.start() <= m.start(2):
            continue
        part = text[g.end():]
        if reaction(part):
            return text[:g.start()], g.group(), part
    return None


def needs_breaks(samples, style):
    """近行尾的选项一次试排。对照同一段有、无反应式时的行数，不在成品中插入测量文字。"""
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
    # 测量副本只含待测选项的字和公式，不复制原卷、图片、页眉或其他附件。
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
    for i, (p, gap, frame) in enumerate(samples.values()):
        marker(i > 0)
        for short in (False, True):
            node = deepcopy(p._p)
            if short:
                for child in list(node)[p._p.index(gap._r):]:
                    node.remove(child)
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
                    if len(pos) == 3:
                        found[key] = (pos[1]-pos[0]) - (pos[2]-pos[1]) > style["pitch"] / 2
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
        return {}
    return found
