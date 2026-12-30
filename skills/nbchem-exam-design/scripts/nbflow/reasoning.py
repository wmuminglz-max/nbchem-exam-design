"""捷径与跨问提示。文本相似只是审查线索；确证泄答、无解或多解另由逐题证据退回。"""
from difflib import SequenceMatcher
import re
from . import text as T, checks, reading, clues, evidence
from .store import Stop, key


def compact(s):
    x=re.sub(r"的最终产物(?:是|为)|最终生成|可经|可得|生成|得到|产物为|可被|可由|可以|可|能|为|得|说明|请回答|填标号|叙述|指出|的|进行|反应后|反应前|混有|采用|洗涤|用","",T.norm(s))
    return re.sub(r"[，、：,.:；;（)()①-⑨▲?？。]","",x)


def _chunks(raw):
    # 以行首题号为边界，页眉页脚和跨页不终止同题。
    text=re.sub(r"(?m)^.*(?:【页\d+】|第\s*\d+\s*页.{0,6}共\s*\d+\s*页).*\n?","",raw)
    text=reading.normalize(text)
    matches=list(re.finditer(r"(?m)^\s*(?:#+\s*)?(\d{1,3})[ \t]*(?:[．、]|\.(?!\d))",text))
    if not matches and re.search(r"(?m)^\s*(?:[A-D][．.、]|[（(]1[）)])",text):
        return [T.Item("1",text)]
    return [T.Item(m[1],text[m.start():matches[i+1].start() if i+1<len(matches) else None]) for i,m in enumerate(matches)]


def attribution(s):
    simple=T.norm(s)
    # 只在已知是双变量时检查强归因。提问是否能归因，不能直接按条件缺失退回。
    if not re.search(r"原因|归因|导致|引起|造成|影响",simple): return ""
    if re.search(r"能否|能不能|是否|可否|有无依据|评价|证据.*充分|足以.*吗|能.*吗|判断.{0,12}成立|是否足以",simple): return "评价"
    if re.search(r"唯一原因|单一原因|确定.{0,20}原因|一定是.{0,12}(?:引起|造成)|证明.{0,20}仅由",simple): return "强归因"
    return ""


def _overlap(first,second):
    x,y=compact(first),compact(second)
    match=SequenceMatcher(None,x,y,autojunk=False).find_longest_match(0,len(x),0,len(y))
    return x[match.a:match.a+match.size]


# 图上要读的量有时在题干中只以上位概念出现。仅在同一类曲线内关联，绝不据此判错。
_CURVES=(
    (r"(?:电池|电解池|电解装置|电极|盐桥)",r"电池|电极|[阴阳正负]极|盐桥|电流|电解池|电极反应|电子.{0,5}(?:移向|流向|流经)|[a-z甲乙丙丁]极|图中"),
    (r"滴定(?:曲线|图)|滴定.{0,9}曲线",r"滴定|中和点|突跃|pH|指示剂|[终起拐交]点|标准液|[横纵]坐标|图中|[A-Za-z甲乙丙丁]点"),
    (r"溶解度曲线",r"溶解度|饱和|析出|温度|结晶|[拐交]点|[横纵]坐标|图中|[A-Za-z甲乙丙丁]点"),
    (r"(?:能量|反应历程|能垒).{0,5}(?:图|曲线)",r"能量|活化能|能垒|过渡态|中间(?:体|产物)|催化剂|焓变|吸热|放热|[横纵]坐标|图中|[A-Za-z甲乙丙丁]点"),
    (r"(?:时间|速率|浓度).{0,5}曲线",r"时间|速率|平衡|浓度|斜率|[横纵]坐标|图中|[A-Za-z甲乙丙丁]点"),
)


def _labeled_object(stem,statement):
    """仅在题干明示代号且该项指回同一对象时采用。排除化学式及拉丁单词中的字母。"""
    desc=r"(?:有机物|化合物|物质|试剂|样品|中间体|原料|产物|分子|溶液|装置|烃|衍生物|醇|醛|酯|醚|有机酸|混合物|配合物|某盐|盐类|晶胞|离子|单质|气体|聚合物|化合物的代号|标为|记为|标作)"
    pattern=desc+r"\s*[“「]?\s*([A-Z])(?![A-Za-z0-9])"
    for m in re.finditer(pattern,T.plain(stem)):
        symbol=m[1]
        if re.search(rf"(?<![A-Za-z0-9]){symbol}(?![A-Za-z0-9])",T.plain(statement)):
            return m[0].strip()
    return ""


