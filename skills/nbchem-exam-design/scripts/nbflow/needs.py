"""约束台账：把老师原话里的每条要求记下来，一直跟到交付。能由程序核的由程序核，核不了的必须拿成品里的原句来对。"""
import os, re
from . import text as T

from .quantities import num, NUM, POINTS

N = NUM
RULES = [   # (类, 正则, 取值)
    ("步数上限", rf"(?:不超过|不多于|至多|最多|最长(?:路径)?(?:为)?|控制在|缩短到|压到|改成|改为|(?<![不无])限(?:定为|于)?)?\s*({N})\s*步(?:以内|之内|内|以下)", lambda m: num(m.group(1))),
    ("步数上限", rf"(?:不要超过|不超过|不多于|至多|最多|别超过|最长(?:路径)?(?:为)?|(?<![不无])限(?:定为|于)?)\s*({N})\s*步", lambda m: num(m.group(1))),
    ("空数", rf"({N})\s*个?空(?!间|气)", lambda m: num(m.group(1))),
    ("题干字数", r"(?:题干|题面)[^，。；]{0,8}?(\d{2,4})\s*字(?:以内|之内|内|以下)?|(\d{2,4})\s*字(?:以内|之内|内)", lambda m: int(m.group(1) or m.group(2))),
]
SPOT = rf"第\s*({N})\s*题\s*第?\s*[（(]?\s*({N})\s*[）)]?\s*(?:小?问|小题|空)|第\s*[（(]?\s*({N})\s*[）)]?\s*(?:小?问|小题|空)|(最后一?(?:小?问|小题|空)|末[问空])|第\s*({N})\s*题|([A-D])\s*(?:选项|项)|(题干|题面|设问)"
MARK = r"要|必须|别|不能|不得|不可|避免|用|以|按|体现|包含|包括|结合|围绕|突出|保留|保持|至少|最好|尽量|注意|确保|只|换|改|加|删|贴近|联系|考查|设计|推断|参考|仿照|统一|放在|控制|每"
NOISE = r"帮我|给我|麻烦|请你?|谢谢|你好|老师|一下|吧|呢|啊|哦|可以吗|好吗|我想要?|我要|需要|的|了|出|来|道|题|个|份|套|做|写|命制?|编"


LIMIT = r"(?<![不别])(?:只|仅)(?:允许|准|许|能|可|需要|要)?(?:修改|改动|改写|调整|更改|变动|重写|动|改)"
QNUM = rf"第({NUM})题"
SUBNUM = rf"(?:第?[（(]({NUM})[）)](?:小?问|小题|空)?|第({NUM})(?:小?问|小题|空))"
OPT = r"(?:选项)?([A-D])(?:选项|项)?(?![a-zA-Z])"
SEPARATOR = r"(?:、|，|,|和|与|及|以及|还有|并|或)"
END = r"最后一?(?:小?问|小题|空)|末[问空]"


def spots(t):
    """单个授权短语由题号、小问和选项组成，不能拆成三个权限的并集。"""
    t=re.sub(r"\s+","",t).translate(str.maketrans("ＡＢＣＤａｂｃｄ","ABCDABCD"))
    t=re.sub(r"(?<=题)[（(]\d+分[）)]","",t)
    t=re.sub(r"(?:根据|利用|结合|读懂|依据|参考|保留|沿用|不动|不改)(?:原有|原来|已有|原)?(?:题干|题面)(?:中|给出|信息|已知)*|(?:题干|题面)(?:条件|信息|已知|不动|不改|保持|不变|照旧|原样|给出)","",t)
    out=[]
    def append(loc):
        if loc and loc not in out: out.append(loc)
    def number(m): return str(num(m[1] or m[2]))
    focus=list(re.finditer(LIMIT,t))
    if not focus:
        # 旧工作流允许直接说“第六问不满意”。去掉明确锁定的部分。
        s=re.sub(r"(?:保留|沿用|不改|不要改|不动|锁定|不动原)[^，,。；;\n]*","",t)
        s=re.sub(r"[^，,。；;\n]*(?:不动|保留|不变|照旧|锁定)","",s)
        loc=re.search(rf"{QNUM}|{SUBNUM}|{END}|[A-D](?:选项|项)|题干|题面|设问",s)
        if not loc: return []
        return spots("只改"+s[loc.start():])
    for act in focus:
        # 支持“第1题只改B”“第1题原稿如下，……只改B的内容”等倒装。
        before=re.split(r"[。；;！!？?\n]",t[:act.start()])[-1]
        prefix=list(re.finditer(QNUM,before))
        no=str(num(prefix[-1][1])) if prefix else ""
        sub=""
        if prefix: before=before[prefix[-1].end():]
        prev=list(re.finditer(SUBNUM,before))
        if prev: sub="（"+number(prev[-1])+"）"
        part=t[act.end():].lstrip("：:把")
        # 仅剥去限定词之后、明确位置之前的来源名。不要跳过整句去吸收原文中的其他题号。
        part=re.sub(r"^(?:这份|这张|这道|附件中?的?)?(?:原试卷|原卷|试卷|原题|原稿|卷子|试题)(?:里|中|上)?的?(?=第|[（(]|最后|末[空问]|题干|题面|设问|(?:选项)?[A-D])","",part)
        part=re.sub(r"^原(?=题干|题面|设问|[A-D])","",part)
        while part:
            q=re.match(QNUM,part)
            if q:
                no=str(num(q[1])); sub=""
                part=part[q.end():].lstrip("里的中")
            subm=re.match(SUBNUM,part)
            last=re.match(END,part)
            if subm:
                sub="（"+number(subm)+"）"
                part=part[subm.end():].lstrip("里的中")
            elif last:
                sub="末问"
                part=part[last.end():].lstrip("里的中")
            option=re.match(OPT,part)
            label=re.match("题干|题面|设问",part)
            if option:
                append(no+sub+option[1]+"项")
                part=re.sub(r"^(?:[两二三四]个?项|的内容|的表述)","",part[option.end():])
            elif label:
                append(no+sub+label[0])
                part=part[label.end():]
            elif subm or last: append(no+sub)
            elif q: append("题"+no)
            else: break
            sep=re.match(SEPARATOR,part)
            if not sep: break
            part=part[sep.end():]
            if re.match(r"(?:第"+NUM+r"题)?(?:不动|不改|保持|保留|另出|新编|原创|新增)",part): break
            segment=re.split(r"[,，。；;]",part)[0]
            if re.search("保留|不改|保持|不动|不变|新编|新增|原创|不许|禁止|原样",segment): break
    return out


