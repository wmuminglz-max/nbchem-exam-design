#!/usr/bin/env python3
"""考后数据分析：难度、区分度、选项诱答力、信度，并给出“该看哪道题”的提示。
  python item_stats.py 成绩.xlsx|csv [--key ACDB...] [--full 3,3,...]
表格：第一行是题号/题名，每行一名考生；可含“姓名/考号/班级/总分”等非题目列（自动忽略）。
  客观题列可填所选选项 A–D（需 --key 按列顺序给答案，默认每题 3 分），也可直接填得分。
  得分列的满分默认取该列最高分；主观题无人满分时请用 --full 逐列给出满分（逗号分隔，空缺写 -）。
口径：难度 P = 平均分/满分；区分度 D = P(前27%) − P(后27%)；r = 该题得分与“其余题总分”的相关系数。"""
import argparse, csv, re, sys
from statistics import mean, pvariance


def table(p):
    if p.lower().endswith((".xlsx", ".xlsm")):
        try: from openpyxl import load_workbook
        except ImportError: sys.exit("读取 xlsx 需要 openpyxl：pip install openpyxl")
        R = [["" if c is None else str(c).strip() for c in r] for r in load_workbook(p, data_only=True, read_only=True).active.iter_rows(values_only=True)]
    else:
        for enc in ("utf-8-sig", "gb18030"):
            try: R = [[c.strip() for c in r] for r in csv.reader(open(p, encoding=enc, newline=""))]; break
            except UnicodeDecodeError: pass
    R = [r for r in R if any(r)]; return R[0], R[1:]


def corr(x, y):
    a, b = mean(x), mean(y); s = (sum((i - a) ** 2 for i in x) * sum((j - b) ** 2 for j in y)) ** .5; return sum((i - a) * (j - b) for i, j in zip(x, y)) / s if s else float("nan")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("file"); ap.add_argument("--key", default=""); ap.add_argument("--full", default=""); ap.add_argument("--mark", type=float, default=3); o = ap.parse_args()
    H, R = table(o.file); skip = re.compile(r"姓名|考号|学号|班|学校|总分|合计|排名|名次|性别|序号|^$"); cols = [j for j, h in enumerate(H) if not skip.search(h)]
    key = list(re.sub(r"[^A-D]", "", o.key.upper())); full = [x.strip() for x in o.full.split(",")] if o.full else []; S, F, choice = {}, {}, {}
    for k, j in enumerate(cols):
        v = [(r[j] if j < len(r) else "").upper() for r in R]
        if sum(bool(re.fullmatch(r"[A-D]+", x)) for x in v) > len(v) * .5:
            if not key: sys.exit(f"列“{H[j]}”是选项，请用 --key 给出答案")
            a = key.pop(0); choice[j] = (a, v); S[j] = [o.mark if x == a else 0. for x in v]; F[j] = o.mark
        else:
            try: S[j] = [float(x) if x else 0. for x in v]
            except ValueError: sys.exit(f"列“{H[j]}”含无法识别的内容")
            F[j] = float(full[k]) if k < len(full) and full[k] not in ("", "-") else max(S[j]) or 1
    n = len(R); tot = [sum(S[j][i] for j in cols) for i in range(n)]; od = sorted(range(n), key=lambda i: -tot[i]); g = max(1, round(n * .27)); hi, lo = od[:g], od[-g:]; T = sum(F.values())
    print(f"考生 {n} 人；满分 {T:g}；平均 {mean(tot):.1f}；整卷难度 {mean(tot) / T:.2f}；标准差 {pvariance(tot) ** .5:.1f}")
    if len(cols) > 1 and pvariance(tot): a = len(cols) / (len(cols) - 1) * (1 - sum(pvariance(S[j]) for j in cols) / pvariance(tot)); print(f"信度 Cronbach α = {a:.2f}（≥0.8 较好；低于 0.7 时不宜据总分作精细比较）")
    if n < 100: print(f"注意：样本 {n} 人偏少，前/后 27% 各只有 {g} 人，下列区分度只能作线索")
    print("\n| 题 | 满分 | 难度P | 区分度D | r | 选项分布（高分组/低分组） | 提示 |\n|---|---|---|---|---|---|---|")
    for j in cols:
        p = mean(S[j]) / F[j]; d = (mean(S[j][i] for i in hi) - mean(S[j][i] for i in lo)) / F[j]; r = corr(S[j], [tot[i] - S[j][i] for i in range(n)]); tip, dist = [], ""
        if d < 0: tip.append("负区分：先查答案与题意")
        elif d < .2 and .2 < p < .9: tip.append("区分度低：查歧义、情境门槛或考点偏离")
        if p > .9: tip.append("很容易，适合作首题")
        if p < .3: tip.append("很难：查台阶与时间")
        if j in choice:
            a, v = choice[j]; c = {x: v.count(x) for x in "ABCD"}; dist = "；".join(f"{x}{'*' if x == a else ''} {c[x] / n:.0%}（{sum(v[i] == x for i in hi)}/{sum(v[i] == x for i in lo)}）" for x in "ABCD")
            for x in "ABCD":
                if x != a and c[x] < .03 * n and p < .9: tip.append(f"{x} 几乎无人选，干扰失效")
                if x != a and sum(v[i] == x for i in hi) > max(1, sum(v[i] == x for i in lo)): tip.append(f"{x} 更吸引高分考生，疑有歧义")
        print(f"| {H[j]} | {F[j]:g} | {p:.2f} | {d:.2f} | {r:.2f} | {dist} | {'；'.join(tip)} |")


if __name__ == "__main__": main()