def _procedure(phrase,question,part):
    """问法变了仍可能在考同一操作。只关联在前一小问中唯一出现的明确操作。"""
    if not re.search(r"目的|作用|原因|为什么|好处|理由|意义",question): return ""
    steps=r"搅拌|振荡|抽滤|过滤|冷凝|分液|蒸馏|冷却|蒸发|萃取|洗涤|趁热过滤|用水浴|重结晶|移液|静置|回流|缓慢滴加|通入氮气"
    actions={a for a in re.findall(steps,question) if a in phrase and part.count(a)==1}
    if len(actions)!=1: return ""
    action=actions.pop()
    # 两次用同样的操作，操作对象不同，不能只比动词就断定已给答案。
    stages=r"溶解|蒸发|结晶|洗涤|转移|分液|萃取|配制|冷却|加热|滴定|蒸馏"
    names=lambda s:set(re.findall(stages,s))-{action}
    a,b=names(phrase),names(question)
    if a and b and not a&b: return ""
    return action


def _shared_object(stem,statement):
    """允许同一个对象与所比较的物理量分隔出现。一个短公用词不够。"""
    alias=_labeled_object(stem,statement)
    if alias: return alias
    x,y=compact(stem),compact(statement)
    for graph,terms in _CURVES:
        if re.search(graph,x):
            match=re.search(terms,y)
            if match: return match[0]
    blocks=SequenceMatcher(None,x,y,autojunk=False).get_matching_blocks()
    named=[x[p.a:p.a+p.size] for p in blocks if p.size>=3 and re.search("[\u4e00-\u9fff]",x[p.a:p.a+p.size])]
    named=[a for a in named if not re.fullmatch(r"正确是|不正确|下列各项|符合条件|一定正确|下列说法|下列叙述|根据图示|根据以上",a)]
    if len(named)>=2: return "、".join(named)
    return named[0] if named and len(named[0])>=4 else ""


def _statements(options):
    """图题有的命题很短。排除一组纯数值、代号或仅列物质名的题，不能要求每句都长。"""
    parts=[compact(x) for x in options]
    return (all(len(x)>=4 and len(re.findall(r"[\u4e00-\u9fff]",x))>=2 for x in parts)
            and (sum(len(x)>=7 for x in parts)>=2 or
                 all(re.search(r"属于|含|反应|导电|是|有|易溶|难溶|不溶|生成|大于|小于",x) for x in parts))
            and sum(bool(re.search(r"是|含|均|都|属于|只有|有|等于|反应|难溶|易溶|溶于|增|减|生成|发生|不|能|为|存在|可以|达到|大于|小于",x)) for x in options)>=2)


def _requests_expression(stem):
    """要求选出式子时才查形式，问陈述、原因、组合或判断依据时允许文字。"""
    if re.search(r"(?:哪一?[条种项个]|选出).{0,6}式子.{0,16}(?:反应|电离|水解)",stem): return True
    if re.search(r"(?:对|关于|依据|根据|由).{0,25}(?:所给|上述|下述|该|此)?(?:方程式|反应式|电离式).{0,20}(?:分析|评价|说法|叙述|判断|解释)",stem): return False
    if re.search(r"编号|①|组合|理由|评价|表述|解释|下列(?:分析|判断|说法|叙述)|有关.+的说法",stem) and not re.search(r"(?:选出|哪项|哪一项|哪条|哪一条|书写).{0,24}(?:方程式|反应式|电离式)",stem):return False
    return bool(re.search(r"方程式|反应式|电离式|电极式|(?:表示|描述|写出)[^？。；]{0,30}(?:电离|水解|电极反应|氧化还原反应)(?:的是|的有|的是哪|过程|$)",stem))


