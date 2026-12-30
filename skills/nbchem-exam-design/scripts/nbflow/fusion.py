"""把教师指定的模块分开核验。材料可删除，知识本身只能让试做者禁用并逐项找捷径。"""
import re
from . import evidence, text as T
from .store import Stop
from .quantities import NUM, num
from .allocation import without_examples

# 优先采用语义字段。只从明确说要联合使用的句子补回漏项，排除单独的进度与范围清单。
TOPICS = (
    ("有机结构", r"有机(?:物的?)?(?:化学|结构|骨架|推断|合成)|异构体.{0,6}结构|官能团|选必三|^有机$"),
    ("分子间作用力", r"(?:分子[间内]|分子之间)作用力?|氢键|范德华力"),
    ("物质结构", r"物质结构|晶胞|杂化|配位键|空间构型|选必二|^结构$"),
    ("化学平衡", r"(?:化学|反应|分配|电离|溶解|沉淀|酸碱|水解)平衡|平衡(?:原理|移动|常数|计算)|^平衡$"),
    ("反应原理", r"(?:化学)?反应原理|选必一|^原理$"),
    ("实验数据", r"实验(?:测定|测得|模拟)?数据|模拟数据|实测数据|数据(?:表|图|分析|处理)|图表数据|定量数据|^数据$"),
    ("电化学", r"电化学|电解池|原电池|电极反应"),
    ("氧化还原", r"氧化还原|电子守恒"),
    ("反应速率", r"反应速率|动力学"),
    ("热化学", r"热化学|反应热|焓变"),
    ("物料守恒", r"物料守恒|质量守恒|物质的量守恒"),
    ("实验设计", r"实验(?:设计|操作|探究|方案)|^实验$"),
)
GENERIC={"跨模块","融合","综合运用","知识融合","跨模块融合","融合题","有机主线"}
REQUIRE=r"融合|跨模块|综合运用|结合|综合考查|综合考察|同时用到|共同决定|缺一不可|缺一都|联立|综合利用|必须用|共同参与|串联"
NEG=r"(?<!不能)(?<!不得)(?:不必|不用|无需|不需|不要|不得(?!不)|不要求|不需要|没有要求|禁止|避免|取消|不考|不做|不涉及|不引入|不加入|不纳入|不包含|不包括|不设|不碰|别(?=再|强制|融合|跨模块|加|用|考|出|涉及|带入|引入|包含|安排|做|纳入|掺|混|放)|不能(?=加入|纳入|包含|涉及|引入|考查|融合)|而非|不必再|不强求|不再|不(?=(?:强制|深度|融合|跨模块|综合运用|结合)))(?:强制|另行|进行|特别|刻意|深度|专门|安排|做|设置|再|要求|知识|的)*"
SHORTCUT=r"(?:仍(?:然)?|依然|照样|也|仅凭|单凭|就|可直接|还能|即可|已能|已经|能够直接).{0,10}(?:唯一(?:确|作|判|选|解|答)|[可还就能]直接选|选出|排除(?:其余|另|其他)?[三3]项|锁定|(?:选|确定为)[ABCD](?![A-D]))|(?:不用|不需|无需|不必|即使不).{0,25}(?:排除|就能|能选|可选|即可|直接得)|(?:只有|仅剩|只剩|仅余|只余)(?:下)?[A-D](?:项|正确|符合|成立|可选|$)|可直接选[ABCD]"


def topics(s):
    return [name for name,pat in TOPICS if re.search(pat,T.norm(s))]


def distinct(values):
    return list(dict.fromkeys(values))


def declared(value):
    result=[]
    for s in re.split(r"[、，,；;+/和与及]",str(value or "")):
        name=s.strip()
        if not name or name in GENERIC: continue
        result.extend(topics(name) or [name])
    return distinct(result)


def scoped_sentences(text):
    # 每个题号或小问号开启一段局部语境。“第一问考 X，第二问才融合 Y 与 Z”不能给第二问追加 X。
    split=rf"(?=第\s*{NUM}\s*(?:小?问|题)(?:[（(]{NUM}[）)])?(?:才|仅|只|须|应|要求|要|考|做|用|设计|出|以|不|融合|跨|综合|结合|是|取|给|为|单独|[：:]))"
    for line in re.split(r"[。！!？?；;\n]",text):
        for sentence in re.split(r"[，,]\s*"+split,line):
            yield sentence


