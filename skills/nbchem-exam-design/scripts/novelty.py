#!/usr/bin/env python3
"""撞题检查：新题与自带样例、案例库、用户旧卷比对，防止照着样例改写。
  python novelty.py 新题.md|.docx|.pdf                 # 与本 Skill 的样例卷、样例专题、案例库比对
  python novelty.py 新题.docx --with 历届试卷/ 去年期末.docx   # 再加用户的旧卷（文件或文件夹）
  python novelty.py 新题.md --only --with 历届试卷/        # 只与用户给的旧卷比对
逐题给出最像的几处：文字重合率、最长相同片段、共有的主要物质。
脚本只看文字和物质。换了素材、推理照旧的题查不出来，要自己把两题各写成“给什么→建立什么关系→得到什么”再比。"""
import argparse, glob, os, re, sys
from collections import Counter
from difflib import SequenceMatcher
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from readdoc import read

OWN = ["assets/sample-set/paper.md", "assets/sample-topic/topic.md", "references/casebook.md", "references/item-writing.md", "references/context-literature.md", "references/innovation.md"]
BOILER = re.compile(r"下列(?:有关)?说法(?:不)?(?:正确|错误)的(?:是|有)|请回答(?:下列问题)?|如图所示|用离子方程式表示|写出[^，。]{0,8}(?:方程式|反应式)|保留[一二三两]位(?:有效数字|小数)|已知|忽略溶液体积变化|不选、?多选、?错选均不得分|每小题列出的四个备选项中只有一个是符合题目要求的|(?:选择性)?必修\s*第?[一二三123]?册?\s*第.章(?:第.节)?|人教版|命题意图|教材(?:来源|依据|出处)|预估难度(?:系数)?|素养与水平|填[“”\w或、><=＞＜]+")
COMMON = set("H2O O2 H2 N2 CO2 NaOH HCl H2SO4 HNO3 NaCl NH3 KOH OH NH4 SO4 CO3 NO3 HCO3 NH3H2O".split())
FORM = re.compile(r"(?<![A-Za-z])(?:\[?\(?(?:[A-Z][a-z]?\d*)+\)?\d*\]?){1,4}(?![a-z])")


