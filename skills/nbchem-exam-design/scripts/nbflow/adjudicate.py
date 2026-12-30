"""只转交未决的采分点。保留两边原始证据，登记实际审校决定，不准改写原试做或绕过硬性错误。"""
import re
from pathlib import Path
from . import adapt, blind, calibration, evidence, text as T
from .store import Stop, key, digest, load_json, now, write_json

NAME="争议裁定"


def prototype(t):
    """D 档仅允许有明确授权的原型路线。保留命题目标，无法验证时保留待核稿。"""
    return adapt.current(t).get("起始")=="D"


def authority(t):
    raw=t.get("用户原话",t.get("原话",""))+" "+" ".join(str(c.get("原话","")) for c in t.get("约束",[]) if c.get("后加") and not c.get("撤销"))
    return (not re.search(r"(?:不得|不可|不能|不准|不要|禁止|不许)(?:使用|采用)?(?:原题|原型|改编)|(?:必须|坚持|要求|请|要|需)原创",raw)
            and bool(re.search(r"(?:允许|同意|授权|可以|请|可)(?:用|根据|基于|使用|按|将|对)?(?:已审定的?|已审核的?)?(?:原题|旧题|原型|原卷|样题)?(?:予以|进行)?改编|按已审定(?:的)?原型(?:改|命题)",raw)))


def requests(t,doc,spec):
    """只核已完成且没有已证实硬错误的核问记录。"""
    from . import trial
    rec=t.get("逐题审查",{})
    if not doc or rec.get("源")!=trial.source(t,doc) or not rec.get("记录",{}).get("核问"):
        raise Stop("先完成本版核问。没有逐问证据，不能登记局部裁定")
    if rec.get("完整答卷")!=trial._fullmark(t) or blind.gate(t,doc)[0]!="通过": raise Stop("完整试做有变或未通过，不能裁定")
    form=trial._read(t,rec,"核问")
    issues,who=trial._check(t,doc,rec,"核问",form,spec)
    if any(x!="争议" for x in issues.values()): raise Stop("已证实的错误须在权限内改稿复验，不能用裁定放行")
    reasons={k:["等价解或判分争议"] for k in issues}
    special=set()
    for category in adapt.SCAFFOLD:
        special.update(adapt.progress(adapt.current(t),t.get("逐题表现",[]),category)["须独立复核"])
    for code,info in spec.items():
        if who=="同一会话" and code in special: reasons.setdefault(code,[]).append("同一缺陷反复出现")
        if who=="同一会话" and calibration.requires_independent(t) and (info["要求遮挡"] or info["选项"] or not any(p["要求遮挡"] or p["选项"] for p in spec.values())):
            reasons.setdefault(code,[]).append("⑥ 漏检，关键判断须独立复核")
        if prototype(t): reasons.setdefault(code,[]).append("D 档须核实已审定原型、授权及判断")
    rows={}
    for code,reason in reasons.items():
        p=spec[code]
        done=t["盲做"][p["题号"]]["空"][code]
        row={"原因":reason,"试做答案":done["答"],"试做依据":done["依据"],"对照答案":done["标"],
             "原核问依据":form["逐问"][code]["反例和排除依据"],"核查原句":"","裁定依据":"","决定":""}
        if prototype(t): row["审定原型及授权依据"]=""
        rows[code]=row
    version=key(rec,t.get("逐题表现"),t.get("命题短测",{}).get("批次"),rows)[:16]
    return {"版本":version,"说明":"只转录实际收到的复核结果。逐问直接摘录本题可见条件，在裁定依据写明反例、等价性与评分点。决定填保留或退修。原型须有授权。判分争议由教师裁定。不可代签。",
            "角色":"","审校人":"","来源":"","逐问":rows,"提交":False}


def path(form):
    return "逐题/"+form["版本"]+"-局部裁定.json"


def prepare(t,doc):
    from . import trial
    pending=requests(t,doc,trial.targets(t,doc))
    if not pending["逐问"]: raise Stop("本版没有需要另行裁定的采分点")
    if prototype(t) and not authority(t): raise Stop("没有明确的原型改编授权，保留待核稿，不能改变原创要求")
    if t.get(NAME,{}).get("版本")==pending["版本"]: raise Stop("该版裁定已登记。改动后按新稿重验")
    name=path(pending)
    if not Path(t.path(name)).exists(): write_json(t.path(name),pending)
    return name