def identity(c):
    return (c["类"],str(c["值"]),str(c.get("位置","")),c.get("口径",""),bool(c.get("精确")),str(c.get("对象","")),str(c.get("名称","")),str(c.get("题位","")))


def merge(rows):
    """同一位置同一要求仅检查一次。相矛盾的要求各自保留，不以最后一句静默覆盖。"""
    found={}
    result=[]
    for c in rows:
        entry=identity(c)
        if c.get("撤销"):
            result.append(c)
            continue
        if entry not in found:
            found[entry]=c
            result.append(c)
        sources=found[entry].setdefault("来源",[])
        for x in c.get("来源") or [c.get("原话","")]:
            if x and x not in sources: sources.append(x)
    return result


def scores(text,local,structured=False):
    """读分值的局部上下文。返回类、分值、位置、原句。"""
    import intake
    pattern=rf"(?<![\d.])({NUM})\s*{POINTS}"
    allocation=intake.allocated_scores(text) if not local and not structured else {}
    for m in re.finditer(pattern,text):
        value=num(m[1])
        if m.start(1) in allocation:
            numbers,phrase=allocation[m.start(1)]
            for no in numbers:yield "单题分值",value,"题"+str(no),phrase
            continue
        if not value: continue
        left=re.sub(r"\s+","",text[:m.start()])
        ctx=re.split(r"[，,。；;！!？?\n]",left)[-1].rstrip("（(为是计：:")
        quota=re.search(r"(有机(?:主线|化学)?|融合(?:题|部分)?)(?:分)?(?:至少|不低于|不少于|最少|≥|>=)$",ctx)
        if quota:
            name=quota[1][:2]+"最低分"
            yield name,value,"整卷",quota[0]+m[0]
            continue
        if re.search(r"(?:给|扣|得|正确|答对|选对|计入|细则|每[个道]?[空点步])$",ctx): continue
        raw=re.split(r"[,，。；;！!？?\n]",text[:m.end()])[-1].strip()[-60:]
        if text[m.end():m.end()+1] in ("）",")") and m.end()<len(text): raw+=text[m.end()]
        q=re.search(QNUM+r"(?:的)?(?:分值)?$",ctx)
        sub=re.search(rf"(?:{QNUM})?(?:{SUBNUM}|({END}))(?:原?分值)?$",ctx)
        each=re.search(r"(?:每(?:道|个)?|各(?:道)?)(单选|多选|选择|非选择|大)?(?:小?题|小?问)?(?:各)?(?:分值)?$",ctx)
        if sub:
            a,b,c,last=sub.groups()
            loc=(str(num(a)) if a else "")+("末问" if last else f"（{num(b or c)}）")
            if not a and len(local)==1 and local[0].endswith(loc): loc=local[0]
            yield "小问分值",value,loc,raw
        elif each:
            scope=each[1] or ("小问" if "问" in each[0] else "全部")
            yield "每题分值",value,{"非选择":"大题","大":"大题"}.get(scope,scope),raw
        elif q: yield "单题分值",value,"题"+str(num(q[1])),raw
        elif len(local)==1 and not re.search(r"整题|全题|全卷|总分|共|满分|合计|总计",ctx):
            yield "小问分值",value,local[0],raw
        elif value>=2 or re.search("总分|满分|共",ctx): yield "总分",value,"整卷",raw


def category(doc,it):
    if it.kind=="大题": return "大题"
    key=doc.letters.get(it.no,"")
    return "多选" if getattr(it,"multi",False) or re.search("多选|有多个选项|有两个选项",it.stem) else "单选"


def matches(doc,it,scope):
    return scope=="全部" or scope==it.kind or category(doc,it)==scope or scope=="题"+it.no


BOTH=r"师生两?[版卷]|学生(?:版|卷)?[、和与及]教师(?:两版|两卷|版|卷)|教师(?:版|卷)?[、和与及]学生(?:两版|两卷|版|卷)"
SAME_REVIEW=r"(?:请|要求)?(?:由|用|在)?(?:本|当前|同一)(?:个)?会话(?:内|中)?(?:如实|自行|完成|进行|自己|并|与|和|自查)*(?:复核|试做并复核|自查)[。！!]?"


def delivery_formats(quote):
    """只处理纯交付句。包含解析细节或其他要求时，不能连带删除这些要求。"""
    text=re.sub(r"\s","",quote)
    if not re.search(BOTH,text): return ()
    rest=re.sub(BOTH,"",text)
    rest=re.sub(r"请|交付|交|给我|给|出|提供|导出|生成|另存|分别|分开|都要|要|同时|格式|文件|可编辑|和|与|及|的|各|一份|两份|[，、,。.!！/+＋]|Word|docx|PDF","",rest,flags=re.I)
    if rest: return ()
    return tuple(w for w in ("Word","PDF") if re.search("Word|docx" if w=="Word" else w,text,re.I))


def same_review(quote):
    return bool(re.fullmatch(SAME_REVIEW,re.sub(r"\s","",quote)))


