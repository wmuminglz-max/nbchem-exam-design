"""由当前会话整理需求。原话、语义字段、程序核算分开保存。这里不调用远程模型。"""
import json
from pathlib import Path
import re

from .store import Stop, key
from .quantities import NUM as COUNT, POINTS, num
from . import allocation, needs, sources

TEXT=("年级","进度","范围","题型","排除","难度","用途","卷型","时长","教材","配图","画什么",
      "版式要求","交付","主线","融合","文献方式","改法","阶段","选案")
FIELDS=set(TEXT)|{"教材考点","任务","题量","题型分组","总分","每题","依据","限改位置","补充要求","融合模块","融合题位","固定数据"}
STAGE="仅计划"
REVIEW=r"(?:只|仅)(?:做|要|需|用)?(?:审题|审校|审查|勘误|审不改|找错|提意见|点评|给建议)|只审|仅审"
HOLD=r"(?:先|暂时)?(?:只|仅)(?:给我|让我|要|需)?(?:看|出|列|给|做|交|提供|展示)?(?:一下)?(?:需求卡|需求|蓝图|分配|分值表|计划|题位|方案|细目表)|(?:暂时|目前|现在|先)(?:不要|不用|不必|别|不)(?:直接)?(?:成卷|出卷|写题|出题|写正文|生成试卷|命题)"
FIXED=r"(?:必须|务必|一定|始终|仍然|仍|保持|维持|固定)?\s*(?:共|是|为|在|定为|固定为|保持为|[:：])?"
TOTAL_POINTS=rf"(?:满分|总分(?:值)?|(?:全卷|卷面|整卷|试卷)(?:一共|共|计|合计|总计)|(?:^|[，,。；;！!\s])(?:合计|总计|一共))\s*{FIXED}\s*({COUNT})\s*{POINTS}"
TOTAL_ITEMS=rf"(?:一共|共计|合计|总计|总数|总题数|题量|共)\s*{FIXED}\s*({COUNT})\s*(?:道题|小题|个题|题)(?!型|图)"


def hold_requested(text):
    s=re.sub(r"\s","",text)
    if re.search(r"(?:不只|不只是|不要只|不必|不用|无需)(?:给|列|看|出|做|先|只|要)*(?:计划|蓝图|题位|需求卡)",s):
        s=re.sub(r"(?:不只|不只是|不要只|不必|不用|无需)(?:给|列|看|出|做|先|只|要)*(?:计划|蓝图|题位|需求卡)","",s)
    return bool(re.search(HOLD+r"|先看(?:看)?(?:计划|蓝图|题位|需求卡)|(?:本轮|这次|这轮)?(?:停在|止于)(?:计划|蓝图|题位)|(?:先|暂时)?(?:别|不要|不用|不)(?:写|出|生成)(?:试题|题面|正文|题目|题)(?!干|解)|(?:题和选项|题目|正文)先别写",s))


def load(path):
    if not path: return None
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result: raise Stop(f"需求理解中字段 {k} 重复，不能以最后一项覆盖前文")
            result[k]=v
        return result
    try:
        raw=path if path.lstrip().startswith("{") else Path(path).read_text(encoding="utf-8-sig")
        data=json.loads(raw,object_pairs_hook=unique)
    except (OSError,ValueError) as e: raise Stop(f"读取需求理解失败，请检查 UTF-8 JSON 文件。{e}") from e
    if not isinstance(data,dict) or not data: raise Stop("需求理解应为非空 JSON 对象")
    return allocation.compact(data)


def context(t):
    return "\n".join([t["原话"]]+t.get("教师补述",[]))


def editable(t):
    if t.get("验收") or t.get("命题短测") or t.files("设计.json","试题.md","讲评稿.md","问题单.json","成品/*","图/*.json"):
        raise Stop("已有底稿或校准记录。请保留当前任务，用原话和更正理解新建任务，不沿用旧验收")


