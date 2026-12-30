#!/usr/bin/env python3
"""读取试卷/文献：docx / pdf / md / txt → 带上下标标记的文本。 python readdoc.py 文件 [-o 输出.txt]
docx、pdf 都标出 _{下标}、^{上标}；docx 的图片记作 [图]，公式(OMML)取线性文本；pdf 需 pymupdf，由 setup_env.py 安装（扫描件无文字层则只能看图）。"""
import re, sys, zipfile
import nbenv
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"; M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"


def _condition(op, upper, lower=""):
    """只识别化学反应的连接符。普通拼音、极限公式保留原来的读法。"""
    tok = op.strip()
    if re.fullmatch("[═=]+", tok): sym = "="
    elif re.fullmatch("[─━]*[→⟶]", tok): sym = "→"
    elif tok == "⇌": sym = "⇌"
    else: return None
    upper, lower = upper.strip(), lower.strip()
    if not (upper or lower): return sym
    return sym + "[" + upper + ("|" + lower if lower else "") + "]" + sym


def _reversible(obj):
    """重新读取图形中实际的条件文字，教师编辑后不沿用旧注释或兼容分支。"""
    prop = obj.find(".//{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}docPr")
    if prop is None or not prop.get("name", "").startswith("NBchem-Reversible-"): return None
    box = obj.find(".//" + W + "txbxContent")
    if box is None: return None
    rows = ["".join(t.text or "" for t in p.iter(W+"t")).strip() for p in box.findall(W+"p")]
    if len(rows) != 3 or rows[1]: return None
    return _condition("⇌", rows[0], rows[2])


def _run(r):
    pr = r.find(W + "rPr"); va = pr.find(W + "vertAlign") if pr is not None else None; mode = va.get(W + "val") if va is not None else ""; out = ""
    if not mode and pr is not None and pr.find(W + "position") is not None:      # 有人用“提升/降低”代替上下标
        v = int(pr.find(W + "position").get(W + "val") or 0); mode = "superscript" if v >= 4 else "subscript" if v <= -4 else ""
    for c in r:
        if c.tag == W + "t": out += c.text or ""
        elif c.tag == W + "ruby":
            def value(key):
                return "".join(t.text or "" for t in c.findall(f"{W}{key}//{W}t"))
            base = value("rubyBase")
            out += _condition(base, value("rt")) or base
        elif c.tag == W + "tab": out += "\t"
        elif c.tag in (W + "br", W + "cr"): out += "\n"
        elif c.tag == W + "sym": out += "▲" if (c.get(W + "char") or "").upper().endswith("70") else "□"
        elif c.tag in (W + "drawing", W + "pict", W + "object") or c.tag.endswith("AlternateContent"): out += _reversible(c) or "[图]"
    u = pr.find(W + "u") if pr is not None else None                            # 整段带下划线的全角空格是长答题线，算一个空
    if u is not None and u.get(W + "val") == "single" and re.fullmatch("\u3000{2,}", out): return "▲"
    out=out.replace("\u200b","")
    if mode.startswith("sub") and out.strip(): return "_{" + out + "}"
    if mode.startswith("super") and out.strip(): return "^{" + out + "}"
    return out


def _editable(obj):
    """读回支持的数学对象，保留根号边界、分子分母、次数和单位。其他 Word 结构沿用原读法。"""
    from nbflow import math_expr as mx
    from nbflow.math_check import math_object
    if not math_object(obj): return ""

    def emit(node):
        if node is None: raise ValueError
        tag=node.tag.removeprefix(M)
        def arg(key): return emit(node.find(M+key))
        if tag=="r":
            value="".join(x.text or "" for x in node.findall(M+"t"))
            if not value.strip(): return r"\," if value else ""
            if re.search(r"[\\{}$]",value): raise ValueError
            if node.find(M+"rPr/"+M+"nor") is not None: return r"\mathrm{"+value+"}"
            style=node.find(M+"rPr/"+M+"sty")
            if style is not None and style.get(M+"val") in ("i","bi"): return r"\mathit{"+value+"}"
            return value
        if tag=="f": return r"\frac{"+arg("num")+"}{"+arg("den")+"}"
        if tag=="rad":
            degree=arg("deg") if node.find(M+"deg") is not None else ""
            return r"\sqrt"+("["+degree+"]" if degree else "")+"{"+arg("e")+"}"
        if tag in ("sSup","sSub","sSubSup"):
            base="{"+arg("e")+"}"
            if tag!="sSup": base+="_{"+arg("sub")+"}"
            if tag!="sSub": base+="^{"+arg("sup")+"}"
            return base
        if tag=="d" and len(node.findall(M+"e"))==1:
            if any(node.find(M+"dPr/"+M+n) is not None for n in ("begChr","endChr")): raise ValueError
            return "("+arg("e")+")"
        if tag in ("oMath","num","den","e","deg","sup","sub"):
            return "".join(emit(x) for x in node if not x.tag.endswith("Pr"))
        raise ValueError

    try:
        text=emit(obj)
        mx.parse(text)
        return "$"+text+"$"
    except (ValueError,RecursionError): return ""


