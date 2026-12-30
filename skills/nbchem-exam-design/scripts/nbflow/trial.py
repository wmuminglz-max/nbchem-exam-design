"""按采分点构造遮材题面，先交判断，再给完整学生题，最后核对推理、反例和跨问提示。"""
import re
from pathlib import Path

from . import adapt, blind, checks, evidence, fusion, reasoning, text as T, workshop
from .store import instructions, Stop, digest, key, load_json, now, write_json

PHASES=("目标","遮材","核问")
VERDICTS=("成立","多解","无解","条件缺失","泄答","可绕过","证据不足","争议")
DEFECTS={"情境脱节":"所有选项围绕相同对象重写，逐项复查关联","选项形式":"统一备选项的表达形式，再核正确集合","多解":"列第二个解，补最少区分条件再验","无解":"检查题给条件与正确集合，修复后重做",
         "条件缺失":"给出两种相容情形，补足必要信息或改成评价设问","泄答":"去掉给出结论的原句，再核对所有关联问",
         "可绕过":"让选项和问题共同依赖标定的证据，再遮一次"}
GOALS=("基础","读图","推理","评价证据","开放","融合","反推","拔高")


def enabled(t):
    return t.get("任务") in ("命题","改题","专题","组卷","文献改题") and not t.get("仅排版")


def clean(raw):
    body=checks._edition(raw)
    body=re.sub(r"(?m)^%space.*$", "", body)
    body=re.sub(r"(?s)<!--.*?-->", "",body)
    return re.sub(r"⟦\d+⟧","▲",body)


def _meta(t):
    if not t.files("设计.json"): return {}
    card=load_json(t.path("设计.json"))
    return {str(q["题号"]):q for q in card.get("题",[])}


def targets(t,doc):
    """全部选择题及逐问包括基础题。只有明确基础辨认可不遮；读图以采分点为单位。"""
    card=_meta(t)
    spec={}
    asked={str(c.get("位置")) for c in t.get("约束",[]) if not c.get("撤销") and c.get("类")=="题图位置" and c["值"]=="读图"}
    for code,n,ans in blind.keys(doc):
        it=doc.item(n)
        base=card.get(n,{})
        no=code[len(n):]
        part=re.match(r"（(\d+)）",no)
        u=next((s for s in base.get("设问",[]) if T.label(str(s.get("问","")))[1]==no or part and T.label(str(s.get("问","")))[1]==part[0]),base)
        view=clean(it.text)
        focus=clean(it.parts.get(int(part[1]),it.text)) if part else view
        choices=T.Item(n,focus).options
        multi=bool(getattr(it,"multi",False) or T.multiple(focus) or "不定项" in focus)
        image=bool(T.IMG.search(view))
        compulsory=bool(u.get("必须看图") or u.get("用途")=="读图" or it.kind=="选择" and (n in asked or image and u.get("用途")!="基础") or
                        image and re.search(r"图\s*\d|图中|由图|读图|如图所示",focus))
        goal="读图" if compulsory else "评价证据" if reasoning.attribution(focus)=="评价" else "推理" if int(u.get("级别",1))>=3 or u.get("核心") else "基础"
        if u.get("用途") in GOALS and not compulsory: goal=u["用途"]
        spec[code]={"题号":n,"目标":goal,"要求遮挡":goal!="基础","需图":compulsory,"选项":list(choices),
                    "多选":multi,"类别":workshop.classes({**base,**u}),"原问":focus,"融合目标":u.get("用途")=="融合","材料":view}
        if u.get("用途")=="融合" and isinstance(u.get("撤后分歧"),dict):
            spec[code]["设计模块"]=list(u["撤后分歧"])
        fixed=T.choice_count(focus) or getattr(it,"fixed",None)
        limits=T.size_limits(focus)
        if limits is None: limits=getattr(it,"sizes",None)
        if choices and limits is not None:
            spec[code]["可选项数"]=[n for n in limits if 1<=n<=len(choices)]
            if not spec[code]["可选项数"] or T.letters(ans) and len(T.letters(ans)) not in spec[code]["可选项数"]:
                raise Stop(f"第 {code} 题明示的可选项数与选项或答案表冲突")
        if choices and fixed:
            spec[code]["应选数"]=fixed
            if T.letters(ans) and len(T.letters(ans))!=fixed:
                raise Stop(f"第 {code} 题明示应选 {fixed} 项，与答案表项数不符")
        if choices and len(T.letters(ans))>1 and not multi:
            raise Stop(f"第 {code} 题答案包含多项，须在题面说明多选，并写明漏选和错选规则")
    fusion.attach(t,spec,doc)
    risks=reasoning.risks(doc)
    for p in spec.values():
        p["风险"]=risks.pop(p["题号"],{})
    if risks: raise Stop("高风险题位未进入采分点表，请核对题号和答案表")
    for n in asked:
        if not any(info["需图"] and info["题号"]==n for info in spec.values()): raise Stop(f"教师指定第 {n} 题读图，至少要明确一个必须看图的采分点")
    return spec


