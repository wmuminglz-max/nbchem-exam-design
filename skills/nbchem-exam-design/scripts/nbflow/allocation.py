"""题位和配分的客观核算。不生成语义理解，不给模型预填题型。"""
from __future__ import annotations
import re
from .quantities import NUM,POINTS,num
from .store import Stop

SINGLE="单项选择题"
MULTI="多项选择题"
ALIASES=(
    (SINGLE,r"四选一(?:的?单选题?)?|单项选择题?|单选题?|(?:每题)?选(?:一[个项]|1[个项])(?:答案)?"),
    (MULTI,r"多项选择题?|多选题?"),
    ("选择题",r"选择题"),
    ("非选择题",r"非选择(?:大)?题"),
    ("填空题",r"填空题?"),
    ("有机推断题",r"有机推断题?"),
    ("有机合成题",r"有机合成题?"),
    ("实验题",r"实验(?:探究)?(?:大)?题?"),
    ("计算题",r"计算题?"),
    ("简答题",r"简答题?"),
    ("综合题",r"综合题?"),
    ("工艺流程题",r"工艺流程题?"),
    ("大题",r"大题"),
)
TYPE="(?:"+"|".join(p for n,p in ALIASES)+")"
DASH=r"(?:—{1,2}|–|～|~|－|-|至|到)"
SPAN=rf"第?\s*({NUM})\s*(?:题\s*)?{DASH}\s*第?\s*({NUM})\s*题"
RANGES=re.compile(rf"(?<![\d第]){SPAN}\s*(?:均|都|全部|全)?(?:是|为|作|用|安排|设为|采用|出|做|[:：])?\s*({TYPE})")
REVERSE=re.compile(rf"(?<![非单多])({TYPE})\s*(?:为|安排在|用|是|[:：])?\s*{SPAN}")
NUMBERED=re.compile(rf"第\s*({NUM})\s*题\s*(?:是|为|作|用|安排|设为|采用|出|做|[:：])?\s*({TYPE})(?!设计|数据|步骤|仪器|条件|结果|方案|装置|误差|原理|方法|过程|式)")
EACH=re.compile(rf"\s*[,，(（]?\s*(?:(?:每(?:道|小)?题|每道|各)(?:占|计|为|是|给|均)?\s*({NUM})\s*{POINTS}|({NUM})\s*{POINTS}\s*[/／]\s*(?:题|道))")
LABEL=re.compile(rf"(?<![非单多])({TYPE})\s*(?:每道(?:题)?|每题|各|每小题)\s*(?:为|计|占)?\s*({NUM})\s*{POINTS}")
FACT=re.compile(
    rf"(?<![第每这那\d一二两三四五六七八九十百])({NUM})\s*(?:道|个|题)\s*(?:均|都)?(?:是|为|做|用)?\s*({TYPE})"
    rf"|(?<![非单多])({TYPE})\s*(?:有|共|占|为|[:：])?\s*({NUM})\s*(?:道|个|题)(?!分)"
    rf"|(?<![非单多])({TYPE})\s*[×xX*✕]\s*({NUM})(?!\d|\s*分)(?:\s*(?:道|个|题))?")
IGNORE=r"(?:原定|原先|此前|上次|以往|旧卷|先前|原来|不是要|不要|并非|比如|例如|如果|若|假设|至少|最多|至多|不少于|不超过|任选|选做|删去|删掉|去掉|取消|不要按|不包括|含有|不含|未选|第|每)\s*$"


def label(name):
    return next((t for t,r in ALIASES if re.fullmatch(r,name)),name)


