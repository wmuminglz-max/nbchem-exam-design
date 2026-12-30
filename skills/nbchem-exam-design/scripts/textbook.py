#!/usr/bin/env python3
"""在教材 PDF 里定位内容，输出“册｜章｜节｜栏目｜该版本印刷页码”。
不同印次页码会变，所以以章节、栏目、实验/图编号为主，页码用本脚本现查，不要凭记忆写。
  textbook.py where                             看能找到哪些教材
  textbook.py find "臭氧 极性"                   在本地教材库里找；空格分隔的词需同页出现，加 --any 为任一出现
  textbook.py find "滴定" --book 选修1            只查书名或文件夹名含该字样的书；--book 大学教材 只查大学教材
  textbook.py find 教材文件夹或某本.pdf "关键词"    用户给了教材时，指定它
  textbook.py page 某本.pdf 45 [--to 46]          看某一印刷页的文字
  textbook.py page 某本.pdf 48 --png 图.png       把该页存成图片；装置图、表格、化学式、扫描件必须看图
  textbook.py index [教材文件夹] [-o 索引.md]      列出所有实验、图、栏目及其页码
  textbook.py ocr 扫描版.pdf                      识别扫描件，结果存为同名 .ocr.json（macOS）
教材库的查找顺序：环境变量 NBCHEM_TEXTBOOKS → 当前目录及上几级的“教材”文件夹 → Skill 所在目录上几级的“教材”文件夹。
路径含“大学”的归为大学教材，其余归为中学教材，分开列出。扫描件的识别文字只供检索，化学式和数据必须看原页图像。
需要 pymupdf，由 setup_env.py 安装。首次运行会在系统临时目录缓存文本。"""
import argparse, glob, hashlib, json, os, re, subprocess, sys, tempfile
import nbenv

COL = ["资料卡片", "科学·技术·社会", "科学史话", "研究与实践", "方法导引", "化学与职业", "思考与讨论", "整理与提升", "复习与提高", "练习与应用", "探究"]
HERE = os.path.dirname(os.path.abspath(__file__))


def pdfs(d): return sorted(f for f in glob.glob(os.path.join(glob.escape(d), "**", "*.pdf"), recursive=True) if not os.path.basename(f).startswith("."))


def library(near=None):
    e = [x for x in os.environ.get("NBCHEM_TEXTBOOKS", "").split(os.pathsep) if x]; up = []
    for s in ([os.path.abspath(near)] if near else [])+[os.getcwd(),HERE]:
        for _ in range(5): up += [os.path.join(s, n) for n in ("教材", "textbooks")]; s = os.path.dirname(s)
    if e:
        return list(dict.fromkeys(f for x in e for f in ([x] if x.lower().endswith(".pdf") else pdfs(x)) if os.path.isfile(f)))
    for d in dict.fromkeys(up):
        if os.path.isdir(d) and pdfs(d): return pdfs(d)
    return []


def load(path):
    side = os.path.splitext(path)[0] + ".ocr.json"
    if os.path.exists(side):
        with open(side, encoding="utf-8") as stream:
            return json.load(stream), []
    key = hashlib.md5(f"v2{os.path.abspath(path)}{os.path.getmtime(path)}{os.path.getsize(path)}".encode()).hexdigest(); c = os.path.join(tempfile.gettempdir(), f"nbtext_{key}.json")
    if os.path.exists(c):
        with open(c, encoding="utf-8") as stream:
            return json.load(stream)
    try:
        try: import pymupdf as fitz
        except ImportError: import fitz
    except ImportError: nbenv.need("pymupdf"); raise
    with fitz.open(path) as d:
        P = [p.get_text() for p in d]
        toc = [[l, re.sub(r"[\x00\s]+", " ", t).strip(), n] for l, t, n in d.get_toc()]
    with open(c, "w", encoding="utf-8") as stream:
        json.dump([P, toc], stream, ensure_ascii=False)
    return P, toc