def mentioned(text):
    text=without_examples(text)
    if _negative(text) and not re.search("结合|综合考查|共同决定|共同参与|缺一不可",text): return []
    found=[]
    for sentence in scoped_sentences(text):
        s=re.sub(r"\s","",sentence)
        s=re.sub(r"(?:不能不|不得不|不可不)(?=考|用|涉及|结合|融合)","必须",s)
        s=re.sub(r"(?:别|不)(?:再)?(?:把|将)[^，,。；;]{1,30}?(?:(?:加|塞|掺|混|算|纳|带|放|列)(?:到|进|入|为)|作为(?:必考|硬性|融合))[^，,。；;]*","",s)
        s=re.sub(NEG+r"(?:(?!但要|只需|仅需|只要求|改为|而是|这次)[^，,。；;])*","",s)
        if not re.search(REQUIRE,s): continue
        # 已学范围及上一次的要求不等于本次的融合范围。
        s=re.sub(r"(?:^|[，,])[^，,]*(?:已学完|学过|已教完|已掌握|上次|原先|范围(?:为|是|包括)|复习过|本学期学了)(?:(?!(?:"+REQUIRE+r"))[^，,])*[，,]", "",s)
        scope=re.search(r"(?:本次|这次|本题|这题|这一问|其中|只需|仅需|只|仅)(?:只|仅|要求|需|请|用|做|要|考|深度){0,3}(?:融合|跨模块|综合运用|共同考查|结合|综合考查)",s)
        if scope and not re.search(REQUIRE,s[:scope.start()]): s=s[scope.start():]
        matches=topics(s)
        if re.search(r"(?:^|[将把用从与和及、])有机(?:[、和与及]|为主)",s): matches.insert(0,"有机结构")
        if re.search(r"(?:有机|选必三)[、和与及]结构",s): matches.append("物质结构")
        if re.search(r"[、和与及]原理(?:[、和与及，,]|[一共]|融合|$)",s): matches.append("反应原理")
        if len(set(matches))>=2 or re.search(r"融合|跨模块|综合运用",s): found.extend(matches)
    return distinct(found)


def _names(names):
    if not isinstance(names,list) or not names or any(not isinstance(m,str) or not m.strip() or len(m)>32 or re.search(r"[\n、,，;；/]",m) or m.strip() in GENERIC for m in names):
        raise Stop("融合模块请逐一列出简短的模块名")
    if any(len(topics(x))>1 and re.search(r"和|与|及|[+＆&]",x) for x in names):
        raise Stop("每个融合模块须单列，不能把两项合在一个名称里")
    result=distinct(m.strip() for m in names)
    if len(result)!=len(names): raise Stop("融合模块有重复项")
    return result


def merge(names,required):
    out=list(names)
    for term in required:
        if term in out or topics(term) and any(set(topics(term))<=set(topics(x)) for x in out): continue
        out.append(term)
    return out


def _negative(text):
    """否定的分句不能生成‘跨模块’要求。可选的常规内容也不能被强行登记。"""
    parts=re.split(r"[。！!？?；;，,\n]|但要|只需|只要求|仅需|改为|而是|这次",re.sub(r"\s","",text))
    clauses=[x for x in parts if re.search("融合|跨模块|综合运用",x)]
    return bool(clauses) and all(re.search(NEG+r"(?:第.{1,6}题)?(?:融合|跨模块|综合运用)|(?:融合|跨模块|综合运用)(?:题)?(?:暂时|先)?(?:取消|不用|不需要|不用做|不作要求|不做|不要|不考|不强求|无需)",x) for x in clauses)


def _subpositions(text,positions,single):
    """同一题不同问可有两组完全不同的融合目标。不明确属于哪道题时保留模型指定的位置。"""
    parent=1 if single else None
    # 范例“第 2 题，第一问考氢键，第二问融合有机结构和实验数据”。
    token=re.compile(rf"第\s*({NUM})\s*题|第\s*[（(]?({NUM})[）)]?\s*(?:小)?问|[（(]({NUM})[）)]\s*(?:小)?问")
    for sentence in re.split(r"[。！？!?；;\n]",text):
        found=list(token.finditer(sentence))
        if not single: parent=None
        for i,m in enumerate(found):
            if m[1]:
                parent=num(m[1])
                continue
            if not parent: continue
            q=num(m[2] or m[3])
            if not q: continue
            local=sentence[m.end():found[i+1].start() if i+1<len(found) else None]
            if not re.match(r"[\s，,：:、]*(?:(?:才|再|要|请|都|应|仅|只|必须|须|需|要求|为|做|是|设计成|安排|深度|同时|用来|采用|重点)\s*){0,5}(?:融合|跨模块|综合运用|共同考查|结合|综合考查)",local): continue
            if re.search(r"(?:不要|取消|不用|别|之前|上次|原先|例如)\s*$",sentence[:m.start()]): continue
            key=str(parent)+"（"+str(q)+"）"
            positions[key]=merge(positions.get(key,[]),mentioned("融合"+local))