def _expression(raw):
    # pH=7、K=常数及质量比不能凑作另一个反应式。
    s=clues.norm(raw)
    if re.search(r"⇌|⇋|⟶|→|⇄|->|<=>",s): return True
    for m in re.finditer("=+",s):
        a,b=s[:m.start()],s[m.end():]
        if re.search(r"(?:pH|pK[a-z]?|Δ[HG]|K[acwp]?|E|[cmnv]\([^)]*\))$",a): continue
        if re.search(r"[A-Z]|e[-−]",a) and re.search(r"[A-Z]|e[-−]",b) and re.search(r"[+]|[A-Z][a-z]?\d|[A-Z][a-z]?[A-Z]",a+b): return True
    return False


def _fact_form(sentence):
    """仅调换可定位的条件和受事。保留物质、先后、程度、正负、单位和数值，拒绝按词袋比对。"""
    s=T.norm(sentence)
    s=re.sub(r"^(?:\d{1,2}[.．、](?!\d))?(?:\(\d+分\))?(?:已知[:，,]?)?","",s)
    # 将句首和句中的同一条件单独提取。多个条件不重新排列。
    m=re.search(r"(?:在)?(常温常压下|室温下|常温下|高温下|低温下|工业上|实验室中|标准状况下|[+-]?\d+(?:\.\d+)?℃时),?",s)
    cond=m[1] if m else ""
    if m:s=s[:m.start()]+s[m.end():]
    # “在乙醇中微溶”和“微溶于乙醇”只改变语序。交换溶质与溶剂不相等。
    desc=r"(极易溶|易溶|可溶|能溶|微溶|难溶|不溶|溶)"
    p=re.fullmatch(r"([^,。]{1,26}?)在([^,。]{1,16}?)中"+desc,s)
    if p:return ("溶解",cond,p[1],p[2],p[3])
    p=re.fullmatch(r"([^,。]{1,26}?)"+desc+r"于([^,。]{1,16})",s)
    if p:return ("溶解",cond,p[1],p[3],p[2])
    # 制备的工艺与产物分别对齐。只支持完整句，不能由关键词相似推定同义。
    method=r"(?:可以|可|能)?(?:采用|通过|利用|用|由)([^,。]{2,38}?)(?:的方法|法)?"
    p=re.fullmatch(method+r"(?:来)?(?:制备|制取|制得|获得)([^,。]{1,20})",s)
    if p:return ("制备",cond,p[1],p[2])
    p=re.fullmatch(r"([^,。]{1,20}?)"+method+r"(?:来)?(?:制备|制取|制得|获得)",s)
    if p:return ("制备",cond,p[2],p[1])
    return ("按序",cond,s)


def _repeated(stem,statement):
    x=T.norm(statement)
    if (re.search("摘录|重复|转述|摘抄|直接从材料",T.norm(stem)) or len(x)<8
        or re.fullmatch(r"[\d+.−-]+(?:[*x]10[\^{}−+\d-]+)?[a-zA-Z0-9./·⁻%℃\-]*",x)):return False
    sentences=[piece for piece in re.split(r"[。；;？?！!\n]",T.norm(stem)) if piece]
    form=_fact_form(x)
    for sentence in sentences:
        given=_fact_form(sentence)
        if given==form:return True
        # 题干“物质 X”在选项中简称“X”时，仅允许省去这一层泛称。
        if (form[0]==given[0]=="溶解" and re.fullmatch("[A-Z]",form[2])
                and re.fullmatch(r"(?:物质|化合物|有机物|试剂|样品)"+form[2],given[2])
                and given[1]==form[1] and given[3:]==form[3:]):return True
    # 保留原来对摘句的检查。短语、否定和数字也必须能在同一句找到。
    pieces=[compact(t) for t in re.split(r"[，,。；;]",x) if compact(t)]
    if sum(map(len,pieces))<8:return False
    qualifiers=r"不|无|未|非|仅|只|都|均|一定|可能|必须|全部|完全|部分|至少|至多|[+-]?\d+(?:\.\d+)?"
    for sentence in sentences:
        # 题号和分值不参与化学数字比较。
        core=re.sub(r"^(?:\d{1,2}[.．、](?!\d))?(?:\(\d+分\))?","",sentence)
        # 物质图、表题注不是反应计量。限定词和数值要与选项一致。
        cue=r"(?:参见|如|见|详见|根据|附)?(?:图|表)\d+(?:[-.]\d+)?"
        if re.findall(qualifiers,re.sub(cue,"",core))!=re.findall(qualifiers,re.sub(cue,"",x)):continue
        if _fact_form(core)[1]!=form[1]:continue
        rest=compact(core)
        for piece in pieces:
            if piece not in rest:break
            rest=rest.split(piece,1)[1]
        else:return True
    return False