def _math(e):
    t = e.tag
    if t == M + "oMath":
        formula = _editable(e)
        if formula: return formula
    if t == M + "t": return e.text or ""
    def g(n): x = e.find(M + n); return _math(x) if x is not None else ""
    if t in (M + "limUpp", M + "limLow"):
        up = g("lim") if t == M + "limUpp" else ""
        down = g("lim") if t == M + "limLow" else ""
        inner = e.find(f"{M}e/{M}limLow") if up else None
        if inner is not None and inner.find(M + "e") is not None and inner.find(M + "lim") is not None:
            op, down = _math(inner.find(M + "e")), _math(inner.find(M + "lim"))
        else: op = g("e")
        marked = _condition(op, up, down)
        if marked is not None: return marked
    if t == M + "f": return f"({g('num')})/({g('den')})"
    if t == M + "sSub": return f"{g('e')}_{{{g('sub')}}}"
    if t == M + "sSup": return f"{g('e')}^{{{g('sup')}}}"
    if t == M + "sSubSup": return f"{g('e')}_{{{g('sub')}}}^{{{g('sup')}}}"
    if t == M + "d":                         # 括号（begChr/endChr 缺省为圆括号）
        pr = e.find(M + "dPr"); b = pr.find(M + "begChr") if pr is not None else None; c = pr.find(M + "endChr") if pr is not None else None
        return ("(" if b is None else b.get(M + "val") or "") + ",".join(_math(x) for x in e.findall(M + "e")) + (")" if c is None else c.get(M + "val") or "")
    if t == M + "sPre": return g("e")
    if t == M + "rad": return (f"√[{g('deg')}]" if g("deg") else "√")+f"({g('e')})"
    if t == M + "groupChr": c = e.find(f"{M}groupChrPr/{M}chr"); return (c.get(M + "val") if c is not None else "=") + "[" + g("e") + "]"
    return "".join(_math(c) for c in e if not c.tag.endswith("Pr"))


def _wps_condition(code):
    """WPS 另存时可能把单上注写成分段 EQ 域。只读化学连接符，不解释其他指令。"""
    if len(code) > 512: return None
    m = re.fullmatch(r"\s*EQ\s+(?:\\\*\s*(?:jc|hps)\d+\s+)*\\o\s*\(\s*\\s\s*\\up\s*\d+\s*"
                     r"\(([^\\\r\n]{1,120})\)\s*[,;]\s*([═=⇌─━→⟶]+)\s*\)\s*", code, re.I)
    return _condition(m[2], m[1]) if m else None


def _para(p):
    out = ""
    fields = []
    for c in p:
        if c.tag == W + "r":
            for child in c:
                if child.tag == W + "fldChar":
                    op = child.get(W + "fldCharType")
                    if op == "begin": fields.append((len(out), []))
                    elif op == "end" and fields:
                        start, parts = fields.pop()
                        marked = _wps_condition("".join(parts))
                        # 有缓存的域只计一次，公式以新条件文字为准。普通页码等仍保留缓存正文。
                        if marked: out = out[:start] + marked
                elif child.tag == W + "instrText" and fields:
                    fields[-1][1].append(child.text or "")
            out += _run(c)
        elif c.tag == W + "fldSimple":
            out += _wps_condition(c.get(W + "instr", "")) or _para(c)
        elif c.tag.startswith(M): out += _math(c)
        elif c.tag.endswith("AlternateContent"): out += _reversible(c) or "[图]"
        elif c.tag in (W + "hyperlink", W + "ins", W + "smartTag", W + "sdt", W + "sdtContent"): out += _para(c)
    # 只合并普通化学式中拆成多段的下标，数学式中的 }_{ 是基字与下标的边界。
    return re.sub(r"\$[^$\n]+\$|}_\{",lambda m: m[0] if m[0].startswith("$") else "",out)