def _locations(text,info,single=False):
    """只有明确限定的题号或‘每道’才把同一判断落实到指定位置。"""
    positions={}
    supplied=info.get("融合题位",{})
    if not isinstance(supplied,dict): raise Stop("融合题位写成题号和模块数组的对应表")
    for key,names in supplied.items():
        m=re.fullmatch(r"第?([1-9]\d{0,2})题?(?:[（(]([1-9]\d?)[）)])?([①-⑨]?)",key)
        if not m and key!="每题": raise Stop("融合题位用题号、题号加小问或每题")
        k=m[1]+("（"+m[2]+"）" if m[2] else "")+m[3] if m else "*"
        if k in positions: raise Stop("融合题位重复 "+key)
        positions[k]=_names(names)
    for clause in scoped_sentences(text):
        for m in re.finditer(rf"(?:第\s*({NUM})(?:题)?(?:[—~～至到-]第?({NUM}))?\s*题(?:[（(]({NUM})[）)])?|每(?:一道|一|道)?题|各题)(?:中|都|均|都要|需要|须|必须|都须|要|请|要求|采用|设计成|做成|安排|是|为|[：:，,\s]){{0,6}}(?:融合|跨模块|综合运用|共同考查|结合|综合考查)",clause):
            if re.search(r"(?:不要|不需|不用|取消|不要求|上次|之前|原定|并非|不是)\s*$",clause[:m.start()]): continue
            first,last=num(m[1]) if m[1] else 0,num(m[2]) if m[2] else 0
            if (m[1] and not first) or (m[2] and not first<=last<=999): raise Stop("核对指定融合题的起止题号")
            tail=re.split(r"第\s*"+NUM+"题",clause[m.end():])[0]
            names=mentioned("融合"+tail)
            for i in range(first,(last or first)+1):
                key=(str(i) if i else "*")+("（"+str(num(m[3]))+"）" if m[3] else "")
                positions[key]=merge(positions.get(key,[]),names)
    _subpositions(text,positions,single)
    return positions