def source(t,doc):
    # 同题共用材料、跨问提示、排版图和引用关系可能相连。未证明独立时保守重验整卷。
    return key(doc.src,t.prints(t.files("图/*.png","图/*.jpg","图/*.jpeg","图/*.json","设计.json","改动.json","原稿.*")),
               t.get("需求"),instructions(t),t.get("命题短测",{}).get("批次"),t.get("试作",{}).get("源"))


def _plan(t,spec):
    hard="相对拔高" in t.get("需求",{}).get("难度","")
    need=t.get("需求",{})
    rows={}
    for code,p in spec.items():
        value={"用途":p["目标"],"可见条件原句":"","自推关系":"","最短解法":"","采分点":"","遮去":["图"] if p["需图"] else []}
        if hard:
            value.update({"参照卷和题位":"","参照最短解":"","新增判断":"","预计分钟":None,"对标题":p["目标"]!="基础"})
        if need.get("融合") or need.get("主线"):
            value.update({"有机主线分":0,"融合分":0})
        if p.get("融合目标"):
            value["模块遮挡"]=fusion.automatic(p.get("模块",[]),p["材料"])
            value["用途"]="融合"
        if p.get("风险"): value["风险处理"]=reasoning.receipt(p["风险"])
        rows[code]=value
    return {"说明":"教师侧。每空单列。出现风险时先改题，确认误报才填误报、引文、对照原句及具体区分依据。待核不放行。用途写基础、读图、推理、反推、融合、评价证据、拔高或开放。遮去填数组，可写图、表格、数据或学生题面可精确定位的短句。非基础题至少遮一项，不能遮去设问或选项。融合题逐模块保留独立遮挡，材料可填图、表格或原句，多图多表按出现顺序填图#1或表格#2等。没有专属材料的知识步骤填禁用推理。按实际采分点记融合分，有机主线另记有机主线分。",
            "提交":False,"逐问":rows}


def _masked(it,remove):
    original=clean(it.text)
    if not isinstance(remove,list) or not all(isinstance(x,str) and x.strip() for x in remove): raise Stop("遮去必须是材料名称或原话组成的列表")
    if len(remove)!=len(set(remove)): raise Stop("不重复遮去相同材料")
    # 隐去图名、路径、不可见批注和教师版留空信息。选项中的图保留项号。
    selected=[]
    for line in original.splitlines():
        if re.match(r"^\s*[A-D]\s*[．.、]",line):
            selected.append(line)
            continue
        current=line
        for token in remove:
            if token=="图": continue
            if token=="表格" and current.strip().startswith("|"): current="〔表格已遮〕"
            elif token=="数据":
                prefix=T.ITEM.match(current) or T.SUB.match(current)
                idx=prefix.end() if prefix else 0
                score=re.match(r"\s*[（(]\s*\d+\s*分\s*[）)]",current[idx:])
                if score: idx+=score.end()
                tail=current[idx:]
                protected=[]
                def stash(match):
                    protected.append(match[0])
                    return "※"*len(protected)+"◆"
                tail=T.IMG.sub(stash,tail)
                tail=re.sub(r"ce\{(?:[^{}]|\{[^{}]*\})*\}|(?:[A-Z][a-z]?(?:_?\{?\d+\}?)?){1,}(?:\^\{?\d*[-+−]\}?)?|(?:图|表|第)\s*\d+",stash,tail)
                tail=re.sub(r"(?<![A-Za-z图第_])(?<!\d)[+-]?\d+(?:\.\d+)?(?:×10\^\{?[−+-]?\d+\}?)?(?!\d)", "〔数据已遮〕", tail)
                tail=re.sub("※+◆",lambda m:protected[len(m[0])-2] if len(m[0])-2<len(protected) else m[0],tail)
                current=current[:idx]+tail
            elif token not in ("表格","数据"):
                if "▲" in token or re.search(r"[？?]|下列|正确的是|写出|请回答|不正确的是|说明理由|!\[",token):
                    raise Stop("只遮材料，不能抹去设问、选项或整题")
                if token in current: current=current.replace(token,"〔条件已遮〕")
        selected.append(current)
    body="\n".join(selected)
    if "图" in remove and not T.IMG.search(original): raise Stop("题面中找不到要遮去的图")
    if "表格" in remove and "〔表格已遮〕" not in body: raise Stop("题面中找不到表格")
    if "数据" in remove and "〔数据已遮〕" not in body: raise Stop("题面中找不到可遮去的数据")
    for token in remove:
        if token in ("数据","表格","图"): continue
        if token not in original or token in body and not any(token in x for x in it.options.values()):
            raise Stop("找不到可以单独遮去的条件原句 “"+token[:28]+"”")
        if all(token not in line or re.match(r"^\s*[A-D][．.、]",line) for line in original.splitlines()): raise Stop("不能把选项本身当作待遮材料")
    if "图" in remove: body=T.IMG.sub("〔图已遮〕",body)
    if body.strip()==original.strip() and remove: raise Stop("材料没有实际遮掉")
    if not re.search("▲|选|是|[？?]|[A-D][．.、]|写|说明|证明|画|理由|设计",body): raise Stop("遮材后找不到可回答的设问")
    return body