def book(path):
    P, toc = load(path); nm = os.path.splitext(os.path.basename(path))[0]
    if not any(x.strip() for x in P): return nm, None, None, []
    off,edge={},{}
    for i,t in enumerate(P):
        lines=[s.strip() for s in t.splitlines() if s.strip()]
        for x in set(lines[:3]+lines[-3:]):
            if re.fullmatch(r"\d{1,4}",x) and int(x)>0: off.setdefault(i-int(x),set()).add(i)
        for x in set(lines[:1]+lines[-1:]):
            for m in re.findall(r"^\d{1,4}(?=\s)|(?<=\s)\d{1,4}$",x):
                if int(m)>0: edge.setdefault(i-int(m),set()).add(i)
    # 每页最多贡献一票。缺少连续证据、并列最高、只有一页时不猜印刷页。
    ranked=sorted(((len(off.get(k,set()) | edge.get(k,set())),k) for k in set(off)|set(edge)),reverse=True)
    if (not ranked or ranked[0][0]<max(2,len(P)*.15) or
        len(ranked)>1 and ranked[0][0]==ranked[1][0]): return nm,P,None,[]
    o=ranked[0][1]; secs,ch=[],""
    for t in P[:14]:
        if len(re.findall(r"第[一二三四五六七八九十]+[章节]", t)) < 4 or len(re.findall(r"(?m)^\s*\d{1,3}\s*$", t)) < 4: continue      # 只认目录页
        flat = re.sub(r"\s*\n\s*", "\n", t)
        for m in re.finditer(r"(第[一二三四五六七八九十]+[章节])[　 ]*([^\n]+?)\s*\n?\s*(\d{1,3})(?=\n|$)", flat):
            if m.group(1).endswith("章"): ch = f"{m.group(1)} {m.group(2).strip()}"; secs.append((int(m.group(3)), ch, ""))
            elif ch: secs.append((int(m.group(3)), ch, f"{m.group(1)} {m.group(2).strip()}"))
        for m in re.finditer(r"(整理与提升|实验活动 *\d*[^\n]*?)\s*\n\s*(\d{1,3})(?=\n|$)", flat): secs.append((int(m.group(2)), None, m.group(1).strip()))
    if not secs:                                     # 大学教材：先用 PDF 书签，再用页眉
        ch = ""
        for l, t, n in toc:
            if re.match(r"(Chapter|CHAPTER|第)\s*\d+", t): ch = t; secs.append((n - 1 - o, t, ""))
            elif re.match(r"\d{1,2}\.\d{1,2}\s", t): secs.append((n - 1 - o, ch or None, t))
    if not secs:
        ch = ""
        for i, t in enumerate(P):
            for x in [y.strip() for y in t.split("\n") if y.strip()][:2]:
                m = re.match(r"(第\s*\d{1,2}\s*章)\s*(\S.{1,20})$", x); k = re.match(r"(\d{1,2}\.\d{1,2})\s*([^\d\s（(][^（(]{1,20})", x)
                if m: ch = f"{re.sub(chr(92) + 's', '', m.group(1))} {m.group(2)}"; secs.append((i - o, ch, "")); break
                if k: secs.append((i - o, ch or None, f"{k.group(1)} {k.group(2).strip()}")); break
    return nm, P, o, sorted(set(secs), key=lambda x: (x[0], x[1] is None))


def where(secs, n):
    c = s = ""
    for p, a, b in secs:
        if p <= n: c, s = a or c, b
    return c, s


def files(d, pat=None):
    if d and not os.path.exists(d): sys.exit(f"找不到 {d}")
    fs = ([d] if d.lower().endswith(".pdf") else pdfs(d)) if d else library()
    if not fs: sys.exit(f"{d} 下没有 PDF" if d else "未找到本地教材。建议教师发送所用版本的全套高中化学教材（必修两册、选择性必修三册）。已有部分不用重发，本次可先提供相关册或原页。也可指定文件夹或设置 NBCHEM_TEXTBOOKS。小测、作业和练习在核到原页前只保留计划。")
    if pat: fs = [f for f in fs if pat in f] or sys.exit(f"没有书名或文件夹名含“{pat}”的教材")
    return fs


def cnt(x, flat, low): return flat.count(x) if re.search(r"[A-Z]", x) else low.count(x)      # 含大写字母的（化学式）区分大小写


def uni(f): return "大学" in os.path.dirname(os.path.abspath(f))


def ocr(f):
    out = os.path.splitext(f)[0] + ".ocr.json"
    if sys.platform != "darwin": sys.exit(f"本机不是 macOS。可用 ocrmypdf -l chi_sim+eng '{f}' 输出.pdf 生成带文字层的 PDF，再检索。")
    if subprocess.call(["swift", os.path.join(HERE, "ocr_mac.swift"), f, out]): sys.exit("识别失败：需要 Xcode 命令行工具（xcode-select --install）")
    print(f"已存 {out}")


