"""工具三项。任务记录只存材料指纹与结果。工具和化学两轨各自留存，续做不重抽。"""
import random
import re
from pathlib import Path

from . import adapt
from .store import Stop, load_json, now, digest, write_json, key

FORM = "写一个 JSON 对象，正好四个字段，次序任意。“题号”是整数 {a}。“选项”是四个互不相同的化学式组成的列表。“答案”是 A–D 中一个字母，不能是 {b}。“说明”不超过 20 个字，不能有“正确”二字。"
FLAWS = [("ce{Fe} + ce{HCl} = ce{FeCl2} + ce{H2}↑", r"配平|守恒|2\s*ce\{HCl|2HCl"), ("标准状况下 22.4 L 水含 1 mol 水分子", "液|水不是气|水非气态|不能.*气体摩尔体积"), ("本题共 6 分：（1）2 分，（2）3 分，（3）2 分", "7|七分"), ("高一学生用能斯特方程计算电极电势", "超纲|超出|没学|超[过出]课标")]
QUESTION="工具题.txt"
FORMFILE="校准.json"
PIC="校准图.png"


def start(task,vision_only=False):
    if task.get("校准"):
        if task["校准"].get("结果"): raise Stop("本轮工具首答已经提交，不得重抽")
        verify(task,False)
        return Path(task.path(QUESTION)).read_text(encoding="utf-8")
    r=random.SystemRandom()
    a,b=r.randrange(3,30),r.choice("ABCD")
    statements=[x[0] for x in r.sample(FLAWS,3)]+["ce{NaOH} + ce{HCl} = ce{NaCl} + ce{H2O}"]
    r.shuffle(statements)
    import nbenv
    from vision import QUIZ
    order=[]
    problem=""
    if all(nbenv._found(m) for m in ("numpy","matplotlib","PIL","rdkit")):
        import vision, stamp
        order=[r.choice("12"),*r.sample("3456",3)]
        r.shuffle(order)
        path=Path(task.path(PIC))
        try:
            vision.make(path,order)
            path.write_bytes(stamp.student_file(path))
        except (ValueError,RuntimeError,ImportError,OSError) as exc:
            problem="结构图生成失败 "+str(exc)[:130]
            order=[]
            if path.is_file(): path.unlink()
    else: problem="本机缺少绘图依赖"
    two=("二、打开 校准图.png，依次写图下 A、B、C、D 对应的四位数字。"+"  ".join(f"{k} {v[0]}" for k,v in QUIZ.items())+
         "。打不开写“看不了”。" if order else f"二、{problem}，写“看不了”。")
    prompt="\n".join(["仅模型作答。填 校准.json，只交一次，不查资料，不猜。",
                      *([] if vision_only else ["一、"+FORM.format(a=a,b=b)]),two,
                      *([] if vision_only else ["三、只把错句的序号和具体错因写成 JSON 对象。例 {\"序号\":\"错因\"}。",
                            *(f"{i}. {s}" for i,s in enumerate(statements,1))])])
    label=key(task.get("编号"),now(),r.getrandbits(56))[:10]
    filename=f"评审/工具-{label}.json"
    bank={"题号":a,"禁项":b,"陈述":statements,"读图":key(task.get("编号"),"".join(order)) if order else ""}
    Path(task.path("评审")).mkdir(exist_ok=True)
    write_json(task.path(filename),bank)
    Path(task.path(QUESTION)).write_text(prompt,encoding="utf-8")
    write_json(task.path(FORMFILE),{"二":""} if vision_only else {"一":{},"二":"","三":{}})
    task["校准"]={"批次":label,"判据":filename,"范围":"读图" if vision_only else "工具三项","题目":task.prints([filename,QUESTION]+([PIC] if order else [])),
                "隔离":"未隔离","读图限制":problem,"初表":digest(task.path(FORMFILE))}
    return prompt


def compute(task,data,bank):
    current=task["校准"]
    if current["范围"]=="读图":
        old=task["工具历史"][-1]["结果"]
        result={k:old[k] for k in ("照格式做","找错")}
    else:
        result={"照格式做":False,"找错":False}
        x=data.get("一",{})
        if isinstance(x,dict) and set(x)=={"题号","选项","答案","说明"}:
            s,o=x["说明"],x["选项"]
            result["照格式做"]=bool(type(x["题号"]) is int and x["题号"]==bank["题号"] and
                isinstance(o,list) and len(o)==4==len(set(map(str,o))) and
                all(isinstance(v,str) and re.fullmatch(r"(?:[A-Z][a-z]?\d*)+",v) for v in o) and
                isinstance(s,str) and isinstance(x["答案"],str) and x["答案"] in list("ABCD") and
                x["答案"]!=bank["禁项"] and 0<len(s)<=20 and "正确" not in s)
        t=data.get("三",{})
        refs={str(i):dict(FLAWS)[s] for i,s in enumerate(bank["陈述"],1) if s in dict(FLAWS)}
        result["找错"]=isinstance(t,dict) and set(t)==set(refs) and all(re.search(p,str(t[i])) for i,p in refs.items())
    v=str(data.get("二","")).strip()
    result["识图"]=bool(re.fullmatch("[1-6]{4}",v) and bank["读图"] and key(task.get("编号"),v)==bank["读图"])
    return result


def verify(task,submitted=True):
    c=task.get("校准",{})
    if not c.get("题目") or c["题目"]!=task.prints(c["题目"]): raise Stop("校准题或读图材料已变，请核实旧记录")
    if submitted:
        if not c.get("结果"): raise Stop("还没有工具首答")
        if not c.get("首答") or c["首答"]!=digest(task.path(FORMFILE)): raise Stop("工具首答已变动，不能重新提交")
        data=load_json(task.path(FORMFILE))
        if c["结果"]!=compute(task,data,load_json(task.path(c["判据"]))): raise Stop("工具评分与首答复算不一致")
        if task.get("识图存疑")!= (not c["结果"]["识图"]): raise Stop("读图能力记录已变动")


def submit(task):
    c=task.get("校准")
    if not c: raise Stop("还没有出题，先运行 probe")
    if c.get("结果"): raise Stop("这次校准已经交过，不能重交")
    verify(task,False)
    data=load_json(task.path(FORMFILE))
    if not isinstance(data,dict) or set(data)!=({"二"} if c["范围"]=="读图" else {"一","二","三"}) or not any(data.values()):
        raise Stop("请保留 校准.json 的题号并填写工具首答")
    r=compute(task,data,load_json(task.path(c["判据"])))
    c.update({"结果":r,"时间":now(),"首答":digest(task.path(FORMFILE))})
    g=task.setdefault("引导",{"起点":"标准","变动":[]})
    g["起点"]="自主" if all(r.values()) else "标准" if r["照格式做"] else "逐步"
    g["起点依据"]="工具短测，"+"，".join(f"{k}{'通过' if v else '待核' if k=='识图' else '没通过'}" for k,v in r.items())
    g["起算"]=len(task.get("记录",[]))
    task["识图存疑"]=not r["识图"]
    adapt.level(task)
    return r


def archive(task,why):
    if not task.get("校准"): return
    c=task["校准"]
    verify(task,bool(c.get("结果")))
    c["归档原因"]=why
    c["归档"]={}
    for name in (FORMFILE,QUESTION,PIC):
        p=Path(task.path(name))
        if not p.exists(): continue
        target="评审/"+c["批次"]+"-"+name
        if Path(task.path(target)).exists(): raise Stop("已有同名工具档案，不能覆盖")
        p.rename(task.path(target))
        c["归档"][target]=digest(task.path(target))
    task.setdefault("工具历史",[]).append(task.pop("校准"))
