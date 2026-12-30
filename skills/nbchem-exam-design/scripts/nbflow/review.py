"""复核：程序判断不了的几件事，逐条写结论和依据。依据必须引用成品里的原句，引文找不到就不算。"""
import json, os, re
from . import text as T
from .store import instructions, digest, load_json, now, key, Stop
from . import course, evidence

BASE = [("事实", "教材以外的事实和数据，逐个写来源：书名版次与页码、DOI，或者写明是题面注明的模拟数据。没有教材以外的事实，就引出教材依据"),
        ("唯一", "按设问核单选唯一性或多选正确集合与漏选规则。逐空举反例，指出哪一条件排除它。开放题给出等价解和不计分边界，评价题允许有依据地否定结论"),
        ("捷径", "对照逐问遮材和完整试做，核对跨问提示。基础辨认允许一步完成，证据型设问要说明关键条件改变了什么"),
        ("台阶", "把学生没学过的词逐个列出，引用题面里解释它的那句话。没有陌生词，写明查过哪几个词"),
        ("推理", "哪一问要学生自己建立关系，题面有没有替他说破。引用那一问"),
        ("细则", "学生最可能写出的另一种答案是什么，细则给不给分。引用细则里的那句")]
ROUTE = ("路线", "逐步说明选择性、官能团兼容和先后次序：为什么这一步只在这个位置反应，换个次序会怎样")
PROTECTION = ("保护", "请分清原有官能团的保护和推迟生成。引用原句，并在引文外填四项，按 原基团=…，干扰=…，临时形式=…，恢复=… 写。只有最后才生成该基团时须说明限制，不能按完整保护计分。")
GOOD = ("通过", "已改"); STATES = GOOD + ("有问题", "查不到")
EMPTY = r"^(?:已|经)?(?:逐[条项一])?(?:检查|核对|核实|复核|确认|查看|审核)?(?:过|完成|完毕)?[，,]?(?:均|都|全部)?(?:没有|无|未发现)?(?:任何)?(?:问题|错误|异常|符合要求|正确|无误|通过|合理|准确)*[。.!！]*$"


def entries(task, doc, notes=()):
    from . import editions
    L = [(f"R{i + 1}", a, b) for i, (a, b) in enumerate(BASE + ([ROUTE] if (doc.organic or "真实结构" in task.get("需求",{}).get("配图","")) and re.search("路线|合成|转化", doc.q + task.get("原话","")) else []))]
    words=task.get("原话","")+" "+" ".join(str(x.get("原话","")) for x in task.get("约束",[]) if not x.get("撤销"))
    if re.search(r"官能团(?:的)?保护|保护基|保护(?:酚)?羟基|保护氨基|脱保护",words) and not re.search(r"(?:不用|不考|无需|不要|不涉及|不要求)[^，。；]{0,6}保护",words):
        optional=task.get("任务")=="改题" and re.search(r"(?:最好|尽量|优先|如有可能|若|如果|如能|可考虑)[^。，；\n]{0,18}保护",words)
        required=re.search(r"(?:必须|一定要|务必|强制|硬性要求)[^。，；\n]{0,16}保护",words)
        if optional and not required:
            tip="教师将保护列为偏好。若主案确有保护，"+PROTECTION[1]+" 若保留原题无法自然设置，引用原句并写 不计保护分=具体原因，替代考点=学生实际要完成的判断，评分表也不得给保护分。"
            L.append((f"R{len(L)+1}","保护取舍",tip))
        else:
            L.append((f"R{len(L)+1}",*PROTECTION))
    student = task.get("需求",{}).get("分版要求",{}).get("学生版",{})
    if student.get("用途") in ("课后作业","课堂学案") and editions.mode(task)=="full":
        L.append((f"R{len(L)+1}","师生分版","单看教师版，逐题核原题、配图、分值与推导。引用最易出错一步，指出对应的给分边界和讲评建议。对照学生用途核实作答空间、必要提示及作业量。"))
    if course.required(task) and task.get(course.PAGES):
        rows,_,_=course.validate(task,doc)
        for i,row in enumerate(rows,1):
            L.append((f"B{i}","教材",course.question(i,row)))
    return L + [(f"Q{i + 1}", "请核", x) for i, x in enumerate(list(dict.fromkeys(notes)))]


