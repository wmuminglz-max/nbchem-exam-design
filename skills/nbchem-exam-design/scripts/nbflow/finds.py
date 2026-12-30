"""审题：问题单里每条都要能在原稿里找到原句，程序查出的“应改”不能漏掉。"""
import os, re
from . import text as T, evidence, semantic_review
from .store import Stop, load_json, digest

LEVELS = ("必改", "建议")


def original(task):
    f = next(iter(task.files("原稿.docx", "原稿.pdf", "原稿.md", "原稿.txt")), None)
    if not f: raise Stop("还没有原稿。把老师的试卷或题目存为 原稿.docx（或 .pdf、.md），放进任务文件夹")
    from .reading import student_text
    return task.path(f), student_text(task.path(f))


def machine(task):
    """程序在原稿上查出的问题 → [(编号, 级别, 内容)]"""
    import itemcheck, lint_paper
    p, raw = original(task); m, a = lint_paper.examine(p, None, None, say=lambda *_: None); q = len(re.findall(r"(?m)^\s*\d{1,2}\s*[．.、](?!\d)", raw))
    if q <= 1:
        x, y, _ = itemcheck.examine(raw, say=lambda *_: None); m += [i for i in x if i not in m]; a += [i for i in y if i not in a]
    from .reasoning import signals, HIGH, _chunks
    from . import science
    decision=[]
    for row in signals(raw):
        target=m if row["类型"] in HIGH else decision
        target.append(f"第{row['题位']}题{row['类型']}。{row['证据']}。{row['建议']}")

    for item in _chunks(raw):
        for row in science.review(item,folder=task.dir):
            if row["级别"]=="复算": continue
            target=m if row["级别"]=="退回" else decision
            target.append(f"第{item.no}题科学性。{row['内容']}")
    m = [x for x in dict.fromkeys(m) if "没有识别到" not in x]
    return [(f"M{i + 1}", "应改", x) for i, x in enumerate(m)] + [(f"A{i + 1}", "请核", x) for i, x in enumerate(list(dict.fromkeys(decision+a[:20])))]


def hints(task):
    return [{"编号":n,"级别":level,"内容":x} for n,level,x in machine(task)]


def prepare(task):
    if task.get("先读学生卷"):
        return {**semantic_review.initial(original(task)[1]),**skeleton()}
    return {**skeleton(),"机检提示":hints(task)}


def compare(task):
    """先由模型穷尽学生可见线索，初审填写后才在问题单显示规则结果。"""
    if not task.get("先读学生卷") or not task.files("问题单.json"): return ""
    path=task.path("问题单.json")
    d=load_json(path)
    if not isinstance(d,dict): return "请保留问题单结构。"
    if "机检提示" in d: return ""
    src,raw=original(task)
    if task.get("原件") and digest(src)!=task["原件"]: return "原稿有改动，请恢复原件。"
    errors,_=semantic_review.validate(raw,d)
    if errors: return "初审尚缺依据。"+"；".join(errors[:5])
    from .store import write_json
    d["机检提示"]=hints(task)
    write_json(path,d)
    return "初审已保留。请对照问题单末尾的机检提示，补核原始材料、判分和相应问题。无编号的发现也保留。"


