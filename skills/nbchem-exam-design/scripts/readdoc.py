#!/usr/bin/env python3
"""读取试卷/文献：docx / pdf / md / txt → 带上下标标记的文本。 python readdoc.py 文件 [-o 输出.txt]
docx、pdf 都标出 _{下标}、^{上标}；docx 的图片记作 [图]，公式(OMML)取线性文本；pdf 需 pymupdf，由 setup_env.py 安装（扫描件无文字层则只能看图）。"""
import re, sys, zipfile
import nbenv
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"; M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"


def _run(r):
    pr = r.find(W + "rPr"); va = pr.find(W + "vertAlign") if pr is not None else None; mode = va.get(W + "val") if va is not None else ""; out = ""
    if not mode and pr is not None and pr.find(W + "position") is not None:      # 有人用“提升/降低”代替上下标
        v = int(pr.find(W + "position").get(W + "val") or 0); mode = "superscript" if v >= 4 else "subscript" if v <= -4 else ""
    for c in r:
        if c.tag == W + "t": out += c.text or ""
        elif c.tag == W + "tab": out += "\t"
        elif c.tag in (W + "br", W + "cr"): out += "\n"
        elif c.tag == W + "sym": out += "▲" if (c.get(W + "char") or "").upper().endswith("70") else "□"
        elif c.tag in (W + "drawing", W + "pict", W + "object") or c.tag.endswith("AlternateContent"): out += "[图]"
    u = pr.find(W + "u") if pr is not None else None                            # 整段带下划线的全角空格是长答题线，算一个空
    if u is not None and u.get(W + "val") == "single" and re.fullmatch("\u3000{2,}", out): return "▲"
    out=out.replace("\u200b","")
    if mode.startswith("sub") and out.strip(): return "_{" + out + "}"
    if mode.startswith("super") and out.strip(): return "^{" + out + "}"
    return out


def _math(e):
    t = e.tag
    if t == M + "t": return e.text or ""
    def g(n): x = e.find(M + n); return _math(x) if x is not None else ""
    if t == M + "f": return f"({g('num')})/({g('den')})"
    if t == M + "sSub": return f"{g('e')}_{{{g('sub')}}}"
    if t == M + "sSup": return f"{g('e')}^{{{g('sup')}}}"
    if t == M + "sSubSup": return f"{g('e')}_{{{g('sub')}}}^{{{g('sup')}}}"
    if t == M + "d":                         # 括号（begChr/endChr 缺省为圆括号）
        pr = e.find(M + "dPr"); b = pr.find(M + "begChr") if pr is not None else None; c = pr.find(M + "endChr") if pr is not None else None
        return ("(" if b is None else b.get(M + "val") or "") + ",".join(_math(x) for x in e.findall(M + "e")) + (")" if c is None else c.get(M + "val") or "")
    if t == M + "sPre": return g("e")
    if t == M + "rad": return f"√({g('e')})"
    if t == M + "groupChr": c = e.find(f"{M}groupChrPr/{M}chr"); return (c.get(M + "val") if c is not None else "=") + "[" + g("e") + "]"
    return "".join(_math(c) for c in e if not c.tag.endswith("Pr"))


def _para(p):
    out = ""
    for c in p:
        if c.tag == W + "r": out += _run(c)
        elif c.tag.startswith(M): out += _math(c)
        elif c.tag in (W + "hyperlink", W + "ins", W + "smartTag", W + "sdt", W + "sdtContent"): out += _para(c)
    return out.replace("}_{", "")            # 合并被拆成多段的下标


def _body(b):
    L = []
    for c in b:
        if c.tag == W + "p": L.append(_para(c))
        elif c.tag == W + "tbl":
            for tr in c.iter(W + "tr"): L.append(" | ".join(" ".join(_para(p) for p in tc.iter(W + "p")).strip() for tc in tr.findall(W + "tc")))
        elif c.tag in (W + "sdt", W + "sdtContent"): L += _body(c)
    return L


def _page(p):
    """PDF 一页的文字；字号明显偏小且基线偏移的，标为上标或下标。"""
    out = []
    for b in p.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            sp = [x for x in l["spans"] if x["text"]]; body = [x for x in sp if x["text"].strip()]
            if not body: continue
            big = max(x["size"] for x in body); y = max((x for x in body if x["size"] > .9 * big), key=lambda x: len(x["text"]))["origin"][1]; t = ""
            for x in sp:
                d = x["origin"][1] - y; w = x["text"]
                if x["size"] < .82 * big and abs(d) > .08 * big and w.strip() and not re.search(r"[\u4e00-\u9fff]", w): t += ("_{" if d > 0 else "^{") + w.strip() + "}"
                else: t += w
            out.append(t)
    return "\n".join(out) + "\n"


def read(path):
    low = path.lower()
    if low.endswith(".docx"):
        with zipfile.ZipFile(path) as z: return "\n".join(_body(ET.fromstring(z.read("word/document.xml")).find(W + "body")))
    if low.endswith(".pdf"):
        try: import pymupdf as fitz
        except ImportError:
            try: import fitz
            except ImportError: nbenv.need("pymupdf"); raise
        d = fitz.open(path); t = [f"\n=== 第{i + 1}页 ===\n" + _page(p) for i, p in enumerate(d)]
        if sum(len(x) for x in t) < 60 * len(t): print("【提示】该 PDF 几乎没有文字层，可能是扫描件，请改为看图识别。", file=sys.stderr)
        return "".join(t)
    if low.endswith(".doc"): sys.exit("旧版 .doc 请先另存为 .docx（macOS 可用：textutil -convert docx 文件.doc）")
    with open(path,encoding="utf-8-sig",errors="replace") as h: return h.read()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"): print(__doc__); sys.exit()
    t = read(sys.argv[1])
    if "-o" in sys.argv: open(sys.argv[sys.argv.index("-o") + 1], "w", encoding="utf-8").write(t)
    else: print(t)