def prepare(task, doc, notes=()):
    p = task.path("审题.json"); old = {}
    author = "同一会话"
    if os.path.exists(p):
        data = load_json(p)
        if not isinstance(data, dict) or not isinstance(data.get("条目"), list): raise Stop("审题.json 应包含条目列表。请保留现有内容，按模板修正。")
        old = {x.get("查什么") or x.get("编号"): x for x in data["条目"] if isinstance(x,dict)}
        author = data.get("复核人", author)


    E = [{"编号": n, "类": a, "查什么": b, "结论": old.get(b, {}).get("结论", ""), "依据": old.get(b, {}).get("依据", "")} for n, a, b in entries(task, doc, notes)]
    with open(p, "w", encoding="utf-8") as f: json.dump({"复核人": author, "说明": "结论写：通过、已改、有问题、查不到。依据里用“”引用试题.md 的原句。换一个会话或子代理来复核时，把复核人改成“独立会话”", "条目": E}, f, ensure_ascii=False, indent=1)
    task["复核项"] = [[n, a, b] for n, a, b in entries(task, doc, notes)]
    return E


def source(task, doc):
    return key(digest(doc.path), task.prints(task.files("图/*.json", "图/*.png", "图/*.jpg", "图/*.jpeg", "原稿.*", "改动.json", "设计.json")), task.get("需求"), instructions(task),task.get("逐题审查"), task.get("盲做"),task.get("争议裁定"),course.fingerprint(task))


