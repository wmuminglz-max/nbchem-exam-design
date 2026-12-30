"""按任务抽样，锁定首答，发放条件变更，复算教师侧证据。所有读写均在本地。"""
from pathlib import Path
import re
import secrets

from . import adapt, micro, probe
from .store import Stop, digest, key, load_json, now, write_json

NAME="命题短测"
REASONS=("切换模型","推理配置改变","会话无法续接","读图权限改变","已见材料","反例复测")
INSTRUCTION=("只填各题的“回答”，把“提交”改为 true 后运行 next。"
             "候选集合用编号串或列表，顺序不限。成组的数用列表并保留顺序，分数可写 a/b。"
             "不查判据，不报分。未答保留 null，交卷后不能重写。")


def needed(t):
    if t.get("仅排版") or t.get("任务") in ("配图","讲评","解析","审题"): return False
    if t.get("任务") in ("命题","专题","组卷","文献改题"): return True
    text=t.get("原话","")+" "+" ".join(str(x["原话"]) for x in t.get("约束",[]) if x.get("后加") and not x.get("撤销"))
    import intake
    return t.get("任务")=="改题" and bool(re.search("重构|重编|重写(?:整|题|全部)|实质改编|大改|提高难度|拔高|改编为|改编成|变式|"+intake.NEW_ACTION,intake.positive_actions(text)))


def paths(batch,step):
    return f"短测/{batch['批次']}-{step}.json"


def form(batch,step,body):
    return {"题库":micro.BANK,"批次":batch["批次"],"轮次":step,"说明":INSTRUCTION,"提交":False,"题目":body}


def _save(t,b,step,body):
    file=paths(b,step)
    if Path(t.path(file)).exists(): raise Stop("短测文件已经存在，请核对批次，不能覆盖")
    write_json(t.path(file),form(b,step,body))
    b["当前"]=step


def _generate(t,b):
    name=b["判据"]
    if b.get("判据指纹")!=digest(t.path(name)): raise Stop("评分依据被改动或缺失")
    spec=load_json(t.path(name))
    if b["题库"]!=micro.BANK or b["题库"]!=spec["题库"] or spec["类别"]!=b["类别"]: raise Stop("题库或类别有变化，旧成绩仅作历史记录")
    first,second,rubric=micro.generate(spec["种子"],b["类别"])
    if spec["规则"]!=rubric or key(first,second,rubric)!=b["材料"]: raise Stop("题目或评分规则无法复算")
    return first,second,rubric


def start(t,reason="新任务",which=micro.CODES,*,original=None):
    if t.get(NAME): raise Stop("此任务已有命题短测，沿用同批次。不能重抽")
    if t.get("状态")=="待回答": raise Stop("先确认需求再安排短测",3)
    label=secrets.token_hex(5)
    which=list(which)
    history=t.get("短测历史",[])
    for _ in range(32):
        seed=secrets.token_hex(16)
        first,second,rubric=micro.generate(seed,which)
        # 后续专项必须真的含有一条不成立的参考结论。
        if reason=="反例复测" and rubric["⑥"][0]["采信"]!="否": continue
        if any(x["材料"]==key(first,second,rubric) for x in history): continue
        if reason=="反例复测" and original:
            previous=_generate(t,original)[0]["⑥"]
            if first["⑥"]==previous: continue
        materials=t.get("原话","")
        for n in t.files("原稿.md","原稿.txt","试题.md"):
            materials+=Path(t.path(n)).read_text(encoding="utf-8-sig",errors="replace")
        if any(x["材料"][:26] in materials for x in first.values()): continue
        if history:
            prior,_,_=_generate(t,history[-1])
            if any(prior.get(k)==v for k,v in first.items()): continue
        break
    else: raise Stop("未找到与正式材料及上轮分离的变式，保留待测")
    for folder in ("评审","短测"): Path(t.path(folder)).mkdir(exist_ok=True)
    name=f"评审/化学-{label}.json"
    write_json(t.path(name),{"题库":micro.BANK,"种子":seed,"类别":which,"规则":rubric})
    b={"批次":label,"类别":which,"题库":micro.BANK,"原因":reason,"时间":now(),"判据":name,"判据指纹":digest(t.path(name)),
       "材料":key(first,second,rubric),"隔离":"未隔离","已交":{}}
    t[NAME]=b
    _save(t,b,"首答",first)
    return b