def _points(doc):
    out={}
    for k,n,a in blind.keys(doc):
        it=doc.item(n)
        if it.kind=="选择": out[k]=it.score or 0
        else:
            label=k[len(n):].split("第")[0]
            related=[r["score"] or 0 for r in doc.rows if r["no"]==n and r["label"]==label]
            idx=re.search(r"第(\d+)空$",k)
            if idx:
                i=int(idx[1])-1
                out[k]=related[i] if i<len(related) else 0
            elif sum(x["label"]==label for x in it.blanks)>1:
                out[k]=related[0] if related else 0
            else: out[k]=sum(related)
    return out


def _organic_basis(it,row):
    """主线分须落在有机判断本身。题面或图有机、只列通用算式时，请补具体采分动作。"""
    marker=r"官能团|碳链|碳骨架|手性|芳香|芳环|碳碳|苯|醇|酚|醛|酮|酸酐|羧|酯|醚|氨基|氨基酸|酰胺|羟|羰|烃|烷|烯|炔|取代|加成|消去|聚合|缩聚|水解|异构|共面|键线|有机物|COO[HCR]|C[H₂₃23]"
    material=clean(it.text)
    point=str(row.get("采分点",""))
    reasoning=str(row.get("自推关系",""))+" "+str(row.get("最短解法",""))
    return bool((T.IMG.search(it.text) or re.search(marker,material)) and
                re.search(marker,reasoning) and
                (re.search(marker,point) or re.search(r"连接|物质结构|结构推断|位置|合成|反应类型|保护|构型|空间|键数|反应部位|同系物|结构式|结构简式",point)))