def extract(text, F, kind, start=1):
    """原话 + 已识别的字段 → 台账条目。"""
    C, used = [], []
    def preserve(phrase):
        return F.get("仅排版") and re.fullmatch(r"(?:原题|原稿|题文|答案|题干|原文|内容|题图|解析|和|与|、)+(?:均|全部|都|一律|保持)?(?:不要改|不改动?|不动|不变|保留|原样)[。！]?",phrase)
    # 去掉调用入口的前缀，完整原话仍单独保存在任务里。避免要求在试题中引用技能名。
    text=re.sub(r"^\s*(?:请(?:你)?\s*)?(?:(?:调用|使用|启用|用|按|根据)\s*)?[$/]?nbchem-exam-design(?:\s*(?:skill|技能))?[\s，,。:：]*","",text,flags=re.I)
    text=re.sub(r"^\s*(?:请|用|使用|调用|启用|按|根据|\s)*(?:NBchem[ -]?)?v?\d+\.\d+(?:\.\d+)?\s*(?:skills?|技能)[，,。:：\s]*","",text,flags=re.I)
    text=text.replace("学生卷","学生版").replace("教师卷","教师版")
    text = re.sub(r"(?:无需|不用|不需要|不要|不出|不生成|不交付|不必)(?:提供|输出|生成|导出)?\s*(?:PDF|DOCX|Word)", "", text, flags=re.I)
    exam = kind not in ("配图","审题","讲评")
    S = spots(text) if exam and (re.search(LIMIT,text) or kind=="改题" and re.search("不满意|不太满意|修改|调整|改写|改编|优化|换掉|重写|改一下|改第|改末|改最后",text)) else []
    if exam and F.get("限改位置"): S=F["限改位置"]
    local = [v for v in S if "（" in v or v=="末问"]
    def add(k, v, raw, how="程序"): C.append(dict(编号=f"C{start + len(C)}", 类=k, 值=v, 原话=raw, 核法=how))
    if exam:
        from . import editions
        for row in editions.constraints(text,F.get("用途") or ""):
            C.append(dict(编号=f"C{start+len(C)}",**row))
        structured=bool(F.get("按语义整理") or F.get("分值安排"))
        from .allocation import clean,current
        effective=current(text) if structured and F.get("题型分组") else text
        for k,value,location,raw in scores(clean(effective) if structured else text,local,structured):
            if structured and k=="总分" and not re.search(r"满分|总分|卷面|全卷|整卷|总计|一共",raw): continue
            if k=="总分" and (F.get("总分") or F.get("分值安排")): continue
            if F.get("分值安排") and k in ("单题分值","每题分值") and location!="小问":
                if k=="单题分值" and re.search(r"第\s*"+NUM+r"\s*题",raw):
                    at=int(location[1:])-1
                    if not 0<=at<len(F["分值安排"]) or F["分值安排"][at] not in (None,value):
                        from .store import Stop
                        raise Stop("逐题配分与教师明确的题号不符，请核对 "+raw)
                    if F["分值安排"][at] is not None: continue
                else: continue
            add(k,value,raw)
            C[-1]["位置"]=location
        if F.get("总分") and not F.get("配分来源"):
            add("总分",F["总分"],str(F["总分"])+" 分（总分）")
            C[-1]["位置"]="整卷"
        for no,value in enumerate([] if F.get("配分来源") else F.get("分值安排",[]),1):
            if value is not None:
                add("单题分值",value,f"第 {no} 题 {value} 分")
                C[-1]["位置"]="题"+str(no)
    for k, r, f in RULES:
        if not exam and (k != "步数上限" or kind != "配图"): continue
        for m in re.finditer(r, text):
            if any(a < m.end() and m.start() < b for a, b in used) or not f(m): continue
            add(k,f(m),m.group().strip().rstrip("的"))
            if k=="步数上限":
                total=re.search(r"(?:合计|总计|总共|总(?:转化|反应)?(?:次数|数|步数)|累计)(?:控制在|为|应|要)?\s*$",text[:m.start()])
                if total:
                    C[-1]["口径"]="合计"
                    C[-1]["原话"]=total.group().strip()+C[-1]["原话"]
            used.append(m.span())
            break
    if F.get("题量") and kind in ("命题","专题","文献改题","组卷"): add("题量", F["题量"], F["题量"])
    if exam:
        import intake
        for match in re.finditer(rf"第\s*({NUM})\s*题(?:的)?(?:要|须|需|必须|要求|学生|明确|一定|只|请|让|自主|依据|通过|根据|靠|必须从|用|做|考查|考|，|、|\s){{0,8}}(不(?:用|要|需|必)?(?:读|看|配|画)图|无图|读图|看图|识图|由图|据图|从图|配图|画图|有图|结构图|键线式)",text):
            value="无图" if match[2].startswith(("不","无")) else "配图" if match[2] in ("配图","有图","画图") else "读图"
            add("题图位置",value,match[0])
            C[-1]["位置"]=str(num(match[1]))
    if exam:
        for cls,value,num_,before,options in linked(text,F,kind):
            add(cls,value,before)
            C[-1].update(位置=num_,**options)
        for field in ("主线","融合","选案"):
            if F.get(field):
                add(field,F[field],F[field])
                if field=="融合":
                    if F.get("融合模块"): C[-1]["模块"]=F["融合模块"]
                    if F.get("融合题位"): C[-1]["题位"]=F["融合题位"]
    if exam and F.get("题型数量"):
        for scope,value in F["题型数量"].items():
            add("题型数量",value,f"{scope} {value} 题")
            C[-1]["位置"]=scope
    if exam and F.get("题型"): add("题型", F["题型"], F["题型"])
    for x in re.split("、", re.sub(r"（[^）]*）", "", F.get("排除", ""))): x and add("排除", x, f"不考{x}")
    if kind not in ("审题","讲评") and F.get("配图") in ("不配图", "要配图"): add("配图", F["配图"], F["配图"])
    elif kind not in ("审题","讲评") and "真实结构" in F.get("配图",""):
        add("结构图", "结构图", "有机物显示真实结构")
    # “学生版只留 B”“把 B、C 留空”要能与成图中的遮挡直接核对。
    group=r"([A-Z]\d?'?(?:\s*(?:、|和|与|，|,|及)\s*[A-Z]\d?'?)*)"
    mask=re.search(r"(?:只留(?:空)?|隐藏|遮住|设空|挖空|留空)\s*"+group+r"(?![A-Za-z0-9])",text)
    if not mask: mask=re.search(r"(?:把|将|让|仅|只)\s*"+group+r"\s*(?:处)?(?:留空|设空|隐藏|挖空|遮住)",text)
    if mask and kind not in ("审题","讲评"):
        add("路线设空", sorted(set(re.findall(r"[A-Z]\d?'?",mask.group(1)))),mask.group())
        C[-1]["精确"]=bool(re.search(r"只|仅",mask.group()))
    if kind == "改题" and "真实结构" in F.get("配图","") and re.search("路线|合成|保护", text):
        add("原题边界", "路线", "核对原料、目标、分值和已知的使用位置")
    if F.get("仅排版") and F.get("排版版别"):
        add("交付",F["排版版别"],F["排版版别"])
    elif exam and re.search("学生版|教师版|"+BOTH, text) and not re.search("只要学生版|只要教师版|不出教师版|不出学生版",text): add("交付", "学生版教师版分开", "学生版、教师版分开")
    if exam and not F.get("仅排版"):
        detail=intake.detail_request(text)
        if detail: add("逐项解析","选择题",detail[0])
    for w in (() if kind=="配图" else ("Word", "PDF")):
        if re.search(w if w == "PDF" else r"word|docx", text, re.I): add("交付", w, w)
    for quote in F.get("补充要求",[]):
        if preserve(quote): continue  # “改动”检查逐字逐图对照原稿，不用在试题上印这句话。
        if exam and editions.handled(quote,C): continue
        delivery=delivery_formats(quote)
        if delivery and {"学生版教师版分开",*delivery}<={x["值"] for x in C if x["类"]=="交付"}: continue
        if exam and not F.get("仅排版") and same_review(quote):
            add("复核方式","同一会话",quote)
            continue
        if not any(c["原话"]==quote for c in C): add("其他",quote,quote,"引文")
    if S:
        add("只改","、".join(S),"改动位置 "+"、".join(S)+"（其余不动）")
        C[-1]["位置"]=S
    elif exam and re.search(LIMIT,text):
        add("限改待定位",text,text)
    if exam and re.search("不得出现|不能出现|禁止|不出现|不要出现|不得给出|不写出|不能给出|隐去",text) and re.search("名称|分子式|SMILES|结构简式|化学式",text,re.I):
        terms=[x for x in ("名称","分子式","SMILES","结构简式","化学式") if x.lower() in text.lower()]
        add("学生禁示",terms,"学生版禁止出现"+"、".join(terms))
        C[-1]["位置"]="学生版"
        names=re.findall(r"(?:对象为|物质为|以|对象是|禁用名称[为：:])\s*([\u4e00-\u9fffA-Za-z0-9-]{2,18})(?=，|。|,|为|；|$)",text)
        C[-1]["名称"]=names
    # 无语义记录的旧入口才推测“其他”要求。会话模型只把原话中须核对成品的部分放进补充要求。
    import intake
    cut = [rf"({NUM})\s*{POINTS}(?:的)?"] + [r for _, r, _ in RULES] + ([SPOT] if S else []) + [r"(?:不要|不考|不含|别出|别考|避开|去掉|除了|排除)[^，。；]*", r"学生版|教师版|word|docx|pdf|分开|都要", r"高[一二三123]|学考|选考|高考|浙江卷?",
           r"选择性必修\s*\S?|选必\s*\S?|必修第?\s*\S册?|第\S章|第\S节", r"不要太难|别太难|简单[点些]?|中等|中档|难度\S{0,4}|由易到难|有?梯度|拔高|压轴", r"(?:不要|要|带|有|配)图|配图",
           rf"(?:{N})\s*[道个套份]\s*\S{{0,4}}?题", r"只改|其余|其他|不要?动|不变|只动|别的"] + [p for _, p in intake.TYPES + intake.USES]
    for cl in (() if F.get("按语义整理") else re.split(r"[，,。；;！!？?\n]", text)):
        s = cl.strip()
        if not s or not re.search(MARK, s): continue
        if preserve(s): continue
        if exam and editions.handled(s,C): continue
        if exam and re.fullmatch(r"(?:也|并)?(?:未|没有|不)(?:要求|需要)(?:只|仅)(?:给|提供|列出)?(?:简答|答案)",s): continue
        from . import intent,sources
        if re.fullmatch(r"(?:包括|包含|涉及|分为)(?:以下|下面)?[一二三四五六七八九十两0-9]+个(?:方面|部分|要点|考点)|(?:我|我们)?(?:之前|上次|以前|先前)(?:也|还)?(?:有过|做过|做了|有|整理过)(?:一些|一份|相关)?(?:整理|资料|练习|作业)?|(?:但是|不过|但)?(?:是)?给(?:你们|他们|我们)?高[一二三123](?:的时候|时)?用的|(?:马上|就|快|要)*(?:元旦|春节|五一|国庆)?(?:要)?放假了?|(?:我|我们)(?:手上|这边)?还?有(?:好)?几(?:样|件|个)(?:事|活|工作)(?:情)?(?:要干|要做|要忙)?",s): continue
        if re.search(intent.HOLD,s) or re.fullmatch(sources.LIMIT_NET,s) or re.fullmatch(sources.NO_LIT,s): continue
        if any(x["类"]=="逐项解析" and x["原话"]==s for x in C): continue
        if exam and re.fullmatch(r"(?:师生两?[版卷]|学生版和教师版)(?:都要|都需|均要|均需|分开|分别|都|要|交|提供|给|格式|的|和|与|、|word|docx|pdf|\s)*",s,re.I): continue
        if re.fullmatch("绘制真实键线式并嵌入试卷|保存\\s*JSON\\s*和\\s*PNG",s,re.I) and any(x["类"]=="题图标识" for x in C): continue
        if re.search(r"^(?:采用|按照?|使用|根据|参照)(?:附件|所附)?[\u4e00-\u9fff]{0,8}(?:任务书|命题要求)$",s): continue
        if any(x["类"]=="题图标识" for x in C) and re.fullmatch(r"(?:图中|图上|图下|题图)(?:仅|只)(?:能|许|可|准)?(?:标注|标|显示|写|保留)(?:代号|字母|为)?\s*[“\"]?[A-Z][0-9]?[”\"]?",s): continue
        if S and re.fullmatch(r"(?:不得改变|不改变)(?:题意|顺序|选项|分值|题干|题面|其他|与|和|及|、|\s)+",s): continue
        if S and re.fullmatch(r"(?:题干|题面|和|[A-D]|、|[二三四两]|[项个]|\s)+(?:原样保留|保持不变|不动)",s): continue
        if re.fullmatch(r"(?:(?:以)?有机(?:化学)?为主|(?:有机(?:主线|化学)?|融合(?:题|部分)?)分?(?:至少|不低于|不少于|最少|≥|>=)\s*\d+\s*分)",s): continue
        if F.get("仅排版") and re.fullmatch(r"(?:原题|原文|题文|其余)(?:保持)?(?:不动|不改|原样|不变)|(?:只|仅|请|要|交|出|提供|生成|只要|不出|不需要|不要|不交)*(?:学生版|教师版|师生两?版)(?:和|与|、|教师版|学生版|只要|分开|均要|都要|WORD|PDF|\s)*",s,re.I): continue
        if F.get("仅排版") and re.fullmatch(r"请?(?:只|仅|单纯)(?:需|要|做|帮我|重新|调整)*(?:重?排版|排一下版|排卷|排一下试卷)(?:这份|这个|这套|原|以下)?(?:试卷|卷子|试题|题目)?",s): continue
        if re.fullmatch(r"(?:方案)?(?:你定|由你定|你决定|你选|你来定|自行选案|我来选|我选|先看蓝图)",s): continue
        if re.search(LIMIT,s) and S and not re.search("同时|需要|必须|保证|确保|不得|不能|不得|保留",s): continue
        if any(x["类"]=="题图位置" and x["原话"]==s for x in C): continue
        if "分" in s and any(x["原话"]==s and "分" in x["类"] for x in C) and not re.search("说明|保证|保留|合成|设计|解析",s): continue
        if any(x["类"]=="学生禁示" for x in C) and re.search("不得出现|不能出现|禁止|隐去",s): continue
        rest = s
        for r in cut: rest = re.sub(r, "", rest, flags=re.I)
        rest = re.sub(NOISE + "|" + MARK + r"|[\s、：:“”\"'（）()]", "", rest)
        if kind == "配图" and re.search("画|图|结构|路线",s) and not re.search("必须|保留|标明|标注|显示|只留|隐藏|设空",s): continue
        if kind=="改题" and re.search("修改意见|不(?:是)?(?:很|太)?满意",s) and not re.search("保留|体现|保护|要求|利用",s): continue
        if mask and mask.group() in s and len(s.replace(mask.group(),"").replace("学生版","").strip())<5: continue
        if kind=="改题" and S and re.fullmatch(r"(?:有机)?(?:合成)?路线(?:设计)?",rest): continue
        if len(rest) >= 3: add("其他", s, s, "引文")
    for c in C:
        c["来源"]=[text]
        c.setdefault("位置","整卷" if exam else "任务")
        c["方向"]="禁止" if c["类"] in ("学生禁示","排除") or c["值"]=="不配图" else "限定" if c["类"] in ("只改","步数上限") else "要求"
    return merge(C)


