"""命题前的试作。按该题所需的能力引导，教师只在明确要求选案时参与。"""
from pathlib import Path
import re
from . import adapt, evidence, calibration
from .store import instructions, Stop, digest, load_json, write_json, key


def classes(q):
    raw=" ".join(str(q.get(k,"")) for k in ("考点","用途","关键一步","设问","学生要做什么"))
    choices=set()
    if re.search(r"隐含|守恒|物质的量|数据|平衡|浓度|定量|计量|电荷|氧化数",raw): choices.add("①")
    if re.search(r"反推|逆向|合成|候选|推断|结构简式|可能.*结构|推导",raw): choices.add("②")
    if q.get("类型")=="选择" or q.get("必须看图") or re.search("选项|读图|情境|根据图|看图|键线式|图表",raw): choices.add("③")
    if re.search(r"难度|拔高|提升|比较方案|自主选择|压轴",raw): choices.add("④")
    if re.search(r"融合|跨模块|独立条件|交叉",raw): choices.add("⑤")
    if re.search(r"评[价估]|控制变量|反例|质疑|归因|证明|充分性|证据是否|保证",raw): choices.add("⑥")
    return sorted(choices or {"①"})


def allocated(t):
    if not calibration.needed(t): return []
    d=load_json(t.path("设计.json"))
    result=[]
    for q in d["题"]:
        cats=classes(q)
        if "相对拔高" in t.get("需求",{}).get("难度","") and "④" not in cats: cats.append("④")
        if t.get("需求",{}).get("融合") and "⑤" not in cats: cats.append("⑤")
        result.append((str(q["题号"]),cats,adapt.effective(t,cats)))
    return result


def rounds(t):
    q=allocated(t)
    groups=[]
    index=0
    while index<len(q):
        num,cats,level=q[index]
        if level in ("C","D"):
            for phase,fields in (("条件与设问",["可见条件","实际设问"]),("候选与边界",["选项或候选","删改一个条件的后果"]),("评分",["作答和计分","可接受与不可接受的例子"])):
                groups.append((level,phase,{num:(cats,fields)}))
            index+=1
            continue
        count={"S":len(q),"A":5,"B":1 if index==0 else 3}[level]
        part={}
        while index<len(q) and q[index][2]==level and len(part)<count:
            no,categories,_=q[index]
            fields=["可见条件","判断与设问","作答和计分"]
            if index==0 and level=="B": fields.append("排除捷径的办法")
            part[no]=(categories,fields)
            index+=1
        groups.append((level,"试作",part))
    return groups


def todo(t,step,levels=None):
    level,phase,part=step
    rows={}
    for no,(cats,fields) in part.items():
        rec=adapt.current(t)
        using=levels or adapt.current_levels(t)
        weak=[k for k in cats if using.get(k,level)!=rec.get("起始",level)]
        rows[no]={"引导":[adapt.SCAFFOLD[k] for k in cats] if level in "BCD" else [],
                  "填写":{k:"" for k in fields+[k+"专项" for k in weak]}}
    return {"档":level,"步骤":phase,"提示":adapt.STRATEGY[level]+"。模型填写下方试作，教师不用逐题确认。","提交":False,"题":rows}


def source(t,levels=None):
    return key(digest(t.path("设计.json")),t.get("需求"),instructions(t),t.get("命题短测",{}).get("批次"),levels or adapt.current_levels(t))


def _tighter(t,old,now):
    cats={item for no,types,_ in allocated(t) for item in types}
    return any(adapt.BANDS.index(now[k])<adapt.BANDS.index(old.get(k,"S")) for k in cats)


def required(t):
    saved=t.get("试作",{})
    levels=saved.get("分项",{})
    if not levels or saved.get("源")!=source(t,levels) or _tighter(t,levels,adapt.current_levels(t)):
        return None
    return saved


def expected(t,rec):
    """按试作时的分项回放，升档不免除已安排的步骤。"""
    from .store import Task
    proxy=Task(t.dir,t.copy())
    proxy["命题短测"]={"建议":dict(adapt.current(t),各类=rec["分项"])}
    proxy["逐题表现"]=[]
    return rounds(proxy)