def compact(info):
    """模型可提交极简有序元组。只做可逆结构转换，不自行补分、选案或改任务。"""
    if not isinstance(info,dict) or not ("组" in info or "暂停" in info): return info
    out=dict(info)
    if "暂停" in out:
        hold=out.pop("暂停")
        if type(hold) is not bool or "阶段" in out: raise Stop("暂停只能填布尔值，与阶段选一个")
        if hold: out["阶段"]="仅计划"
    if "组" not in out: return out
    if "题型分组" in out: raise Stop("组与题型分组只交一种")
    rows=out.pop("组")
    if not isinstance(rows,list) or not rows: raise Stop("组须为按题位排列的非空列表")
    result=[]
    for i,g in enumerate(rows,1):
        if not isinstance(g,list) or len(g) not in (2,3) or not isinstance(g[0],str) or not g[0].strip():
            raise Stop(f"第 {i} 组写 [题型, 数量或题号范围, 每题分值]，末项可省")
        desc,count=g[:2]
        if isinstance(count,str):
            m=re.fullmatch(rf"第?\s*({NUM})\s*题?\s*{DASH}\s*第?\s*({NUM})\s*题?",count)
            if not m: raise Stop(f"第 {i} 组须填正整数或起止题号")
            start,end=map(num,m.groups())
            if start!=sum(r["数量"] for r in result)+1 or end<start:
                raise Stop(f"第 {i} 组题号重叠、倒序或有缺口，核实区间")
            count=end-start+1
        if type(count) is not int or not 1<=count<=999: raise Stop(f"第 {i} 组数量须为正整数，不超过999")
        points=g[2] if len(g)==3 else None
        values=points if isinstance(points,list) else [points]*count
        if len(values)!=count or any(v is not None and (type(v) is not int or v<0) for v in values):
            raise Stop(f"第 {i} 组分值应逐题对应，未知写 0 或省略")
        last=None
        for v in values:
            if last and last.get("每题")== (v or None):
                last["数量"]+=1
            else:
                last={"题型":label(desc.strip()),"数量":1}
                if v: last["每题"]=v
                result.append(last)
    out["题型分组"]=result
    return out


def without_examples(text):
    """只屏蔽明确声明与本次任务无关的引文。被采纳、无归属的引文均需保留。"""
    quote=r'“[^”\n]+”|「[^」\n]+」|『[^』\n]+』|"[^"\n]+"'
    def relevant(m):
        left=text[:m.start()].rstrip()
        right=text[m.end():].lstrip()
        past=r"(?:隔壁班|别的班|其他班|另一班|别班|上次|上回|去年|往年|旧卷|旧版|原来|之前|上一份|上一版|上一轮)"
        ignored=(re.match(r"[，,]?\s*(?:这句|这段|这条|那句)?(?:只是|原是|是|属于|仅为|仅是|为)(?:"+past+r"(?:的|用的|要的|[，,。；;\s]|$)|(?:举例|例子|示例|反例|举个例子|错误示范|错误理解))",right)
                 or re.match(r"[，,]?\s*(?:这句|这段|这条)?(?:不是|并非|不代表)(?:我|本次|这次|本班|现在|当前|本轮)",right)
                 or re.search(past+r"(?:的)?(?:安排|原话|计划|要求|例子|指令)(?:是|为|写着|写的是|说)?[：:]?\s*$",left))
        reused=re.search(r"(?:沿用|照搬|照用|照着|采用|按照|重复|按|参照)"+past+r"[^，。；;\n]*$",left)
        if ignored and not reused and not re.match(r"[^。；;\n]{0,20}(?:照此|照办|沿用|照旧|一样|相同|也按|也用|同样做|照做)",right):
            return " "*len(m[0])
        return m[0]
    return re.sub(quote,relevant,text)


def clean(text):
    """消去明确否定、往次安排。以空格占位，仍能回指教师原文。"""
    pattern=r"(?:不要按|不是要|不想要|不是每|上次|原定|原先|原来|此前|以前|先前|比如|例如|假如|如果|假设)[^，,。；;！!？?\n]*?(?=改成|改为|现在|这次|本次|而是|[，,。；;！!？?\n]|$)"
    # 已采纳的往次安排仍有效，清掉时间指示语，保留其后的数字及在原句中的位置。
    raw=without_examples(text)
    raw=re.sub(r"(?<!不要)(?<!不用)(?<!不得)(?<!别)(?<!不)(?:沿用|照用|照搬|照着|采用|按照|重复|按)(?:上次|原定|原先|原来|此前|以前|先前)(?:的)?",lambda m:" "*len(m[0]),raw)
    return re.sub(pattern,lambda m:" "*len(m[0]),raw)