def page_label(index,offset):
    if offset is None or index-offset<1: return f"PDF 第 {index+1} 页，印刷页未校准"
    return f"印刷页 {index-offset}（PDF 第 {index+1} 页）"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("find"); a.add_argument("args", nargs="+", metavar="[教材] 关键词"); a.add_argument("--any", action="store_true"); a.add_argument("-n", type=int, default=8); a.add_argument("--book")
    a = sp.add_parser("index"); a.add_argument("dir", nargs="?"); a.add_argument("-o", "--out"); a.add_argument("--book")
    a = sp.add_parser("where"); a.add_argument("dir", nargs="?")
    a = sp.add_parser("page"); a.add_argument("pdf"); a.add_argument("n", type=int); a.add_argument("--to", type=int); a.add_argument("--png", metavar="图.png")
    a = sp.add_parser("ocr"); a.add_argument("pdf")
    o = ap.parse_args(); hits, out = {0: [], 1: []}, []
    if o.cmd == "ocr": return ocr(o.pdf)
    if o.cmd == "page":
        if not os.path.exists(o.pdf): o.pdf = files(None, o.pdf)[0]
        nm, P, off, secs = book(o.pdf)
        if P is None: sys.exit(f"{nm} 是扫描件，先运行 textbook.py ocr")
        base = -1 if off is None else off
        if off is None: print("印刷页未校准，本次按 PDF 页序定位。")
        for n in range(o.n, (o.to or o.n) + 1):
            if 0 <= n+base < len(P): print(f"—— {nm}｜{'｜'.join(x for x in where(secs,n) if x)}｜{page_label(n+base,off)}" + ("" if o.png else f"\n{P[n+base]}"))
        if o.png:                                    # 原页图像：图、表、化学式以此为准
            try: import pymupdf
            except ImportError: import fitz as pymupdf
            r, x = os.path.splitext(o.png)
            with pymupdf.open(o.pdf) as d:
                for n in range(o.n, (o.to or o.n) + 1):
                    if 0 <= n + base < len(d):
                        out = o.png if not o.to else f"{r}-{n}{x or '.png'}"; g = d[n + base]
                        g.get_pixmap(matrix=pymupdf.Matrix(1100 / g.rect.width, 1100 / g.rect.width)).save(out); print("已保存", out)
        return
    if o.cmd == "where":
        for f in files(o.dir):
            nm, P, off, secs = book(f); side = os.path.exists(os.path.splitext(f)[0] + ".ocr.json")
            print(f"{'大学' if uni(f) else '中学'}｜{nm}｜" + ("扫描件，尚未识别，先运行 textbook.py ocr" if P is None else f"{len(P)} 页，印刷页未校准" if off is None else f"{len(P)} 页，印刷页＝PDF 页 − {off + 1}" .replace("− 0", "").replace("− -", "+ ") + ("，识别文字，仅供检索" if side else "")) + f"\n    {f}")
        return
    d = o.args[0] if o.cmd == "find" and len(o.args) > 1 and os.path.exists(o.args[0]) else o.dir if o.cmd == "index" else None
    words = o.args[1:] if o.cmd == "find" and d else o.args if o.cmd == "find" else []
    if o.cmd == "find" and not words: sys.exit("缺少关键词")
    w = " ".join(words).split(); skip = []
    for f in files(d, o.book):
        nm, P, off, secs = book(f)
        if P is None: skip.append(nm); continue
        if o.cmd == "index": out.append(f"\n## {nm}\n")
        for i, t in enumerate(P):
            n = i+1 if off is None else i-off; c, s = where(secs, n); flat = re.sub(r"\s+", "", t); low = flat.lower()
            if o.cmd == "find":
                k = [x for x in w if cnt(x, flat, low)]
                if not k or (len(k) < len(w) and not o.any): continue
                j = flat.find(k[0]) if k[0] in flat else low.find(k[0].lower()); near = [x for x in COL if x in flat] + re.findall(r"【(实验\d+-\d+)】", flat)
                hits[uni(f)].append((-sum(min(cnt(x, flat, low), 5) for x in k) - 5 * len(k), f"{nm}｜{c}｜{s or '章首/章末'}｜{page_label(i,off)}｜本页栏目：{'、'.join(dict.fromkeys(near)) or '正文'}\n    …{flat[max(0, j - 36):j + 64]}…"))
            else:
                A = re.findall(r"【(实验\s*\d+-\d+)】", t) + [x for x in COL if re.search(rf"^\s*{re.escape(x)}\s*$", t, re.M)] + [m.group(1) + " " + m.group(2)[:24] for m in re.finditer(r"^(图\s*\d+-\d+)\s+(\S.*)$", t, re.M) if not re.match(r"所示|可见|），", m.group(2))]
                if A: out.append(f"- {c}｜{s}｜{page_label(i,off)}：" + "；".join(dict.fromkeys(A)))
    if skip: print("未检索（扫描件，先运行 textbook.py ocr）：" + "、".join(skip), file=sys.stderr)
    if o.cmd == "find":
        for g, ti in ((0, "中学教材"), (1, "大学教材（作参考，不作给分口径）")):
            if hits[g]: print(f"【{ti}】共 {len(hits[g])} 页" + (f"，列前 {o.n} 条" if len(hits[g]) > o.n else ""))
            for _, h in sorted(hits[g])[:o.n]: print(h)
        if not hits[0] and not hits[1]: print("没有命中：换近义词，或加 --any")
    else:
        t = "\n".join(out)
        if o.out:
            with open(o.out, "w", encoding="utf-8") as dst: dst.write(t)
        else: print(t)


if __name__ == "__main__": main()
