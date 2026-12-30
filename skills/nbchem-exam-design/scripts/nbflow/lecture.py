"""讲评只核对能从输入表算出的结论。输出只含汇总，不能据错选推定某位学生的心理。"""
import math
import re

from .store import Stop,load_json,digest

NUMBER=r"(-?\d+(?:\.\d+)?%?)"
QUERY=r"(?:整卷难度|得分率|区分度|均分|平均(?:分|成绩)?(?:为|是)?\d|[高低]分组|人选[A-D])"


def _matches(literal,value,count=False):
    if value is None or not math.isfinite(value): return False
    text=literal.rstrip("%")
    percentage=text!=literal
    scale=100 if percentage else 1
    dec=len(text.partition(".")[2])
    if count: return not percentage and float(text)==value
    return abs(float(text)-scale*value)<=(.5*10**(-dec) if dec or percentage else 0)+1e-10


def _item(summary,number):
    for label,row in summary["逐题"].items():
        if re.fullmatch(r"(?:第|Q)?0*"+str(int(number))+r"(?:题|小题)?",label,re.I): return row


def compare(summary,text):
    bad=[]
    manual=[]
    checks=0
    def check(word,what,expected,count=False):
        nonlocal checks
        checks+=1
        if not _matches(word,expected,count):
            reason="边界同分导致重叠，不应报告数值" if expected is None else f"复算为 {expected:.6g}"
            bad.append(f"{what} 写成 {word}，{reason}")
    def one(number,label,word,sub=""):
        row=_item(summary,number)
        if not row or label not in row:
            manual.append(f"作答表没有能与第 {number} 题{label}唯一对应的列")
            return
        expected=row[label][sub] if sub else row[label]
        check(word,f"第 {number} 题{label} {sub}".strip(),expected,label in ("空答","选项人数"))
    patterns={"整卷难度":"整卷难度(?:系数)?","均分":"(?:平均分?|均分|平均成绩)(?=(?:为|是|[:：])?[0-9.]+分)","满分":r"(?<!题)(?<!列)(?<!问)(?<!空)满分(?=[为是：:]?[\d.]+分)","高分组":"高分组(?:人数)?","低分组":"低分组(?:人数)?"}
    for label,prefix in patterns.items():
        for m in re.finditer(prefix+r"(?:为|是|[:：])?"+NUMBER,text):
            if label=="满分" and re.search(r"第\d+题.{0,6}$",text[:m.start()]): continue
            check(m[1],label,summary[label],label.endswith("组"))
    for m in re.finditer(r"高低分组各(?:有)?(\d+)人",text):
        for g in ("高分组","低分组"): check(m[1],g,summary[g],True)
    for m in re.finditer(r"(?:本次|共|使用|样本量|样本|考生)(?:使用|为|共)?(\d+)(?:份(?:模拟)?(?:答卷|作答)|名考生|人(?:作答|参加))",text):
        check(m[1],"考生人数",summary["人数"],True)
    for m in re.finditer(r"第(\d+)题的?(得分率|区分度|满分)(?:为|是|[:：])?"+NUMBER,text):
        one(m[1],m[2],m[3])
    for m in re.finditer(r"第(\d+(?:[、,，]\d+)+)题的?(得分率|区分度|满分)分别(?:为|是|[:：])?([0-9.、,，%\-]+)",text):
        nos=re.split("[、,，]",m[1])
        values=re.findall(NUMBER,m[3])
        if len(nos)!=len(values): bad.append(m[2]+"的数量与题号不符")
        else:
            for no,value in zip(nos,values): one(no,m[2],value)
    for m in re.finditer(r"第(\d+)题([^。；;\n第]{0,70})",text):
        for n,a in re.findall(r"(\d+)人(?:选|选择)([A-D])",m[2]): one(m[1],"选项人数",n,a)
        for a,n in re.findall(r"选(?:择)?([A-D])(?:的|有|为|共)?(\d+)人",m[2]): one(m[1],"选项人数",n,a)
        for n in re.findall(r"空答(?:为|有)?(\d+)人",m[2]): one(m[1],"空答",n)
    return bad,manual,checks


def check(t,raw):
    import item_stats
    text=re.sub(r"[ \t　*]","",raw).replace("％","%").replace("−","-")
    sources=[x for x in t.files("附件/*") if x.lower().endswith((".csv",".xlsx",".xlsm"))]
    if not sources:
        if re.search(QUERY,text) and not re.search("无作答|未提供|假设|举例|示例|模拟|没有实测|不报(?:告)?区分度",text):
            return [],["未找到原始作答表，不能确认班级实测数据"],"请核实讲评的数据来源"
        return [],[],"无可复算的作答表，未作实测结论核验"
    settings={}
    if t.files("计分.json"):
        settings=load_json(t.path("计分.json"))
        if not isinstance(settings,dict): raise Stop("计分.json 应含答案、满分等字段")
    if settings.get("表"):
        sources=[n for n in sources if n==settings["表"] or n[3:]==settings["表"]]
    if len(sources)!=1: return [],["请在计分.json 指定唯一的作答表"],"作答来源待核"
    name=sources[0]
    if name in t.get("原始附件",{}) and digest(t.path(name))!=t["原始附件"][name]:
        return ["作答表已经改变，请从原始附件恢复后复算"],[],"作答表已改动"
    key=re.search(r"答案(?:依次|分别|顺序)?(?:是|为|[:：])([A-D](?:[、,，]?[A-D])*)",text)
    each=re.search(r"每(?:小)?题(?:为|计)?(\d+(?:\.\d+)?)分",text)
    answer=settings.get("答案",key[1] if key else "")
    mark=settings.get("每题",each[1] if each else None)
    full=settings.get("满分","")
    if isinstance(answer,list): answer=",".join(map(str,answer))
    if isinstance(full,list): full=",".join(map(str,full))
    if key and re.sub(r"[-、,，\s]","",str(answer).upper())!=re.sub(r"[、,，]","",key[1]):
        return ["讲评答案顺序和计分.json不相符"],[],"答案表待核"
    if not (mark or full):
        return [],["按列给出答案和满分，或补齐计分.json 再复算"],"计分口径待核"
    try:
        heads,students=item_stats.table(t.path(name))
        summary=item_stats.summarize(heads,students,str(answer),str(full),float(mark or 3))
    except (SystemExit,ImportError) as exc: return [],["本机暂不能读取作答表，请另存为 CSV 核实"],"读取作答受限"
    except (OSError,ValueError,TypeError) as exc: return ["无法复算作答表。"+str(exc)[:160]],[],"计分口径不清"
    bad,manual,count=compare(summary,text)
    if each and any(abs(v["满分"]-float(each[1]))>1e-9 for v in summary["逐题"].values()):
        bad.append("每题分值与各列计分上限不符")
    caps=str(full).replace("，",",").split(",")
    if any((i>=len(caps) or caps[i].strip() in ("","-")) and ("答案" not in v or not mark) for i,v in enumerate(summary["逐题"].values())):
        manual.append("有得分列未指定满分，不能用该列最高分确认实测难度")
    if count==0 and re.search(QUERY,text): manual.append("未有唯一可核对的讲评数字，请注明题号、计分口径和统计值")
    note=f"按作答表复算 {summary['人数']} 人、{len(summary['逐题'])} 题，可定位 {count} 项，边界同分全部纳入"
    return list(dict.fromkeys(bad)),list(dict.fromkeys(manual)),note