def ranges(text):
    result=[]
    s=clean(text)
    covered=[]
    for pattern in (RANGES,REVERSE,NUMBERED):
        for m in pattern.finditer(s):
            if re.search(IGNORE,s[:m.start()].rstrip()): continue
            if any(a<m.end() and b>m.start() for a,b in covered): continue
            if pattern==NUMBERED:
                start=end=num(m[1]); kind=label(m[2])
                if re.match("中|内|的",s[m.end():]): continue
            elif pattern==RANGES:
                start,end=num(m[1]),num(m[2]); kind=label(m[3])
            else:
                start,end=num(m[2]),num(m[3]); kind=label(m[1])
            if start<1 or end<start: raise Stop("起止题号不成立，核对 "+m[0])
            rate=EACH.match(s,m.end())
            val=num(rate[1] or rate[2]) if rate else None
            stop=rate.end() if rate else m.end()
            if start==end and not rate:
                scalar=re.match(rf"\s*[,，]?\s*(?:整题|占|计|给|为)?\s*({NUM})\s*{POINTS}",s[stop:])
                if scalar: val=num(scalar[1]); stop+=len(scalar[0])
            result.append((start,end,kind,val,text[m.start():stop]))
            covered.append((m.start(),stop))
    # 只有一个孤立题号时，大多在指定改动位置，不能据此推断全卷。
    if len(result)==1 and result[0][0]==result[0][1] and result[0][0]!=1: return []
    ordered=sorted(result,key=lambda m:(m[0],m[1]))
    for a,b in zip(ordered,ordered[1:]):
        if a[1]>=b[0]: raise Stop("题号区间重叠，核对 "+a[4]+" 和 "+b[4])
    return ordered


def compatible(a,b):
    a,b=label(a),label(b)
    return a==b or "选择题" in (a,b) and {a,b}<={SINGLE,MULTI,"选择题"} or (
        "非选择题" in (a,b) or "大题" in (a,b)) and not {a,b}&{SINGLE,MULTI,"选择题"}


def direct(text):
    """只抽有数量及题型双方明示的局部约束。不能从不完整清单推出总数。"""
    s=clean(text)
    groups=[]
    for match in FACT.finditer(s):
        prefix=s[:match.start()].rstrip()
        if re.search(IGNORE,prefix) or re.search(r"(?:第|每|[–—~～\-至到])\s*$",prefix): continue
        if re.match("以上|以下|以内|之中|中选|任选|改成|改为|减少到",s[match.end():]): continue
        n=num(match[1] or match[4] or match[6])
        name=label(match[2] or match[3] or match[5])
        rate=EACH.match(s,match.end())
        if not rate and n==1:
            rate=re.match(rf"\s*({NUM})\s*{POINTS}",s[match.end():])
        value=num(next(v for v in rate.groups() if v)) if rate else None
        if n:
            groups.append((name,n,value,match.start(),match.end()))
    return groups


def current(text):
    return projection(text)[0]


def projection(text,quote=''):
    """只将本次可核实的要求交给数量和分值核对，原话另存。"""
    cleaned=clean(text)
    changes=list(re.finditer(rf"(?:题量|总题数|题数|全卷|整卷)\s*(?:改为|改成|调整为|换成|改到|调整成|减到|增加到|最终定为)\s*({NUM})\s*(?:道题|题)",cleaned))
    if not changes:
        from .revisions import resolve,arithmetic,selected,numbered
        ranges_now=numbered(text)
        if ranges_now: return ranges_now,None
        plan=resolve(text) or selected(text,quote) or arithmetic(text)
        return (plan.text,plan) if plan else (text,None)
    last=changes[-1]
    tail=text[last.end():]
    qty=num(last[1])
    if sum(n for _,n,*_ in direct(tail))==qty or sum(b-a+1 for a,b,*_ in ranges(tail))==qty:
        return " "*last.start()+text[last.start():], None
    return text,None