def prepare(text,fields,info=None):
    info=info or {}
    text=without_examples(text)
    if fields.get("融合")=="跨模块" and not info.get("融合") and not re.search("融合|跨模块|综合运用",text):
        fields.pop("融合",None)
    if _negative(text) and not re.search(NEG+r"(?:融合|跨模块|综合运用).{0,30}(?:只需|只要求|仅需|改为|而是|但要|[，,；;。]).{0,10}(?:结合|综合考查)",text):
        if info.get("融合题位") or info.get("融合模块") or info.get("融合"):
            raise Stop("教师没有要求强制融合，核对否定原句。请勿擅自添加融合题位")
        for k in ("融合","融合模块","融合题位"): fields.pop(k,None)
        return
    single=bool(re.fullmatch(r"1\s*题",str(fields.get("题量",""))))
    locations=_locations(text,info,single)
    inferred=mentioned(text)
    explicit=_names(info["融合模块"]) if "融合模块" in info else []
    typed=declared(info.get("融合"))
    stated=[*explicit,*typed,*(name for row in locations.values() for name in row)]
    # 明确禁止的模块不可作为硬要求，含“不能只用 X”等防捷径指令时不按排除处理。
    if stated:
        claims={x for name in stated for x in topics(name)}
        for m in re.finditer(r"(?<!不能)(?<!不得)(?:别|不得|不能|不要|不许|不再|禁止|不)(?:再|另外|单独再)?(?:涉及|包含|加入|纳入|引入|考查|考察|考|掺入|掺|混入)([^。！!？?，,；;\n]{1,64})",text):
            item=re.split(r"改为|而是|只要|只需|改成|但|不过|这次|现在",m[1])[0]
            if re.search(r"只|单独|仅仅|作为|独立|为主|之外|以外|太深",item): continue
            no=(set(topics(item)) & claims)-set(inferred)
            if no: raise Stop("指定融合模块与教师的排除要求冲突，核对 "+m[0])
    if not fields.get("融合") and re.search(r"融合|跨模块|综合运用",text): fields["融合"]="跨模块"
    if not (explicit or typed or inferred or locations or fields.get("融合")): return
    if not (explicit or typed or inferred or locations) and re.search(NEG+r"(?:融合|跨模块|综合运用)",text):
        fields.pop("融合",None)
        return
    values=merge(explicit,typed)
    values=merge(values,inferred or declared(fields.get("融合")))
    if "分子间作用力" in values and "物质结构" in values and "物质结构" not in explicit and not re.search(r"杂化|晶胞|配位|空间构型|物质结构[、和与及]",text):
        values.remove("物质结构")
    if "化学平衡" in values and "反应原理" in values and "反应原理" not in explicit and not re.search(r"反应原理[、和与及]",text):
        values.remove("反应原理")
    if fields.get("主线")=="有机": values=merge(values,["有机结构"])
    if locations:
        total=re.fullmatch(r"(\d+)\s*题",fields.get("题量",""))
        if total and any(k!="*" and int(re.match(r"\d+",k)[0])>int(total[1]) for k in locations):
            raise Stop("指定融合题位超出本卷题量")
        # 只有一个模型指定的题位且原话没有点名其他题位时，漏项可唯一定位。
        if len(locations)==1 and info.get("融合题位") and not _locations(text,{},single):
            key=next(iter(locations))
            locations[key]=merge(locations[key],values)
        # 不同题位可以要求完全不同的学科组合。只把共同明确指定的模块向下传递。
        for k,row in locations.items():
            locations[k]=merge(explicit,row or values)
        fields["融合题位"]=locations
        values=distinct(x for row in locations.values() for x in row)
        fields["融合"]="跨模块"
    if values:
        fields["融合模块"]=distinct(values)
        fields["融合"]="、".join(fields["融合模块"])
        if "有机结构" in values and re.search(r"(?:从|以).{0,12}有机(?:物)?结构.{0,5}(?:出发|入手|为主)",text):
            fields.setdefault("主线","有机")


def restore(need,rows):
    """从仍生效的各条指令重建题位。撤回某条要求不能连带撤回另一题。"""
    locations={}
    common=[]
    for c in rows:
        if c.get("题位"):
            for k,mods in c["题位"].items():
                locations[k]=merge(locations.get(k,[]),mods)
        else: common=merge(common,c.get("模块",declared(c["值"])))
    for k,mods in locations.items(): locations[k]=merge(mods,common)
    names=distinct([*common,*(m for row in locations.values() for m in row)])
    for k in ("融合题位","融合模块","融合"): need.pop(k,None)
    if locations: need["融合题位"]=locations
    if names: need["融合模块"]=names
    if rows or need.get("融合最低分"): need["融合"]="、".join(names) or "跨模块"


def at(location,code):
    return location=="*" or location==code or any(code.startswith(location+x) for x in ("（","第","①","②","③","④","⑤","⑥","⑦","⑧","⑨"))


def required(t,code=None):
    need=t.get("需求",{})
    if code and need.get("融合题位"):
        return distinct(x for k,names in need["融合题位"].items() if at(k,code) for x in names)
    modules=list(need.get("融合模块") or declared(need.get("融合")))
    if not modules and not any(c.get("类")=="融合" for c in t.get("约束",[])):
        modules=mentioned(t.get("原话",""))
    if need.get("融合") and need.get("主线")=="有机": modules=merge(modules,["有机结构"])
    return distinct(modules)


def for_item(t,no):
    return distinct(m for k,names in t.get("需求",{}).get("融合题位",{}).items()
                    if k=="*" or at(no,k) for m in names)


def assigned(t,spec):
    targets=t.get("需求",{}).get("融合题位",{})
    for location in targets:
        anchors=distinct(p["题号"] for p in spec.values()) if location=="*" else [location]
        for anchor in anchors:
            codes=[code for code in spec if at(anchor,code)]
            if not codes: raise Stop("指定融合题位 "+anchor+" 没有对应的可评分设问")
            yield anchor,codes