def _body(b):
    L = []
    for c in b:
        if c.tag == W + "p": L.append(_para(c))
        elif c.tag == W + "tbl":
            # 按单元格读取正文和嵌套表格。图形中的三个条件段落已由 _reversible 读取。
            for tr in c.findall(W + "tr"):
                L.append(" | ".join(" ".join(_body(tc)).strip() for tc in tr.findall(W + "tc")))
        elif c.tag in (W + "sdt", W + "sdtContent"): L += _body(c)
    return L


def _join_runs(lines):
    """只拼接同一基线、横向相邻的片段。保留列间隔、上下标和图注的原顺序。"""
    # 有的 PDF 将缺字改用别的字体补画，读取顺序为“溶解、失、损”。
    out=[]
    i=0
    while i<len(lines):
        start=i
        y=lines[i][0]["origin"][1]
        h=lines[i][0]["size"]
        i+=1
        while i<len(lines) and abs(lines[i][0]["origin"][1]-y)<.12*h:
            i+=1
        group=lines[start:i]
        if len(group)==1 or not any(re.search("[\u4e00-\u9fff]",x["text"]) for sp in group for x in sp):
            out.extend(group)
            continue
        row=[]
        for sp in sorted(group,key=lambda v:v[0]["origin"][0]):
            if row:
                gap=sp[0]["bbox"][0]-row[-1]["bbox"][2]
                if not (-.15*h <= gap <= .30*h):
                    out.append(row)
                    row=[]
            row.extend(sp)
        if row: out.append(row)
    return out


def _page(p):
    """PDF 一页的文字；字号明显偏小且基线偏移的，标为上标或下标。"""
    lines = []
    for b in p.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            sp = [x for x in l["spans"] if x["text"]]
            if not sp or not any(x["text"].strip() for x in sp): continue
            # 同一角标列的电荷常被 PDF 解析为另一行。仅合并同起点、同字号的数目和电荷。
            if lines:
                a, v = lines[-1][-1], sp[0]
                x, y = a["origin"]; u, w = v["origin"]; h = a["size"]
                if (a["text"].strip().isdigit() and re.fullmatch(r"\d*[+−-]", v["text"].strip())
                        and abs(u - x) < .15 * h and abs(v["size"] - h) < .1 * h
                        and .4 * h < y - w < 1.65 * h):
                    lines[-1].extend(sp)
                    continue
            lines.append(sp)
    out = []
    for sp in _join_runs(lines):
        body = [x for x in sp if x["text"].strip()]
        big = max(x["size"] for x in body)
        # 中西文混排时宋体的基线有时比西文低，角标要与化学式本身比较。
        large = [x for x in body if x["size"] > .9 * big]
        latin = [x for x in large if re.search(r"[A-Za-z]", x["text"])]
        y = max(latin or large, key=lambda x: len(x["text"]))["origin"][1]
        t = ""
        for x in sp:
            w = x["text"]
            # 单标与成对角标混排时，按最近基字的基线判断，防止漏记 Cr₂O₇²⁻ 的第一个 2。
            if x["size"] > .9 * big and re.search(r"[A-Za-z]", w): y = x["origin"][1]
            d = x["origin"][1] - y
            if x["size"] < .82 * big and abs(d) > .08 * big and w.strip() and not re.search(r"[\u4e00-\u9fff]", w):
                t += ("_{" if d > 0 else "^{") + w.strip() + "}"
            else: t += w
        out.append(t)
    return "\n".join(out) + "\n"


def read(path):
    path=str(path)
    low = path.lower()
    if low.endswith(".docx"):
        with zipfile.ZipFile(path) as z: return "\n".join(_body(ET.fromstring(z.read("word/document.xml")).find(W + "body")))
    if low.endswith(".pdf"):
        try: import pymupdf as fitz
        except ImportError:
            try: import fitz
            except ImportError: nbenv.need("pymupdf"); raise
        with fitz.open(path) as d:
            t = [f"\n=== 第{i + 1}页 ===\n" + _page(p) for i, p in enumerate(d)]
        if sum(len(x) for x in t) < 60 * len(t): print("【提示】该 PDF 几乎没有文字层，可能是扫描件，请改为看图识别。", file=sys.stderr)
        return "".join(t)
    if low.endswith(".doc"): sys.exit("旧版 .doc 请先另存为 .docx（macOS 可用：textutil -convert docx 文件.doc）")
    with open(path,encoding="utf-8-sig",errors="replace") as h: return h.read()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"): print(__doc__); sys.exit()
    t = read(sys.argv[1])
    if "-o" in sys.argv:
        with open(sys.argv[sys.argv.index("-o") + 1], "w", encoding="utf-8") as stream:
            stream.write(t)
    else: print(t)