def exhaustive(text,facts):
    """完整枚举可用于核算多出来的题。含余项、总分小计或上下限时不推断总数。"""
    if not facts: return False
    s=clean(text)
    if re.search(r"其中|含|包括|任选|选做|至少|至多|不得超过|可选|比如|例如|若干|余下|其余|剩余|其他|剩下|头尾|首尾|中间|调整|改成|加在|后面再|改[为到]|挑选|以外|之外|等题|题等|备选|可以|另有|待定",s): return False
    # 只有相邻且完整的并列清单才按合计核对。中间可以有“每题 N 分”。
    for i,(_,_,_,start,end) in enumerate(facts):
        rate=EACH.match(s,end)
        if rate: end=rate.end()
        if i+1<len(facts):
            if not re.fullmatch(r"(?:[\s、，,；;+＋与及和再加另配出补然后接着有跟最后共并且为还道题]|各自)*",s[end:facts[i+1][3]]): return False
        elif not re.fullmatch(r"(?:[\s，,。；;！!]|即可|就行|就好|只给计划|先给计划|先不要写题|先别写题|不要写题|就这些)*",s[end:]): return False
    return not re.search(rf"{NUM}\s*(?:道|题|个)|先来|先给|先出|部分|只规定|前面|开头|最后|收尾|第",s[:facts[0][3]])


def check(text,groups,count):
    """核对模型已给出的题位。数量、题型冲突时只返回原句，不以另一份计划替换。"""
    if not groups: return
    slots=[g for g in groups for _ in range(g["数量"])]
    spans=ranges(text)
    for start,end,name,value,raw in spans:
        if end>count: raise Stop("题号超过提交的题量，核对 "+raw)
        for g in slots[start-1:end]:
            if label(g["题型"]) in {n for n,_ in ALIASES} and not compatible(name,g["题型"]):
                raise Stop("题型与教师指定的题号区间不符，核对 "+raw)
            if value and g.get("每题")!=value: raise Stop("逐题分值与区间不符或遗漏，核对 "+raw)
    if spans:
        # 连续且完整的区间清单已经给出末题号。只有明示另有题位时才允许追加。
        last=spans[-1][1]
        closed=spans[0][0]==1 and all(a[1]+1==b[0] for a,b in zip(spans,spans[1:]))
        if closed and count>last and (len(spans)>1 or last>1):
            from . import intent
            tail=text[text.rfind(spans[-1][4])+len(spans[-1][4]):]
            stated=intent.explicit(intent.TOTAL_ITEMS,clean(text))
            extra=direct(tail) or re.search(r"另外|另有|另加|再来|再出|加上|余下|其余|最后|后.{0,5}(?:道|题)|压轴|收尾|续加|之后|剩下|追加|其后",tail)
            if count not in stated and not extra: raise Stop("分组在末题号之后增加了未列出的题位，请核对原话")
        return
    facts=direct(text)
    if not facts: return
    # 例示、选择方案、包含关系不能机械等同于逐题清单。
    if re.search("任选|至少|至多|二选一|选做|方案[一二AB]|可选|例如|或者|也可|有一[道题]|[道题]中.{0,10}选|合计.{0,8}等分|按题型排序",text): return
    if re.search("其中|包括|包含",text) and sum(x[1] for x in facts)!=count:
        # “8道选择题，其中6道单选”有包含关系，不能按清单相加。
        if any(compatible(a,b) and a!=b for a,*_ in facts for b,*_ in facts): return
    total=sum(n for _,n,_,_,_ in facts)
    by_type={}
    for name,n,*_ in facts: by_type[name]=by_type.get(name,0)+n
    if all(label(g["题型"]) in {name for name,_ in ALIASES} for g in groups):
        for name,n in by_type.items():
            if sum(compatible(name,g["题型"]) for g in slots)<n:
                raise Stop("题型数量少于原话明确要求，核对 "+name)
    if total<count and len(facts)==1 and re.search(r"(?:余下|剩下|其余|其他).{0,6}"+TYPE,text):
        name,n,*_=facts[0]
        if sum(compatible(name,g["题型"]) for g in slots)!=n: raise Stop("核对明确给出的首组与剩余题数")
    if total<count and exhaustive(text,facts):
        raise Stop("题型清单之外又多出了题位，请核对原话")
    if total!=count: return
    if re.search("头尾|补到前面|加在前面|前面再加|置于最前|不要排|调换|顺序不限|打乱|混排|穿插|随意|随机|倒序|反过来|顺序你定",text): return
    offset=0
    known={name for name,_ in ALIASES}
    for name,n,v,start,end in facts:
        for g in slots[offset:offset+n]:
            if label(g["题型"]) in known and not compatible(name,g["题型"]):
                raise Stop("题型次序与明示的分组不符，核对 "+text[start:end])
            if v and g.get("每题")!=v: raise Stop("分组分值与明确的分值不符，请核对 "+text[start:end])
        offset+=n