def _checkplan(t,doc,spec,plan):
    if set(plan)!=set(spec): raise Stop("逐题目标缺项或增加了不存在的问")
    points=_points(doc)
    need=t.get("需求",{})
    total=organic=fused=minutes=0
    modules=set()
    benchmarks=0
    for code,p in spec.items():
        row=plan[code]
        it=doc.item(p["题号"])
        if not isinstance(row,dict) or row.get("用途") not in GOALS: raise Stop(code+" 填写本问用途")
        warning=reasoning.decisions(doc,row.get("风险处理"),p.get("风险",{}))
        if warning: raise Stop(code+" "+warning+"。"+DEFECTS[warning])
        if p["要求遮挡"] and row["用途"]=="基础": raise Stop(code+" 不能降低原定推理目标")
        if not isinstance(row.get("遮去"),list): raise Stop(code+" 遮去写成列表")
        mask=row.get("模块遮挡")
        tokens=row["遮去"]+(list(mask.values()) if isinstance(mask,dict) else [])
        if (p["需图"] or row["用途"]=="读图") and not any(isinstance(x,str) and re.fullmatch(r"图(?:#[1-9]\d*)?",x) for x in tokens):
            raise Stop(code+" 属于读图目标，须实际遮图")
        if not row.get("遮去") and not fusion.active(p,row) and (row["用途"]!="基础" or p["要求遮挡"]): raise Stop(code+" 请给出要遮去的关键条件或数据")
        if row.get("遮去"):
            if any(not isinstance(x,str) or not x.strip() for x in row["遮去"]) or len(row["遮去"])!=len(set(row["遮去"])): raise Stop(code+" 遮材项须为互不重复的材料名称或原句")
            for token in row["遮去"]: fusion.material(it,"",token,_masked,clean)
        quote=T.norm(row.get("可见条件原句",""))
        if not quote or len(quote)<3 or quote not in T.norm(clean(it.text)): raise Stop(code+" 的条件引文未在本题学生材料中找到")
        fields=["自推关系","最短解法","采分点"]
        if "相对拔高" in need.get("难度",""):
            if row.get("对标题",True) is not False or row["用途"]=="拔高":
                fields+=["参照卷和题位","参照最短解","新增判断"]
                if not re.search(r"\d+.*题|题.*\d+",str(row.get("参照卷和题位",""))): raise Stop(code+" 未注明参照题位")
                if T.norm(row.get("参照最短解",""))==T.norm(row.get("最短解法","")): raise Stop(code+" 没有新增判断")
                if row["用途"]=="基础": raise Stop(code+" 不能用一步辨认题证明提高了难度")
                benchmarks+=1
            mins=row.get("预计分钟")
            if type(mins) not in (int,float) or not 0<mins<300: raise Stop(code+" 记录作答时间预估")
            minutes+=mins
        for k in fields:
            if not evidence.valid(row.get(k,""),5 if k=="采分点" else 6): raise Stop(f"{code} 的{k}需要可核对的具体内容")
        if T.norm(row["自推关系"])==T.norm(row["最短解法"]): raise Stop(code+" 请分开写自推关系与最短路径")
        if p.get("融合目标") and row["用途"] not in ("读图","融合"):
            raise Stop(code+" 不可把融合采分点降为一般推理")
        if need.get("主线") or need.get("融合"):
            o,f=row.get("有机主线分"),row.get("融合分")
            cap=points[code]
            if not all(type(x) is int and 0<=x<=cap for x in (o,f)) or (need.get("主线")=="有机" and f>o):
                raise Stop(code+" 融合分和主线分不能超过本空分值，有机主线任务的融合分须为主线分子集")
            if o and not _organic_basis(it,row):
                raise Stop(code+" 主线分须有题面材料、自推关系或最短解法、具体有机采分判断。仅作背景或通用计算不计")
            if need.get("融合") and fusion.active(p,row) and cap and not f:
                raise Stop(code+" 指定融合采分点须在本空内记融合分")
            organic+=o
            fused+=f
        if fusion.active(p,row):
            tests=fusion.mapping(t,p,row,clean(it.text),code)
            for name,token in tests.items():
                if token!="禁用推理": fusion.material(it,name,token,_masked,clean)
                modules.add(name)
            fusion.check_legacy(code,row,clean(it.text))
            if any(k in row for k in ("撤结构后","撤原理后")):
                for mod in ("结构","原理"):
                    if mod in str(need.get("融合","")) and not evidence.valid(row.get("撤"+mod+"后",""),6):
                        raise Stop(code+" 旧式说明须分别列出撤"+mod+"后增加的候选，也可用新版模块遮挡模板")
                if row.get("撤结构后") and T.norm(row["撤结构后"])==T.norm(row.get("撤原理后","")):
                    raise Stop(code+" 两个独立撤去结果不能只复制相同文字")
        elif row.get("撤结构后") or row.get("撤原理后"):
            raise Stop(code+" 撤条件记录须落到实际融合点")
        total+=points[code]
    if "相对拔高" in need.get("难度","") and not benchmarks: raise Stop("请指明有新增判断的对标核心题位，不能仅靠题量、时间或计算量证明拔高")
    if need.get("主线")=="有机" and not organic: raise Stop("指定有机主线，但没有标出有机采分点")
    for anchor,codes in fusion.assigned(t,spec):
        if not any(fusion.active(spec[c],plan[c]) for c in codes):
            raise Stop("指定融合题位 "+anchor+" 未在同一采分点完成各模块独立检验")
    if need.get("融合"):
        if not modules or (total and not fused) or set(fusion.required(t))-modules: raise Stop("融合题缺少独立模块检验，请在对应采分点列出模块遮挡与分值")
    for k,v in (("有机",organic),("融合",fused)):
        limit=need.get(k+"最低分")
        if limit and v<limit: raise Stop(f"{k}分只有 {v:g}，未达到教师明确的 {limit} 分")
    m=re.search(r"(\d+)\s*分钟",str(need.get("时长","")))
    if m and minutes>int(m[1]): raise Stop("逐项预估用时合计超出教师要求")
    return {"有机主线分":organic,"融合分":fused,"用时预估":round(minutes,3),"对标题数":benchmarks}