def loose(text, C):
    """原话里没有收进台账的句子，交给模型判断是不是要求。"""
    n = lambda s: re.sub(r"[\s、，,]", "", s)
    return [s.strip() for s in re.split(r"[，,。；;！!？?\n]", text) if len(s.strip()) > 5 and not any(n(s) in n(c["原话"]) or n(c["原话"]) in n(s) for c in C)]


def _missing_options(why):
    """检查 A–D 的独立依据。只列字母、只写正误或连续列举多个字母都不算说明。"""
    verdict=r"不?正确|错误|不?合理|不?成立|对|错"
    marker=rf"(?<![a-zA-Z])([A-D])(?=\s*(?:选?项|[．.、:：，,]|{verdict}|中|的|所|因|将|把|忽略|认为|漏|可|不|能|只|含|与))"
    marks=list(re.finditer(marker,why))
    present=set()
    for i,m in enumerate(marks):
        end=marks[i+1].start() if i+1<len(marks) else len(why)
        block=why[m.end():end]
        head=re.sub(r"^\s*(?:选?项)?\s*[．.、:：，,]?\s*","",block)
        body=re.split(r"[\n；;]",head,maxsplit=1)[0]
        body=re.sub(rf"^(?:{verdict})[。．.、:：，,]?\s*","",body)
        body=re.sub(r"故选\s*[A-D]+|[\W_]","",body)
        if len(body)>=3 and body not in ("均正确","均错误","都正确","都错误","已核对"):
            present.add(m[1])
            continue
        if re.match(verdict,head):
            left=re.split(r"[\n。；;]",why[:m.start()])[-1]
            if re.search(r"[^，。；;]{5,}(?:故|所以|因此|则|可知|，)\s*$",left) and not re.search(marker,left):
                present.add(m[1])
    return [letter for letter in "ABCD" if letter not in present]