def uniform(text):
    return {num(m[1]) for m in re.finditer(rf"(?:全部|所有|全卷|每道题均|统一)(?:题目?|的题)?(?:都|一律|均|按|为|每题|每道|各|每道题)*\s*({NUM})\s*{POINTS}",clean(text))}


def legacy_spans(text,fields):
    """无语义文件的兼容入口。区间不连续时不把末题号当数量。"""
    spans=ranges(text)
    if not spans: return False
    if spans[0][0]!=1 or any(a[1]+1!=b[0] for a,b in zip(spans,spans[1:])):
        raise Stop("题号区间缺少题位。请根据完整原话用 --intent 列明题位，不能把末题号当题数")
    import intake
    groups=[]
    for start,end,kind,rate,raw in spans:
        g=dict(题型=kind,数量=end-start+1,类型=intake._family(kind))
        if rate: g["每题"]=rate
        groups.append(g)
    count=spans[-1][1]
    from . import intent
    stated=intent.explicit(intent.TOTAL_ITEMS,clean(text))
    if (len(spans)==1 and count==1 and (stated and min(stated)>count or direct(text))):
        return False
    if stated and (len(stated)>1 or min(stated)<count):
        raise Stop("明示总数与题号区间冲突，请核对教师原话")
    if stated and count<min(stated):
        # 连续区间后，可继续给出定长尾段及逐题分值。只在数量和分数都能核对时补入。
        tail=text[text.rfind(spans[-1][4])+len(spans[-1][4]):]
        tail_match=re.search(rf"(?:最后|余下|其余|后)\s*({NUM})\s*(?:道|题)(?:均|都)?(?:为|是|用)?\s*({TYPE})",tail)
        if tail_match and num(tail_match[1])+count==min(stated):
            n=num(tail_match[1])
            appendix=tail[tail_match.end():]
            ordered=re.match(r"[,， ]*(?:按|分别|依次)(?:为|给)?([零一二三四五六七八九十百两0-9、,，分和与及 ]+分)",appendix)
            rate=EACH.match(appendix)
            tail_scores=unpack_scores(ordered[1]) if ordered else [num(rate[1] or rate[2]) if rate else None]*n
            if len(tail_scores)!=n: raise Stop("末组所列分值个数与题数不符")
            kind=label(tail_match[2])
            for v in tail_scores:
                if groups[-1]["题型"]==kind and groups[-1].get("每题")==v: groups[-1]["数量"]+=1
                else: groups.append(dict(题型=kind,数量=1,类型=intake._family(kind),**({"每题":v} if v else {})))
            count+=n
    if stated and count<min(stated):
        fields["题量"]=f"{min(stated)} 题"
        fields["题型数量"]=intake._counts(groups)
        return True
    fields["题型分组"]=groups
    fields["题型数量"]=intake._counts(groups)
    fields["题量"]=f"{count} 题"
    fields["题型"]="、".join(dict.fromkeys(g["题型"] for g in groups))
    if any("每题" in g for g in groups):
        scores=[g.get("每题") for g in groups for _ in range(g["数量"])]
        fields["分值安排"]=scores
        if all(scores): fields["总分"]=sum(scores)
    return True


def unpack_scores(raw):
    return [num(t[0]) for t in re.finditer(NUM,raw)]