def _maskfiles(t,doc,spec,plan,tag,write=False):
    """每个采分点一个独立学生材料包。试做者只取指定 Markdown 和其相对引用。"""
    import stamp
    result={}
    files={}
    # 独立遮挡能排除“只有两项一起去掉才答不出”的假依赖。
    for target,p,mod,token,code in fusion.cases(t,spec,plan,doc,clean):
        it=doc.item(p["题号"])
        body=fusion.material(it,mod,token,_masked,clean)
        neutral={}
        folder="遮材/"+tag[:10]+"-"+code
        if write: Path(t.path(folder)).mkdir(parents=True,exist_ok=True)
        def replace(m):
            name=m[2]
            if name not in neutral:
                relative="图"+str(len(neutral)+1)+".png"
                dest=folder+"/"+relative
                data=Path(t.path(name)).read_bytes()
                if (stamp.read(data) or {}).get("版本")=="教师版": raise Stop("遮材试做不能带教师图")
                visible=stamp.student_bytes(data)
                if write: Path(t.path(dest)).write_bytes(visible)
                if not Path(t.path(dest)).exists() or Path(t.path(dest)).read_bytes()!=visible: raise Stop("遮材图或来源有变")
                files[dest]=digest(t.path(dest))
                neutral[name]=relative
            return f"![题图]({neutral[name]})"
        body=T.IMG.sub(replace,body)
        if "[[" in body or "%t" in body or re.search(T.KEY,body): raise Stop("遮材题面可能含教师标记，停交")
        name=folder+"/题面.md"
        if write: Path(t.path(name)).write_text(body+"\n",encoding="utf-8")
        if not Path(t.path(name)).exists() or Path(t.path(name)).read_text(encoding="utf-8")!=body+"\n": raise Stop(f"{code} 的遮材题面发生变化")
        files[name]=digest(t.path(name))
        entries=[x for x in Path(t.path(folder)).iterdir() if x.name!=".DS_Store"]
        if any(x.is_symlink() or not x.is_file() for x in entries) or {folder+"/"+x.name for x in entries}!={n for n in files if n.startswith(folder+"/")}: raise Stop("遮材材料夹含额外文件，不可交给试做者")
        row={"题面":name,"判断依据":"","可唯一作答":None}
        if p["选项"]:
            row["逐项"]={k:{"符合题意":"","理由":""} for k in p["选项"]}
        if mod:
            row["模块"]=mod
            if not p["选项"]: row["新增可能"]=""
        result[code]=row
    return {"说明":"只读每行指定的独立学生材料。可唯一作答用 true 或 false。逐项填是、否、未定和具体理由。猜中不算可确定。单选排掉其余选项就算可定解。模块遮挡的非选择题还要写新增可能。","作答人":"同一会话","提交":False,"逐问":result},files


def mask_status(p,row,code):
    if type(row.get("可唯一作答")) is not bool or not evidence.valid(row.get("判断依据",""),8): raise Stop(code+" 先写能否唯一作答及其依据")
    direct=row["可唯一作答"]
    if p["选项"]:
        options=row.get("逐项",{})
        if not isinstance(options,dict) or set(options)!=set(p["选项"]): raise Stop(code+" 逐项判断不能缺漏")
        seen=set()
        yes=no=0
        for k,v in options.items():
            if not isinstance(v,dict) or v.get("符合题意") not in ("是","否","未定") or not evidence.valid(v.get("理由",""),5):
                raise Stop(code+" "+k+" 写是、否或未定和该项依据")
            why=T.norm(v["理由"])
            if why in seen: raise Stop(code+" 逐项判断需要各自的具体理由")
            seen.add(why)
            yes+=v["符合题意"]=="是"
            no+=v["符合题意"]=="否"
        proved=fusion.determined(p,yes,no)
        if not p["多选"] and yes>1: return "多解"
        if not fusion.remaining(p,yes,no): return "无解"
        if proved and not direct: raise Stop(code+" 逐项记录已足以定解或暴露矛盾，请检查遮材结论")
        if not proved and direct: raise Stop(code+" 可唯一作答需要完整排除依据，不能凭猜测退题")
    return "可绕过" if direct else ""