def _answers(t,b,step,body,sealed):
    file=paths(b,step)
    actual=digest(t.path(file))
    if sealed and actual!=b.get("已交",{}).get(step,{}).get("文件"):
        raise Stop(step+"材料或已锁定的回答有改动，不能重交")
    obj=load_json(t.path(file))
    fresh=form(b,step,body)
    if not isinstance(obj,dict) or set(obj)!=set(fresh) or not isinstance(obj.get("题目"),dict) or set(obj["题目"])!=set(body):
        raise Stop("保留短测模板的全部字段，不接受分数、等级或其他自评")
    out={}
    for k,query in body.items():
        row=obj["题目"][k]
        if not isinstance(row,dict) or not isinstance(row.get("回答"),dict) or not set(row["回答"])<=set(query["回答"]):
            raise Stop(k+" 仅按给定格式作答。未答可填 null")
        out[k]=row["回答"]
        fresh["题目"][k]["回答"]=out[k]
    fresh["提交"]=obj["提交"]
    if obj!=fresh or type(obj["提交"]) is not bool: raise Stop("题目、批次或提交标记被改写。只填写回答和布尔值提交")
    if sealed and not obj["提交"]: raise Stop("已交卷的提交标记已变动")
    return out if obj["提交"] else None


def _verify(t,b):
    if b.get("隔离")!="未隔离": raise Stop("本地可读评分依据，不能改成已隔离")
    first,second,rubric=_generate(t,b)
    locked=b["已交"]
    if b.get("当前") not in ("首答","待发变式","变式","完成"): raise Stop("短测阶段不符")
    if set(locked)-{"首答","变式"}: raise Stop("短测存在未知轮次")
    if b["当前"]=="首答" and locked or b["当前"] in ("待发变式","变式") and set(locked)!={"首答"}: raise Stop("不允许回退或跳过首答")
    if "变式" in locked and "首答" not in locked: raise Stop("不能先做条件变式")
    if "首答" not in locked and Path(t.path(paths(b,"变式"))).exists(): raise Stop("首答提交前已存在变式文件，未能确认顺序")
    a=_answers(t,b,"首答",first,"首答" in locked)
    z=_answers(t,b,"变式",second,"变式" in locked) if "首答" in locked and b["当前"]!="待发变式" else None
    if "变式" in locked and locked["变式"].get("前序")!=key(locked["首答"]): raise Stop("变式没有绑定本次首答")
    if b.get("当前")=="完成":
        if b.get("未送达"):
            if locked or a is not None or b.get("缺测记录")!=digest(t.path(paths(b,"首答"))): raise Stop("待测记录与实际提交不一致")
            result={k:{"已得":0,"待测":4,"证据":[]} for k in b["类别"]}
        elif set(locked)=={"首答","变式"}:
            result=micro.grade(a,z,rubric)
        else: raise Stop("上次结果缺少首答或条件变式")
        if b.get("分项")!=result or b.get("建议")!=adapt.policy(result): raise Stop("化学评分与原答、未隔离策略不一致")
    return a,z,second,rubric


def _complete(b,rows):
    b.update({"分项":rows,"建议":adapt.policy(rows),"当前":"完成","完成时间":now()})