def remember(t,info,reason):
    t["需求理解"]=info
    t.setdefault("理解记录",[]).append({"原因":reason,"记录":info,"补述数":len(t.get("教师补述",[]))})
    t.pop("继续制作",None)


def paused(t):
    instruction=t.get("继续制作") or {}
    return t.get("需求",{}).get("阶段")==STAGE and (
        not isinstance(instruction,dict) or instruction.get("计划")!=key(t.get("原话"),t.get("需求")))


def resume(t,quote):
    if not paused(t): raise Stop("此任务没有处于仅计划阶段")
    if not re.fullmatch(r"(?:好的?|行|可以|确认|同意|没问题)?[，,。 ]*(?:请|可以|现在请?|直接|就)?(?:按(?:(?:这个|原|上述|此|刚才那张|刚才的)?(?:计划|方案|蓝图)|上面说好的))?(?:继续|开始|接着|直接)?(?:出题|命题|制作|成卷|组卷|出卷|写题|生成试卷|完成试卷|做下去|把整套题出完)[吧了。！! ]*",quote.strip()):
        raise Stop("需要教师明确要求继续制作的原话。此步不登记选案或发卷决定")
    t["继续制作"]={"原话":quote,"计划":key(t["原话"],t["需求"])}
    t.save()
    print("已记录继续制作的原话，尚未选案或审定。可继续 next。")


def positive(value,k):
    if type(value)!=int or value<=0: raise Stop(f"{k} 须为正整数，未知请省略")
    return value


def content(value,k):
    if not isinstance(value,str) or not value.strip(): raise Stop(f"{k} 须为有内容的文字")
    return value.strip()


def check_keys(data,allowed):
    extra=set(data)-set(allowed)
    if extra: raise Stop("需求理解不接受字段 "+"、".join(sorted(extra))+"。选案、审定、撤销和授予权限须另按教师原话办理")


def ensure_raw(text,task,guess,fields,info):
    """AI 可以更正粗分类。显式只读和限改边界仅可收窄。"""
    import intake
    if re.search(REVIEW,text) and task!="审题":
        raise Stop("原话限定只审，请保留审题流程")
    if fields.get("仅排版") and task!="解析": raise Stop("原话限定只排版，不能改作命题或改题")
    if re.search(needs.LIMIT,text) and task not in ("改题","审题") and not re.search(intake.NEW_ACTION,intake.positive_actions(text)):
        raise Stop("明确限定了改动位置，不能转成不受限的任务")
    if info.get("任务")=="仅排版":
        if not fields.get("仅排版") and not re.search("排版|版式|重排|字体|调格式|行距|页边距|排成|整理格式",text):
            raise Stop("原话没有排版要求，不能跳过命题步骤")
        if re.search(needs.LIMIT,text) or re.search(REVIEW,text): raise Stop("不得用排版覆盖只审或限改要求")
        fields["仅排版"]=True
    if fields.get("配图")=="不配图" and (task=="配图" or info.get("配图","不配图")!="不配图"):
        raise Stop("原话要求不配图，请核对需求理解")
    if info.get("配图") and info["配图"] not in ("要配图","不配图","按需配图"):
        raise Stop("配图请用 要配图、不配图 或 按需配图")
    if info.get("年级"):
        grades=set(re.findall("高[一二三]",text))
        if len(grades)==1 and info["年级"] not in grades and not re.search("改为|改成|调整为|不是|而是",text):
            raise Stop("年级与教师原话冲突，请核对")
    if info.get("进度") and fields.get("进度") and (re.search(intake._NOTDONE,fields["进度"]) or intake.compulsory_only(fields["进度"])):
        # 留住尚未学习的条件，以便教材范围检查仍可以独立核对。
        if fields["进度"] not in info["进度"]: fields["_进度边界"]=fields["进度"]
    if info.get("选案"):
        delegated=info["选案"]=="老师让我定" and fields.get("选案")=="老师让我定"
        if not delegated and info["选案"] not in ("老师选定","系统比选"): raise Stop("AI 不得自行登记教师授权或选定结果")
        if info["选案"]=="系统比选" and re.search(r"我来选|我选|先.{0,8}(?:方案|蓝图)|等我(?:确认|选)",text):
            raise Stop("教师要求先看方案，不能改为自动比选")
    if info.get("阶段") and info["阶段"]!=STAGE: raise Stop("需求理解只能设为“仅计划”。继续制作须有教师后续原话")
    if info.get("阶段") and not hold_requested(text) and not re.search("先|暂|停|本轮|计划|蓝图|方案|题位|需求卡|要求|别|不出|不写|不做|不用|稍后|下次|再说|到此|过目",text):
        raise Stop("教师未要求暂停，请核对只交计划的依据")
    if info.get("文献方式"):
        mode=info["文献方式"]
        if mode not in sources.MODES: raise Stop("文献方式可填 "+"、".join(sources.MODES))
        if re.search(sources.LIMIT_NET,text) and mode in ("代检索","先列候选"): raise Stop("原话限制了联网，不能改为代检索")
        if re.search(sources.NO_LIT,text) and not sources.detection(text,[]): raise Stop("教师未要求外查或明确排除了文献，不能擅自增加检索")
        if fields.get("文献方式") in ("先列候选","指定出处") and mode!=fields["文献方式"]:
            raise Stop("不可替换教师指定的出处或跳过候选选择")
    if "限改位置" in info:
        spots=info["限改位置"]
        if not isinstance(spots,list) or not spots or not all(isinstance(x,str) for x in spots):
            raise Stop("限改位置请填位置列表")
        raw=needs.spots(text)
        if task!="改题" or not raw or not set(spots)<=set(raw):
            raise Stop("限改位置必须与可定位的原话相符，不能扩大。不明确时请保留原话待定位")
        fields["限改位置"]=list(dict.fromkeys(spots))