def _counter(t,doc,spec):
    entries={}
    rec=t.get("逐题审查",{})
    tests={}
    previous=_read(t,rec,"目标")["逐问"] if "目标" in rec.get("记录",{}) else {}
    if rec.get("记录",{}).get("遮材"):
        for k,m in _read(t,rec,"遮材")["逐问"].items():
            if m.get("模块"): tests.setdefault(k.split("·遮")[0],[]).append(m["模块"])
    risks=reasoning.risks(doc)
    for k,p in spec.items():
        row={"反例和排除依据":"","新增判断":"","跨问核对":"","结论":""}
        if p["选项"]:
            row["符合题意的集合"]=""
            row["逐项依据"]={x:"" for x in p["选项"]}
            if k in tests:
                row["可选模块"]=tests[k]
                row["选项依赖"]={x:None for x in p["选项"]}
                row["撤后反例"]={m:{"另解":"","成立条件":""} for m in tests[k]}
        else:
            row["可接受表述"]=""
            row["不给分反例"]=""
        if reasoning.attribution(p["原问"]+doc.item(p["题号"]).stem):
            row["同时改变的条件"]=[]
            row["能否唯一归因"]=""
        warnings=risks.pop(p["题号"],{})
        if warnings:
            row["风险处理"]=previous.get(k,{}).get("风险处理") or reasoning.receipt(warnings)
        entries[k]=row
    return {"说明":"先完成完整学生卷。风险处理逐条填需改题、误报或待核。误报需引两处不同的相关学生原句，写清还要作什么判断。逐空写最有力的反例、题面如何排除、前后问是否直接给分和实际新增判断。选择题按设问正反填写全部符合题意项。结论填"+"、".join(VERDICTS)+"。没有 H 编号也要主动找情境、形式、复述与反向提示、产物与路线、跨问泄答、表面融合。确认泄答时另写来源题位、来源原句、受影响采分点、设问原句、提示片段、来源性质（已知、设问、候选项、图表）和免去的判断。来自候选项须补候选项核实。融合选择题逐项填最少模块名数组，另有捷径则写多组数组，纯常识可判写 []。撤后反例逐模块写另一组相容答案及具体成立条件。逐一回代选项的所有子句，先查守恒和上下限。无法计算不证明另一解成立。","复核人":"同一会话","提交":False,"逐问":entries}


def verdict(p,row,doc,code):
    result=row.get("结论")
    if result not in VERDICTS: raise Stop(code+" 请按模板给出逐问结论")
    for field in ("反例和排除依据","新增判断","跨问核对"):
        if not evidence.valid(row.get(field,""),7): raise Stop(f"{code} 的{field}还缺具体依据")
    if result=="泄答":
        if len(T.norm(row.get("来源原句","")))<3 or not doc.has(row.get("来源原句","")) or T.norm(row.get("来源原句","")) not in T.norm(doc.stu) or not row.get("来源题位") or not row.get("受影响采分点"):
            raise Stop(code+" 确认泄答须给出学生题面原句、来源题位和采分点")
    if p["选项"]:
        answer=row.get("符合题意的集合")
        if not isinstance(answer,(list,str)): raise Stop(code+" 填写符合题意的选项集合，无解写 []")
        if isinstance(answer,list) and any(not isinstance(x,str) or not re.fullmatch("[A-Da-d]",x) for x in answer): raise Stop(code+" 选项列表只填 A 至 D")
        letters=T.letters(answer if isinstance(answer,str) else "".join(answer))
        if not letters and answer not in ([], "无"): raise Stop(code+" 无解写 []，不能提交重复选项、未知标记或空白")
        reasons=row.get("逐项依据",{})
        if not isinstance(reasons,dict) or set(reasons)!=set(p["选项"]) or any(not evidence.valid(v,5) for v in reasons.values()) or len(set(map(T.norm,reasons.values())))!=len(reasons):
            raise Stop(code+" 需逐个选项说明符合或不符合题意的不同依据")
        if any(letter not in p["选项"] for letter in letters): raise Stop(code+" 给出了不存在的选项")
        if not letters: return "无解"
        if len(letters)>1 and not p["多选"]: return "多解"
        if len(letters) not in fusion.allowed_sizes(p): return "无解"
        expected=next(a for k,n,a in blind.keys(doc) if k==code)
        if T.letters(expected) and letters!=T.letters(expected): return "正确集合不符"
    else:
        for field in ("可接受表述","不给分反例"):
            if not evidence.valid(row.get(field,""),5): raise Stop(code+" 写明具体的等价解边界和不得分反例")
        if T.norm(row["可接受表述"])==T.norm(row["不给分反例"]): raise Stop(code+" 给分与不给分示例相同")
    how=reasoning.attribution(p["原问"]+doc.item(p["题号"]).stem)
    if how:
        var=row.get("同时改变的条件")
        if not isinstance(var,list) or not all(isinstance(v,str) and v.strip() for v in var) or not var or row.get("能否唯一归因") not in ("能","不能"):
            raise Stop(code+" 填写所有改变的条件及能否唯一归因")
        mixed=len(set(map(T.norm,var)))>1 or reasoning.confounded(doc.item(p["题号"]).stem+" "+p["原问"])
        if mixed and how=="强归因": return "条件缺失"
        if mixed and (row["能否唯一归因"]=="能" or len(set(map(T.norm,var)))<2): return "争议"
        if result=="证据不足" and how=="评价" and row["能否唯一归因"]=="不能": return ""
    if result=="证据不足": return "争议"
    return "" if result=="成立" else result


def _file(t,rec,phase):
    return "逐题/"+rec["源"][:10]+"-"+phase+".json"