def gate(task):
    must, ask = [], []; p, raw = original(task); d = load_json(task.path("问题单.json"), "问题单 问题单.json"); L = d.get("问题", []) if isinstance(d, dict) else d; body = T.norm(raw); done = set()
    if not isinstance(d,dict) or not isinstance(L,list) or "问题" not in d or not all(isinstance(x,dict) for x in L):
        return ["问题单.json 需要问题列表和逐项核对对象，每条意见用一个对象填写"], []
    if task.get("原件") and digest(p)!=task["原件"]: must.append("原稿有改动，请恢复原稿后重核")
    if task.get("先读学生卷") or "逐问初审" in d:
        errors,pending=semantic_review.validate(raw,d)
        must.extend(errors)
        ask.extend(pending)
        if task.get("先读学生卷") and "机检提示" not in d:
            must.append("请先提交初审并运行 next 对照机检提示")
    for i, x in enumerate(L, 1):
        for k in ("位置", "原文", "问题", "改为", "依据"):
            if not isinstance(x.get(k),str) or not x[k].strip(): must.append(f"第 {i} 条没有写“{k}”" + ("。写出可以直接替换的句子" if k == "改为" else ""))
        if not evidence.valid(x.get("依据",""),8): must.append(f"第 {i} 条需说明具体的教材、数据或推理依据")
        if x.get("级别") not in LEVELS: must.append(f"第 {i} 条的“级别”写：必改 或 建议")
        q = str(x.get("原文", ""))
        if q and T.norm(q) not in body: must.append(f"第 {i} 条引的原文“{q[:30]}”在原稿里找不到，照抄原稿")
        if q and T.norm(q) == T.norm(x.get("改为", "")): must.append(f"第 {i} 条“改为”和原文一样")
        done |= set(re.findall(r"[MA]\d+", str(x.get("机检", ""))))
    skip = d.get("机检不采纳", {}) if isinstance(d, dict) else {}
    if not isinstance(skip,dict) or not isinstance(d.get("逐项核对"),dict): return ["机检不采纳与逐项核对都要按字段填写"], []
    if not all(isinstance(v,str) for v in d["逐项核对"].values()) or not all(isinstance(v,str) for v in skip.values()):
        return ["逐项核对与不采纳理由须填写文字"], []
    machine_rows=machine(task)
    unknown=(set(skip)|done)-{x[0] for x in machine_rows}
    if unknown: must.append("机检编号不存在 "+ "、".join(sorted(unknown)))
    if set(skip)&done: must.append("同一条机检意见不可同时采纳和不采纳")
    from .reasoning import HIGH, _chunks, anchor, compare_quotes
    items={item.no:item for item in _chunks(raw)}
    source={no:T.norm(item.text) for no,item in items.items()}
    seen=set()
    for n, lv, t in machine_rows:
        risk=re.match(r"第(\d+)题("+"|".join(sorted(HIGH|{"科学性"}))+r")。",t)
        if risk:
            where=risk[1]
            def relevant(q,amend=False):
                if anchor(q,source.get(where,""),t): return True
                if amend and risk[2] in ("情境脱节","选项形式") and where in items:
                    # 警报引用唯一相关项，改动常落在另外三项。
                    return any(anchor(q,v) for v in items[where].options.values())
                return False
            if n in done:
                attached=[x for x in L if n in re.findall(r"[MA]\d+",str(x.get("机检","")))]
                if not any(relevant(x.get("原文",""),True) and len(T.norm(x.get("改为","")))>=2 and
                           x.get("级别")=="必改" and not re.search(r"第\s*(?!"+where+r"\s*题)\d+\s*题",str(x.get("位置",""))) for x in attached):
                    must.append(f"{n} 是第 {where} 题高风险线索，须在本题引用原句并给出实际改法")
                continue
            if n in skip:
                reply=skip[n]
                quotes=re.findall(evidence.QUOTED,reply)
                pairs=any(relevant(q) and compare_quotes(risk[2],q,other,items.get(where)) for q in quotes for other in quotes if q!=other)
                if not evidence.valid(reply,10,True) or T.norm(reply) in seen or not pairs or not re.search("条件|推|算|判|评分|检验|区分|比较|对应|对象|证据|题意|选项|相同|不同|理由",reply):
                    must.append(f"{n} 不采纳须用引号对照第 {where} 题两处不同的学生原句，并说明仍需的推理或所考差异")
                seen.add(T.norm(reply))
                continue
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
    # 单独调用 sheet 也要先核对原件、字段、机检与引文，不能先排序后报错。
    snapshot = task.prints(task.files("原稿.*","问题单.json"))
    errors, _ = gate(task)
    if errors: raise Stop("审题单未生成。" + "；".join(errors))
    d = load_json(task.path("问题单.json"))
    if task.prints(task.files("原稿.*","问题单.json")) != snapshot:
        raise Stop("原稿或问题单在核对期间有变化，请重试")
    L = sorted(d["问题"],key=lambda x: LEVELS.index(x["级别"]))
    def c(v): return str(v).replace("|","｜").replace("\n"," ").replace("![","！[")
    out = ["# 审题单", f"共提出 {len(L)} 条，其中必改 {sum(x['级别'] == '必改' for x in L)} 条。"]
    for i, x in enumerate(L, 1): out += [f"<b>{i}．{c(x['位置'])}（{x['级别']}）</b>", f"原文：{c(x['原文'])}", f"问题：{c(x['问题'])}", f"改为：{c(x['改为'])}", f"依据：{c(x['依据'])}", ""]
    out += ["## 逐项核对", "| 项目 | 结果 |", "|---|---|"] + [f"| {k} | {c(v)} |" for k, v in d.get("逐项核对", {}).items()]
    pending=[(k,row["作答依据"]) for k,row in d.get("逐问初审",{}).items() if row.get("结论")=="待核"]
    if pending: out+=["", "## 待核的采分点"]+[f"- {k}　{c(v)}" for k,v in pending]
    if d.get("机检不采纳"):
        out += ["", "## 未采纳的机检意见", "| 编号 | 核对理由 |", "|---|---|"] + [f"| {k} | {c(v)} |" for k,v in d["机检不采纳"].items()]
    with open(task.path("审题单.md.tmp"), "w", encoding="utf-8") as f: f.write("\n".join(out) + "\n")
    os.replace(task.path("审题单.md.tmp"), task.path("审题单.md"))
    return task.path("审题单.md")
