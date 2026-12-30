#!/usr/bin/env python3
"""考后数据分析：难度、区分度、选项诱答力、信度，并给出“该看哪道题”的提示。
  python item_stats.py 成绩.xlsx|csv [--key ACDB...] [--full 3,3,...]
表格：第一行是题号/题名，每行一名考生；可含“姓名/考号/班级/总分”等非题目列（自动忽略）。
  客观题列可填所选选项 A–D（需 --key 按列顺序给答案，默认每题 3 分，混合表按题列用 A,-,B，- 表示得分），也可直接填得分。
  得分列的满分默认取该列最高分；主观题无人满分时请用 --full 逐列给出满分（逗号分隔，空缺写 -）。
口径：难度 P = 平均分/满分；区分度 D = P(前27%) − P(后27%)；r = 该题得分与“其余题总分”的相关系数。"""
import argparse, csv, re, sys, math
import nbenv
from statistics import mean, pvariance


def table(p):
    p=str(p)
    if p.lower().endswith((".xlsx", ".xlsm")):
        try: from openpyxl import load_workbook
        except ImportError: nbenv.need("openpyxl"); raise
        book=load_workbook(p,data_only=True,read_only=True)
        try: R=[["" if c is None else str(c).strip() for c in r] for r in book.active.iter_rows(values_only=True)]
        finally: book.close()
    else:
        for enc in ("utf-8-sig", "gb18030"):
            try:
                with open(p, encoding=enc, newline="") as h: R = [[c.strip() for c in r] for r in csv.reader(h)]
                break
            except UnicodeDecodeError: pass
        else: raise ValueError("无法读取成绩表，请另存为 UTF-8 CSV")
    R = [r for r in R if r]
    # 仅有样式的空单元格会放大 XLSX 的使用范围。标识列有值的全空卷仍按该生零分保留。
    while R and not any(R[0]):
        R.pop(0)
    if R:
        identified=any(re.fullmatch(r"姓名|考号|学号|序号|编号|ID",h,re.I) for h in R[0])
        if identified:
            R=[r for r in R if any(r)]
        elif p.lower().endswith((".xlsx",".xlsm")) and any(not any(r) for r in R[1:]):
            raise ValueError("无考生编号的全空行可能是空卷或表格格式，请补匿名编号后统计")
    if len(R)<2: raise ValueError("成绩表需要表头和至少一行作答")
    if any(any(r[len(R[0]):]) for r in R[1:]): raise ValueError("有作答超出表头列，先核对列名")
    return R[0], R[1:]


def corr(x, y):
    a, b = mean(x), mean(y); s = (sum((i - a) ** 2 for i in x) * sum((j - b) ** 2 for j in y)) ** .5; return sum((i - a) * (j - b) for i, j in zip(x, y)) / s if s else float("nan")


def score(H,R,key="",full="",mark=3):
    """先判定列的含义，再一次性绑定答案。整列空答也占题位。"""
    skip = re.compile(r"姓名|考号|学号|班|学校|总分|合计|排名|名次|性别|序号|^$|^(ID|编号)$",re.I)
    cols = [j for j,h in enumerate(H) if not skip.search(h)]
    if not cols or not R: raise ValueError("没有识别到题列或作答")
    if any(not h and any(len(r)>j and r[j] for r in R) for j,h in enumerate(H)):
        raise ValueError("有作答列缺失表头，请补齐再统计")
    if len({H[j] for j in cols}) != len(cols): raise ValueError("题列名称重复，请核对题号")
    values = {j:[(r[j] if j < len(r) else "").upper() for r in R] for j in cols}
    def kind(j):
        v = {x for x in values[j] if x}
        if not v: return "空"
        if all(re.fullmatch(r"[A-D]+",x) for x in v): return "选择"
        if any(re.fullmatch(r"[A-D]+",x) for x in v):
            raise ValueError(f"列“{H[j]}”混有选项和得分，请先统一")
        return "得分"
    types = {j:kind(j) for j in cols}
    letters = [j for j in cols if types[j]=="选择"]
    keys = re.sub(r"[\s,，、]","",key.upper())
    keys=re.sub(r"(?<=[A-D-])[/／](?=[A-D-])","",keys)
    if not re.fullmatch(r"[A-D\-]*",keys): raise ValueError("答案只接受 A–D 或得分列占位 -")
    if len(keys)==len(cols): bound=dict(zip(cols,keys))
    elif len(keys)==len(letters) and "-" not in keys and "空" not in types.values():
        bound=dict(zip(letters,keys))
    elif not keys and not letters: bound={}
    else: raise ValueError("答案无法唯一对应题列，请确认 --key（如 A,-,B，- 表示得分列，空答也占一列）")
    full = [x.strip() for x in full.replace("，",",").split(",")] if full else []
    if len(full)>len(cols): raise ValueError("--full 列数多于题列")
    S,F,choice = {},{},{}
    for k,j in enumerate(cols):
        v=values[j]
        a=bound.get(j,"-")
        cap=float(full[k]) if k<len(full) and full[k] not in ("","-") else None
        if a!="-":
            if types[j]=="得分": raise ValueError(f"列“{H[j]}”为得分，--key 对应位置请填 -")
            choice[j]=(a,v)
            F[j]=mark if cap is None else cap
            S[j]=[F[j] if x==a else 0.0 for x in v]
        else:
            if types[j]=="选择": raise ValueError(f"列“{H[j]}”是选项，请用 --key 给出对应答案")
            try: S[j]=[float(x) if x else 0. for x in v]
            except ValueError: raise ValueError(f"列“{H[j]}”含无法识别的内容")
            F[j]=max(S[j]) if cap is None else cap
        if not math.isfinite(F[j]) or F[j]<=0: raise ValueError(f"列“{H[j]}”需要指定正的满分 --full")
        if not all(math.isfinite(x) and 0<=x<=F[j] for x in S[j]): raise ValueError(f"列“{H[j]}”有分数超出 0 至满分")
    return cols,S,F,choice