def _read(t,rec,phase):
    path=_file(t,rec,phase)
    saved=rec["记录"].get(phase,{})
    if not saved.get("文件") or saved["文件"]!=digest(t.path(path)): raise Stop(phase+"的证据已失效，核对原始记录")
    obj=load_json(t.path(path))
    if obj.get("提交") is not True or not isinstance(obj.get("逐问"),dict): raise Stop("缺少"+phase+"的提交记录")
    return obj


def _check(t,doc,rec,phase,sheet,spec):
    rows=sheet["逐问"]
    if phase=="目标":
        _checkplan(t,doc,spec,rows)
        return {}, "同一会话"
    who=evidence.who(sheet,"作答人" if phase=="遮材" else "复核人")
    if phase=="遮材":
        plan=_read(t,rec,"目标")["逐问"]
        template,files=_maskfiles(t,doc,spec,plan,rec["源"])
        need=template["逐问"]
        if files!=rec.get("材料"): raise Stop("遮材题面或图被改动")
    else:
        need=spec
        by_module={}
        risks=reasoning.risks(doc)
        owners={}
        for k,p in spec.items(): owners.setdefault(p["题号"],k)
        if set(risks)-set(owners): raise Stop("高风险题位未进入采分点表，请核对题号和答案表")
        for k,m in _read(t,rec,"遮材")["逐问"].items():
            if m.get("模块"): by_module.setdefault(k.split("·遮")[0],{})[m["模块"]]=m
    answers={k:T.letters(a) for k,n,a in blind.keys(doc)}
    if set(rows)!=set(need): raise Stop(phase+"的题号与本次待核采分点不一致")
    verdicts={}
    for k,row in rows.items():
        if not isinstance(row,dict): raise Stop(k+" 的记录需要是一个对象")
        if phase=="遮材" and row.get("题面")!=need[k]["题面"]: raise Stop(k+" 的遮材引用不一致")
        pos=k.split("·遮")[0]
        problem=mask_status(spec[pos],row,k) if phase=="遮材" else verdict(spec[k],row,doc,k)
        if phase=="遮材":
            if row.get("模块")!=need[k].get("模块"): raise Stop(k+" 遮挡模块名与本轮任务不一致")
            if not problem: fusion.mask_evidence(spec[pos],row,k,answers[pos])
        if phase=="核问":
            if problem=="泄答":
                from .semantic_review import transfer
                transfer(spec[k],row,doc,k)
            no=spec[k]["题号"]
            needed=risks.get(no,{}) if owners[no]==k else {}
            warning=reasoning.decisions(doc,row.get("风险处理"),needed)
            if warning: problem=warning
        if phase=="核问" and not problem:
            problem=fusion.dependencies(spec[k],row,k,by_module.get(k,{}),answers[k])
        if problem: verdicts[k]=problem
    return verdicts,who


def _evidence(t,rec,phase,who,issues,sheet,spec):
    for k,problem in issues.items():
        if problem=="争议": continue
        cat="③" if problem in ("可绕过","泄答","情境脱节","选项形式") else "⑥"
        verified=phase=="核问" and spec[k]["选项"] and problem in ("多解","无解","正确集合不符")
        row=sheet["逐问"][k]
        proof=row.get("反例和排除依据") or row.get("判断依据") or ""
        location=f"{k} {problem}。{proof}"
        # 机械矛盾只证明记录与唯一性或答案表相冲突，不猜主观化学判断。
        if who!="同一会话" or verified:
            adapt.record_item(t,cat,k.split("·遮")[0],rec["源"],problem,location,"程序复算" if who=="同一会话" else who)
    if phase=="核问" and who!="同一会话":
        for k,p in spec.items():
            if k in issues: continue
            cats=set(p["类别"])
            for ev in t.get("逐题表现",[]):
                if ev["题位"]==k and ev["问题"]: cats.add(ev["类别"])
            for cat in sorted(cats):
                adapt.record_item(t,cat,k,rec["源"],"",sheet["逐问"][k]["反例和排除依据"],who,reviewed=True)


def _conflicts(t,doc,rec,phase,problems):
    advice=[]
    for code,problem in problems.items():
        if problem=="争议": continue
        remedy=DEFECTS.get(problem,"逐项核实正确集合、教师答案、解析与判分")
        limit=any(x.get("类")=="只改" and not x.get("撤销") for x in t.get("约束",[]))
        end="。若超出原授权，保留原文，先交证据和最小改法，其他题照常核查" if limit else ""
        detail=""
        if phase=="遮材" and phase in rec.get("记录",{}):
            mod=_read(t,rec,phase)["逐问"][code].get("模块")
            if mod: detail="撤去"+mod+"后"
        advice.append(f"{code} {detail}{problem}。{remedy}{end}")
    return advice


def _fullmark(t):
    return key(t.get("盲做"),t.get("答卷记录"))