def confounded(s):
    """只判断明示的同源等量滤液、浓缩后体积不同且冷速不同。复杂实验仍请核对。"""
    x=T.norm(s)
    if not (re.search(r"两份(?:等量|等体积|等质量)(?:同组成|同种|同一|同浓度)?(?:滤液|溶液)",x)
            and re.search(r"(?:快冷|快速冷却|迅速冷却).{0,18}(?:慢冷|缓慢冷却)|一快一慢|冷却快慢(?:也)?不同|降温速率(?:也)?不同",x)
            and re.search("浓缩",x)
            and not re.search("再稀释|补水|对照组|控制实验|调至相同|相同浓度|浓度相同|定容至|另取",x)): return False
    m=re.search(r"浓缩(?:至|到)(\d+(?:\.\d+)?)(?:mL|毫升)?(?:和|、|与|,)(\d+(?:\.\d+)?)(?:mL|毫升)",x,re.I)
    return bool(m and float(m[1])!=float(m[2]))


def signals(raw):
    """返回需要落实的题位、证据和建议，始终保留原题。"""
    items=_chunks(re.split(T.KEY,raw)[0])
    out=[]
    def add(it,kind,source,fix):
        out.append({"题位":it.no,"类型":kind,"证据":source,"建议":fix})
    old=[]
    for it in items:
        stem=T.norm(it.stem)
        marked=bool(re.search(r"\[图\]|如图|图示|图中|[下上右左附据看读]图|结构见图|图\d+",stem))
        if it.options and not it.parts:
            eq=[k for k,s in it.options.items() if _expression(s)]
            if len(eq)<len(it.options) and _requests_expression(stem):
                k=eq[0] if eq else "A"
                note=("仅 "+"、".join(eq)+" 项给出式子 “"+T.plain(it.options[k])[:66]+"”" if eq else "选项中没有可供判断的完整式子")
                sentence=T.norm(it.options[k])
                if "苯酚钠" in sentence and "CO2" in sentence and "Na2CO3" in sentence:
                    note+="。随包选必三第三章第2节 p65 给出 NaHCO3，复核反应条件"
                add(it,"选项形式",note,"四项均给可判断的反应式，重核产物、守恒和正确集合")
            named=[]
            if marked:
                for k,s in it.options.items():
                    overlap=_shared_object(it.stem,s)
                    if overlap: named.append((k,overlap))
                implicit=sum(bool(re.match(r"(?:该|此|它|其|分子中|分子内|能与|可与|可发生|能发生|含有|不含|所有碳原子)",clues.norm(s))) for k,s in it.options.items() if k not in dict(named))
                if len(named)==1 and implicit<2 and _statements(it.options.values()) and sum(len(_overlap(it.stem,i))>=3 for i in it.options.values())<2:
                    k,w=named[0]
                    add(it,"情境脱节",f"仅 {k} 项有明显关联线索“{w[:24]}”，其余项可能脱离图示对象",
                        "分别遮图和可替代图的名称，逐项判断。若能绕过读图，统一各项的作答对象")
            if not any(r["题位"]==it.no and r["类型"]=="情境脱节" for r in out):
                note=clues.related(it.stem,it.options,named)
                if note: add(it,"情境脱节",note,"逐项核对所指物质、图表依据和操作，改成对同一对象的可判陈述")
            for k,s in it.options.items():
                hint=clues.cause(it.stem,s)
                if _repeated(it.stem,s) or hint:
                    add(it,"题干复述",f"{k} 项“{T.plain(s)[:54]}”"+(hint or "可能从题干直接取得"),"对照已知条件、反应方向和设问。若无需推理即可得分，隐去原结论后重新试做")
                for no,letter,previous in old:
                    if no==it.no: continue
                    common=_overlap(s,previous)
                    if len(common)>=10 and len(common)>=.55*min(len(compact(s)),len(compact(previous))):
                        add(it,"疑似重复",f"{no}{letter} 与 {it.no}{k} 都涉及“{common[:34]}”","比对学生实际任务和评分依据，选项重合不能证明泄答")
                old.append((it.no,k,s))
        # 非选择题也可能在已知中提前给出所求，或在嵌套选择项中直接复现已知。
        if not it.options or it.parts:
            for num,block in (it.parts or {0:it.text}).items():
                head=re.split(r"(?m)^\s*[A-D][.．、]",block)[0]
                label=f"（{num}）" if num else ""
                clue=clues.result_clue(head,it.stem if num else "")
                if clue: add(it,"题干复述",label+clue,"只保留起始物和必要现象，或改考配平、条件及依据")
                for m in re.finditer(r"(?m)^\s*([A-D])[.．、]\s*([^\n]+)",block):
                    info=clues.cause(it.stem+"。"+head,m[2])
                    if info or _repeated(it.stem+"。"+head,m[2]):
                        add(it,"题干复述",label+m[1]+" 项“"+m[2][:46]+"”"+(info or "复述了已知"),"隐去待考结论，保留推导条件，重新试做")
        for other,n,excerpt,prop in clues.indirect(it.parts):
            add(it,"跨问提示",f"第{it.no}（{other}）“{excerpt}”直接提示（{n}）所求的{prop}","删除前后问中提前给出的数值或名称，重新逐问试答")
        for n,part in it.parts.items():
            if not re.search("作用|目的|原因|解释|为什么|理由|原理|有何好处|好处|意义",part): continue
            question=re.split(r"(?m)^\s*[A-D][.．、]",part)[0]
            for other,block in it.parts.items():
                if other==n: continue
                for m in re.finditer(r"(?m)^\s*([A-D])\s*[．.、]\s*([^\n]+)",block):
                    phrase=m[2]
                    common=_overlap(phrase,question)
                    if len(common)<4:
                        alt=_overlap(clues.action(phrase),clues.action(question))
                        common=alt if len(alt)>=3 and re.search("加|洗|过滤|冷却|转入",alt) else _procedure(phrase,question,block)
                        if not common: continue
                    extra=re.split(r"便于|有利于|可以|可使|能够|从而|为了|使得|以便|目的是|可|能|以|用于|是为",phrase,maxsplit=1)
                    if len(extra)>1 and len(compact(extra[-1]))>=3:
                        add(it,"跨问提示",f"第{it.no}（{other}）{m[1]} 项“{phrase.strip()[:52]}”提示（{n}）的“{common[:20]}”",
                            "前问只给操作，后问要求用性质解释。对照采分点，若只提供起点可保留")
        if attribution(it.text)=="强归因":
            add(it,"归因条件","同量滤液浓缩至不同体积，冷速也变化，不能分离两个因素" if confounded(it.text) else "设问要求确定单一原因","核对其他条件是否同时变化。可改成评价现有证据是否充分")
    return out


