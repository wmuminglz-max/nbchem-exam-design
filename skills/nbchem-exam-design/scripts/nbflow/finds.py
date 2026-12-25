"""审题：问题单里每条都要能在原稿里找到原句，程序查出的“应改”不能漏掉。"""
import os, re
from . import text as T, evidence
from .store import Stop, load_json, digest

LEVELS = ("必改", "建议")


def original(task):
    f = next(iter(task.files("原稿.docx", "原稿.pdf", "原稿.md", "原稿.txt")), None)
    if not f: raise Stop("还没有原稿。把老师的试卷或题目存为 原稿.docx（或 .pdf、.md），放进任务文件夹")
    from readdoc import read
    return task.path(f), read(task.path(f))


def machine(task):
    """程序在原稿上查出的问题 → [(编号, 级别, 内容)]"""
    import itemcheck, lint_paper
    p, raw = original(task); m, a = lint_paper.examine(p, None, None, say=lambda *_: None); q = len(re.findall(r"(?m)^\s*\d{1,2}\s*[．.、](?!\d)", raw))
    if q <= 1:
        x, y, _ = itemcheck.examine(raw, say=lambda *_: None); m += [i for i in x if i not in m]; a += [i for i in y if i not in a]
    m = [x for x in dict.fromkeys(m) if "没有识别到" not in x]
    return [(f"M{i + 1}", "应改", x) for i, x in enumerate(m)] + [(f"A{i + 1}", "请核", x) for i, x in enumerate(list(dict.fromkeys(a))[:20])]


def gate(task):
    must, ask = [], []; p, raw = original(task); d = load_json(task.path("问题单.json"), "问题单 问题单.json"); L = d.get("问题", []) if isinstance(d, dict) else d; body = T.norm(raw); done = set()
    if not isinstance(d,dict) or not isinstance(L,list) or "问题" not in d or not all(isinstance(x,dict) for x in L):
        return ["问题单.json 需要问题列表和逐项核对对象，每条意见用一个对象填写"], []
    if task.get("原件") and digest(p)!=task["原件"]: must.append("原稿有改动，请恢复原稿后重核")
    for i, x in enumerate(L, 1):
        for k in ("位置", "原文", "问题", "改为", "依据"):
            if not str(x.get(k, "")).strip(): must.append(f"第 {i} 条没有写“{k}”" + ("。写出可以直接替换的句子" if k == "改为" else ""))
        if not evidence.valid(x.get("依据",""),8): must.append(f"第 {i} 条需说明具体的教材、数据或推理依据")
        if x.get("级别") not in LEVELS: must.append(f"第 {i} 条的“级别”写：必改 或 建议")
        q = str(x.get("原文", ""))
        if q and T.norm(q) not in body: must.append(f"第 {i} 条引的原文“{q[:30]}”在原稿里找不到，照抄原稿")
        if q and T.norm(q) == T.norm(x.get("改为", "")): must.append(f"第 {i} 条“改为”和原文一样")
        done |= set(re.findall(r"[MA]\d+", str(x.get("机检", ""))))
    skip = d.get("机检不采纳", {}) if isinstance(d, dict) else {}
    if not isinstance(skip,dict) or not isinstance(d.get("逐项核对"),dict): return ["机检不采纳与逐项核对都要按字段填写"], []
    machine_rows=machine(task)
    unknown=(set(skip)|done)-{x[0] for x in machine_rows}
    if unknown: must.append("机检编号不存在 "+ "、".join(sorted(unknown)))
    if set(skip)&done: must.append("同一条机检意见不可同时采纳和不采纳")
    for n, lv, t in machine_rows:
        if n in done or evidence.valid(skip.get(n,""),8): continue
        (must if lv == "应改" else ask).append(f"程序查出的 {n} 没有交代：{t}")
    look = d.get("逐项核对", {}) if isinstance(d, dict) else {}
    for k in ("重做一遍的答案", "方程式", "数据与单位", "唯一答案", "超出课标", "分值与细则", "图与设问"):
        if not evidence.valid(look.get(k, ""),8): must.append(f"“逐项核对”里“{k}”没有写结果。没有问题也要写查了什么、结果是什么")
    if len({T.norm(x) for x in look.values() if isinstance(x,str)})<len(look): must.append("逐项核对有重复内容，请分别给出学科依据")
    if not L and not must: ask.append("一个问题也没有提出，确认是否真的没有")
    return must, ask


def skeleton(): return {"问题": [{"位置": "第 1 题 B 项", "原文": "", "问题": "", "级别": "必改", "改为": "", "依据": "", "机检": ""}], "逐项核对": {k: "" for k in ("重做一遍的答案", "方程式", "数据与单位", "唯一答案", "超出课标", "分值与细则", "图与设问")}, "机检不采纳": {}}


def sheet(task):
    """问题单 → 可以排版的 审题单.md"""
    d = load_json(task.path("问题单.json")); L = sorted(d["问题"], key=lambda x: LEVELS.index(x["级别"])); c = lambda s: str(s).replace("|", "｜").replace("\n", " ")
    out = ["# 审题单", f"共提出 {len(L)} 条，其中必改 {sum(x['级别'] == '必改' for x in L)} 条。"]
    if not isinstance(d,dict) or not isinstance(L,list) or "问题" not in d or not all(isinstance(x,dict) for x in L):
        return ["问题单.json 需要问题列表和逐项核对对象，每条意见用一个对象填写"], []
    if task.get("原件") and digest(p)!=task["原件"]: must.append("原稿有改动，请恢复原稿后重核")
    for i, x in enumerate(L, 1): out += [f"<b>{i}．{c(x['位置'])}（{x['级别']}）</b>", f"原文：{c(x['原文'])}", f"问题：{c(x['问题'])}", f"改为：{c(x['改为'])}", f"依据：{c(x['依据'])}", ""]
    out += ["## 逐项核对", "| 项目 | 结果 |", "|---|---|"] + [f"| {k} | {c(v)} |" for k, v in d.get("逐项核对", {}).items()]
    if d.get("机检不采纳"):
        out += ["", "## 未采纳的机检意见", "| 编号 | 核对理由 |", "|---|---|"] + [f"| {k} | {c(v)} |" for k,v in d["机检不采纳"].items()]
    with open(task.path("审题单.md"), "w", encoding="utf-8") as f: f.write("\n".join(out) + "\n")
    return task.path("审题单.md")
