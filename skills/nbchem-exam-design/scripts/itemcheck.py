#!/usr/bin/env python3
"""单题机检：把一道大题里容易出错的“账”先算清楚。
  python itemcheck.py 题.md [--key 答案.md] [--type 17|18|19|20]
检查：各问分值与总分、采分点之和、0.5 分采分点；答案里每一个能算的算式；空数与每空分值；计算占比；
  设问动词有没有答案形状；一空两问；参照值是否绕过前一问；数据来源的说法；图有没有用上；方程式守恒。
支持 .md/.docx/.pdf。结果分“应改 / 请核”两级；化学对错仍要人工判断。"""
import argparse, ast, operator, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from readdoc import read
from chemcheck import scan

SPEC = {17: ("无机与结构", (16, 16), (7, 10)), 18: ("反应原理", (12, 14), (5, 8)), 19: ("化学实验", (10, 12), (5, 7)), 20: ("有机合成", (12, 12), (5, 8))}
MOD = {"电化学": "电极|原电池|电解|正极|负极|阴极|阳极|外电路|放电", "热力学": "Δ_?\\{?r?\\}?H|焓|自发|盖斯|ΔS|熵|kJ", "平衡": "平衡|转化率|K_\\{|水解|电离常数|溶度积", "速率": "速率|催化|活化能",
       "结构": "杂化|晶胞|空间结构|空间构型|配位|氢键|电负性|价层|从结构角度|化学键角度|键角|键能|σ键|π键", "实验": "过滤|蒸馏|萃取|仪器|装置[^。]{0,8}名称|滴定|洗涤|干燥|检验|设计实验", "有机": "官能团|结构简式|同分异构|酯化|加成反应|合成路线", "元素": "化合价|氧化剂|还原剂|焰色|两性"}
VAGUE = {"核对": "没有答案形状，改成“判断……是否一致，并说明理由”或删去", "校验": "没有答案形状，改成判断或计算", "谈谈": "无法统一给分", "你的看法": "无法统一给分", "有什么启示": "无法统一给分", "简要论述": "改成“说明原因”，并限定角度",
         "分析一下": "改成“说明……的原因”", "并说明判断依据": "与“说明理由”重复，只留一个"}


def plain(t):
    t = re.sub(r"<sup>(.*?)</sup>", r"^{\1}", t); t = re.sub(r"<sub>(.*?)</sub>", r"_{\1}", t)
    t = re.sub(r"</?(?:b|i|em|u|k|strong)>", "", t); return t.replace("**", "").replace("*", "").replace("&nbsp;", " ")


