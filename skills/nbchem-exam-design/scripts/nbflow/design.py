"""设计卡：动笔之前把目标、方案、设问级别、误区和图的用处想清楚。程序查得出空话、重复和没有着落的条件，查不出立意高低。"""
import re
from difflib import SequenceMatcher
from .store import load_json

LEVEL = {1: "辨认或代公式", 2: "从几个关系中选", 3: "自己建立关系或选对照", 4: "由结果反推", 5: "评价方法与范围"}      # 见 references/innovation.md 第五节
EMPTY = r"^\s*$|待填|……|<[^>]*>|＜[^＞]*＞|TODO|^(?:略|无|同上|\?|？)$"


def skeleton(need, items=1, kind="大题"):
    big = kind == "大题"
    d = {"目标": "", "教材落点": ""}
    d["三案"] = [{"给什么": "", "建立什么关系": "", "得到什么": ""} for _ in range(3)]; d["选"] = 1; d["理由"] = ""; d["选定"] = ""
    q = lambda n: {"问": f"（{n}）", "学生要做什么": "", "级别": 0, "用到": [], "必须看图": False}
    d["题"] = [({"题号": str(i + 1), "类型": "大题", "分值": 0, "考点": "", "设问": [q(1), q(2), q(3)]} if big else
              {"题号": str(i + 1), "类型": "选择", "分值": 3, "考点": "", "关键一步": "", "级别": 0, "误区": {"A": "", "B": "", "C": "", "D": ""}, "用到": []}) for i in range(items)]
    d["已知"] = [{"内容": "", "用在": ""}]; d["图"] = [{"文件": "图/名称.json", "用在": "", "学生从图里做什么": ""}]
    return d


def alike(a, b): return SequenceMatcher(None, re.sub(r"\W", "", a), re.sub(r"\W", "", b), autojunk=False).ratio()


def blank(x): return not isinstance(x, (str, int, float)) or bool(re.search(EMPTY, str(x)))


WHO = ("老师选定", "老师让我定", "无人可问", "系统比选")