def positions(groups):
    for g in groups:
        for _ in range(g["数量"]): yield g


def groups_from(data):
    import intake
    rows=data["题型分组"]
    if not isinstance(rows,list) or not rows: raise Stop("题型分组须为非空数组")
    groups=[]
    for i,row in enumerate(rows,1):
        if not isinstance(row,dict): raise Stop(f"第 {i} 组须包含题型、数量，分值可省略")
        check_keys(row,("题型","数量","每题","类型","依据"))
        desc=content(row.get("题型"),"题型")
        family=row.get("类型",intake._family(desc))
        if family not in ("单选","多选","选择","大题"): raise Stop("类型可用 单选、多选、选择、大题，具体名称放在题型")
        if re.fullmatch(intake._QTYPE,desc) and family!=intake._family(desc):
            raise Stop(f"第 {i} 组的类型与题型不一致")
        row_new={"题型":desc,"数量":positive(row.get("数量"),"数量"),"类型":family}
        if "每题" in row: row_new["每题"]=positive(row["每题"],"每题分值")
        if "依据" in row: row_new["依据"]=content(row["依据"],"组内依据")
        groups.append(row_new)
    return groups


def explicit(pattern,text):
    return {num(m[1]) for m in re.finditer(pattern,text) if
            not re.search(r"(?:不要|并非|不是|不再|原来|原卷|上次|此前|原定|去年|原|调整前|例子|原稿)\s*$",text[:m.start()])}