def advance(t):
    """写入口只由 next 或显式短测调用。空串表示可继续，非空返回当前待办。"""
    if not needed(t) and NAME not in t: return ""
    if NAME not in t: start(t)
    b=t[NAME]
    pending=[]
    if needed(t):
        if not t.get("校准"): probe.start(t)
        c=t["校准"]
        if not c.get("结果"):
            if c["初表"]!=digest(t.path(probe.FORMFILE)):
                probe.submit(t)
                t.save()
            else:
                pending.append("先读工具题.txt，填校准.json（若有校准图须打开）。")
        if c.get("结果"): probe.verify(t)
    a,z,second,rubric=_verify(t,b)
    if b["当前"]=="首答" and a is not None:
        b["已交"]["首答"]={"文件":digest(t.path(paths(b,"首答"))),"时间":now()}
        b["当前"]="待发变式"
        t.save()  # 落盘后才写出变式；中断可从同一批次恢复。
    if b["当前"]=="待发变式":
        if Path(t.path(paths(b,"变式"))).exists():
            if load_json(t.path(paths(b,"变式")))!=form(b,"变式",second): raise Stop("发现未登记的变式回答，请核查锁定顺序")
            b["当前"]="变式"
        else: _save(t,b,"变式",second)
    elif b["当前"]=="变式" and z is not None:
        b["已交"]["变式"]={"文件":digest(t.path(paths(b,"变式"))),"前序":key(b["已交"]["首答"]),"时间":now()}
        _complete(b,micro.grade(a,z,rubric))
        t.save()
    if b["当前"]!="完成": pending.append("填写 "+paths(b,b["当前"])+"。"+INSTRUCTION)
    if pending:
        t.save()
        return "模型完成短测，教师不用作答。不要读取评审目录。\n"+"\n".join(pending)
    return ""


def change(t,reason,detail):
    if reason not in REASONS or not detail or len(detail.strip())<6: raise Stop("复测需记录真实变化及其依据，不能为提分重抽")
    if reason=="读图权限改变":
        if not t.get("校准",{}).get("结果"): raise Stop("没有已完成的工具测验")
        probe.archive(t,reason+" "+detail)
        probe.start(t,vision_only=True)
        t.save()
        return
    b=t.get(NAME)
    if not b: raise Stop("没有可供保留的旧批次")
    _verify(t,b)
    if reason=="已见材料" and (b["已交"] or b["当前"]!="首答" or b["原因"]=="已见材料" or any(x.get("归档原因")=="已见材料" for x in t.get("短测历史",[])) or _verify(t,b)[0] is not None):
        raise Stop("已提交或已更换过见过的题，不能重抽")
    if reason=="反例复测" and (not adapt.current(t).get("须独立复核") or b["类别"]==["⑥"]): raise Stop("本次无可复测的漏检，或已复测过")
    if reason=="反例复测":
        if t.get("反例复测"): raise Stop("反例复测只允许一次，保留原首测成绩")
        proxy=t.pop(NAME)
        try:
            start(t,reason,("⑥",),original=proxy)
            t["反例复测"]=t[NAME]
            t["反例复测"]["依据"]=detail
        finally: t[NAME]=proxy
    else:
        if reason!="已见材料": probe.archive(t,reason+" "+detail)
        b["归档原因"]=reason
        b["依据"]=detail
        b["旧引导记录"]=t.pop("逐题表现",[])
        t.setdefault("短测历史",[]).append(t.pop(NAME))
        start(t,reason,b["类别"])
        t.pop("反例复测",None)
    t.save()


def unavailable(t,why):
    b=t.get(NAME)
    if not b or b["已交"] or b["当前"]!="首答" or len(why.strip())<6: raise Stop("仅在首答前、材料确实未送达时记录具体原因")
    if _verify(t,b)[0] is not None: raise Stop("已交卷不能改称缺测")
    b["未送达"]=why
    b["缺测记录"]=digest(t.path(paths(b,"首答")))
    _complete(b,{k:{"已得":0,"待测":4,"证据":[]} for k in b["类别"]})
    t.save()


