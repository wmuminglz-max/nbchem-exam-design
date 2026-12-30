"""记录一次可重验的交付。审核时只读现场文件，绝不先重排或给自己补通过记录。"""
import copy
import os
import re
import sys
from collections import Counter
from . import course, VERSION, adapt, approval, calibration, gates, publish
from .store import digest, key, now


def files(task):
    patterns=("成品/*","计分.json","试题.md","审题单.md","讲评稿.md","设计.json","问题单.json","改动.json","原稿.*",
              "图/*.json","图/*.png","图/*.jpeg","图/*.jpg","盲做/题面.md","盲做/已交答卷.json","看图.json","审题.json")
    patterns+=("短测/*","评审/*","工具题.txt","校准.json","校准图.png","教师核验/*")
    patterns+=(course.SHEET,"逐题/*","附件/*","看图/*.png","任务书.*","文献依据.json","文献材料/*")
    if task["任务"]=="配图": patterns+=("图/*.svg",)
    # 改题后此前的遮材文件可能仍在。验收覆盖所有轮次，新增提示文件也会使复算失效。
    history=set()
    for dirname,_,names in os.walk(task.path("遮材")):
        for name in names:
            if name.startswith((".","~$")): continue
            rel=os.path.relpath(os.path.join(dirname,name),task.dir).replace(os.sep,"/")
            if os.path.isfile(task.path(rel)): history.add(rel)
    return sorted(history | set(f for f in task.files(*patterns) if not re.search(r"\.(?:旧图|待改|tmp)\.",f)) | set(task.get("试做材料",{})) | set(task.get("逐题审查",{}).get("材料",{})))


def checks(R):
    return {g:[r["状态"],r["说明"],r["应改"],r["请核"]] for g,r in R.items()}


def code(task, P, R, draft=False):
    # 运行时间与历史打印次数不参与复算。绑定约束、证据、每一项结论及工具版本。
    keys=("编号","任务","原话","需求","约束","约束结果","复核","盲做","看图","看不了图","看图文件","答卷记录","试做材料","基础需求","附件","原始附件","指定任务",
          "排版","原图","原件","步数上限","校准","命题短测","短测历史","工具历史","反例复测","逐题表现","补答","识图存疑","逐题审查","试作","争议裁定","裁定历史","仅排版","选案决定","版本差异","采用任务书","重建自","用户原话","题源","环境","模型","版本")
    keys+=("文献题录","文献附件","需求理解","理解记录","教师补述","继续制作","需求卡","J","自动","创建版本")
    if course.PAGES in task: keys+=(course.PAGES,)
    keys+=("文献候选","选材决定","采用文献","先读学生卷")
    return key(gates.code(),P,checks(R),{n:task.get(n) for n in keys},bool(draft))[:16]


def cell(x):
    return re.sub(r"\s+"," ",str(x)).replace("|","｜").replace("<","＜").replace(">","＞").strip()