def flat(s):
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)(?:\{[^}]*\})?|\[图\]|</?\w+>|\*\*|`[^`]*`", "", s); s = s.replace("ce{", "")
    return re.sub(r"[_^{}]", "", s)


def norm(s): return re.sub(r"[^\w\u4e00-\u9fff]|_", "", BOILER.sub("", flat(s)))


def species(s):
    out = set()
    for m in FORM.findall(flat(s)):
        m = re.sub(r"[\[\]]", "", m)
        if len(re.findall(r"[A-Z]", m)) >= 2 and re.search(r"\d|[a-z]", m) and m not in COMMON and not re.fullmatch(r"[A-D]+|pH|NBchem|DOI|EDTA\d*", m): out.add(m)
    return out


def terms(x, keep):
    """把连续出现的少见 5 字片段接成词句，作为“共有说法”。"""
    out, i = [], 0
    while i < len(x) - 4:
        if x[i:i + 5] in keep:
            j = i
            while x[j:j + 5] in keep and j < len(x) - 4: j += 1
            w = x[i:j + 4]
            if len(re.findall(r"[\u4e00-\u9fff]", w)) >= 4 and w not in out: out.append(w)
            i = j + 4
        else: i += 1
    return out


def blocks(path, text):
    """按题号或案例编号切块；切不出来就按约 400 字切。"""
    L, out, name, buf = text.split("\n"), [], "", []
    def push():
        if len(norm("\n".join(buf))) >= 40 and not re.match(r"\s*(?:%|#+ .*(?:部分|选择题（))", buf[0]): out.append((name or (buf[0].strip()[:18] if buf else ""), "\n".join(buf)))
    for l in L:
        m = re.match(r"^\s*(?:\*\*|###?\s*案例\s*)?(\d{1,2})\s*[．.、：:](?!\d)\s*(.*)", l)
        if m or re.match(r"^#{2,3} ", l):
            push(); buf = [l]; name = (f"第{m.group(1)}题 " if m and "references" not in path else "") + flat(re.sub(r"^[#\s*\d．.、]+", "", l)).strip("* ")[:20]
        else: buf.append(l)
    push()
    if len(out) <= 1: t = text; out = [(f"第{i // 400 + 1}段", t[i:i + 400]) for i in range(0, len(t), 400) if len(norm(t[i:i + 400])) >= 30]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("draft"); ap.add_argument("--with", dest="extra", nargs="+", default=[], metavar="旧卷"); ap.add_argument("--only", action="store_true", help="不与自带材料比对"); ap.add_argument("--top", type=int, default=3); o = ap.parse_args()
    files = [] if o.only else [os.path.join(ROOT, f) for f in OWN]
    for p in o.extra:
        files += sorted(f for e in ("docx", "pdf", "md", "txt") for f in glob.glob(os.path.join(p, "**", "*." + e), recursive=True) if not os.path.basename(f).startswith("~$")) if os.path.isdir(p) else [p]
    own = [os.path.realpath(os.path.join(ROOT, f)) for f in OWN]; named = {os.path.realpath(p) for p in o.extra}      # 扫文件夹时跳过 Skill 自身的说明文件
    files = [f for f in dict.fromkeys(files) if os.path.realpath(f) != os.path.realpath(o.draft) and (os.path.realpath(f) in own or os.path.realpath(f) in named or not os.path.realpath(f).startswith(os.path.realpath(ROOT) + os.sep))]
    C, bad, short_files = [], [], set()
    for f in files:
        try: t = read(f)
        except Exception as e: bad.append(f"{os.path.basename(f)}（{e.__class__.__name__}）"); continue
        if len(norm(t)) < 60:
            if f.lower().endswith((".docx", ".pdf")): bad.append(f"{os.path.basename(f)}（几乎没有文字，可能是图片或扫描件，要人工看）")
            # 短题不作近似判断，保留有足够文本的整段完全重复。不能用缺文字的扫描件证明没有撞题。
            if len(norm(t))<24: continue
            short_files.add(f)
        for n, b in blocks(f, t):
            x = norm(b); C.append((os.path.basename(os.path.dirname(f)) + "/" + os.path.basename(f), n, x, {x[i:i + 5] for i in range(len(x) - 4)}, species(b), f in short_files))
    D = blocks(o.draft, read(o.draft)); DF = Counter(g for c in C for g in c[3])
    print(f"新题 {len(D)} 块，比对材料 {len(files) - len(bad)} 份、{len(C)} 块"); [print("  未能比对：" + b) for b in bad[:12]]; len(bad) > 12 and print(f"  另有 {len(bad) - 12} 份未能比对"); worst = 0
    for n, b in D:
        x = norm(b); g = {x[i:i + 5] for i in range(len(x) - 4)}; sp = species(b); R = []
        for f, cn, cx, cg, cs, short in C:
            if short and not (x==cx and len(x)>=24): continue
            both = g & cg; r = 1.0 if short else len(both) / max(60, min(len(g), len(cg))); com = sp & cs; rare = terms(x, {q for q in both if DF[q] <= 3})
            if r < .04 and len(com) < 2 and not rare: continue
            m = SequenceMatcher(None, x, cx, autojunk=False).find_longest_match(0, len(x), 0, len(cx)); lv = 2 if r >= .30 or m.size >= 28 else 1 if r >= .12 or m.size >= 16 or len(com) >= 3 or com and (len(rare) >= 2 or any(len(w) >= 6 for w in rare)) or len(rare) >= 4 else 0
            R.append((lv, r + .05 * len(com) + .03 * len(rare), r, m.size, x[m.a:m.a + min(m.size, 30)], com, f, cn, rare))
        R.sort(key=lambda t: (-t[0], -t[1])); top = [t for t in R if t[0]][:o.top]; worst = max([worst] + [t[0] for t in top])
        print(f"\n■ {n}")
        if not top: print("  文字和物质都没有明显重合")
        for lv, _, r, k, seg, com, f, cn, rare in top: print(f"  {'⚠ 疑似照搬' if lv == 2 else '· 题材相近'}｜{f}｜{cn}｜文字重合 {r:.0%}，最长相同 {k} 字“{seg}”" + (f"｜共有物质 {'、'.join(sorted(com))}" if com else "") + (f"｜共有说法 {'、'.join(rare[:5])}" if rare and lv < 2 else ""))
    print("\n结论：" + ("有疑似照搬之处。回到“列三案”，换一条推理重做，不要只改措辞。" if worst == 2 else "有题材相近之处。对照原题，确认推理不同；相同就另选一案。" if worst else "文字和物质没有撞题。") + "\n还要人工比一次推理：两题各写成“给什么→建立什么关系→得到什么”，句式能对上就算撞题。")
    if worst == 2: sys.exit(1)


if __name__ == "__main__": main()