def attach(t,spec,doc):
    """教师只要求卷中设置融合题时，不把整卷每空都改为融合。"""
    need=t.get("需求",{})
    assigned_once={c[0] for k,c in assigned(t,spec) if len(c)==1}
    for code,p in spec.items():
        names=required(t,code)
        if not (code in assigned_once or p.get("融合目标") or (need.get("融合") or names) and len(spec)==1): continue
        p["融合目标"]=True
        p["要求遮挡"]=True
        if not p["需图"]: p["目标"]="融合"
        p["模块"]=merge(names,p.get("设计模块",[])) or topics(doc.item(p["题号"]).stem)


def resources(body):
    # 复印到后页的同图是同一份材料。选项图不能计作可删除的题设材料。
    labels=[line for line in body.splitlines() if not re.match(r"\s*[A-D]\s*[.．、]",line)]
    text="\n".join(labels)
    images=distinct(m[2] for m in T.IMG.finditer(text))
    tables=list(re.finditer(r"(?m)(?:^[ \t]*\|[^\n]*(?:\n|$))+",text))
    return images,tables


def single_source(it,token,clean):
    """只取走一个指定图或表。保留其他材料、选项和重复题图的一致性。"""
    body=clean(it.text)
    call=re.fullmatch(r"(图|表格)#([1-9]\d*)",token)
    if not call: raise Stop("分图、分表须写成图#1或表格#1")
    images,_=resources(body)
    i=int(call[2])-1
    if call[1]=="图":
        if i>=len(images): raise Stop("未找到要撤去的 "+token)
        path=images[i]
        if any(m[2]==path for option in it.options.values() for m in T.IMG.finditer(option)):
            raise Stop("该图也出现在选项中，不能只删题设来证明图不可少")
        return T.IMG.sub(lambda m:"〔图已遮〕" if m[2]==path else m[0],body)
    tables=list(re.finditer(r"(?m)(?:^[ \t]*\|[^\n]*(?:\n|$))+",body))
    if i>=len(tables): raise Stop("未找到要撤去的 "+token)
    m=tables[i]
    if re.search(r"[A-D][.．、]|▲",m[0]): raise Stop("表内含选项或设问，不能整表删去")
    return body[:m.start()]+"〔表格已遮〕\n"+body[m.end():]


def automatic(names,body):
    result={}
    images,tables=resources(body)
    for name in names:
        kinds=topics(name) or [name]
        if "有机结构" in kinds and images:
            result[name]="图" if len(images)==1 and len(distinct(m[2] for m in T.IMG.finditer(body)))==1 and not any(re.match(r"^\s*[A-D][．.、]",line) and T.IMG.search(line) for line in body.splitlines()) else "图#?"
        elif "实验数据" in kinds and tables:
            result[name]="表格" if len(tables)==1 else "表格#?"
        else:
            result[name]="禁用推理"
            if "化学平衡" in kinds:
                # 有明文的恒定条件时实际删去，保留分配比的定义、测量值、相体积及其他假设。
                matches=[]
                for line in body.splitlines():
                    if re.match(r"^\s*(?:[A-D][．.、]|\|)",line): continue
                    for pat in (r"(?:<i>D</i>|\bD|分配比|分配系数)\s*(?:在[^。，,；;！？?]{1,18}内)?\s*(?:保持不变|恒定|为常数|为定值)",
                                r"固定温度与\s*pH\s*时，同一物质在分配平衡的两相中浓度之比[^。；;！？?]{1,42}(?:为定值|为常数)"):
                        for m in re.finditer(pat,line):
                            # 校准、标定等引导语也会透露哪项恒定。只扩到无读数、无其他条件的同一句。
                            prefix=re.search(r"(?:^|[。；;])((?:另|已)?经(?:校准|标定|验证|测定|实验确认)[，,：:]?\s*(?:(?:对)?同一(?:种)?溶质(?:在|与)同一(?:种)?溶剂(?:与水之间)?的?[，,]?\s*)?)$",line[:m.start()])
                            if prefix and re.match(r"[。；;]|$",line[m.end():]):
                                matches.append(prefix[1]+m[0]+line[m.end():m.end()+1])
                            else: matches.append(m[0])
                if len(distinct(matches))==1: result[name]=matches[0]
            if "分子间作用力" in kinds:
                # 只删专属条件。与其他模块共用的设问、表格或物质名称不能整段删去。
                lines=[line.strip() for line in body.splitlines() if re.search("氢键|分子间作用力",line)
                       and not re.search(r"^\s*(?:[A-D][．.、]|\d+[.．、]|\||[（(]\d+[)）])|下列|正确的是|写出|请回答|[▲？?]|!\[|平衡|分配比",line)]
                if len(lines)==1: result[name]=lines[0]
    return result