def write(task, R, draft=False, failures=()):
    P=task.prints(files(task))
    left=[g for g,r in R.items() if not gates.done(r)]
    manual=[g for g,r in R.items() if r["状态"]==gates.MAN]
    draft=bool(draft or left or failures)
    previous=task.get("验收",{}).get("指纹",{})
    if previous:
        diff=sorted(f for f in set(previous)|set(P) if P.get(f)!=previous.get(f))
        if diff:
            substantive=[f for f in diff if f.startswith(("图/","原稿","试题","设计","改动","问题单"))]
            task["版本差异"]="变动 "+str(len(diff))+" 个文件，包括"+"、".join((substantive or diff)[:5])
    receipt=code(task,P,R,draft)
    ready=not draft and not manual
    summary=approval.summary(task,receipt,ready,manual,left,failures)
    c=Counter(r["状态"] for r in R.values())
    counts="，".join(f"{s} {c[s]} 项" for s in (gates.OK,gates.MAN,gates.NA,gates.BAD,gates.NOT,gates.OLD) if c[s])
    state="草稿" if draft else "待人工确认" if manual else "流程验收通过"
    L=["# NBchem 验收单","",f"**{state}**　共 {len(R)} 项，{counts}。","",
       f"任务为{'仅排版' if task.get('仅排版') else task['任务']}。{cell(task['原话'])}","",
       f"本次运行使用 NBchem {VERSION}，{task.get('环境','通用')}，Python {sys.version.split()[0]}。记录于 {now()}。",""]
    L+=["## 核验与发卷权限","",f"- 程序核验　{state}。","- 独立复核　"+cell(approval.independence(task))+"。",
        "- 教师审定　"+cell(approval.label(task,receipt,ready))+"。只登记决定，系统不发送。",""]
    from . import editions
    labels=editions.report(task)
    if labels: L+=["## 分版要求与实际页数",""]+["- "+cell(s) for s in labels]+[""]
    if R.get("教材",{}).get("状态") in (gates.OK,gates.MAN):
        L+=course.summary(task,cell)
    if task.get("逐题审查",{}).get("记录",{}).get("目标"):
        rows=approval.confirmed_goals(task)
        L+=["## 逐问证据","","| 题位 | 用途 | 条件原句 | 自推关系 | 最短解法 | 采分点 |","|---|---|---|---|---|---|"]
        for n,row in rows.items(): L.append("| "+n+" | "+" | ".join(cell(row[a]) for a in ("用途","可见条件原句","自推关系","最短解法","采分点"))+" |")
        L+=["","遮材与反例原始记录保存在教师侧逐题目录，完整试做另见试做对照。",""]
    if manual or left or failures:
        L+=["## 还需处理",""]
        for g in left+manual:
            r=R[g]
            L.append(f"- **{g}**　{cell('，'.join(r['应改']) or r['说明'])}")
            L.extend("- "+cell(x) for x in r["请核"] if g=="要求")
        L+=["- "+cell(x) for x in failures]+[""]
    L+=["## 逐项检查","","| 项目 | 核对内容 | 结果 | 记录 |","|---|---|---|---|"]
    for g,r in R.items():
        msg=r["说明"] or "，".join(r["应改"][:2]) or ("另有 "+str(len(r["请核"]))+" 条复核意见" if r["请核"] else "—")
        L.append(f"| {g} | {gates.WHAT[g]} | {r['状态']} | {cell(msg)} |")
    if task.get("约束"):
        seen={i:(s,m) for i,s,m in task.get("约束结果",[])}
        L+=["","## 要求与落实位置","","| 编号 | 要求 | 结果 | 依据 |","|---|---|---|---|"]
        for x in task["约束"]:
            s,m=("已撤销",x["撤销"]) if x.get("撤销") else seen.get(x["编号"],(gates.NOT,""))
            L.append(f"| {x['编号']} | {cell(x['原话'])} | {s} | {cell(m)} |")
    if task.get("盲做") and R.get("盲做",{}).get("状态")!=gates.OLD:
        L+=["","## 试做对照","","| 空号 | 作答人 | 比对方式 | 判断 | 依据 |","|---|---|---|---|---|"]
        for n,b in task["盲做"].items():
            for i,x in b["空"].items():
                L.append(f"| {i} | {cell(b['作答人'])} | {x.get('判法','待判')} | {x['判']} | {cell(x.get('判据') or x.get('依据',''))} |")
    if task.get("看图") and R.get("看图",{}).get("状态")!=gates.OLD:
        L+=["","## 看图记录","","| 文件与页码 | 页面观察 | 问题 |","|---|---|---|"]
        for n,v in task["看图"].items():
            L.append(f"| {cell(n)} | {cell(v.get('看到','未核'))} | {cell(v.get('问题','未核'))} |")
    local=task.get("争议裁定")
    if local:
        L+=["","## 局部裁定","",f"已登记版本 {local['版本']}。题位 {'、'.join(local['题位'])}，{cell(local['角色'])} {cell(local['审校人'])}，{local['来源']}。详见 {cell(local['文件'])}。仅限所列题位，当前有效性以核问重查为准。",""]
    r=task.get("复核")
    if r and R.get("复核",{}).get("状态")!=gates.OLD:
        L+=["","## 复核记录","",f"复核人填报为{cell(r['复核人'])}。程序核对是否有引文，仍需审题者判断引文能否支持结论。","",
             "| 项目 | 结论 | 依据 |","|---|---|---|"]
        for x in r["条目"]:
            name=x["类"] if x["类"]!="请核" else x["查什么"]
            L.append(f"| {x['编号']} {cell(name)} | {x['结论']} | {cell(x['依据'])} |")
        if r.get("改后说明"): L+=["",cell(r["改后说明"])]
    elif gates.notes(task):
        L+=["","## 请复核",""]+["- "+cell(x) for x in gates.notes(task)]
    tier,why=adapt.level(task)
    L+=["","## 运行情况","",f"- 当前引导档为{tier}，依据为{why}。"]
    if task.get("校准"):
        L.append("- 工具三项（读图以实物复核为准）　"+"，".join(k+("通过" if v else "未证实") for k,v in task["校准"].get("结果",{}).items()))
    if task.get("命题短测"):
        L+=["","## 化学命题短测","",calibration.describe(task),"","程序只复核列明的客观证据。开放创作质量待独立评价，未隔离结果不能用于免检。",""]
        for k,v in task["命题短测"].get("分项",{}).items():
            items="，".join(x["依据"]+(" ✓" if x["得分"] else " ✗") for x in v["证据"])
            state=adapt.progress(adapt.current(task),task.get("逐题表现",[]),k)
            L.append(f"- {k} {items or '材料待测'}。当前 {state['档']} 档，{state['原因']}")
        for event in task.get("逐题表现",[]):
            L.append("- "+cell(f"{event['题位']} {event['类别']} {event['原档']} → {event['现档']}，{event['理由']}，{event['依据']}"))
    if task.get("模型"): L.append(f"- 模型名称由操作者填写为 {cell(task['模型'])}，仅供追踪。")
    if task.get("排版"):
        L.append("- PDF 导出情况为"+cell(task["排版"].get("PDF","未记录"))+"。")
        for x in task["排版"].get("导出诊断",[]): L.append("- 已尝试 "+cell(x))
    L+=["- 校验码用于发现交付后的改动。页面短码只能核对读图记录，无法证明已正确理解图中内容。",
        "- 化学选择性、条件相容性、答案唯一性、题目区分度和资料来源仍需专业判断。","",
        "## 成品文件与指纹","","| 文件 | 内容指纹 |","|---|---|"]
    for name in publish.active(task):
        if name in P: L.append(f"| {cell(name)} | "+chr(96)+P[name]+chr(96)+" |")
    L+=["",f"本次校验码为 **{receipt}**。",""]
    path=task.path("验收单.md")
    with open(path+".tmp","w",encoding="utf-8",newline="\n") as stream: stream.write("\n".join(L))
    os.replace(path+".tmp",path)
    task["验收"]={"审定指纹":key(task.get("审定历史",[])),"摘要":summary,"码":receipt,"指纹":P,"时间":now(),"草稿":draft,"待人工":manual,"验收单":digest(path),
                  "程序":gates.code(),"结论":checks(R),"状态":task["状态"]}
    task.save()
    return path,receipt,left


