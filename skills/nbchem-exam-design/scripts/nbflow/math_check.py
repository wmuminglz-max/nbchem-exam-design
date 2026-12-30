"""检查 DOCX 中的原生结构，避免读回的线性记法与漏排的普通字符混淆。"""
from collections import Counter
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from . import math_expr as mx
from readdoc import M, W

ARGS = {"rad": ("deg", "e"), "f": ("num", "den"), "sSup": ("e", "sup"),
        "sSub": ("e", "sub"), "sSubSup": ("e", "sub", "sup")}
NAMES = {"rad":"根式", "f":"分式", "sSup":"指数", "sSub":"下标", "sSubSup":"双角标"}


def read(path):
    with ZipFile(path) as z:
        return ET.fromstring(z.read("word/document.xml"))


def content(element):
    if element is None: return ""
    return "".join(n.text or "" for n in element.iter(M+"t")).strip()


def math_object(obj):
    # 同列离子和反应条件已有专用检查，不能对它们套用数学变量斜体。
    if any(obj.find(".//"+M+k) is not None for k in ("limLow","limUpp","groupChr")): return False
    return (any(obj.find(".//"+M+k) is not None for k in ("rad", "f", "sSup", "sSub"))
            or obj.find(".//"+M+"sty") is not None
            or any(f.get(W+"ascii")==mx.FONT for f in obj.iter(W+"rFonts")) and obj.find(M+"r") is not None)


def pending(path, has_pdf):
    """结构能查，不能实排时不把版面记为已核。离子同列角标仍按专用流程检查。"""
    if not any(math_object(obj) for obj in read(path).iter(M+"oMath")): return ""
    if not has_pdf: return "缺少同版 PDF，需实排核对公式横线、范围和字形"
    try: import pymupdf
    except ImportError: return "缺少 PyMuPDF，未核对最终 PDF 的公式渲染"
    return ""


def value(el, name, ns=M):
    node = el.find(name)
    return node.get(ns+"val", "") if node is not None else ""


def structure(obj):
    for node in obj.iter():
        k = node.tag[len(M):] if node.tag.startswith(M) else ""
        if k not in ARGS: continue
        keys = ARGS[k]
        if any(len(node.findall(M+key)) != 1 or not content(node.find(M+key))
               for key in keys if key != "deg"):
            yield NAMES[k]+"的参数缺失、重复或为空（"+"、".join(keys)+"）"
        if k == "rad":
            hide = value(node, M+"radPr/"+M+"degHide") in ("1", "true", "on")
            if len(node.findall(M+"deg")) != 1 or hide == bool(content(node.find(M+"deg"))):
                yield "根式的次数与显示设置不符，平方根需隐藏空次数，其他根式须标出次数"
        if k == "f" and value(node, M+"fPr/"+M+"type") not in ("", "bar"):
            yield "分式未用上下分子、分母和水平分数线（m:type=bar）"
    if not math_object(obj): return
    indices = {node for sub in obj.iter(M+"sub") for node in sub.iter(M+"r")}
    for run in obj.iter(M+"r"):
        text = content(run)
        if not text: continue
        normal = run.find(M+"rPr/"+M+"nor") is not None
        style = value(run, M+"rPr/"+M+"sty")
        italic = style in ("i","bi") or not normal and not style
        if normal and run.find(W+"rPr/"+W+"i") is not None:
            italic = value(run, W+"rPr/"+W+"i", W) not in ("0","false","off")
        if italic and (mx.UNIT.fullmatch(text) and len(text)>1 or text in mx.ROMAN):
            yield f"单位或算符 {text} 应用正体"
        if (not italic and run not in indices and re.fullmatch(mx.LETTER,text)
                and text not in mx.UNITS and text not in mx.ROMAN and text not in ("Δ",)):
            yield f"数学变量 {text} 应用斜体"
        fonts = run.find(W+"rPr/"+W+"rFonts")
        if fonts is not None and any(fonts.get(W+k) not in (None, mx.FONT) for k in ("ascii","hAnsi")):
            yield "公式字体不统一，请统一数学区域的 Cambria Math"


def residual(text):
    if next(mx.roots(text),None) or re.search(r"\\sqrt\b",text):
        yield "有普通字符根式，缺少可编辑的 m:rad 及根号横线，请核对被开方数"
    if re.search(r"\\(?:d?frac)\b",text) or any(re.search(r"[/／]",m[0].removesuffix(m["unit"] or "")) for m in mx.legacy(text)):
        yield "有斜杠分式，请改为带分数线的 m:f，并核对分子、分母"
    if re.search(r"(?<![A-Za-z])(?:\d+(?:\.\d+)?|[a-zα-ω])\^\{?[+−-]?\d", text):
        yield "有普通文本指数，请使用 m:sSup"


def paragraphs(root):
    for i, p in enumerate(root.iter(W+"p"), 1):
        # 合并相邻 run 以识别跨字体的 √ 和数字，不能跨过原生公式、图或制表符。
        text = "".join((n.text or "") if n.tag == W+"t" else "\n" if n.tag in
                       (M+"oMath",W+"tab",W+"br",W+"drawing") else "" for n in p.iter())
        label = f"第 {i} 段「{text.strip()[:16]}」"
        for line in text.splitlines():
            for issue in residual(line): yield label+issue
        for obj in p.iter(M+"oMath"):
            for issue in residual(content(obj)): yield label+"公式内"+issue
            for issue in structure(obj): yield label+issue
            spacing = p.find(W+"pPr/"+W+"spacing")
            if (math_object(obj) and spacing is not None and spacing.get(W+"lineRule")=="exact"
                    and any(obj.find(".//"+M+k) is not None for k in ("rad","f"))):
                yield label+"根式或分式使用固定行距，可能截断横线或分母"


def errors(path):
    if not str(path).lower().endswith(".docx"): return []
    with ZipFile(path) as z:
        return list(dict.fromkeys(("" if name=="word/document.xml" else name+" ")+msg
                    for name in z.namelist()
                    if re.fullmatch(r"word/(?:document|header\d*|footer\d*|footnotes|endnotes)\.xml", name)
                    for msg in paragraphs(ET.fromstring(z.read(name)))))


def expected(expr, counts):
    parts = tuple(expected(x,counts) for x in expr.parts)
    if expr.kind in ARGS:
        if expr.kind == "rad" and len(parts) == 1: parts = ("",)+parts
        counts[expr.kind,parts] += 1
    return re.sub(r"\s","",expr.value) or "".join(parts)


def compare(visible, path):
    """从题稿另算结构和各参数。整个原生对象被删、横线盖错范围也要报。"""
    want, got = Counter(), Counter()
    for line in visible.splitlines():
        masked = mx.IMAGE.sub(lambda m: " "+m[1]+" ", line)
        _, parts = mx.protect(masked, mx.IMAGE)
        for kind, expr in parts:
            if kind == "math":
                full=expected(expr,want)
                want["oMath",(full,)] += 1
    root = read(path)
    for obj in root.iter(M+"oMath"):
        if not math_object(obj): continue
        got["oMath",(re.sub(r"\s","",content(obj)),)] += 1
        for key, args in ARGS.items():
            for node in obj.iter(M+key):
                got[key,tuple(re.sub(r"\s","",content(node.find(M+tag))) for tag in args)] += 1
    issues = []
    for which, counts in (("缺失或范围变化", want-got), ("多出或参数变化", got-want)):
        for (k, parts), count in counts.items():
            issues.append(f"与源稿相比，{NAMES.get(k,'公式')}{which} {count} 处，参数为 {'、'.join(x for x in parts if x)[:60]}")
    return issues
