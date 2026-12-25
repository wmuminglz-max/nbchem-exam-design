"""引导档：按这次任务里实际做得怎么样来定，不看模型叫什么。三档只改变“一次交代多少、讲得多细”，过关标准完全一样。
逐步：一次只说一件事，附写法示例，一次只改一条。标准：给步骤卡和全部问题。自主：只给目标和过关条件，次序自己定。"""
from .store import now, key as signature

TIERS = ("逐步", "标准", "自主")


def record(task, gate, ok, key="", n=0):
    """记一次检查。同一份内容反复检查只算一次。"""
    L = task.setdefault("记录", [])
    if L and key and any(r["项"] == gate and r.get("键") == key and r["过"] == ok for r in L[-40:]): return
    L.append(dict(时=now(), 项=gate, 过=ok, 键=key, 条=n))
    if len(L) > 400:
        del L[:-400]
        g = task.get("引导", {})
        g["起算"] = max(0, g.get("起算", 0) - 1)
    level(task)


def trouble(task, what, detail=None):
    """记一次执行层面的失误：JSON 写坏、跳步、改了不该改的地方。"""
    record(task, what, False, signature(detail or (task.get("检查"), task.get("约束"))))


def streak(task, gate):
    """某一项最近连续没过几次。"""
    n = 0
    for r in reversed(task.get("记录", [])):
        if r["项"] != gate: continue
        if r["过"]: break
        n += 1
    return n


def level(task):
    """→ (档, 依据)"""
    g = task.setdefault("引导", {"起点": "标准", "变动": []})
    if g.get("固定") in TIERS:
        tier = g["固定"]
        if tier != g.get("现档"):
            g["变动"].append(dict(时=now(), 从=g.get("现档", ""), 到=tier, 依据="指定引导档"))
            g["现档"] = tier
        return tier, "用户或操作者指定"
    L = task.get("记录", []); tier, why = g.get("起点", "标准"), g.get("起点依据", "默认起点"); tail = L[g.get("起算", 0):]
    hurdles={"改题":("改动","配图","题面","一致"),"解析":("范围","配图","题面","一致")}.get(task.get("任务"),("设计","配图","题面","一致"))
    fails = {}; run = set(); first = {}; auto = True
    for r in tail:
        k = r["项"]
        if r["过"]: run.add(k); fails[k] = 0
        else: run.clear(); fails[k] = fails.get(k, 0) + 1; auto = False
        first.setdefault(k, r["过"])
        if fails[k] >= 2 and tier != "逐步": tier, why = "逐步", f"“{k}”连续 {fails[k]} 次没过"; run.clear()
        elif tier == "逐步" and len(run) >= 4: tier, why = "标准", f"连续 {len(run)} 个不同检查项通过"; run.clear(); fails = {}
        elif tier == "标准" and auto and all(first.get(x) for x in hurdles) and not any(not v for v in first.values()): tier, why = "自主", "、".join(hurdles)+"首次通过"
    if task.get("识图存疑") and tier == "自主":
        tier, why = "标准", "结构读图尚未确认，保留逐页检查指引"
    if tier != g.get("现档"): g["变动"].append(dict(时=now(), 从=g.get("现档", ""), 到=tier, 依据=why)); g["现档"] = tier
    return tier, why