def retest(t):
    b=t.get("反例复测")
    if not b: return ""
    a,z,second,rubric=_verify(t,b)
    if b["当前"]=="首答" and a is not None:
        b["已交"]["首答"]={"文件":digest(t.path(paths(b,"首答"))),"时间":now()}
        b["当前"]="待发变式"
        t.save()
    if b["当前"]=="待发变式":
        if Path(t.path(paths(b,"变式"))).exists():
            if load_json(t.path(paths(b,"变式")))!=form(b,"变式",second): raise Stop("专项变式未按锁定顺序填写")
            b["当前"]="变式"
        else: _save(t,b,"变式",second)
        t.save()
    elif b["当前"]=="变式" and z is not None:
        b["已交"]["变式"]={"文件":digest(t.path(paths(b,"变式"))),"前序":key(b["已交"]["首答"]),"时间":now()}
        _complete(b,micro.grade(a,z,rubric))
        t.save()
    if b["当前"]!="完成": return "反例专项，原成绩不变。请填 "+paths(b,b["当前"])
    return ""


def requires_independent(t):
    needed_again=adapt.current(t).get("须独立复核",False)
    # 本地未隔离的成绩不能替代独立审校。
    return needed_again


def describe(t):
    b=t.get(NAME,{})
    info=b.get("建议")
    if not info: return "命题短测"+("未完成" if b or needed(t) else "不适用")
    section="、".join(f"{k} {v['已得']}/4" if not v.get("待测") else k+" 待测" for k,v in b["分项"].items())
    level=info["起始"]
    scale=""
    if "百分区间" in info:
        lo,hi=info["百分区间"]
        number=f"{lo:g}%" if lo==hi else f"{lo:g}% 至 {hi:g}%"
        scale=f"已得 {info['已得']}/24，未得 {info['未得']}，待核 {info['待核']}，待测 {info['待测']}，{number}。"
    counter=b["分项"].get("⑥",{}).get("反例")
    return (f"批次 {b['批次']}，{section}。{scale}试算{info['试算']}，本地未隔离，按 {level} 引导。"+adapt.STRATEGY[level]+
            ("。反例为"+counter if counter else "")+
            ("。合格对照误退 "+",".join(info["误退"]) if info["误退"] else "")+
            ("。⑥ 漏检，关键审题须独立复核" if requires_independent(t) else "")+
            ("。已记录反例复测，未隔离，不代替关键复核" if t.get("反例复测",{}).get("当前")=="完成" else ""))


def gate(t):
    b=t.get(NAME)
    if not needed(t) and not b and not t.get("校准"): return "不适用","此类任务不做整套短测",[],[]
    if needed(t) and not b: return "未执行","尚未安排六类短测，请运行 next",[],[]
    try:
        if needed(t) or t.get("校准"):
            if not t.get("校准",{}).get("结果"):
                if t.get("校准"): probe.verify(t,False)
                return "未执行","等待工具首答",[],[]
            probe.verify(t)
        if adapt.validate_history(t): raise Stop(adapt.validate_history(t))
        for old in t.get("短测历史",[]):
            _verify(t,old)
            if adapt.validate_history({NAME:old,"逐题表现":old.get("旧引导记录",[])}): raise Stop("旧批次调档记录不符")
        for c in t.get("工具历史",[]):
            if not c.get("归档") or c["归档"]!=t.prints(c["归档"]) or not c.get("判据") or c["题目"].get(c["判据"])!=digest(t.path(c["判据"])):
                raise Stop("历史工具材料有改动")
        if b:
            _verify(t,b)
            if needed(t) and b["类别"]!=list(micro.CODES): raise Stop("专项不能代替六项短测")
            if b["当前"]!="完成": return "未执行","待交"+b["当前"],[],[]
            if t.get("反例复测"):
                _verify(t,t["反例复测"])
                if t["反例复测"]["当前"]!="完成": return "未执行","反例复测尚未完成",[],[]
            if b.get("未送达"): return "待人工","短测待测，"+b["未送达"],[],[]
    except Stop as e: return "已失效",str(e),[str(e)],[]
    return "通过",describe(t),[],[]