def revision(text,data,field):
    """模型指明最后的更正原句时，仅更新该句中可复算的题量或总分，保留其余限制。"""
    quote=data.get("依据",{}).get(field,"").strip()
    part=r"(?:总题数|题数|题量|全卷|整卷)?" if field=="题量" else r"(?:总分|满分|全卷|整卷|卷面)"
    unit=r"(?:道题|题)(?!型|图|号)" if field=="题量" else POINTS
    action=r"(?:改成|改为|改到|调整为|调整成|换成|减到|增加到|最终定为|最后定为)"
    if not quote:
        # 显式改口也受核对。未指明是题量还是总分的不作推断。
        named=r"(?:总题数|题数|题量|全卷|整卷)" if field=="题量" else part
        changes=list(re.finditer(rf"{named}\s*{action}\s*{COUNT}\s*{unit}",allocation.clean(text)))
        if not changes: return None
        quote=changes[-1][0]
    new=re.fullmatch(rf"{part}\s*{action}\s*({COUNT})\s*{unit}[。！!]?",quote)
    if not new: return None
    i=text.rfind(quote)
    before=re.split(r"[。！？!\n]",text[:i])[-1]
    after=text[i+len(quote):]
    if re.search(r"(?:别|不|勿|无需|禁止|不要|不用|不能|不必|不准|考虑|能否|可以|是否|建议|要不要)(?:再|把)?(?:题量|总分|满分)?\s*$|如果|假如|要是",before):
        raise Stop("更正依据含否定或假设，请核实当前"+field)
    if re.match(r"\s*(?:[？?]|吗|如何|行不行|好不好|可以吗)",after):
        raise Stop("更正依据是询问，请核实当前"+field)
    if re.search((TOTAL_ITEMS if field=="题量" else TOTAL_POINTS)+rf"|{part}\s*{action}\s*{COUNT}\s*{unit}",after):
        raise Stop("更正后又出现新的"+field+"，请核对最后一次明确要求")
    return positive(num(new[1]),field)


def supplement(previous,delta,words,context=""):
    """合并增量。只有教师明说修订且新分组可复算时，才替换遗留的总数和依据。"""
    info={**previous,**delta}
    anchors={**previous.get("依据",{}),**delta.get("依据",{})}
    if "题型分组" in delta:
        groups=groups_from(delta)
        from .revisions import resolve,selected
        revised=(resolve(context) or selected(context,delta.get("依据",{}).get("题型分组",""))) if context else None
        if revised and "题型分组" not in delta.get("依据",{}): anchors.pop("题型分组",None)
        old_groups=groups_from(previous) if previous.get("题型分组") else []
        old=list(positions(old_groups))
        if revised and revised.replaced and old_groups:
            # 只变一组且明确保留其余组时，允许用增量提交。未陈述的组不得猜数。
            active={e.kind:e for e in revised.active}
            before={allocation.label(g["题型"]):g for g in old_groups}
            sent={allocation.label(g["题型"]):g for g in groups}
            changed={k for k,r in active.items() if k in before and before[k]["数量"]!=r.qty}
            if (len(active)==len(revised.active)==len(before)==len(old_groups)
                    and set(before)==set(active) and sent.keys()==changed and len(sent)<len(active)
                    and len(sent)==len(groups) and re.search("不变|保留|不动|照旧|其余照常|其余照原",words)):
                groups=[sent.get(k,before[k]).copy() for k in active]
            # 未重新指定分值且旧组有单一明确分值时承接。若新句另有配分，仍须模型明确填写。
            if not re.search(rf"{COUNT}\s*{POINTS}|不.*配分|分值待定",words):
                for g in groups:
                    k=allocation.label(g["题型"])
                    if len(before)==len(old_groups) and before.get(k,{}).get("每题"):
                        g.setdefault("每题",before[k]["每题"])
            info["题型分组"]=groups
        slots=list(positions(groups))
        for field,amount in (("题量",len(slots)),("总分",sum(g.get("每题",0) for g in slots))):
            if field in delta or field not in previous: continue
            if field=="总分" and not all(g.get("每题") for g in slots): continue
            probe={"依据":delta.get("依据",{})}
            # 旧理解中的合计若只是从分组推算出来的，改组后重算。教师明确写出的总数仍由 reconcile 核对。
            derived=(len(old) if field=="题量" else sum(g.get("每题",0) for g in old))
            if amount==revision(words,probe,field) or (
                    context and old and previous[field]==derived and field not in anchors and revised):
                info[field]=amount
                if field not in delta.get("依据",{}): anchors.pop(field,None)
    if "依据" in info: info["依据"]=anchors
    return info