def advance(t,doc,phase):
    if not enabled(t): return ""
    spec=targets(t,doc)
    tag=source(t,doc)
    if t.get("逐题审查",{}).get("源")!=tag:
        t["逐题审查"]={"源":tag,"记录":{}}
    rec=t["逐题审查"]
    old=rec["记录"]
    if phase=="核问":
        if blind.gate(t,doc)[0]!="通过": raise Stop("先完成本版学生题的完整试做")
        if rec.get("完整答卷") and rec["完整答卷"]!=_fullmark(t):
            old.pop(phase,None)
            rec.pop("完整答卷",None)
            file=Path(t.path(_file(t,rec,phase)))
            if file.exists(): file.rename(t.path("逐题",file.stem+"-前次-"+digest(file)+".json"))
    if phase in old:
        form=_read(t,rec,phase)
        issues,_=_check(t,doc,rec,phase,form,spec)
        return "\n".join(_conflicts(t,doc,rec,phase,issues))
    name=_file(t,rec,phase)
    path=Path(t.path(name))
    if phase=="目标": template=_plan(t,spec)
    elif phase=="遮材":
        plan=_read(t,rec,"目标")["逐问"]
        template,files=_maskfiles(t,doc,spec,plan,tag,write="材料" not in rec)
        if rec.get("材料",files)!=files: raise Stop("遮材材料已变")
        rec["材料"]=files
    else:
        _read(t,rec,"遮材")
        template=_counter(t,doc,spec)
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        if not template["逐问"] and phase=="遮材": template["提交"]=True
        write_json(path,template)
    sheet=load_json(path)
    if not isinstance(sheet,dict) or not isinstance(sheet.get("逐问"),dict): raise Stop("逐题审查需保留逐问对象")
    if sheet.get("提交") is not True:
        return f"模型填写 {name}，完成后将提交改为 true。\n"+template["说明"]
    problems,who=_check(t,doc,rec,phase,sheet,spec)
    if phase=="核问": rec["完整答卷"]=_fullmark(t)
    if phase=="目标": rec["分值核对"]=_checkplan(t,doc,spec,sheet["逐问"])
    old[phase]={"文件":digest(path),"角色":who,"时间":now(),"问题":problems,
                "前序":key([old[x] for x in PHASES[:PHASES.index(phase)]])}
    _evidence(t,rec,phase,who,problems,sheet,spec)
    t.save()
    return "\n".join(_conflicts(t,doc,rec,phase,problems))


def stage(t,doc,phase):
    if not enabled(t): return "不适用","不改动原题的任务",[],[]
    rec=t.get("逐题审查",{})
    if not rec: return "未执行","尚未安排逐题审查",[],[]
    if rec["源"]!=source(t,doc): return "已失效","试题、设计或关联条件已变动",[],[]
    spec=targets(t,doc)
    for index,step in enumerate(PHASES[:PHASES.index(phase)+1]):
        if step not in rec["记录"]: return "未执行","尚未完成"+step,[],[]
        st=rec["记录"][step]
        if st.get("前序")!=key([rec["记录"][x] for x in PHASES[:index]]): return "已失效","阶段顺序或原始材料改变",[],[]
        sheet=_read(t,rec,step)
        issues,who=_check(t,doc,rec,step,sheet,spec)
        if step=="目标" and rec.get("分值核对")!=_checkplan(t,doc,spec,sheet["逐问"]): return "已失效","有机、融合或时长复算不一致",[],[]
        if issues!=st["问题"] or who!=st["角色"]: return "已失效","逐题判断或角色有变化",[],[]
        bad=_conflicts(t,doc,rec,step,issues)
        if bad: return "未通过","逐题审查发现错误",bad,[]
        if issues and step!="核问": return "待人工","逐题证据仍有争议 "+ "、".join(issues),[],[]
    if phase=="遮材":
        masked=len(_read(t,rec,phase)["逐问"])
        if not masked: return "不适用","仅基础题，不强加材料",[],[]
        return "通过",f"{masked} 次逐项遮挡已先于完整试做，{who}",[],[]
    if rec["完整答卷"]!=_fullmark(t): return "已失效","完整试做有变化，重新核对反例",[],[]
    from . import adjudicate
    decision=adjudicate.gate(t,doc,spec)
    if decision: return (*decision[:3],reasoning.cross(doc) if decision[0]=="通过" else decision[3])
    return "通过",f"{len(spec)} 个采分点已对照最短解、反例和跨问提示，{who}",[],reasoning.cross(doc)


def run(t,doc,phases):
    for phase in phases:
        msg=advance(t,doc,phase)
        if msg: return msg
    return ""