def evaluate(task, doc, need, extra):
    """→ [(条目, 状态, 说明)]；状态：通过 / 未通过 / 未执行 / 待人工"""
    out = []
    for c in task.get("约束", []):
        if c.get("撤销"): continue
        out.append((c, *_one(task, c, doc, need, extra)))
    return out


def _one(task, c, doc, need, extra):
    k, v = c["类"], c["值"]
    if k in ("页数","拼版","教师内容"):
        from . import editions
        return editions.verify(task,c,extra.get("成品",[]))
    # 已开始的任务也按真实文件清单核对纯交付句，避免要求在卷面写出文件名或格式。
    if k=="其他" and (formats:=delivery_formats(v)):
        missing=[label+fmt for label in ("学生版","教师版") for fmt in formats
                 if not any(label in name and name.endswith(".pdf" if fmt=="PDF" else ".docx") for name in extra.get("成品",[]))]
        if missing: return "未执行","成品尚缺 "+"、".join(missing)
        return "通过","师生两版文件齐全，已核对 "+"、".join(formats)
    if k=="复核方式" or (k=="其他" and same_review(v) and task.get("任务") in ("命题","专题","组卷","文献改题","改题","解析") and not need.get("仅排版")):
        if task.get("复核") and task["复核"].get("复核人")!="同一会话":
            return "未通过","本轮要求同一会话复核，请按实际身份补做"
        return "通过","已登记同一会话要求，实际复核人由复核步骤核对"
    if c["核法"] == "引文":
        q = c.get("引文")
        if c.get("说明") and not q: return "待人工", c["说明"]
        if not q: return "未执行", f"运行 confirm {c['编号']} --quote \"成品里落实这条要求的原句\""
        if len(T.norm(q)) < 4: return "未通过", "引文至少四个有效字符"
        body = doc.has(q) if doc else False
        if not doc:
            files = {"审题":["审题单.md"],"讲评":["讲评稿.md"],"配图":["图/*.json"]}.get(task["任务"],[])
            for f in task.files(*files):
                with open(task.path(f),encoding="utf-8-sig") as stream:
                    if T.norm(q) in T.norm(stream.read()): body=True; break
        return ("通过", f"见“{q[:40]}”") if body else ("未通过", f"原来引用的“{q[:30]}”在成品里已经找不到，重新确认")
    if k in ("主线","融合","选案"):
        if k=="融合" and need.get(k):
            from . import fusion
            if c.get("题位"):
                ok=all(key in need.get("融合题位",{}) and set(names)<=set(need["融合题位"][key]) for key,names in c["题位"].items())
            else: ok=set(c.get("模块",fusion.declared(v)))<=set(fusion.required(task))
            return ("通过" if ok else "未通过","核对指定模块及题位，是否能绕过由逐问审查另核")
        if k=="选案":
            from . import approval
            if approval.scheme(task) and not approval.selected(task): return "未执行","等待教师明确选案"
        return ("通过" if need.get(k)==v else "未通过","任务设置为 "+str(need.get(k,"未设定"))+"，另核实际记录")
    if k in ("有机最低分","融合最低分"):
        scores=task.get("逐题审查",{}).get("分值核对",{})
        if not scores: return "未执行","先完成采分点分值核对"
        x=scores.get("有机主线分" if k.startswith("有机") else "融合分",0)
        return ("通过" if x>=v else "未通过",f"采分点合计 {x} 分，要求至少 {v} 分")
    if k == "结构图":
        import stamp
        from . import figures
        from .store import load_json
        N = []
        for name in figures.specs(task):
            spec = load_json(task.path(name))
            if not isinstance(spec,dict): continue
            f = figures.outputs(name, spec).get("教师")
            if f and (not doc or f in doc.images(True)) and os.path.isfile(task.path(f)):
                mark = stamp.read(task.path(f)) or {}
                if mark.get("结构") and not mark.get("空框"): N.append(f"{os.path.basename(f)} 有 {len(mark['结构'])} 个结构")
        if N: return "通过", "，".join(N)
        if doc and any(os.path.basename(f).startswith("原图") for f in doc.images(True)):
            return "待人工", "沿用原稿图，需对照原图核实结构"
        return "未通过", "没有核实到教师版的实际结构图，完成 图/*.json 后运行 next"
    if k=="路线设空":
        import stamp
        from . import figures
        active=figures.current(task)
        included=doc.images(False) if doc else active
        found=set()
        for name in active:
            if name not in included: continue
            tag=stamp.read(task.path(name)) or {}
            if tag.get("版本")=="学生版" and tag.get("类型")=="scheme": found.update(tag.get("空框",[]))
        ok=found==set(v) if c.get("精确") else set(v)<=found
        return ("通过" if ok else "未通过","学生图实际设空 "+("、".join(sorted(found)) or "无")+"，要求 "+"、".join(v))
    if k == "原题边界":
        from . import change
        if not doc: return "未执行", "请先填写改动.json 的路线核对"
        return change.route_contract(task,doc)
    if k == "步数上限":
        from . import network
        return network.assess(task,v,c.get("口径")=="合计")


    if k == "交付":
        if v == "聊天": return "通过", ""
        files=extra.get("成品") or []
        requests={x["值"] for x in task.get("约束",[]) if x["类"]=="交付" and not x.get("撤销")}
        both="学生版教师版分开" in requests or v=="学生版教师版分开"
        relevant=[name for name in files if v not in ("Word","PDF") or name.endswith(".docx" if v=="Word" else ".pdf")]
        if v in ("学生版","教师版"):
            if not relevant or any(v not in name for name in relevant): return "未执行","仅排版应只输出 "+v
            return "通过","仅输出"+v
        if both:
            missing=[label for label in ("学生版","教师版") if not any(label in name for name in relevant)]
            if missing: return "未执行", "、".join(missing)+" 缺少"+(v if v in ("Word","PDF") else "成品")+"，请运行 make"
        if not relevant: return "未执行","成品还没有生成，运行 make"
        if v=="学生版教师版分开": return "通过","学生版和教师版各自成卷"
        return "通过","、".join(os.path.basename(x) for x in relevant)


    if k == "配图" and task["任务"]=="配图":
        from . import figures
        n = len(figures.specs(task))
        return ("通过",f"已写 {n} 份图说明") if n and v=="要配图" else ("未通过","请核对配图要求")
    if doc is None: return "未执行", "还没有 试题.md"
    if k in ("题图标识","指定选项","逐项误区","答案表标分"): return check_linked(task,c,doc)
    if k=="逐项解析":
        choices=[it for it in doc.items if it.kind=="选择"]
        if not choices: return "待人工","没有独立选择题，请对照原要求核实哪些小问需逐项解析"
        missing=[]
        for it in choices:
            why=T.plain(doc.why.get(it.no,""))
            unspoken=_missing_options(why)
            if unspoken or not doc.letters.get(it.no):
                missing.append("第 "+it.no+" 题"+("未交代 "+"、".join(unspoken)+" 项的依据" if unspoken else "缺答案"))
        if missing: return "未通过","，".join(missing)
        return "通过",f"已找到 {len(choices)} 道选择题的答案及逐项说明，推理另核"
    if k=="题图位置":
        item=doc.item(c["位置"])
        if not item: return "未通过","题号不存在"
        seen=bool(T.IMG.search(T.BLANK.sub("",item.text)))
        return ("通过" if seen==(v!="无图") else "未通过",f"第 {item.no} 题要求{v}，题面"+("有图" if seen else "无图"))
    if k=="限改待定位": return "待人工","限改范围尚未定位。请按题号、小问和选项核对原话。"
    if k=="题型数量":
        n=sum(1 for it in doc.items if matches(doc,it,c["位置"]))
        return ("通过" if n==v else "未通过",f"{c['位置']}要求 {v} 题，实际 {n} 题")
    if k in ("单题分值","每题分值"):
        scope=c["位置"]
        if scope=="小问":
            subs={}
            for row in doc.rows:
                label=row["no"]+row["label"].rstrip(T.CIRC)
                subs[label]=subs.get(label,0)+(row["score"] or 0)
            values=list(subs.items())
        else: values=[(it.no,it.score) for it in doc.items if matches(doc,it,scope)]
        if not values: return "未通过","无法定位分值要求 "+scope
        diff=[f"{no} 实际 {x if x is not None else '未标分'}" for no,x in values if x!=v]
        return ("未通过",f"要求 {v} 分，"+"、".join(diff)) if diff else ("通过",f"{scope} 共 {len(values)} 处，各 {v} 分")
    if k=="学生禁示":
        from .student import inspect_task
        m,a=inspect_task(task,doc)
        if m: return "未通过",m[0]
        if a: return "待人工",a[0]
        return "通过","已查学生文件、嵌图属性及可提取文字。图面另见逐页记录"
    if k == "小问分值":
        from . import change
        loc = [p for p in change.target(c["位置"],change.blocks(doc.stu)) if p.endswith("）")]
        if len(loc)!=1: return "未通过","无法唯一定位该小问，请写明题号和问号"
        score=sum(r["score"] or 0 for r in doc.rows if (r["no"] + r["label"]).startswith(loc[0]))
        return ("通过",f"{loc[0]} 采分点合计 {score:g} 分") if score==v else ("未通过",f"{loc[0]} 应为 {v} 分，实际为 {score:g} 分")
    if k == "总分":
        t = doc.total
        return ("通过", f"共 {t} 分") if v == t else ("未通过", f"要求 {v} 分，现在是 {t} 分")
    if k == "题量":
        m = [int(x) for x in re.findall(r"\d+", v)]; n = len(doc.items); lo, hi = (m[0], m[-1]) if m else (0, 99); hi = 99 if "以上" in v else hi
        return ("通过", f"{n} 题") if lo <= n <= hi else ("未通过", f"要求 {v}，现在 {n} 题")
    if k == "空数":
        from . import blind
        n = sum(1 for _,no,_ in blind.keys(doc) if doc.item(no).kind != "选择"); return ("通过", f"{n} 空") if n == v else ("未通过", f"要求 {v} 空，现在 {n} 空")
    if k == "题干字数":
        w = {x.no: len(re.sub(r"\s", "", T.plain(x.stem))) for x in doc.items}; bad = {a: b for a, b in w.items() if b > v}
        return ("未通过", "；".join(f"第 {a} 题题干 {b} 字" for a, b in bad.items()) + f"，要求 {v} 字以内") if bad else ("通过", "；".join(f"第 {a} 题 {b} 字" for a, b in w.items()))
    if k == "题型":
        kinds = {x.kind for x in doc.items}; w = set(); re.search("单选|多选|(?<!非)选择", v) and w.add("选择"); re.search("大题|推断|流程|实验|说理|合成|填空|计算题|简答题", v) and w.add("大题")
        if not w: return "待人工", f"请按{v}核对题型和设问内容"
        miss = w - kinds; return ("未通过", f"要求{v}，现在没有{'、'.join(miss)}") if miss else ("通过", "、".join("选择题" if x=="选择" else "非选择题" for x in sorted(kinds)))
    if k == "排除":
        from . import scope
        bad = [x for x in scope.check(doc, {"排除": v})[0] if "说过不考" in x]; return ("未通过", bad[0]) if bad else ("通过", "题面、答案、解析里都没有出现")
    if k == "配图":
        n = len(doc.images(True)); return ("通过", f"{n} 处图") if (n == 0) == (v == "不配图") else ("未通过", f"{v}，现在有 {n} 处图")
    if k == "只改":
        m, a = extra.get("改动") or (["还没有做改动对照"], []); return ("未通过", m[0]) if m else ("待人工", a[0]) if a else ("通过", "未指定题段的规范化文字无差异，版式和图面另核")
    return "待人工", ""