def reconcile(data,text,F,odd,note):
    import intake
    if not set(data)&{"题量","题型分组","总分","每题"}: return
    groups=groups_from(data) if "题型分组" in data else []
    n=positive(data["题量"],"题量") if "题量" in data else None
    total=positive(data["总分"],"总分") if "总分" in data else None
    each=positive(data["每题"],"每题") if "每题" in data else None
    if not groups and n and allocation.ranges(text):
        raise Stop("教师已经指定题型对应的题位，请按原话补全分组再核算")
    if groups:
        subtotal=sum(g["数量"] for g in groups)
        if n and subtotal!=n: raise Stop(f"分组共 {subtotal} 题，与理解中的 {n} 题不符。核对漏项，不自动缩放")
        n=subtotal
        if n>999: raise Stop("题号超过三位数，请按卷分开核对")
        for row in groups:
            if "依据" in row and row["依据"] not in text: raise Stop("分组依据必须是教师原话中的连续片段")
            if each:
                if row.get("每题",each)!=each: raise Stop("分组分值与统一每题分值冲突")
                row["每题"]=each
        current,plan=allocation.projection(text,data.get('依据',{}).get('题型分组',''))
        if plan:
            plan.verify(groups,n,text,data.get("依据",{}).get("题型分组",""))
        else:
            allocation.check(current,groups,n)
        F["题型分组"]=groups; F["题型数量"]=intake._counts(groups)
        if "题型" not in data: F["题型"]="、".join(dict.fromkeys(g["题型"] for g in groups))
        odd[:]=[(k,v) for k,v in odd if k!="题数冲突"]
        F.pop("_分项",None)
        note[:]=[s for s in note if not s.startswith("已明确 ")]
    scored=bool(total or each or any(g.get("每题") for g in groups))
    if scored and re.search(r"分数.{0,5}(?:未定|没定)|不(?:用|要|必).{0,5}(?:分配分值|算分|给分|定分值)|不设分值|分值待定",text):
        raise Stop("教师明确暂不配分，请保留分值待定")
    # 未给配分时不把模型建议伪装成教师要求。
    if scored and not re.search(rf"{COUNT}\s*{POINTS}|分值|配分|赋分|得点|配点|各占|每(?:道|题|个)(?:拿|得|计|给|占)|赋值|满点|计作|凑|权重|按惯例",allocation.clean(text)):
        F["配分来源"]="模型建议"
        note.append("原话未指定分值。已把配分单列为模型建议，不算教师硬性要求。")
    if n:
        if n>999: raise Stop("题号超过三位数，请分卷核对")
        amended=revision(text,data,"题量")
        stated={amended} if amended else explicit(TOTAL_ITEMS,allocation.clean(text))
        if not stated:
            stated=explicit(rf"(?:要|安排|需要|请出|出|限|控制在)\s*({COUNT})\s*(?:道题|小题|个题|题)(?!型|图|号|中)",allocation.clean(text))
        if stated and stated!={n}: raise Stop("题量与教师明示总数冲突。请核对原话，不要按比例猜题数")
        F["题量"]=f"{n} 题"
        if not groups and F.get("题型数量") and sum(F["题型数量"].values())>n:
            raise Stop("题量比已列出的题型合计还少，请补全题型分组")
    amended=revision(text,data,"总分")
    stated_points={amended} if amended else explicit(TOTAL_POINTS,allocation.clean(text))
    if len(stated_points)==1:
        given=next(iter(stated_points))
        if total and given!=total: raise Stop(f"原话明确总分 {given} 分，与需求理解中的 {total} 分冲突")
        total=given
    elif len(stated_points)>1: raise Stop("原话中有不同的总分，请确认本次采用的总分")
    scores=[]
    if groups and any("每题" in g for g in groups):
        scores=[g.get("每题") for g in positions(groups)]
    elif each:
        if not n:
            m=re.fullmatch(r"(\d+)\s*题",F.get("题量",""))
            if not m: raise Stop("请给出题量，才能核对统一分值")
            n=int(m[1])
        scores=[each]*n
    if groups and not scores and (allocation.uniform(text) or allocation.LABEL.search(allocation.clean(text))):
        raise Stop("理解遗漏了明示的分值，请在分组中写明每题分值")
    if scores:
        # 分组中的“每题”作用于本组。只在对象唯一或明示全卷时核对统一配分。
        score_text=current if groups else allocation.current(text)
        for point in allocation.uniform(score_text):
            if any(x!=point for x in scores): raise Stop("统一配分与教师明示要求不符")
        for m in allocation.LABEL.finditer(allocation.clean(score_text)):
            if re.search(r"(?:道|个|题)\s*(?:为|是)?\s*$",score_text[:m.start()]): continue
            target=allocation.label(m[1])
            if re.search("不是|不要|不必",score_text[max(0,m.start()-4):m.start()]): continue
            if groups and any(allocation.compatible(g["题型"],target) and g.get("每题")!=num(m[2]) for g in groups):
                raise Stop("分组分值与明示要求不符，请核对 "+m[0])
        rates=list(needs.scores(allocation.clean(score_text),[],structured=True))
        for kind,points,scope,phrase in rates:
            if kind!="每题分值" or scope=="小问": continue
            if scope=="全部":
                if not re.search("每(?:[个道])?(?:小)?题",phrase): continue
                if len(groups)>1 and not re.search("全卷|所有|全部|统一|每题均",phrase): continue
                values=scores
            elif groups:
                values=[s for s,g in zip(scores,positions(groups)) if g["类型"]==scope or
                        (scope=="选择" and g["类型"] in ("单选","多选","选择"))]
            else: continue
            if any(v is not None and v!=points for v in values):
                raise Stop("每题分值与明示要求不符，请核对 "+phrase)
        subtotal=sum(v or 0 for v in scores)
        missing=scores.count(None)
        if not missing:
            if total and subtotal!=total: raise Stop(f"分组合计 {subtotal} 分，与总分 {total} 分不符。请核对分组或只询问冲突处")
            total=subtotal
        elif total and subtotal+missing>total: raise Stop("已分配分值没有给其余各题留出正分值")
        F["分值安排"]=scores
    if total: F["总分"]=total