def active(p,row):
    return bool(p.get("融合目标") or row.get("用途")=="融合" or row.get("融合分") or row.get("模块遮挡"))


def mapping(t,p,row,body,code):
    if not active(p,row): return {}
    required_names=required(t,code)
    required_names=merge(required_names,p.get("设计模块",[]))
    names=required_names or p.get("模块",[])
    given=row.get("模块遮挡")
    if given is None: given=automatic(names,body)
    if not isinstance(given,dict) or len(given)<2 or any(not isinstance(k,str) or not k.strip() or len(k)>32 or k in GENERIC for k in given):
        raise Stop(code+" 须在模块遮挡中分别列出至少两个实际参与判断的模块")
    missing=set(required_names)-set(given)
    if missing: raise Stop(code+" 不能遗漏指定模块 "+"、".join(sorted(missing)))
    seen=set()
    expected=automatic(given,body)
    for name,token in given.items():
        preferred=expected[name]
        if not isinstance(token,str) or not token.strip(): raise Stop(code+" 请给 "+name+" 指明材料原句、图、表格或禁用推理")
        if preferred.endswith("#?"):
            prefix=preferred[:-1]
            if not re.fullmatch(prefix+r"[1-9]\d*",token):
                raise Stop(code+" 有多份材料。请按题设出现顺序填 "+prefix+"1 等编号，一次只取去一份")
        elif preferred!="禁用推理" and token!=preferred:
            raise Stop(code+" "+name+" 须单独遮去已定位的专属材料，不能换成其他线索")
        if token=="禁用推理": continue
        if preferred=="禁用推理" and re.fullmatch(r"(?:图|表格)#\d+",token):
            raise Stop(code+" 题图和数据表不能代替独立禁用 "+name+" 的推理")
        if token in ("图","表格") and any(x.startswith(token+"#") for x in expected.values()):
            raise Stop(code+" 多份材料须逐份指定，不能一次全部遮去")
        if preferred=="禁用推理" and token=="图" and any(x=="图" for x in expected.values()):
            raise Stop(code+" 不能用结构图兼作其他模块的独立证据")
        if preferred=="禁用推理" and token not in ("图","数据","表格") and topics(name) and topics(token) and not set(topics(name))&set(topics(token)):
            raise Stop(code+" 遮去的原句对应其他知识模块，请定位专属条件或选择禁用推理")
        if token in seen: raise Stop(code+" 各模块不能合用同一遮挡，材料重叠时另选禁用推理")
        if any(a in token or token in a for a in seen if len(a)>=3 and len(token)>=3 and "#" not in token and "#" not in a):
            raise Stop(code+" 两个模块的遮挡原句彼此包含，请拆开或改为禁用推理")
        seen.add(token)
        if preferred.endswith("#?"): continue
        if token not in ("图","表格","数据") and (len(T.norm(token))<3 or token not in body):
            raise Stop(code+" "+name+" 的遮挡须精确引用本题学生条件")
        if token in ("表格","数据") and "实验数据" not in topics(name) and any("实验数据" in topics(n) for n in given):
            raise Stop(code+" 不可用整表或全部数字替代 "+name+" 的独立检验")
    return given


def cases(t,spec,plan,doc,clean):
    for code,p in spec.items():
        row=plan[code]
        given=mapping(t,p,row,clean(doc.item(p["题号"]).text),code)
        tests=[(k,v) for k,v in given.items()]
        split={v.split("#")[0] for v in given.values() if re.fullmatch(r"(图|表格)#[1-9]\d*",v)}
        tests.extend(("",v) for v in row["遮去"] if v not in given.values() and v not in split)
        for i,(mod,token) in enumerate(tests,1):
            yield code,p,mod,token,code if len(tests)==1 else code+"·遮"+str(i)


def material(it,name,token,masked,clean):
    if re.fullmatch(r"(?:图|表格)#\d+",token):
        return "只用当前可见的材料作答，尝试排除法、直接读表和反推。\n"+single_source(it,token,clean)
    if not name: return masked(it,[token])
    if token=="禁用推理":
        body=clean(it.text)
        return "本轮不借助【"+name+"】及其推论。其余条件照用，先尝试排除法、直接读表和反推。\n"+body
    return "只用当前可见的材料作答，尝试排除法、直接读表和反推。\n"+masked(it,[token])


