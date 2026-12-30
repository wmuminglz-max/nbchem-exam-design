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


# 工具记录中的异常、图像和格式失败永不参与以下化学调档。
BANDS="DCBAS"
STRATEGY={
    "S":"可先设计全卷。每个核心问仍做遮挡、完整试做和反例核对",
    "A":"按题组设计。逐题说明关键判断和最短解法",
    "B":"先看正反例，用一题验证目标和证据，再按不超过三题的小组扩展",
    "C":"一次一题，先交条件与设问，再验选项，最后核答案和评分",
    "D":"不改教师目标。限已授权的审定原型改编，关键判断交独立审校；原创能力未证实时只交草稿"
}
SCAFFOLD={
    "①":"列出已知、可推与仍未知的量，单次读数不能证明已达平衡",
    "②":"写出加减条件前后的全部候选，例如只看水解产物不一定能确定原酯",
    "③":"遮住材料逐项判断。只排除两项不能证明可以绕图，三项均能排除才可能唯一",
    "④":"对照原题和新题的最短解法。增加一行重复数据没有增加独立判断",
    "⑤":"分别删去结构、原理条件，列出各自新增的候选，共用素材不等于融合",
    "⑥":"先独立求解再核参考答案，构造相容反例。评价证据的题可以有依据地答不能确定"
}


def band(total):
    if type(total) is not int or not 0<=total<=24: raise ValueError("已得分须为 0 到 24 的整数")
    return "S" if total>=22 else "A" if total>=18 else "B" if total>=15 else "C" if total>=10 else "D"


def stricter(*values):
    return min(values,key=BANDS.index)


def placement(earned,pending=0,untested=0,isolated=True):
    if any(type(n) is not int or n<0 for n in (earned,pending,untested)) or earned+pending+untested>24:
        raise ValueError("短测计分范围不符")
    low,high=band(earned),band(earned+pending+untested)
    determined=low if not pending+untested else "未定"
    working=stricter(high,"B") if pending+untested or not isolated else low
    return {"已得":earned,"未得":24-earned-pending-untested,"待核":pending,"待测":untested,
            "百分区间":[round(100*x/24,2) for x in (earned,earned+pending+untested)],
            "区间档":[low,high],"试算":determined,"起始":working,"隔离":"已隔离" if isolated else "未隔离"}


def policy(rows,isolated=False):
    earned=sum(v["已得"] for v in rows.values())
    pending=sum(v.get("待核",0) for v in rows.values())
    untested=sum(v.get("待测",0) for v in rows.values())
    summary=placement(earned,pending,untested,isolated) if len(rows)==6 else {
        "试算":"专项不定档","起始":"B","已得":earned,"待核":pending,"待测":untested,"隔离":"已隔离" if isolated else "未隔离"}
    start=summary["起始"]
    weak={}
    for k,v in rows.items():
        upper=v["已得"]+v.get("待核",0)+v.get("待测",0)
        weak[k]=stricter(start,"C" if upper==0 else "B" if upper<=2 or v.get("误退合格题") else start)
    summary["各类"]=weak
    summary["须独立复核"]=bool(rows.get("⑥",{}).get("漏检"))
    summary["误退"]=[k for k,r in rows.items() if r.get("误退合格题")]
    return summary


def current(task):
    return task.get("命题短测",{}).get("建议",{})


def record_item(task,category,number,revision,defect,evidence,source,reviewed=False):
    """逐题收录可复算冲突，或有独立依据的结论。仅格式过关、同稿再查均不计入。"""
    if category not in SCAFFOLD or source not in ("程序复算","独立会话","教师"): return False
    # 程序只能确认可复算的矛盾。操作受阻、版式和程序错误一律不写入化学表现。
    if defect and defect not in ("多解","无解","条件缺失","泄答","可绕过","正确集合不符","情境脱节","拔高不足","归因不充分","融合失效","计量错误","反推遗漏"): return False
    if not number or not revision or not evidence or not defect and (not reviewed or source=="程序复算"): return False
    events=task.setdefault("逐题表现",[])
    event_id=signature(category,str(number),revision,defect)
    if any(v["编号"]==event_id for v in events): return False
    before=progress(current(task),events,category)
    row=dict(编号=event_id,类别=category,题位=str(number),版本=revision,问题=defect,依据=evidence,来源=source,时间=now())
    events.append(row)
    after=progress(current(task),events,category)
    row.update({"原档":before["档"],"现档":after["档"],"理由":after["原因"]})
    return True


def progress(summary,events,category):
    """按时间回放。修好旧题解除锁定，不计首次通过。每类只计算独立的新题。"""
    cap=summary.get("起始","B")
    level=summary.get("各类",{}).get(category,cap)
    reason="短测分项" if level!=cap else "起始策略"
    seen=set()
    pending={}
    last=None
    streak=0
    special=set()
    history=set()
    for e in events:
        if e["类别"]!=category or e.get("来源") not in ("程序复算","独立会话","教师"): continue
        no=e["题位"]
        ident=(no,e["版本"],e["问题"])
        if ident in history: continue
        history.add(ident)
        new=no not in seen
        seen.add(no)
        if e["问题"]:
            streak=0
            previous=pending.get(no)
            count=previous[1]+1 if previous and previous[0]==e["问题"] and previous[2]!=e["版本"] else 1
            repeat=bool(new and last and last[0]!=no and last[1]==e["问题"])
            if repeat or count>1:
                level=stricter(level,"C")
                reason="连续两道新题同类失误" if repeat else "同题改后再犯"
            if count>=3: special.add(no)
            pending[no]=(e["问题"],count,e["版本"])
            if new: last=(no,e["问题"])
        else:
            if no in pending:
                if pending[no][2]==e["版本"] or no in special and e["来源"]=="程序复算": continue
                pending.pop(no)
                special.discard(no)
                reason="原题已修，修订不计首次通过"
            if not new: continue
            last=None
            if pending: continue
            streak+=1
            if streak==3:
                if level!=cap and cap!="D" and level!="D":
                    level=stricter(cap,BANDS[BANDS.index(level)+1])
                    reason="连续三道不同新题首次复核通过"
                streak=0
    return {"档":level,"原因":reason,"连续首次通过":streak,"未解决":sorted(pending),"须独立复核":sorted(special)}


def effective(task,categories=()):
    rec=current(task)
    return stricter(rec.get("起始","B"),*(progress(rec,task.get("逐题表现",[]),k)["档"] for k in categories))


def combined(task,tool_tier,classes=()):
    """只让需要同时命题和执行工具的步骤取较细的一级。"""
    if not current(task): return tool_tier
    tier={"S":"自主","A":"标准","B":"标准","C":"逐步","D":"逐步"}[effective(task,classes)]
    return min((tier,tool_tier),key=TIERS.index)


def validate_history(t):
    """重新计算每一条适应记录。不能靠改档位字段或重复同稿伪造恢复。"""
    rows=t.get("逐题表现",[])
    state={"命题短测":{"建议":current(t)}}
    for row in rows:
        try:
            ok=record_item(state,row["类别"],row["题位"],row["版本"],row["问题"],row["依据"],row["来源"],reviewed=True)
            if ok and all(state["逐题表现"][-1][k]==row.get(k) for k in ("编号","原档","现档","理由")): continue
        except (TypeError,KeyError,AttributeError): pass
        return "逐题表现存在重复、来源错误或调档复算不符"
    return ""


def current_levels(t):
    rec=current(t)
    return {k:progress(rec,t.get("逐题表现",[]),k)["档"] for k in SCAFFOLD}