def apply(text,files,guess,F,note,odd,task,info):
    """模型负责解释自由语言，程序保留原句、核对计量和不可扩大的约束。"""
    import intake
    if not isinstance(info,dict) or not info: raise Stop("需求理解须为非空对象")
    check_keys(info,FIELDS)
    name=info.get("任务",task or guess)
    if name=="仅排版": name="解析"
    if name not in intake.TASKS: raise Stop("任务请选现有流程或仅排版")
    if task and name!=task: raise Stop("--task 与需求理解冲突，请保留一个一致的任务")
    for k in TEXT:
        if k in info: content(info[k],k)
    anchors=info.get("依据",{})
    if not isinstance(anchors,dict): raise Stop("依据应为字段与教师原话片段的对应表")
    for k,v in anchors.items():
        if k not in FIELDS or k=="依据": raise Stop(f"未知的依据字段 {k}")
        if content(v,"依据") not in text:
            raise Stop(f"{k} 的依据必须逐字来自教师要求，附件正文不授予权限")
        if k not in info and k not in F: raise Stop(f"已找到 {k} 的原话，请在理解文件顶层补上对应字段 {k}")
    if "教材考点" in info:
        pts=info["教材考点"]
        if not isinstance(pts,list) or not pts or any(not isinstance(p,str) or not p.strip() or p.strip() not in text for p in pts):
            raise Stop("教材考点须按教师原话分项摘录，请勿增加题型或改写难度")
        if len(set(p.strip() for p in pts))!=len(pts): raise Stop("教材考点有重复，请逐项列明")
    ensure_raw(text,name,guess,F,info)
    for k in TEXT:
        if k not in info: continue
        val=info[k].strip()
        if k=="选案" and val=="系统比选" and F.get(k)=="老师让我定": continue
        if k=="排除" and F.get(k): val="、".join(dict.fromkeys((F[k]+"、"+val).split("、")))
        if k=="进度" and F.get("_进度边界"): val+="（"+F.pop("_进度边界")+"）"
        if k=="版式要求" and F.get(k) and F[k] not in val: val=F[k]+"，"+val
        F[k]=val
    if "范围" in info: F.pop("_哪一册",None)
    if "固定数据" in info:
        locked=info["固定数据"]
        if not isinstance(locked,list) or not locked or any(content(s,"固定数据") not in text for s in locked):
            raise Stop("固定数据须逐条摘录教师给定的对象、数值和单位")
        F["固定数据"]=list(dict.fromkeys(locked))
    if "补充要求" in info:
        quotes=info["补充要求"]
        if not isinstance(quotes,list) or any(content(s,"补充要求") not in text for s in quotes):
            raise Stop("补充要求必须逐条引用教师原话")
        accounted={anchors.get(k) for k in ("阶段","版式要求","题量","总分","文献方式","选案") if k in F}
        if isinstance(info.get("题型分组"),list):
            accounted.update(g.get("依据") for g in info["题型分组"] if isinstance(g,dict) and isinstance(g.get("依据"),str))
        F["补充要求"]=[s for s in dict.fromkeys(quotes) if s not in accounted]
    if name in ("审题","讲评","配图","解析","改题") and any(k in info for k in ("题型分组","每题")):
        raise Stop("分组计划供新命题、组卷、专题和文献改题使用。改原题请保留原题号与分值")
    if name in ("组卷","命题","专题","文献改题") and "题型分组" not in info:
        effective=allocation.current(text)
        spans=allocation.ranges(effective)
        clear=allocation.direct(effective)
        if spans or len(clear)>=2 and not re.search("方案[一二AB]|任选|或者|选做|二选一",text):
            raise Stop("理解遗漏了教师指定的题位。请由当前模型按原话补全题型分组，不从程序初读生成分组")
        if "题量" not in info and (explicit(TOTAL_ITEMS,allocation.clean(text)) or clear):
            raise Stop("理解遗漏了明确题量。请由当前模型按教师原话补上题量或题型分组")
        if len(clear)==1 and "题量" in info and type(info["题量"]) is int and info["题量"]<clear[0][1]:
            raise Stop("题量少于题型数量，请核对教师原话")
        if len(clear)==1 and allocation.exhaustive(effective,clear):
            typ,n,rate,*_=clear[0]
            if info.get("题量")!=n: raise Stop("单一题型对应的题数与教师原话不符")
            if rate and info.get("每题")!=rate: raise Stop("核对教师明确要求的每题分值")
            if "题型" in info and allocation.label(info["题型"]) in {k for k,_ in allocation.ALIASES} and not allocation.compatible(typ,info["题型"]):
                raise Stop("题型与教师原话不符")
    reconcile(info,text,F,odd,note)
    F["按语义整理"]=True
    if info.get("限改位置") and not files: F["需要原题"]=True
    return name