def bypass(value):
    s=re.sub(r"(?:仍然?|依然|也)?(?:不(?:能|会|足以|可|足)|没(?:有|法)|未(?:必|能)|无法|难以|不足以|不能够|并非|尚不能|无法再)(?:直接|据此)?(?:唯一)?(?:确定|锁定|选出|判断|作答|排除|定解|选|得出)", "",T.norm(value))
    return bool(re.search(SHORTCUT,s))


def check_legacy(code,row,body):
    for key in ("撤结构后","撤原理后"):
        val=row.get(key)
        if not val: continue
        if not evidence.valid(val,6) or bypass(val):
            raise Stop(code+" "+key+" 仍可定解或没有列出第二种可能，须重新设计")
        # 说明至少要能落在本题的选项/物质或题面条件上。
        words=re.findall(r"[\u4e00-\u9fff]{2,}|[A-Z][a-z]?\d*",T.norm(val))
        shared=any(w[i:i+2] in T.norm(body) for w in words for i in range(len(w)-1) if w[i:i+2] not in ("不能","可以","确定","原理","结构","反应","符合","只有","可能","条件"))
        labels={a for a in re.findall(r"[甲乙丙丁ABCD]",val) if a in body}
        if not shared and len(labels)<2: raise Stop(code+" "+key+" 的理由必须能定位到本题材料或至少两个候选")


def mask_evidence(p,row,code,expected):
    if not row.get("模块") or row.get("可唯一作答") is not False: return
    if bypass(row.get("判断依据","")):
        raise Stop(code+" 仍能唯一选出或排除其余选项，与不可作答的声明矛盾")
    if p["选项"]:
        choices=row["逐项"]
        if any(choices[k]["符合题意"]=="否" for k in expected if k in choices):
            raise Stop(code+" 删除条件后连原解都被排除，请核对被遮材料及依据")
        if any(v["符合题意"]=="是" and k not in expected for k,v in choices.items()):
            raise Stop(code+" 遮挡后已判定的选项与完整解不符")
        if any(v["符合题意"]=="未定" and bypass(v["理由"]) for v in choices.values()):
            raise Stop(code+" 逐项说明已透露可以定解，不能只填未定")
    else:
        extra=row.get("新增可能")
        if not evidence.valid(extra,6) or T.norm(extra)==T.norm(row["判断依据"]):
            raise Stop(code+" 须给出另一种与剩余条件相容的具体答案")


def allowed_sizes(p):
    if not p.get("多选"): return [1]
    if p.get("应选数"): return [p["应选数"]]
    return p.get("可选项数",range(1,len(p["选项"])+1))


def remaining(p,yes,no):
    """符合逐项结论及选项数量限制的答案集合总数。"""
    from math import comb
    unknown=len(p["选项"])-yes-no
    return sum(comb(unknown,n-yes) for n in allowed_sizes(p) if yes<=n<=yes+unknown)


def determined(p,yes,no):
    return remaining(p,yes,no)==1