HIGH={"情境脱节","选项形式","题干复述","跨问提示","采分点复现"}


def concerns(doc):
    suggestions=signals(doc.stu)
    for it in doc.items:
        for blank in it.blanks:
            ans=T.norm(blank["ans"])
            if len(ans)<4 or T.IMG.search(blank["ans"]) or re.search("见答案图|略|示意图",ans) or not re.search("[一-龥]",ans): continue
            for other in doc.items:
                if ans in T.norm(checks._edition(other.text)):
                    suggestions.append({"题位":it.no,"类型":"采分点复现","证据":f"第 {other.no} 题出现“{ans[:36]}”，关联 {it.no}{blank['label']}","建议":"对照问题所问和引用语境，核查能否直接抄得分","来源":other.no})
    return suggestions


def risks(doc):
    rows={}
    for v in concerns(doc):
        if v["类型"] in HIGH:
            name="H"+key(v["题位"],v["类型"],v["证据"])[:8]
            rows.setdefault(v["题位"],{})[name]=v
    return rows


def receipt(required):
    return {n:{"线索":v["类型"]+"。"+v["证据"],"处理":"","引文":"","对照原句":"","依据":""} for n,v in required.items()}


def anchor(quote,source,signal=""):
    """题号或标题相同不能当证据。若警报有具体引用，至少一处引文应落到警报指向的学生原句。"""
    if not isinstance(quote,str): return False
    def strip(x):
        return re.sub(r"[\\|:，,。；;“”？！?（）()·．.、\s]","",clues.norm(x))
    v,s=strip(quote),strip(source)
    if len(v)<3 or v not in s: return False
    marked=[strip(c) for c in re.findall(r'“([^”]{3,})”',signal)]
    available=[c for c in marked if len(c)>2 and c in s]
    if not available: return True
    return any(SequenceMatcher(None,c,v,autojunk=False).find_longest_match(0,len(c),0,len(v)).size>=min(4,len(c),len(v)) for c in available)