def check(path, need, kind="命题", auto=False):
    d = load_json(path, "设计卡"); must, ask = [], []
    if not isinstance(d, dict): return ["设计卡最外层要是一个对象 { }"], []
    g = str(d.get("目标", ""))
    if blank(g) or len(g) < 14: must.append("“目标”没有写成一句完整的话：学生能根据____，推理出____，从而说明____")
    elif not re.search(r"根据|由|利用|通过", g) or not re.search(r"推|判断|解释|说明|设计|评价|选择", g): must.append("“目标”只写了知识点。改成学生的动作：根据什么，推出什么，说明什么")
    if blank(d.get("教材落点")) or not re.search(r"必修", str(d.get("教材落点"))) or "章" not in str(d.get("教材落点")): must.append("“教材落点”写到册—章—节—栏目或实验、图号")
    from .facts import citations
    m,a=citations(d.get("教材落点",""))
    must+=m
    ask+=a
    Q = d.get("题") if isinstance(d.get("题"), list) else []; hard = bool(re.search("压轴|拔高", need.get("难度", "") + need.get("题型", ""))); big = [q for q in Q if isinstance(q, dict) and q.get("类型") == "大题"]
    if not Q or not all(isinstance(q, dict) for q in Q): return must + ["“题”是列表，每题一个对象，写题号、类型、分值和考点"], ask
    # 三案
    P = d.get("三案") if isinstance(d.get("三案"), list) else []
    if big or len(Q) <= 2 or need.get("选案")=="老师选定":
        full = [p for p in P if isinstance(p, dict) and not any(blank(p.get(k)) for k in ("给什么", "建立什么关系", "得到什么"))]
        if len(full) < 3: must.append(f"“三案”写全了 {len(full)} 个，要 3 个。每案写：给什么、学生自己建立什么关系、得到什么")
        for i in range(len(full)):
            for j in range(i):
                r = alike(full[i]["建立什么关系"], full[j]["建立什么关系"])
                if r > .62: must.append(f"第 {j + 1} 案和第 {i + 1} 案要学生建立的关系几乎一样（相似 {r:.0%}）。只换素材不算新方案，换一条推理")
        if d.get("选") not in (1, 2, 3): must.append("“选”写 1、2 或 3")
        if blank(d.get("理由")) or len(str(d.get("理由"))) < 10: must.append("“理由”写明为什么淘汰另两案")
    if big or kind in ("专题", "组卷") or need.get("选案"):
        w = str(d.get("选定", "")).strip()
        if need.get("选案")=="老师选定" and w!="老师选定": must.append("老师明确要求先看三案或蓝图，等待其选择后再继续")
        if need.get("选案")=="老师让我定" and w!="老师让我定": must.append("已授权系统比选，选定写老师让我定，沿用原限制")
        if w not in WHO and not need.get("选案"): must.append("请标明选案来源。通常写“系统比选”。仅当教师明确要求三案先给老师挑时才等待选择，取得原话后运行 select")
        elif w=="无人可问" and not auto: must.append("当前有老师可问，未要求先选则写“系统比选”，有明确委托则据实登记，不能标成“无人可问”")
    # 每题
    asks, seen = [], {}
    for q in Q:
        n = str(q.get("题号", "?")); s = q.get("分值")
        if type(s) is not int or s <= 0: must.append(f"第 {n} 题没有写分值")
        if blank(q.get("考点")): must.append(f"第 {n} 题没有写考点")
        if q.get("类型") not in ("大题","选择"): must.append(f"第 {n} 题类型请写大题或选择"); continue
        if q.get("类型") == "大题":
            U = q.get("设问") if isinstance(q.get("设问"), list) else []; lv = []
            if len(U) < 2: must.append(f"第 {n} 题至少写两问"); continue
            if any(not isinstance(u,dict) for u in U): must.append(f"第 {n} 题每一问要是一个对象"); continue
            for u in U:
                if type(u.get("必须看图",False)) is not bool: must.append(f"第 {n} 题的必须看图请用 true 或 false")
                w = str(u.get("问", "")); asks.append((n, w, u)); lv.append(u.get("级别") if isinstance(u.get("级别"), int) else 0)
                if blank(u.get("学生要做什么")): must.append(f"第 {n} 题{w}没有写学生要做什么")
                if lv[-1] not in LEVEL: must.append(f"第 {n} 题{w}的“级别”写 1–5：" + "、".join(f"{k} {v}" for k, v in LEVEL.items()))
            top = max(lv or [0])
            if top in LEVEL and top < 3: must.append(f"第 {n} 题最高只到 {top} 级（{LEVEL[top]}），学生只需辨认或代公式。至少一问到 3 级：让学生自己由证据推出题面没有说的结论")
            if hard and 3 <= top < 4: must.append(f"需求卡要求拔高或压轴，第 {n} 题最高 {top} 级。至少一问到 4 级：由结果反推，或自己选择对照、选择关系")
        else:
            e = q.get("误区") if isinstance(q.get("误区"), dict) else {}; W = {k: str(v) for k, v in e.items() if str(v).strip()!="正确"}
            if set(e) != set("ABCD") or (len(W)>3 if q.get("多选") else len(W)!=3): must.append(f"第 {n} 题的“误区”写 A、B、C、D 四项，正确项写“正确”，其余写这个选项对应的错误想法")
            for k, v in W.items():
                if blank(v) or len(v) < 5: must.append(f"第 {n} 题 {k} 项没有写清对应什么错误想法")
            K = list(W); [must.append(f"第 {n} 题 {K[j]}、{K[i]} 两项的误区相同，换掉一个") for i in range(len(K)) for j in range(i) if alike(W[K[i]], W[K[j]]) > .75]
            k = str(q.get("关键一步", "")); asks.append((n, "", q))
            if blank(k) or len(k) < 8: must.append(f"第 {n} 题没有写“关键一步”：学生自己要做的那步推理")
            for m, v in seen.items():
                if alike(k, v) > .8: ask.append(f"第 {m} 题和第 {n} 题的关键一步很像，确认不是同一道题换了物质")
            seen[n] = k
            if q.get("级别") not in LEVEL: must.append(f"第 {n} 题的“级别”写 1–5：" + "、".join(f"{a} {b}" for a, b in LEVEL.items()))
            elif q["级别"]==1:
                if re.search("证据推理|归因|融合|反推|读图推理",str(q.get("用途",""))): must.append(f"第 {n} 题声称考推理，实际只需一步辨认，请核对教学目标")
                elif not re.search("分类|辨认|识别|概念|基础|常识|记忆",str(q.get("用途",""))+str(q.get("考点",""))):
                    ask.append(f"第 {n} 题可一步作答，核对是否用于基础辨认并说明误区")
    # 条件和图都要有着落
    names = {f"{n}{w}" for n, w, _ in asks} | {w for _, w, _ in asks if w} | {n for n, _, _ in asks}
    def where(x):
        s = re.sub(r"\s|第|题|问", "", str(x)).replace("(", "（").replace(")", "）")
        return re.findall(r"\d+(?:（\d+）)?[①-⑨]?|（\d+）[①-⑨]?", s)
    for key, what in (("已知", "内容"), ("图", "文件")):
        values=d.get(key) or []
        if not isinstance(values,list):
            must.append(f"{key} 必须是列表，不用时写 []")
            continue
        for x in values:
            if not isinstance(x, dict) or blank(x.get(what)) or x.get(what) == "图/名称.json":
                must.append(f"{key} 仍有未填模板，请写明{what}，无此项时用 []")
                continue
            if key=="图" and type(x.get("仅教师版",False)) is not bool: must.append(f"{x[what]} 的仅教师版请填 true 或 false")
            u = where(x.get("用在", ""))
            if not u: must.append(f"{key}“{str(x[what])[:20]}”没有写用在哪一问。用不上就删去")
            elif not any(y in names for y in u): must.append(f"{key}“{str(x[what])[:20]}”写着用在 {x['用在']}，设计卡里没有这一问")
            if key == "图" and not x.get("仅教师版") and (blank(x.get("学生从图里做什么")) or len(str(x.get("学生从图里做什么"))) < 5): must.append(f"图“{x['文件']}”没有写学生要从图里做什么。只作装饰的图不用画")
    if len({str(q.get("题号")) for q in Q})!=len(Q) or any(not re.fullmatch(r"[1-9]\d?",str(q.get("题号",""))) for q in Q): must.append("题号请用不重复的 1–99")
    for name in figures(d):
        if not re.fullmatch(r"图/[^/\\]+\.json",name): must.append(f"图文件 {name} 应写成 图/名称.json")
    if len(set(figures(d)))!=len(figures(d)): must.append("设计卡中同一个图文件只列一次，在用在字段写明涉及的题号")
    F = figures(d, True)
    if F and big and not any(u.get("必须看图") for _, _, u in asks): must.append("有图，但没有一问标为“必须看图”。遮住图照样能答，图就没有参与作答")
    if need.get("配图") == "不配图" and F: must.append("老师说过不配图，设计卡里却有图")
    if big and not F and need.get("配图") != "不配图": ask.append("大题没有配图，请按任务目标判断是否需要图示证据")
    return must, ask