def _validate(sheet,template):
    if not isinstance(sheet,dict) or sheet.get("提交") is not True or not isinstance(sheet.get("题"),dict) or set(sheet["题"])!=set(template["题"]):
        raise Stop("试作应保留批次与题号，填好后将提交改为 true")
    seen=set()
    for no,row in sheet["题"].items():
        fields=row.get("填写",{}) if isinstance(row,dict) else {}
        if not isinstance(fields,dict) or set(fields)!=set(template["题"][no]["填写"]): raise Stop("第 "+no+" 题请按试作模板逐项填写")
        for field,value in fields.items():
            if not evidence.valid(value,6) or value.strip() in seen: raise Stop(f"第 {no} 题 {field} 需独立证据，写明具体条件、判断或采分标准")
            seen.add(value.strip())
        template["题"][no]["填写"]=fields
    template["提交"]=True
    if sheet!=template: raise Stop("不能自行修改引导、步骤或题目批次")


def advance(t):
    if not calibration.needed(t) or t["任务"]=="改题": return ""
    rec=required(t)
    if not rec:
        levels=adapt.current_levels(t)
        rec=t["试作"]={"源":source(t,levels),"批次":[],"计划":rounds(t),"分项":levels,"事件数":len(t.get("逐题表现",[]))}
    tag=rec["源"]
    plan=rec["计划"]
    if key(plan)!=key(expected(t,rec)): raise Stop("试作计划与分项档位不符")
    for i,step in enumerate(plan):
        name=f"逐题/{tag[:10]}-试作-{i+1:02}.json"
        path=Path(t.path(name))
        if i<len(rec["批次"]):
            if rec["批次"][i]!=[name,digest(path)]: raise Stop("已交试作有改动，请按新设计生成下一版")
            continue
        template=todo(t,step,rec["分项"])
        if not path.exists():
            path.parent.mkdir(exist_ok=True)
            write_json(path,template)
        sheet=load_json(path)
        if not isinstance(sheet,dict) or sheet.get("提交") is not True:
            return f"模型试作 {i+1}/{len(plan)}，{step[0]} 档。{template['提示']}\n填写 {name}，将提交改为 true，再运行 next。"
        _validate(sheet,template)
        rec["批次"].append([name,digest(path)])
        t.save()
    return ""


def gate(t):
    if not calibration.needed(t) or t["任务"]=="改题": return "不适用","沿用限定修改或原稿校核",[],[]
    rec=required(t)
    if not rec: return "未执行","当前设计或弱项引导改变，请完成对应试作",[],[]
    events=rec.get("事件数")
    if type(events) is not int or not 0<=events<=len(t.get("逐题表现",[])): raise Stop("试作起点记录不完整")
    snapshot=dict(t,逐题表现=t.get("逐题表现",[])[:events])
    if rec["分项"]!=adapt.current_levels(snapshot) or key(rec["计划"])!=key(expected(t,rec)): raise Stop("试作批次或调档依据不符")
    stored=rec.get("计划",[])
    fresh=allocated(t)
    targets=[no for _,_,part in stored for no in part]
    if list(dict.fromkeys(targets))!=[x[0] for x in fresh] or len(rec["批次"])!=len(stored):
        return "未执行","分批试作不完整",[],[]
    for (name,h),step in zip(rec["批次"],stored):
        if not h or digest(t.path(name))!=h: return "已失效","试作文件已变动",[name],[]
        _validate(load_json(t.path(name)),todo(t,step,rec["分项"]))
    if adapt.current(t).get("起始")=="D":
        from . import adjudicate
        if not adjudicate.authority(t): return "待人工","D 档须核实原型授权和关键判断，原创目标不可降为改编",[],[]
        return "通过",f"{len(stored)} 步已记录。已指定改编，原型和关键判断仍须在核问时独立核验",[],[]
    return "通过",f"{len(stored)} 批，共 {len(fresh)} 题，模型试作已记录",[],[]