def dependencies(p,row,code,masks,answer):
    """每个选项可有多条独立最短路径。任一路径仍可用就不能声称该项未定。"""
    if not masks or not p["选项"]: return ""
    matrix=row.get("选项依赖")
    if not isinstance(matrix,dict) or set(matrix)!=set(p["选项"]): raise Stop(code+" 请逐项登记足以判定正误的最少模块")
    usable={}
    for letter,entry in matrix.items():
        paths=entry if isinstance(entry,list) and entry and isinstance(entry[0],list) else [entry]
        if any(not isinstance(path,list) or any(not isinstance(v,str) or v not in masks for v in path)
               or len(path)!=len(set(path)) for path in paths):
            raise Stop(code+letter+" 每条判断路径只填本题模块名，直接可判填空数组")
        if any(set(path)<=set(other) for i,path in enumerate(paths) for j,other in enumerate(paths) if i!=j):
            raise Stop(code+letter+" 有重复或包含其他路径的非最小判断依据")
        usable[letter]={m for m in masks if any(m not in path for path in paths)}
    for name,record in masks.items():
        certain={k for k,v in usable.items() if name in v}
        if determined(p,len(certain&set(answer)),len(certain-set(answer))):
            return "可绕过"
        for k in p["选项"]:
            claim=record["逐项"][k]["符合题意"]
            if (k in certain)!=(claim!="未定"):
                raise Stop(f"{code} 撤去{name}时 {k} 的独立判断与最短路径表矛盾，核实遗漏的捷径")
            if claim!="未定" and (claim=="是")!=(k in answer):
                raise Stop(f"{code} 撤去{name}时 {k} 的判断与完整解相反")
    # 未定的标签不足以证明必要性，必须构造保留其他约束而答案不同的反例。
    witnesses=row.get("撤后反例")
    if not isinstance(witnesses,dict) or set(witnesses)!=set(masks): raise Stop(code+" 请逐模块给出撤后反例")
    seen=set()
    for name,w in witnesses.items():
        if not isinstance(w,dict) or not isinstance(w.get("另解"),str): raise Stop(code+" 写出另一组相容答案及理由")
        other=T.letters(w["另解"])
        if (not other or other==answer or not set(other)<=set(p["选项"]) or not p["多选"] and len(other)!=1):
            raise Stop(code+" 撤去"+name+" 须列出不同于完整解的候选")
        if len(other) not in allowed_sizes(p):
            raise Stop(code+" 另解也须符合题面指定的正确项个数")
        for k,x in masks[name]["逐项"].items():
            if x["符合题意"]!="未定" and (x["符合题意"]=="是")!=(k in other):
                raise Stop(code+" 另解与撤去"+name+" 后的逐项判断矛盾")
        reason=w.get("成立条件")
        if not evidence.valid(reason,9,True) or T.norm(reason) in seen or bypass(reason):
            raise Stop(code+" 补明撤去"+name+" 后哪项条件可改变、为何其他条件仍成立")
        seen.add(T.norm(reason))
    return ""


def design_rows(card):
    """题位采用与逐问试做相同的中文括号，展开到可评分的设问。"""
    for item in card.get("题",[]):
        if not isinstance(item,dict): continue
        n=str(item.get("题号",""))
        if item.get("类型")=="大题":
            for q in item.get("设问",[]) or []:
                if isinstance(q,dict):
                    sub=T.label(str(q.get("问","")))[1]
                    yield n+sub,n,q
        else: yield n,n,item


def outline(t,card):
    """首轮就要求指出少用一项后到底还差哪一步，避免写完才发现只须读表。"""
    need=t.get("需求",{})
    if not need.get("融合"): return
    names=required(t)
    locations=need.get("融合题位",{})
    card["融合提示"]="把用途标在同一评分点。撤后分歧按模块填写，写清少用它时仍相容的两种情况。若仍能排除其他选项或直接得到答案，请先换方案。"
    if names: card["指定模块"]=names
    if locations: card["指定题位"]=locations
    rows=list(design_rows(card))
    for code,n,q in rows:
        if len(rows)==1 or any(at(k,code) and (k==code or code==n) for k in locations):
            q["用途"]="融合"
            q["撤后分歧"]={m:"" for m in required(t,code)}


def intentions(t,card):
    """一处要完成全部指定推理。在无指定题位的整卷中只需至少一个这样的评分点。"""
    need=t.get("需求",{})
    if not need.get("融合"): return []
    rows=list(design_rows(card))
    locations=need.get("融合题位",{})
    selected={code:q for code,n,q in rows if q.get("用途")=="融合"}
    if not selected: return ["请在设计卡的选择题或具体设问标明用途为融合，写出各模块的撤后分歧"]
    errors=[]
    if locations:
        anchors=distinct(n for _,n,q in rows) if "*" in locations else []
        anchors+= [k for k in locations if k!="*"]
        for k in distinct(anchors):
            if not any(at(k,code) for code in selected):
                errors.append(k+" 没有设计融合采分点，不能用另一题代替")
    for code,row in selected.items():
        names=required(t,code)
        reasons=row.get("撤后分歧")
        if not isinstance(reasons,dict) or len(reasons)<2 or not set(names)<=set(reasons):
            errors.append(code+" 请在撤后分歧中分别写明 "+("、".join(names) or "至少两个具体模块")+" 各自拿掉后还分不清什么")
            continue
        try: _names(list(reasons))
        except Stop as exc: errors.append(code+" "+str(exc)); continue
        seen=set()
        for k,why in reasons.items():
            if not evidence.valid(why,8,True) or T.norm(why) in seen or bypass(why) or re.search(r"仍能唯一|可直接选|(?:不|无)需.{0,10}(?:推理|判断|计算)就",T.norm(why)):
                errors.append(f"{code} 撤去{k}后请给出本题的具体分歧。仍能定解须更换设计")
            seen.add(T.norm(why))
    return errors