def submit(task, doc, changed=""):
    """→ 问题列表；没有问题就记下这次复核。"""
    if not doc or not task.get("复核项"): raise Stop("先运行 next 生成这次的复核条目。")
    d = load_json(task.path("审题.json"), "复核记录 审题.json")
    if not isinstance(d, dict) or not isinstance(d.get("条目"), list) or not all(isinstance(x,dict) for x in d["条目"]): raise Stop("审题.json 的条目应为列表，逐条保留编号和依据。")
    who = evidence.who(d, "复核人")
    X = {x.get("编号"): x for x in d["条目"]}; bad, seen = [], {}; last = task.get("复核", {})
    if len(X) != len(d["条目"]) or set(X) != {x[0] for x in task["复核项"]}: return ["复核的条目有增删或重复编号，按本轮清单逐条填写。"], []
    if changed and not evidence.valid(changed, 10): return ["--after 须具体说明改了什么及为何原结论仍成立。"], []
    if last.get("源") and last["源"] != source(task,doc) and not changed and last.get("内容") == T.norm(json.dumps(d.get("条目"), ensure_ascii=False)): return ["试题或图、约束改过，审题.json 仍保持原样。请重看并更新受影响的条目，或用 --after 说明改动为何不影响结论。"], []


    for n, a, b in task.get("复核项", []):
        x = X.get(n) or {}; c, y = str(x.get("结论", "")).strip(), str(x.get("依据", "")).strip(); k = re.sub(r"\s", "", y)
        if x.get("类") != a or x.get("查什么") != b: bad.append(f"{n} 的核查对象被修改，请按原表填写。"); continue
        if c not in STATES: bad.append(f"{n}（{a}）没有结论。写：{'、'.join(STATES)}"); continue
        if len(k) < 12 or re.match(EMPTY, k) or not evidence.valid(y, 8, outside=True): bad.append(f"{n}（{a}）的依据太空，写不出具体依据就不能算查过"); continue
        proof=re.sub(evidence.QUOTED,"",y)
        if a=="保护取舍" and c in GOOD and re.search(r"不计保护分\s*[=＝：:]",proof):
            alternative=[re.search(field+r"\s*[=＝：:]\s*([^，,。；;\n]+)",proof) for field in ("不计保护分","替代考点")]
            if any(not m or not evidence.valid(m[1].strip(),6) for m in alternative):
                bad.append(f"{n} 说明原条件下为何不计保护分，以及替代考点具体考什么。")
            if any(re.search("保护",str(row.get("rule",""))) and not re.search("不计|不给|不得|不设",str(row.get("rule",""))) for row in doc.rows):
                bad.append(f"{n} 主案声称不计保护分，但评分细则仍涉及保护，请核对。")
        elif a in ("保护","保护取舍") and c in GOOD:
            details=[re.search(label+r"\s*[=＝：:]\s*([^，,。；;\n]+)",proof) for label in ("原基团","干扰","临时形式","恢复")]
            if any(not match or len(match[1].strip())<2 or re.search("同上|待定|未涉及|不存在|^没有|^无$",match[1].strip()) for match in details):
                bad.append(f"{n} 分别写明原基团、干扰、临时形式和恢复的证据。缺完整过程时改题或列为待核。")
            elif re.search(r"硝基|NO2|NO₂",details[2][1]) and re.search(r"氨基|NH2|NH₂",details[0][1]) and not re.search(r"先.{0,10}(?:氧化|转化).{0,8}(?:硝基|NO2|NO₂)",proof):
                bad.append(f"{n} 硝基直接还原到氨基只说明生成时机。未证明先保护已有氨基，不应按保护计分。")
        if k in seen: bad.append(f"{n} 和 {seen[k]} 的依据一字不差，分别写"); continue
        seen[k] = n; Q = re.findall(r"[“\"「]([^”\"」]{4,})[”\"」]", y)
        if c != "查不到":
            if not Q: bad.append(f"{n}（{a}）的依据没有引用原句。用“”引出 试题.md 里的那句话")
            else:
                missing=[q for q in Q if not doc.has(q)]
                if missing: bad.append(f"{n}（{a}）引用的“{missing[0][:24]}”在 试题.md 里找不到。照抄原句")
        if a=="教材" and c in GOOD:
            bad.extend(course.check_review(task,n,proof,Q))
        if c=="已改" and last.get("源")==source(task,doc) and any(r["编号"]==n and r["结论"]=="有问题" for r in last.get("条目",[])):
            bad.append(f"{n} 上次提出问题后源稿未改动，不能直接写成已改")
    wrong = [f"{n}（{a}）：{X[n]['依据'][:80]}" for n, a, b in task.get("复核项", []) if str((X.get(n) or {}).get("结论")) == "有问题"]
    if not bad: task["复核"] = {"来源":d.get("来源","同源性未核") if d.get("来源") in ("同源","同源性未核","自报不同模型") else "同源性未核","源": source(task,doc), "表": digest(task.path("审题.json")), "时间": now(), "复核人": who, "条目": [{"编号": n, "类": a, "查什么": b, "结论": X[n]["结论"], "依据": X[n]["依据"]} for n, a, b in task.get("复核项", [])], "改后说明": changed, "内容": T.norm(json.dumps(d.get("条目"), ensure_ascii=False))}
    return bad, wrong


def gate(task, doc):
    r = task.get("复核")
    if not r: return "未执行", "还没有复核", []
    if r["源"] != source(task,doc) or r.get("表") != digest(task.path("审题.json")): return "已失效", "复核以后试题又改过，重新运行 review", []
    from .gates import notes
    from .needs import same_review
    if any(not x.get("撤销") and (x["类"]=="复核方式" or x["类"]=="其他" and same_review(x["值"])) for x in task.get("约束",[])) and r.get("复核人")!="同一会话":
        return "未通过","本轮明确要求同一会话复核。请按实际身份补做",["复核人和要求不符"]
    if set(entries(task, doc, notes(task))) != {(x["编号"], x["类"], x["查什么"]) for x in r["条目"]}:
        return "已失效", "请核清单有变化，运行 next 复核新增或变更条目", []
    bad = [f"{x['编号']}（{x['类']}）：{x['依据'][:80]}" for x in r["条目"] if x["结论"] == "有问题"]
    if bad: return "未通过", "复核发现的问题还没有改", bad
    miss = [x for x in r["条目"] if x["结论"] == "查不到"]
    if miss: return "待人工", "有查不到依据的条目，请老师定夺：" + "；".join(f"{x['类']}：{x['依据'][:50]}" for x in miss), []
    return "通过", f"{len(r['条目'])} 条有结论、有引文，复核人：{r['复核人']}", []