def check_answers(sets,F,text,has_intent=False):
    """自由补答不能向模型内部状态、审批结果或计算字段写值。"""
    import intake
    for kv in sets or ():
        if "=" not in kv: raise Stop("补答写成 字段=值")
        k,v=(x.strip() for x in kv.split("=",1))
        if k.startswith("确认:") and v not in intake.CONFIRM.get(k[3:],()):
            raise Stop("请按实际确认项作答，不能用自造确认项改变权限")
        if not v or not k or k.startswith("_") or k in ("任务","仅排版","分版要求","限改位置","选案","固定数据","融合题位","融合模块","融合","主线","分值安排","题型分组","题型数量","总分","阶段","文献方式","禁止联网","审定","选案决定","撤销","批准","自动"):
            raise Stop("不能通过 --set 覆盖 "+k+"，请按原话整理需求或单独登记教师决定")
        if k=="配图" and F.get(k)=="不配图" and v!="不配图": raise Stop("不能用补答取消原话的禁图要求")
        if k=="素材" and (F.get("文献方式") in ("先列候选","指定出处") or F.get("禁止联网")) and v!=F.get(k):
            raise Stop("不能用补答替换指定来源、跳过选材或更改联网限制")
        if k in ("进度","年级","排除") and F.get(k) and v!=F[k]:
            raise Stop("不能以 --set 静默替换已说明的"+k+"。请保留补充原话并更新理解")
        if k=="题量":
            raw=re.fullmatch(r"(\d+)\s*(?:道题|题|道)?",v)
            if raw and ((explicit(TOTAL_ITEMS,text)-{int(raw[1])}) or
                    (F.get("题型分组") and int(raw[1])!=sum(g["数量"] for g in F["题型分组"]))):
                raise Stop("补答题量与总数或分组冲突，请核对原话")
            if not raw and (F.get("题型分组") or has_intent): raise Stop("题量请给明确总数")