# ---------- 算式 ----------
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg}
def value(e):
    def go(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS: return OPS[type(n.op)](go(n.left), go(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS: return OPS[type(n.op)](go(n.operand))
        raise ValueError
    return go(ast.parse(e, mode="eval").body)


UNIT = r"(?:mmol|mol|kJ|mA|mL|cm|mg|kg|min|Pa|kPa|MPa|℃|[gLCshAVJKnmM])(?:\s*\^\{?[−-]?\d\}?)?"
def clean(s):
    """去掉单位和化学标注，只留数字与运算符。"""
    s = s.replace("−", "-").replace("–", "-").replace("×", "*").replace("✕", "*").replace("÷", "/").replace("（", "(").replace("）", ")").replace("＋", "+")
    s = re.sub(r"(\d)\s*\*\s*10\s*\^\{?(-?\d+)\}?", r"\1e\2", s); s = re.sub(r"(?<![\d.e])10\s*\^\{?(-?\d+)\}?", r"1e\1", s)
    s = re.sub(r"(?<=[\d)])\s*%", "*0.01", s)
    s = re.sub(rf"(?<=\d)\s*{UNIT}(?:\s*[·/]\s*{UNIT})*(?:\s*(?:e|Al|H_\{{2\}}))?(?:\s*\^\{{-\}})?(?:\s*[·/]\s*{UNIT})*(?![A-Za-z])", "", s)
    return s


def sig(s):
    """数值写到的最后一位的一半，用来判断修约。"""
    m = re.match(r"-?(\d+)(?:\.(\d+))?(?:e(-?\d+))?", s); return .5 * 10 ** (-len(m.group(2) or "") + int(m.group(3) or 0))


def sums(text):
    """→ [(原文, 算得, 写的, 相差几个末位)]"""
    out = []
    for line in plain(text).split("\n"):
        if line.lstrip().startswith("|") or "⇌" in line: continue
        for seg in re.split(r"[，,；;。：:、\u4e00-\u9fff]", line):
            c = clean(seg); P = [p.strip() for p in re.split(r"≈|=|＝", c)]
            for a, b in zip(P, P[1:]):
                a = re.sub(r"^.*[A-Za-z_}{Δη](?=\s)", "", a).strip(); m = re.match(r"(-?\d+(?:\.\d+)?(?:e-?\d+)?)(\*0\.01)?(?:\s|$|\()", b + " ")
                if not m or not re.fullmatch(r"[\d.e+\-*/() ]+", a) or not re.search(r"\d\s*[-+*/]\s*\(?\d", re.sub(r"e-?\d+", "", a)): continue
                try: v = value(a)
                except Exception: continue
                w = float(m.group(1)); h = sig(m.group(1)); k = .01 if m.group(2) else 1
                if re.search(r"\*100\*0\.01$", a.replace(" ", "")) and not m.group(2): v *= 1
                d = abs(v - w * k) / (2 * h * k)
                if v and w and any(abs(v / (w * k) / 10 ** e - 1) < .006 for e in (-6, -3, 3, 6)): continue          # A→mA、mol→mmol 之类的单位换算
                if d > .52: out.append((re.sub(r"\s+", " ", seg.strip()), v / k, m.group(1) + ("%" if m.group(2) else ""), d))
    return out


# ---------- 分值 ----------
def split(text):
    """题面与答案分开；解析、档案不参与分值统计。"""
    m = re.search(r"(?m)^#*\s*(?:[一二三四五六]、)?\s*(?:参考答案|答案与|答案及|标准答案)[^\n]*$", text)
    if not m: return text, "", ""
    k = text[m.end():]; n = re.search(r"(?m)^##?\s*(?:[一二三四五六]、)?\s*(?:解析|命题档案|命题意图)[^\n]*$", k)
    return text[:m.start()], k[:n.start()] if n else k, k[n.start():] if n else ""


SUB = re.compile(r"(?m)^\s*#*\s*[（(]\s*(\d{1,2})\s*[）)]")
def parts(t):
    M = list(SUB.finditer(t)); R = {}
    for i, m in enumerate(M):
        n = int(m.group(1))
        if n in R or n != len(R) + 1: continue
        j = next((x.start() for x in M[i + 1:] if int(x.group(1)) == n + 1), len(t)); R[n] = t[m.start():j]
    return R


def scores(t): return [float(x) for x in re.findall(r"[（(]\s*(\d+(?:\.\d)?)\s*分\s*[）)]", t)]
def points(t):
    """采分点：括号里以“n 分”开头的；“共”“不给分”“扣”一类说明不算。"""
    r = 0; L = []
    for l in t.split("\n"):
        if re.search(r"不给分|不得分|可接受|其他答案|扣\s*\d", l) and not re.search(r"^\s*[-•]?\s*[（(]?\s*\d+\s*分", l): continue
        for m in re.finditer(r"[（(]\s*(\d+(?:\.\d)?)\s*分\s*(?=[）)；;，,：:])([^）)]*)", l):
            if re.match(r"\s*#", l) or re.search(r"^\s*[（(]\d+[）)]\s*[（(]\s*\d+\s*分\s*[）)]\s*$", l): continue
            r += float(m.group(1)); L.append(float(m.group(1)))
    return r, L


def examine(raw, key=None, kind=None, say=print):
    """raw 是题面（可连答案）的文本，key 是另放的答案。→ (应改, 请核, 概况)。"""
    q, k, rest = split(raw)
    if key: k = split(key)[1] or key
    q, k, rest = plain(q), plain(k), plain(rest); must, ask = [], []; Q, K = parts(q), parts(k)
    head = q[:next(iter(SUB.finditer(q)), re.search(r"\Z", q)).start()]; m = re.search(r"(\d{1,2})\s*分\s*[）)]", head); total = int(m.group(1)) if m else None
    # 分值
    S = {}
    for n, t in Q.items():
        v = scores(t)
        if v: S[n] = sum(v)
    if not Q: ask.append("没有识别到“（1）（2）”形式的分问，分值类检查从略")
    if S and total and len(S) == len(Q) and sum(S.values()) != total: must.append(f"各问分值之和 {sum(S.values()):g} 分，题目标的是 {total} 分")
    halves = 0
    for n, t in K.items():
        p, L = points(t); halves += sum(x % 1 > 0 for x in L)
        h = re.match(r"\s*#*\s*[（(]\d+[）)]\s*[（(]\s*(\d+(?:\.\d)?)\s*分", t); want = S.get(n) or (float(h.group(1)) if h else None)
        if want and p and abs(p - want) > .01: must.append(f"第（{n}）问采分点加起来 {p:g} 分（{'+'.join(f'{x:g}' for x in L)}），这一问是 {want:g} 分")
    if halves: must.append(f"有 {halves} 个采分点不是整数分：选考按整分给，合并或重排采分点")
    # 算式
    for s, v, w, d in sums(k + "\n" + rest)[:12]:
        g = f"{v:.4g}"
        (must if d > 1.5 else ask).append(f"算式与结果对不上：“{s[:70]}”，按所写数字算得 {g}，写的是 {w}。中间值多留一位，或写成一步连算")
    # 空
    blank = len(re.findall(r"▲|\[\[|_{4,}|＿{2,}", q)); T = total or sum(S.values())
    if Q and not blank: (ask if re.search(r"教师版|答案[:：]|故选", q) else must).append("没有▲空（教师版已把答案填进空里，可忽略）" if re.search(r"教师版|答案[:：]|故选", q) else "没有▲空：大题每一处作答都要给空，学生才知道写几处、写多长")
    if blank and T: r = T / blank; (ask if r > 3 or r < 1 else []).append(f"{blank} 空共 {T:g} 分，平均每空 {r:.1f} 分（真卷约 2 分）")
    calc = [n for n, t in Q.items() if re.search(r"计算(?!机)|求(?!助)|换算|多少", t)]; c = sum(S.get(n, 0) for n in calc)
    if T and c > .4 * T: must.append(f"第（{'）（'.join(map(str, calc))}）问以计算为主，共 {c:g} 分，占 {100 * c / T:.0f}%：真卷大题中动笔算的空不超过一两个，把中间量改成题给，或改成判断、读图、说理")
    n = len(re.findall("写出计算过程|计算过程", q)); n and ask.append(f"“写出计算过程”出现 {n} 次：全卷最多一处，确认必要")
    if Q and not re.search(r"原因|理由|为什么|说明|解释", q): ask.append("未单列理由空，若要考查证据推理，请核对解题过程是否有对应得分点")
    # 设问
    for w, why in VAGUE.items():
        for m in re.finditer(w, "\n".join(Q.values())): must.append(f"设问用了“{w}”：{why}"); break
    for n, t in Q.items():
        for s in re.split(r"[①②③④⑤⑥]|\n", re.sub(r"[（(][^（）()]*[）)]", "", t)):
            if len(re.findall(r"写出|指出|计算|求(?=本|该|出)|说明|画出|判断|核对|评价", s)) >= 2 and blank < 2 * len(Q) and not re.search("判断.*说明理由|是否.*理由", s): ask.append(f"第（{n}）问一句里有两个任务：“{re.sub(chr(10), ' ', s.strip())[:44]}”，拆成两空并分别给分"); break
    if re.search(r"压轴|难题", head): ask.append("题面标题写了“压轴”或“难题”，学生卷上去掉")
    for m in re.finditer(r"(?:若|如)[^。\n]{0,14}(?:未能|没有|不能)[^。\n]{0,8}(?:得出|求出|算出)[^。\n]*", q): ask.append(f"给了参照值：“{m.group()[:46]}”。用它直接做下一问，看是否一步得到答案，若是，后一问就没有考到东西")
    if re.search(r"测得|(?<!模拟)实验数据|文献", q) and "模拟" not in q and re.search(r"命题设定|设定的|虚拟|模拟|非引用", rest): must.append("题面写“测得”，档案里说明数据是命题设定：题面改为“模拟实验数据”，或换成有出处的数据")
    if re.search(r"(?:速率|浓度|温度|电流)[^，。\n]{0,8}恒为", q): ask.append("把某个量写成“恒为”：若只是为了简化，改成“假设……不变”")
    # 图
    imgs = len(re.findall(r"!\[|\[图\]", q)); body = "\n".join(Q.values()); tab = bool(re.search(r"(?m)^\|", q))
    if imgs and not re.search(r"图|装置|曲线|晶胞|流程|步骤", body): must.append("有图，但没有一问提到图：遮住图照样能做，图没有参与作答。见 references/figure-design.md")
    elif imgs and not re.search(r"如?图\s*\d?|图中|由图|据图", body): ask.append("分问里没有出现“图”字，确认至少一问离不开图")
    if Q and not imgs: ask.append("没有图，请按任务目标判断是否需要图示证据")
    # 模块
    mods = [a for a, r in MOD.items() if re.search(r, q)]; main_ = {a: len(re.findall(r, q)) for a, r in MOD.items()}; s = sum(main_.values()) or 1; top = max(main_, key=main_.get)
    if T and T >= 10 and main_[top] / s > .7: ask.append(f"内容集中在“{top}”（约 {100 * main_[top] / s:.0f}%）：仅在有融合目标时核对是否需要结构、平衡或实验证据")
    if kind:
        nm, (a, b), (x, y) = SPEC[kind]
        if T and not a <= T <= b: must.append(f"第 {kind} 题（{nm}）为 {a if a == b else f'{a}–{b}'} 分，本题 {T:g} 分")
        if blank and not x <= blank <= y: ask.append(f"第 {kind} 题（{nm}）通常 {x}–{y} 空，本题 {blank} 空")
    # 方程式
    rows, skip = scan(re.sub(r"\[\[(.*?)(\|\|.*?)?\]\]", r"\1", raw if "<sub>" not in raw else plain(raw))); bad = [r for r in rows if not r[2]]
    for ln, s, ok, msg, sug in bad: must.append(f"方程式 {s} {msg}")
    say((f"分问 {len(Q)} 个，▲空 {blank} 个，总分 {T or '未标'}；" + (f"计算约占 {100 * c / T:.0f}%；" if S else "") if T else f"分问 {len(Q)} 个，▲空 {blank} 个；")
        + f"涉及 {'、'.join(mods) or '未识别'}；图 {imgs} 幅{'，有数据表' if tab else ''}；方程式可核 {len(rows)} 个，守恒 {len(rows) - len(bad)} 个")
    return list(dict.fromkeys(must)), list(dict.fromkeys(ask)), dict(分问=len(Q), 空=blank, 总分=T, 各问=S, 图=imgs)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("item"); ap.add_argument("--key"); ap.add_argument("--type", type=int, choices=list(SPEC)); o = ap.parse_args()
    must, ask, _ = examine(read(o.item), read(o.key) if o.key else None, o.type)
    for t, X in (("应改", must), ("请核", ask)): print(f"\n【{t}】{len(X)} 条"); [print(" -", x) for x in X]
    sys.exit(1 if must else 0)


if __name__ == "__main__": main()
