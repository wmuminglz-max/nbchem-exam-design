"""只拼印学生卷。A4 原页按阅读顺序两页一面，每张 A3 纸留足正反两面。"""
from pathlib import Path
import math


def _boxes(fitz, doc):
    width,height=doc[0].rect.width,doc[0].rect.height
    if abs(width-595.28)>3 or abs(height-841.89)>3 or any(
            abs(p.rect.width-width)>.1 or abs(p.rect.height-height)>.1 for p in doc):
        raise ValueError("学生卷须为统一的纵向 A4 页面")
    return (fitz.Rect(0,0,width,height),fitz.Rect(width,0,2*width,height))


def _side(doc, source, boxes, number):
    page=doc.new_page(width=boxes[-1].x1,height=boxes[0].y1)
    for slot,rect in enumerate(boxes):
        i=2*number+slot
        if i<len(source) and source[i].get_contents():
            page.show_pdf_page(rect,source,i)
    return page


def create(student,destination):
    import pymupdf as fitz
    if Path(student).resolve()==Path(destination).resolve(): raise ValueError("请另存拼版，不得覆盖 A4 原卷")
    with fitz.open(student) as src, fitz.open() as doc:
        boxes=_boxes(fitz,src)
        for n in range(2*math.ceil(len(src)/4)): _side(doc,src,boxes,n)
        doc.xref_set_key(doc.pdf_catalog(),"ViewerPreferences","<</Duplex /DuplexFlipShortEdge /PrintScaling /None>>")
        doc.save(destination,garbage=3,deflate=True)


def verify(student,imposed,rule=None):
    """逐面比对可见像素，包含最后一个空白半面。PDF 里的文字层不能掩盖印刷缺漏。"""
    try:
        import pymupdf as fitz
        with fitz.open(student) as src, fitz.open(imposed) as doc:
            boxes=_boxes(fitz,src)
            if len(doc)!=2*math.ceil(len(src)/4):
                return "未通过","学生 A3 拼版的正反面数与 A4 原卷不符"
            if rule and rule.get("张数") and len(doc)!=2*rule["张数"]:
                return "未通过",f"学生拼印需 {len(doc)//2} 张 A3 纸，要求 {rule['张数']} 张"
            if rule and rule.get("第四面留白") and len(src)>3:
                return "未通过","学生版第 4 面有正文，应按要求留白"
            for i,page in enumerate(doc):
                with fitz.open() as ref:
                    want=_side(ref,src,boxes,i)
                    if not page.rect.is_valid or any(abs(a-b)>.1 for a,b in zip(want.rect,page.rect)):
                        return "未通过",f"学生拼版第 {i+1} 面尺寸不是横向 A3"
                    if page.get_pixmap(dpi=96).digest!=want.get_pixmap(dpi=96).digest:
                        return "未通过",f"学生拼版第 {i+1} 面与 A4 原卷不一致，请查顺序、图文与末尾留白"
            return "通过",f"学生 A4 原卷 {len(src)} 页，A3 双面 {len(doc)//2} 张，末尾留白 {len(doc)*2-len(src)} 面"
    except (ImportError,ValueError,RuntimeError,OSError,IndexError) as exc:
        return "待人工","无法复核学生拼版，"+str(exc)[:100]