def validate(t,doc,template,form,spec):
    if not isinstance(form,dict) or form.get("提交") is not True or set(form)!=set(template):
        raise Stop("按原裁定单填写并确认提交，不要改动题位、原判断或版本")
    if any(form.get(k)!=template[k] for k in ("版本","说明")) or not isinstance(form["逐问"],dict) or not template["逐问"] or set(form["逐问"])!=set(template["逐问"]):
        raise Stop("待核题位或版本已改变，重新取得局部裁定单")
    role=evidence.who(form,"角色")
    person=str(form.get("审校人","")).strip()
    if role=="同一会话" or len(person)<2 or re.search("同一会话|自动|系统|待定|未知|代签|^None$",person):
        raise Stop("须据实标明教师或独立审校者，原会话不得自批")
    if form["来源"] not in ("教师","同源","同源性未核","自报不同模型") or (form["来源"]=="教师")!=(role=="教师"):
        raise Stop("如实填来源，教师、同源、同源性未核或自报不同模型")
    if prototype(t) and not authority(t): raise Stop("未授权使用审定原型，不能下调原创要求")
    fail=[]
    for code,orig in template["逐问"].items():
        row=form["逐问"][code]
        if not isinstance(row,dict) or set(row)!=set(orig) or any(row[k]!=v for k,v in orig.items() if k not in ("核查原句","裁定依据","决定","审定原型及授权依据")):
            raise Stop(code+" 原始作答和对照依据不能更改")
        if "等价解或判分争议" in orig["原因"] and role!="教师": raise Stop(code+" 判分争议须由教师裁定")
        if prototype(t) and not evidence.valid(row["审定原型及授权依据"],10): raise Stop(code+" 缺原型和授权依据")
        text=T.norm(row["核查原句"])
        from .trial import clean
        if len(text)<4 or text not in T.norm(clean(doc.item(spec[code]["题号"]).text)): raise Stop(code+" 核查原句须摘自该题学生可见的材料")
        if not evidence.valid(row["裁定依据"],10) or row["决定"] not in ("保留","退修"): raise Stop(code+" 须有明确决定和具体理由")
        if row["决定"]=="退修": fail.append(code+" 审校退修。"+row["裁定依据"])
    return fail


def submit(t,doc):
    from . import trial
    spec=trial.targets(t,doc)
    template=requests(t,doc,spec)
    name=path(template)
    if t.get(NAME,{}).get("版本")==template["版本"]: raise Stop("已登记，不能改写旧决定")
    form=load_json(t.path(name))
    validate(t,doc,template,form,spec)
    if t.get(NAME): t.setdefault("裁定历史",[]).append(t.pop(NAME))
    t[NAME]={"版本":template["版本"],"文件":name,"指纹":digest(t.path(name)),"角色":form["角色"],"来源":form["来源"],
             "审校人":form["审校人"],"题位":list(form["逐问"]),"时间":now()}
    t["状态"]="进行中"
    t.save()


def gate(t,doc,spec):
    template=requests(t,doc,spec)
    if not template["逐问"]: return None
    if prototype(t) and not authority(t): return "待人工","D 档没有改编授权，不能以改编代原创，保留待核稿",[],[]
    record=t.get(NAME,{})
    if record.get("版本")!=template["版本"]:
        return "待人工","以下题位须另核 "+"、".join(template["逐问"])+"。运行 resolve 取得局部裁定单",[],[]
    name=path(template)
    if record.get("文件")!=name or not record.get("指纹") or record["指纹"]!=digest(t.path(name)): return "已失效","局部裁定原文有变",[],[]
    form=load_json(t.path(name))
    fail=validate(t,doc,template,form,spec)
    if any(record[k]!=form[k] for k in ("审校人","来源","角色")) or record["题位"]!=list(form["逐问"]): raise Stop("裁定登记人与原始记录不符")
    if fail: return "未通过","裁定需改稿并重新核实",fail,[]
    return "通过",f"{len(spec)} 个采分点已核，局部裁定 "+"、".join(record["题位"])+"。"+record["角色"]+"（转录）",[],[]
