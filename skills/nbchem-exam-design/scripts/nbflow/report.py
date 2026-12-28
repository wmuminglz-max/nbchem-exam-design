"""记录一次可重验的交付。审核时只读现场文件，绝不先重排或给自己补通过记录。"""
import copy
import os
import re
import sys
from collections import Counter
from . import VERSION, adapt, gates, publish
from .store import digest, key, now


def files(task):
    patterns=("成品/*","试题.md","审题单.md","讲评稿.md","设计.json","问题单.json","改动.json","原稿.*",
              "图/*.json","图/*.png","图/*.jpeg","图/*.jpg","盲做/题面.md","盲做/已交答卷.json","看图.json","审题.json")
    if task["任务"]=="配图": patterns+=("图/*.svg",)
    return sorted(set(f for f in task.files(*patterns) if not re.search(r"\.(?:旧图|待改|tmp)\.",f)) | set(task.get("试做材料",{})))


def checks(R):
    return {g:[r["状态"],r["说明"],r["应改"],r["请核"]] for g,r in R.items()}


def code(task, P, R, draft=False):
    # 运行时间与历史打印次数不参与复算。绑定约束、证据、每一项结论及工具版本。
    keys=("编号","任务","原话","需求","约束","约束结果","复核","盲做","看图","看不了图","看图文件","答卷记录","试做材料","基础需求","附件","指定任务",
          "排版","原图","原件","步数上限","校准","环境","模型","版本")
    return key(gates.code(),P,checks(R),{n:task.get(n) for n in keys},bool(draft))[:16]


def cell(x):
    return re.sub(r"\s+"," ",str(x)).replace("|","｜").replace("<","＜").replace(">","＞").strip()


def write(task, R, draft=False, failures=()):
    P=task.prints(files(task))
    left=[g for g,r in R.items() if not gates.done(r)]
    manual=[g for g,r in R.items() if r["状态"]==gates.MAN]
    draft=bool(draft or left or failures)
    k=code(task,P,R,draft)
    c=Counter(r["状态"] for r in R.values())
    counts="，".join(f"{s} {c[s]} 项" for s in (gates.OK,gates.MAN,gates.NA,gates.BAD,gates.NOT,gates.OLD) if c[s])
    state="草稿" if draft else "待人工确认" if manual else "流程验收通过"
    L=["# NBchem 验收单","",f"**{state}**　共 {len(R)} 项，{counts}。","",
       f"任务为{task['任务']}。{cell(task['原话'])}","",
       f"本次运行使用 NBchem {VERSION}，{task.get('环境','通用')}，Python {sys.version.split()[0]}。记录于 {now()}。",""]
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
    if task.get("模型"): L.append(f"- 模型名称由操作者填写为 {cell(task['模型'])}，仅供追踪。")
    if task.get("排版"): L.append("- PDF 导出情况为"+cell(task["排版"].get("PDF","未记录"))+"。")
    L+=["- 校验码用于发现交付后的改动。页面短码只能核对读图记录，无法证明已正确理解图中内容。",
        "- 化学选择性、条件相容性、答案唯一性、题目区分度和资料来源仍需专业判断。","",
        "## 成品文件与指纹","","| 文件 | 内容指纹 |","|---|---|"]
    for name in publish.active(task):
        if name in P: L.append(f"| {cell(name)} | "+chr(96)+P[name]+chr(96)+" |")
    L+=["",f"本次校验码为 **{k}**。",""]
    path=task.path("验收单.md")
    with open(path+".tmp","w",encoding="utf-8",newline="\n") as stream: stream.write("\n".join(L))
    os.replace(path+".tmp",path)
    task["验收"]={"码":k,"指纹":P,"时间":now(),"草稿":draft,"待人工":manual,"验收单":digest(path),
                  "程序":gates.code(),"结论":checks(R),"状态":task["状态"]}
    task.save()
    return path,k,left


def audit(task):
    """只读重跑，检查验收单全文、明细、证据和程序版本，不能用审计来覆盖原件。"""
    v=task.get("验收")
    if not v: return ["没有验收单，请先按 next 完成任务。"]
    bad=[]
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