def legacy_list(text,fields):
    """旧命令只展开能逐项核算的明确清单。缺项、可选或数据相冲突时不强行补齐。"""
    import intake
    from . import intent
    s=clean(text)
    if re.search(r"其中|任选|至少|至多|不超过|不少于|选做|或者|也可|可选|组内|原题|只改|[和与]往年|配图.{0,3}题",s): return False
    facts=direct(s)
    # 两种明示题型分别给出位置，后文统一给出“各 N 道”。
    ends=re.search(rf"({TYPE})(?:开头|起步|开局|在前).{{0,15}}?({TYPE})(?:收尾|结尾|压轴|在后)[^；;]{{0,28}}?(?:两种|这两种)(?:题型|题)各({NUM})道",s)
    if ends and not facts:
        facts=[(label(ends[i]),num(ends[3]),None,ends.start(i),ends.end(i)) for i in (1,2)]
    # 仅当前文只有一组且改口再次引用原数量时，才允许绑定“原来 N 个，改为 M 个”。
    revised=re.search(rf"(?:原先|原来|原定|上次)[^。；;，,]{{0,8}}?({NUM})(?:道|个|题)({TYPE})[，,。；;](?:现在|这次)?({NUM})(?:个|题|道)改[成为]({NUM})(?:道|个|题)[，,。；;][^。；;，,]{{0,5}}?(前面|后面|末尾|开头)(?:再)?(?:加|补|添)",text)
    if revised and len(facts)==1 and num(revised[1])==num(revised[3]) and revised.end()<=facts[0][3]:
        entry=(label(revised[2]),num(revised[4]),None,revised.start(4),revised.end(4))
        facts.append(entry) if revised[5] in ("前面","开头") else facts.insert(0,entry)
    if not facts and not re.search(r"各一半|各半|各.{1,3}道",s): return False
    # 单独给出的总题量与局部计数分开。
    sums=intent.explicit(intent.TOTAL_ITEMS,s)
    for m in re.finditer(rf"(?<![第每这那\d一二三四五六七八九十])({NUM})\s*(?:道题|题(?!型|图|号))",s):
        if any(start<=m.start()<end for *_,start,end in facts): continue
        if re.search(r"第|每|其中|最后|先|前|后|开头|其余|再|压轴|末|[—–~～\-至到]",s[max(0,m.start()-2):m.start()]): continue
        if re.match("各|每|是|填|为|选",s[m.end():]): continue
        sums.add(num(m[1]))
    for m in re.finditer(rf"(?:排成|总共|一共|共计|改成|换成|全卷共?)\s*({NUM})\s*道(?!题)",s):
        if not any(a<=m.start(1)<b for *_,a,b in facts): sums.add(num(m[1]))
    if len(sums)>1: return False
    n=next(iter(sums),0)
    # 末尾重复的是某一类合计，不再加作题目。
    rates={}
    clean_facts=[]
    for name,qty,v,start,end in facts:
        aggregate=re.match(rf"\s*(?:合计|共计|一共|总计)\s*({NUM})\s*{POINTS}(?:且|并|，)?(?:均分|等分)",s[end:])
        if aggregate and sum(r[1] for r in clean_facts if r[0]==name)==qty:
            if num(aggregate[1])%qty: return False
            rates[name]=num(aggregate[1])//qty
        else: clean_facts.append((name,qty,v,start,end))
    facts=clean_facts
    slots=[]
    for i,(name,qty,v,start,end) in enumerate(facts):
        if not 1<=qty<=999 or len(slots)+qty>999: return False
        tail=s[end:facts[i+1][3] if i+1<len(facts) else len(s)]
        if not v and qty==1:
            scalar=re.match(rf"(?:(?:\s*[,，]?\s*(?:含|有|分|设|下设|分为)\s*{NUM}\s*个?小?问)?\s*[,，]?\s*(?:整道|全题|整题|共|计|给|占)(?:给|计)?)\s*({NUM})\s*{POINTS}",tail)
            if scalar: v=num(scalar[1])
        vector=re.match(r"\s*[,，]?\s*(?:分值)?(?:分别|依次)(?:为|是|给)?\s*([\d零一二三四五六七八九十两百、与和及分 ]+分)",tail)
        vals=unpack_scores(vector[1]) if vector else [v]*qty
        if len(vals)!=qty: return False
        slots.extend((name,x) for x in vals)
    half=re.search(rf"({TYPE})\s*(?:和|与|、)\s*({TYPE})\s*(?:各一?半|各占一半)",s)
    if half and n and n%2==0 and not slots:
        slots=[(label(half[1]),None)]*(n//2)+[(label(half[2]),None)]*(n//2)
    if not slots: return False
    if re.search("头尾各|首尾各",s) and len(facts)==2:
        slots+=slots[:facts[0][1]]
    if n and len(slots)<n:
        rest=re.search(rf"(?:其余|剩下|余下|其他)(?:的|题目?|小题)?\s*(?:均|全|都)?(?:为|是|用|做|出)?\s*({TYPE})",s)
        if not rest:
            exception=re.search(rf"除最后一(?:题|道)(?:为|是)({NUM})分(?:的)?({TYPE})外[，,]?均为每题({NUM})分的({TYPE})",s)
            if not exception: return False
            slots.extend([(label(exception[4]),num(exception[3]))]*(n-len(slots)-1))
            slots.append((label(exception[2]),num(exception[1])))
        else:
            remaining=[(label(rest[1]),None)]*(n-len(slots))
            slots=remaining+slots if "最后" in s[:facts[0][3]] else slots+remaining
    if n and n!=len(slots): return False
    if not n and re.search("其余|剩下|余下",s) and not re.search(rf"(?:其余|剩下|余下)\s*{NUM}",s): return False
    if not n and re.search(r"(?:^|[，。、；;])[^，。、；;]{0,5}第\s*"+NUM+"题",s) and not re.search("每题",s): return False
    if len(facts)>1 and not revised and re.search(r"前面再加|加在前面|顺序相反|倒过来",s): return False
    if not any(x[1] for x in slots) and len(facts)==1:
        # 明确分段给分但题型相同，不能把头尾两段误作新题。
        sub=re.findall(rf"(?:头|前|后|末)\s*({NUM})\s*(?:道|题)(?:每题|各)\s*({NUM})\s*{POINTS}",s)
        if sub and sum(num(a) for a,b in sub)==len(slots):
            slots=[(facts[0][0],num(b)) for a,b in sub for _ in range(num(a))]
    for m in re.finditer(rf"(?<![非单多])({TYPE})\s*(?:(?:每道(?:题)?|每题|各|每小题)\s*(?:为|计|占)?)?\s*({NUM})\s*{POINTS}",s):
        if any(a<=m.start()<b for *_,a,b in facts): continue
        k=label(m[1])
        if k in rates and rates[k]!=num(m[2]): return False
        rates[k]=num(m[2])
    same=uniform(s)
    same.update(num(m[1]) for m in re.finditer(rf"(?:均为|都是|都按|每题均为|一律)\s*({NUM})\s*{POINTS}",s))
    if len(same)>1: return False
    if len(facts)>1 and slots[-1][1] and not any(v for _,v in slots[:-facts[-1][1]]) and not rates and re.match(r"\s*[,，]\s*每(?:小?题|道)",s[facts[-1][4]:]):
        same.add(slots[-1][1])
    uniform_rate=next(iter(same),None)
    vector=re.search(r"各题(?:的)?分值(?:依次|分别)(?:是|为)?([0-9零一二三四五六七八九十百两、,，与和及分 ]+分)",s)
    values=unpack_scores(vector[1]) if vector else [None]*len(slots)
    if len(values)!=len(slots): return False
    groups=[]
    scores=[]
    for (name,v),value in zip(slots,values):
        proposed={a for a in (v,value,rates.get(name),uniform_rate) if a is not None}
        if len(proposed)>1 or 0 in proposed: return False
        score=next(iter(proposed),None)
        scores.append(score)
        if groups and groups[-1]["题型"]==name and groups[-1].get("每题")==score: groups[-1]["数量"]+=1
        else:
            g={"题型":name,"类型":intake._family(name),"数量":1}
            if score: g["每题"]=score
            groups.append(g)
    known=intent.explicit(intent.TOTAL_POINTS,s)
    if all(scores) and known and known!={sum(scores)}: return False
    fields.update(题量=f"{len(slots)} 题",题型分组=groups,题型数量=intake._counts(groups),题型="、".join(dict.fromkeys(g["题型"] for g in groups)))
    if any(scores): fields["分值安排"]=scores
    if all(scores): fields["总分"]=sum(scores)
    return True