def audit(task):
    """损坏或不完整的历史只读报错，不给补写或猜测字段。"""
    from .store import Stop
    try:
        return _audit(task)
    except (Stop,ValueError,AttributeError,TypeError,KeyError,IndexError,OSError) as exc:
        return ["复算中止，原始记录或文件不完整，请核对原件。"+str(exc)[:180]]


def _audit(task):
    """只读重跑，检查验收单全文、明细、证据和程序版本，不能用审计来覆盖原件。"""
    v=task.get("验收")
    if not v: return ["没有验收单，请先按 next 完成任务。"]
    from . import brief
    bad=approval.verify(task)+brief.verify(task)
    if v.get("摘要",{})!=task.prints(task.files(approval.SUMMARY,approval.PDF)): bad.append("教师审定摘要有改动、新增或缺失")
    if v.get("草稿"): bad.append("本次只交了草稿，尚未正式验收")
    if v.get("程序")!=gates.code(): bad.append("检查程序版本有变化，请重新运行 next")
    if v.get("状态")!=task.get("状态"): bad.append("任务状态已经改变")
    if not v.get("验收单") or digest(task.path("验收单.md"))!=v["验收单"]: bad.append("验收单正文被修改或缺失")
    saved = task.get("检查",{})
    if set(saved)!=set(v.get("结论",{})) or checks(saved)!=v.get("结论"): bad.append("任务中的逐项结论被修改或缺失")
    if sorted(v.get("待人工",[]))!=sorted(g for g,r in saved.items() if r.get("状态")==gates.MAN):
        bad.append("待人工项目与记录不一致")
    P=task.prints(files(task))
    if code(task,P,saved,v.get("草稿"))!=v.get("码"): bad.append("记录校验码与本次任务不符")
    for f in sorted(set(v["指纹"])|set(P)):
        if v["指纹"].get(f)!=P.get(f): bad.append(f+" 在验收后有改动、新增或缺失")
    t=copy.deepcopy(task)
    t["检查"]={}
    R=gates.run(t,log=False)
    for g,r in R.items():
        if not gates.done(r): bad.append(f"{g} 重查为{r['状态']}，{r['说明'] or '，'.join(r['应改'][:2])}")
        elif v.get("结论",{}).get(g)!=checks(R)[g]: bad.append(g+" 的重查明细与验收时不同")
    if code(t,P,R,v.get("草稿"))!=v["码"]: bad.append("复算校验码不同，请核对需求、证据或文件")
    return list(dict.fromkeys(bad))