def linked(text,fields,kind):
    """只在有唯一题位时把图标、题给对象、教师指定选项绑定到该题。"""
    if kind not in ("命题","组卷","改题","专题","文献改题","解析"): return []
    anchors=list(re.finditer(rf"第\s*({NUM})\s*题(?!型)",text))
    if not anchors:
        groups=[("单题" if fields.get("题量")=="1 题" else "全卷",text)]
    else:
        groups=[(str(num(m[1])),text[m.start():anchors[i+1].start() if i+1<len(anchors) else None]) for i,m in enumerate(anchors)]
    out=[]
    for no,raw in groups:
        x=re.sub(r"\s+","",raw).translate(str.maketrans("ＡＢＣＤ","ABCD"))
        # 负面限定或原参考答案只作为比对材料。
        match=re.search(r"(?<!原)(?<!不)(?<!非)(?:正确选项|正确答案|答案)(?:应|须|必须|指定|设定|设)?(?:定为|为|是|选|[：:])([A-D](?:[、和与]?[A-D]){0,3})(?![a-zA-Z])|(?:保证|确保|使|保留)([A-D])(?:项)?(?:成)?(?:为|是)唯一正确",x)
        if match and not re.search("原(?:稿|题|参考)?答案|原来.*正确选项|参考答案|不(?:要|得|能|许)?(?:保证|确保|令|使)",x[:match.end()]):
            out.append(("指定选项",T.letters(match[1] or match[2]),no,match[0],{}))
        label=re.search(r"(?:图中|图上|图下|题图)(?:仅|只)(?:能|许|可|准)?(?:标注|写|标|保留|显示)(?:代号|字母|为)?[“\"]?([A-Z][0-9]?)(?![A-Za-z])",x)
        if label:
            named=re.search(r"(?:对象为|对象是|物质是|物质为|结构为|以)([\u4e00-\u9fffA-Za-z0-9\-]{2,18})(?:为对象|为素材|[，,。；;])",x)
            out.append(("题图标识",label[1],no,label[0],{"对象":named[1] if named else ""}))
        read=re.search(r"(?:学生|考生)?(?:必?须|需|应|必须|要求)?(?:根?据图|从图中?|读图)(?:示|中)?(?:判断|识别|推断|确定|计算|提取|推理)",x)
        if read and not re.search(r"(不[应可需要能必得]?|无须|无需|避免)$",x[:read.start()]) and no.isdigit():
            out.append(("题图位置","读图",no,read[0],{}))
        if re.search(r"三个错误项.{0,6}不同误区|三[个项]干扰项.{0,6}不同",x):
            out.append(("逐项误区",3,no,"三个错误项对应不同误区",{}))
    if re.search("教师版[^。；]{0,18}答案表[^。；]{0,8}分值|答案表[^。；]{0,8}注明[^。；]{0,6}分值",text):
        out.append(("答案表标分",True,"教师版","答案表标分",{}))
    return out