def compare_quotes(kind,joint,other,item):
    """误报须能对读两处实际材料。单有‘仍需判断’无法解释只列一个式子。"""
    if not item or not isinstance(other,str): return False
    raw=checks._edition(item.text)
    first,second=clues.norm(joint),clues.norm(other)
    if not anchor(other,raw) or first in second or second in first: return False
    if kind in ("选项形式","情境脱节"):
        options=T.Item(item.no,raw).options
        if not options: return False
        if not any(anchor(other,x) and not anchor(joint,x) for x in options.values()): return False
        if kind=="选项形式":
            # 只有另一种可查的表示法（图、引用编号、反应符号或文字式）才可否定硬证据。
            def comparable(s):
                return _expression(s) or T.IMG.search(s) or re.search(r"[⇄⇆↔⇋⇌→⟶]|反应[①-⑨]|式[①-⑨Ⅰ-Ⅳ]|[①-⑨Ⅰ-Ⅳ]|(?:与|和).{1,9}(?:反应|生成|制得)",s)
            if any(not comparable(v) for v in options.values()): return False
    return True


def decisions(doc,records,required):
    if not required and not records: return ""
    if not isinstance(records,dict) or set(records)!=set(required): raise Stop("高风险提示须逐项处理，不能缺项或沿用旧编号")
    seen=set()
    for name,issue in required.items():
        rec=records[name]
        if not isinstance(rec,dict) or rec.get("处理") not in ("需改题","误报","待核"): raise Stop(name+" 请登记需改题、误报或待核")
        if rec["处理"]=="需改题": return issue["类型"] if issue["类型"] in ("情境脱节","选项形式") else "泄答"
        if rec["处理"]=="待核": raise Stop(name+" 尚未查清，补齐题面和采分依据或改题重做",4)
        quote=rec.get("引文","")
        target=doc.item(issue.get("来源",issue["题位"]))
        if not target or not anchor(quote,checks._edition(target.text),issue["证据"]):
            raise Stop(name+" 误报须引用对应题学生实际看到的原文")
        if not compare_quotes(issue["类型"],quote,rec.get("对照原句"),doc.item(issue["题位"])):
            raise Stop(name+" 误报须另引对应设问或另一项作对照。形式不齐时各项都要有可判的式子或指代，否则改题")
        if rec.get("线索",issue["类型"]+"。"+issue["证据"])!=issue["类型"]+"。"+issue["证据"]:
            raise Stop(name+" 风险线索已变动，请保留原提示")
        reason=rec.get("依据","")
        if not evidence.valid(reason,10,True) or T.norm(reason) in seen or not re.search("推|算|比|判|求|条件|问|区分|依据|题意|检验|证明|变量|原因|选项|对象|评分",reason):
            raise Stop(name+" 请具体说明引用内容与实际所考判断的区别，不能重复填已复核")
        seen.add(T.norm(reason))
    return ""


def cross(doc):
    return [f"第 {v['题位']} 题{v['类型']}。{v['证据']}。{v['建议']}" for v in concerns(doc)]
