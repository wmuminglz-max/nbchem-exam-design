"""核对成品 PDF。对应根号与横线、分数线与上下两行字，再在实际渲染中检查线条可见。"""
from collections import Counter
from dataclasses import dataclass
import unicodedata

from .math_check import M, content, math_object


def letters(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text) if c.isalnum())


@dataclass(frozen=True)
class Glyph:
    c: str
    x: float
    right: float
    y: float
    size: float
    italic: bool


def glyphs(page):
    # 只取文字，避免为带有大图的页读取整张图片。
    for block in page.get_text("rawdict", flags=0)["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                for ch in span["chars"]:
                    char = ch["c"]
                    v = letters(char)
                    if not v and char != "√": continue
                    italic = bool(span["flags"] & 2) or "ITALIC" in unicodedata.name(char, "")
                    yield Glyph(v or char, (ch["bbox"][0]+ch["bbox"][2])/2, ch["bbox"][2],
                                ch["origin"][1],span["size"],italic)


def visible(page, rect, fitz):
    """矢量对象可能被白块遮住。按最终绘制结果检查线端和中部是否连续。"""
    box = fitz.Rect(rect.x0,rect.y0-.55,rect.x1,rect.y1+.55)
    pix = page.get_pixmap(matrix=fitz.Matrix(6,6), colorspace=fitz.csGRAY, clip=box, alpha=False)
    if not pix.width or not pix.height: return False
    data = pix.samples
    return any(sum(v < 185 for v in data[y:y+pix.width]) >= .8*pix.width
               for y in range(0,len(data),pix.stride))


def rules(page):
    for d in page.get_drawings():
        r = d["rect"]
        if r.width >= 1.5 and 0 <= r.height <= 1.5 and len(d["items"]) == 1:
            yield r


def candidates(page, fitz):
    chars = list(glyphs(page))
    radicals = [c for c in chars if c.c == "√"]
    roots, fractions, raised = [], [], []
    for rect in rules(page):
        y = (rect.y0+rect.y1)/2
        near = [c for c in chars if rect.x0-.35 <= c.x <= rect.x1+.35 and c.c != "√"
                and abs(c.y-y) <= 36]
        if not near: continue
        # Chrome 的可伸缩根号常保留原字号，基线却已移至整个联立式的下缘。
        sign = next((c for c in radicals if abs(c.right-rect.x0)<1.5 and 3<c.y-y<max(36,2*c.size)),None)
        if sign:
            inside = [c for c in near if y+.8<c.y<=sign.y+2]
            if inside and visible(page,rect,fitz):
                roots.append(inside)
                radicals.remove(sign)
            continue
        above = [c for c in near if 0 < y-c.y+c.size*.32 < 17]
        below = [c for c in near if 0 < c.y-y-c.size*.32 < 17]
        # 表格边框、下划线与真正的分数线都可能是水平线段。两侧均须有紧邻的字。
        if (above and below and min(y-c.y+c.size*.32 for c in above)<10
                and min(c.y-y-c.size*.32 for c in below)<10 and visible(page,rect,fitz)):
            fractions.append((above,below))
    sizes = {}
    for c in chars: sizes.setdefault(int(c.right // 30), []).append(c)
    for c in chars:
        col = int(c.x // 30)
        if c.size >= 1 and any(c.size < .9*base.size
                               and 0 < c.x-base.right < 2.5*base.size
                               and .16*base.size < base.y-c.y < 1.1*base.size
                               for j in (col-1, col) for base in sizes.get(j, ())):
            raised.append(c)
    return roots, fractions, chars, raised


def ink(items):
    return Counter("".join(c.c for c in items if c.c != "√"))


def problem(doc, raw):
    """校验 Word 中真实存在的数学对象。普通判断标记与离子不计入根式或分式数。"""
    objects = [x for x in raw.iter(M+"oMath") if math_object(x)]
    if not objects: return ""
    try: import pymupdf as fitz
    except ImportError: import fitz
    roots, fractions, chars, raised = [], [], [], []
    for page in doc:
        for dest, src in zip((roots,fractions,chars,raised), candidates(page, fitz)):
            dest.extend(src)
    for obj in objects:
        for root in obj.iter(M+"rad"):
            radicand = root.find(M+"e")
            expected = Counter(letters(content(radicand)))
            # 多层根式可能把根指数排在被开方数的上方。简单根式还须排除线外的变量。
            simple = radicand is not None and all(n.tag==M+"r" for n in radicand)
            match = next((i for i,x in enumerate(roots)
                          if (expected==ink(x) if simple else expected<=ink(x))),None)
            if match is None:
                return "根号横线缺失、被遮挡或覆盖范围与 Word 不符，请放大检查被开方数「"+content(radicand)[:30]+"」"
            roots.pop(match)
        for fraction in obj.iter(M+"f"):
            num, den = [Counter(letters(content(fraction.find(M+k)))) for k in ("num","den")]
            match = next((i for i,(a,b) in enumerate(fractions) if num<=ink(a) and den<=ink(b)),None)
            if match is None:
                return "未找到与 Word 分子、分母对应的可见分数线和上下两行，请核对「"+content(fraction)[:32]+"」"
            fractions.pop(match)
    variables, upright, powers = Counter(), Counter(), Counter()
    for obj in objects:
        for r in obj.iter(M+"r"):
            style = r.find(M+"rPr/"+M+"sty")
            if style is not None and style.get(M+"val") in ("i","bi"):
                variables.update(letters(content(r)))
            if r.find(M+"rPr/"+M+"nor") is not None:
                upright.update(letters(content(r)))
        for e in obj.iter(M+"sup"):
            if all(c.tag==M+"r" for c in e):
                powers.update(letters(content(e)))
    for want, actual, issue in ((variables,ink(c for c in chars if c.italic),"变量斜体"),
                                (upright,ink(c for c in chars if not c.italic),"单位或说明文字正体"),
                                (powers,ink(raised),"指数上标位置")):
        missing = want-actual
        if missing:
            return f"无法确认{issue}（{'、'.join(missing)[:40]}），请核对公式渲染与字体"
    return ""