def check_linked(task,c,doc):
    key,no=c["类"],c["位置"]
    v=c["值"]
    if key=="答案表标分":
        missing=[x.no for x in doc.items if x.kind=="选择" and (not x.score or doc.points.get(x.no)!=x.score)]
        return ("未通过","教师答案表缺少分值或不一致，题号 "+"、".join(missing)) if missing else ("通过","选择题分值与题面相符，大题见逐空计分表")
    items=[it for it in doc.items if it.no==no] if no.isdigit() else doc.items
    if not items: return "未通过",f"未找到第 {no} 题"
    if key=="题图标识":
        from . import facts
        rows=facts.collect(task)
        from . import figures
        included={figures.rel(m[2]) for it in items for m in T.IMG.finditer(T.BLANK.sub("",it.text))}
        links=[r for r in rows if r["学生图"] in included]
        if not included: return "未通过",f"{no} 未找到学生图"
        if not links: return "待人工",f"{no} 未取得题图标识，请核实是否仅标 {v}"
        if len(included)!=1 or len(links)!=1 or links[0]["标签"]!=v: return "未通过",f"{no} 应只标 {v}，图示为 "+",".join(r["标签"] or "无标记" for r in links)
        name=c.get("对象")
        if name:
            # 只比较明确对应的结构。未知名称交由复核，不能按分子式猜异构体。
            expected=facts.reference(name)
            if not expected: return "待人工",f"需对照指定物质 {name} 核图，图中标为 {v}"
            if not links[0].get("规范结构"): return "待人工","结构暂无法核对"
            if not facts.same_molecule(links[0]["规范结构"],expected):
                return "未通过",f"第 {no} 题 {v} 的连接关系与教师指定的 {name} 不符"
        return "通过",f"{no} 图中已核对 {v}"+(" 与 "+name+" 的连接关系" if name else "")
    if len(items)!=1: return "待人工","有多个题位，不能猜测指定选项所属题号"
    it=items[0]
    actual=doc.letters.get(it.no)
    if key=="指定选项":
        return ("通过" if actual and actual==v else "未通过",f"第 {it.no} 题要求 {v}，答案表为 {actual or '空'}，唯一性另核")
    if key=="逐项误区":
        from .store import load_json
        from .evidence import valid
        if not task.files("设计.json"): return "待人工","请核对各错误项的不同误区"
        item=next((x for x in load_json(task.path("设计.json"))["题"] if str(x["题号"])==it.no),{})
        evidence=[item.get("误区",{}).get(k,"") for k in "ABCD" if k not in (actual or "")]
        if len(evidence)!=v or len({T.norm(x) for x in evidence if valid(x,4)})!=v: return "未通过",f"第 {it.no} 题应有 {v} 个不同的误区说明"
        why=T.plain(doc.why.get(it.no,""))
        if any(not re.search(rf"(?<![A-Za-z]){x}(?![A-Za-z])",why) for x in "ABCD"): return "未通过",f"第 {it.no} 题教师解析未覆盖全部选项"
        return "通过","设计中列出不同误区，解析涵盖四项，内容另见逐项核问"
    return "待人工","须核实对应题位"