def groups(totals):
    """边界同分全部纳入。同一分组会重叠时不给出虚假的区分度。"""
    order=sorted(totals)
    g=max(1,round(len(order)*.27))
    high,low=order[-g],order[g-1]
    if high<=low: return [],[]
    return ([i for i,t in enumerate(totals) if t>=high],
            [i for i,t in enumerate(totals) if t<=low])


def summarize(headers,rows,key="",full="",mark=3):
    """无个人标识的合计。CLI 与讲评稿核对共用列绑定、边界同分、缺答和分值规则。"""
    columns,points,maximum,choices=score(headers,rows,key,full,mark)
    totals=[math.fsum(points[j][i] for j in columns) for i in range(len(rows))]
    top,bottom=groups(totals)
    cap=math.fsum(maximum.values())
    result={"人数":len(rows),"满分":cap,"均分":mean(totals),"整卷难度":mean(totals)/cap,
            "高分组":len(top) if top else None,"低分组":len(bottom) if bottom else None,"逐题":{}}
    for j in columns:
        entry={"满分":maximum[j],"得分率":mean(points[j])/maximum[j],
               "区分度":(mean(points[j][i] for i in top)-mean(points[j][i] for i in bottom))/maximum[j] if top else None}
        if j in choices:
            letter,values=choices[j]
            entry.update({"答案":letter,"选项人数":{a:values.count(a) for a in "ABCD"},"空答":values.count(""),
                          "多填":sum(len(k)>1 for k in values)})
        result["逐题"][headers[j]]=entry
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("file"); ap.add_argument("--key", default=""); ap.add_argument("--full", default=""); ap.add_argument("--mark", type=float, default=3); o = ap.parse_args()
    try:
        H,R=table(o.file)
        cols,S,F,choice=score(H,R,o.key,o.full,o.mark)
    except (ValueError,OSError) as e: sys.exit(str(e))
    n=len(R)
    tot=[math.fsum(S[j][i] for j in cols) for i in range(n)]
    hi,lo=groups(tot)
    T=sum(F.values())
    print(f"考生 {n} 人；满分 {T:g}；平均 {mean(tot):.1f}；整卷难度 {mean(tot) / T:.2f}；标准差 {pvariance(tot) ** .5:.1f}")
    if len(cols) > 1 and pvariance(tot): a = len(cols) / (len(cols) - 1) * (1 - sum(pvariance(S[j]) for j in cols) / pvariance(tot)); print(f"信度 Cronbach α = {a:.2f}（≥0.8 较好；低于 0.7 时不宜据总分作精细比较）")
    print(f"前后各取约 27%，边界同分全部纳入。高分组 {len(hi)} 人，低分组 {len(lo)} 人。" if hi else "边界同分导致两组重叠，不报告区分度及分组人数。")
    if n < 100: print(f"注意：样本 {n} 人偏少，结果只作线索")
    if not o.full and len(choice)<len(cols): print("未给满分的得分列按该列最高分暂估。")
    print("\n| 题 | 满分 | 难度P | 区分度D | r | 选项分布（高分组/低分组） | 提示 |\n|---|---|---|---|---|---|---|")
    for j in cols:
        p = mean(S[j]) / F[j]; d = (mean(S[j][i] for i in hi) - mean(S[j][i] for i in lo)) / F[j] if hi else float("nan"); r = corr(S[j], [tot[i] - S[j][i] for i in range(n)]); tip, dist = [], ""
        if d < 0: tip.append("负区分：先查答案与题意")
        elif d < .2 and .2 < p < .9: tip.append("区分度低：查歧义、情境门槛或考点偏离")
        if p > .9: tip.append("很容易，适合作首题")
        if p < .3: tip.append("很难：查台阶与时间")
        if j in choice:
            a, v = choice[j]; c = {x: v.count(x) for x in "ABCD"}; dist = "；".join(f"{x}{'*' if x == a else ''} {c[x] / n:.0%}（{sum(v[i] == x for i in hi)}/{sum(v[i] == x for i in lo)}）" for x in "ABCD")
            if not hi: dist=re.sub(r"（0/0）","",dist)
            dist+=f"；空答 {v.count('')} 人"
            if any(len(s)>1 for s in v): dist+="；单选多填按零分，另计 "+str(sum(len(s)>1 for s in v))+" 人"
            for x in "ABCD":
                if x != a and c[x] < .03 * n and p < .9: tip.append(f"{x} 几乎无人选，干扰失效")
                # 边界同分可能使组员数不相等，比较各组内的比例，保留至少两人的提示门槛。
                h,l=sum(v[i]==x for i in hi),sum(v[i]==x for i in lo)
                if x!=a and h>=2 and h*len(lo)>l*len(hi): tip.append(f"{x} 更吸引高分考生，疑有歧义")
        print(f"| {H[j]} | {F[j]:g} | {p:.2f} | {d:.2f} | {r:.2f} | {dist} | {'；'.join(tip)} |".replace(" nan |"," — |"))


if __name__ == "__main__": main()