def figures(d, student=False): return [x["文件"] for x in d.get("图") or [] if isinstance(x, dict) and not blank(x.get("文件")) and x["文件"] != "图/名称.json" and not (student and x.get("仅教师版"))]


def match(task, doc):
    """设计和最终题面在题号、类型、分值、选择题正项、图的实际使用上应一致。"""
    import os
    path=task.path("设计.json")
    if not os.path.isfile(path): return ["还没有设计卡"]
    d=load_json(path)
    if not isinstance(d,dict) or not isinstance(d.get("题"),list): return ["设计卡格式有误"]
    Q=d["题"]
    if [str(q.get("题号","")) for q in Q if isinstance(q,dict)] != [x.no for x in doc.items]:
        return ["题面题号或题量与设计卡不一致。请同步设计卡、题目和答案。"]
    bad=[]
    for q,it in zip(Q,doc.items):
        if q["类型"]!=it.kind: bad.append(f"第 {it.no} 题的题型与设计卡不符")
        if it.score and it.score!=q.get("分值"): bad.append(f"第 {it.no} 题标分与设计卡不符")
        if it.kind=="选择":
            correct=[k for k,v in q.get("误区",{}).items() if str(v).strip()=="正确"]
            if bool(q.get("多选"))!=bool(getattr(it,"multi",False)): bad.append(f"第 {it.no} 题单选或多选与设计不符")
            if correct and doc.letters.get(it.no)!="".join(sorted(correct)): bad.append(f"第 {it.no} 题答案与设计卡的正确项不一致")
        elif len(q.get("设问",[]))!=len(it.parts): bad.append(f"第 {it.no} 题的分问数量与设计卡不符")
    return bad