def plan_text(t):
    f=t["需求"]
    rows=["题位计划"+("（配分由模型建议）" if f.get("配分来源")=="模型建议" else "")]
    i=0
    scores=f.get("分值安排",[])
    for row in positions(f.get("题型分组",[])):
        i+=1; score=row.get("每题") or (scores[i-1] if len(scores)>=i else None)
        rows.append(f'{i}. {row["题型"]}　'+(str(score)+" 分" if score else "分值待定"))
    if not i and scores:
        for no,value in enumerate(scores,1):
            rows.append(f'{no}. '+f.get("题型","题型待定")+"　"+(str(value)+" 分" if value else "分值待定"))
    elif not i: rows.append(f.get("题量","题量待定")+"　"+f.get("题型","题型待定"))
    total=f.get("总分")
    if total is None:
        totals={c["值"] for c in t.get("约束",[]) if c["类"]=="总分" and not c.get("撤销")}
        if len(totals)==1: total=next(iter(totals))
    if total: rows.append(f"总分 {total} 分")
    for where,modules in f.get("融合题位",{}).items():
        rows.append(("每题" if where=="*" else "题位 "+where)+" 独立检验　"+"、".join(modules))
    if f.get("融合模块") and not f.get("融合题位"): rows.append("独立检验　"+"、".join(f["融合模块"]))
    if f.get("版式要求"): rows.append("版式要求　"+f["版式要求"])
    from . import editions
    rows.extend(editions.descriptions(f))
    return "\n".join(rows)


def design_issues(t):
    """按教师给定次序核对设计卡，防止题量和总分正确但分组顺序错了。"""
    from .store import load_json
    if not t.files("设计.json") or not (t.get("需求理解") or t.get("需求",{}).get("题型分组") or t.get("需求",{}).get("融合")): return []
    f=t["需求"]; doc=load_json(t.path("设计.json"))
    if not isinstance(doc,dict) or not isinstance(doc.get("题"),list): return ["设计卡需要题目列表"]
    planned=list(positions(f.get("题型分组",[])))
    from . import fusion
    actual=doc["题"]; errors=fusion.intentions(t,doc)
    if planned and len(actual)!=len(planned): errors.append(f"计划 {len(planned)} 题，设计卡有 {len(actual)} 题")
    for i,(g,q) in enumerate(zip(planned,actual),1):
        if not isinstance(q,dict): errors.append(f"第 {i} 题格式异常"); continue
        kind=q.get("类型")
        family=("多选" if q.get("多选") else "单选") if kind=="选择" else kind
        if str(q.get("题号"))!=str(i) or g["类型"] not in (family,kind) or q.get("题型")!=g["题型"]:
            errors.append(f"第 {i} 题应为{g['题型']}，请按原计划核对顺序和题型")
        if g.get("每题") and q.get("分值")!=g["每题"]: errors.append(f"第 {i} 题应为 {g['每题']} 分")
    if f.get("总分") and sum(q["分值"] for q in actual if isinstance(q,dict) and type(q.get("分值"))==int)!=f["总分"]:
        errors.append(f"设计分值之和不等于要求的 {f['总分']} 分")
    return errors
