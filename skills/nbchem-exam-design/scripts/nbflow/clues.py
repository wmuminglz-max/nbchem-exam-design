"""语义风险线索。保留条件、主体、因果和方向；线索要逐条核实，不直接改原文。"""
import re
import unicodedata
from . import text as T

def norm(s):
    return unicodedata.normalize("NFKC",T.norm(s)).replace("−","-").replace("﹣","-")


def related(stem,options,known):
    """限定了对象才检查。两项失联也要核；数值式、无主语的省略句不作无关判定。"""
    x=norm(stem)
    if not re.search(r"图|下表|表中|该物质|该分子|该样品|该有机物|研究对象|结构(?:简式|式)|关于.{1,16}的(?:说法|叙述|判断)",x):
        return None
    if re.search(r"各组|各物质的用途|以下四种|下列各组|分别判断",x): return None
    links={}
    known=dict(known)
    for letter,claim in options.items():
        y=norm(claim)
        if letter in known:
            links[letter]=known[letter]
            continue
        if re.search(r"^(?:该|此|它|其|二者|两者|两种|分子中|分子内|分子含|分子有|图中|表中|上述|含有|不能|能发生|可以|与足量|可发生|所有碳原子)",y):
            links[letter]=y[:6]
            continue
        if re.search("样品|物质|气体|溶液|纯品|代号|测得|化合物|有机物|实验",x):
            if any(q in x for q in re.findall(r"[甲乙丙丁](?=的|样品|中|含有|溶液|能|可|是|与|浓度|质量)",y)):
                links[letter]=y[:6]
                continue
        # 物质名、官能团和式子可能只有两字。不以“分子、反应、物质、属于”等泛词关联。
        words=re.findall(r"[\u4e00-\u9fff]{1,10}?(?:醇|醛|烷|酮|烃|酯|酚|酸|酰胺|烯|炔|醚|糖|油|苯|胺|苷|键|基)|[邻间对]位|(?:[A-Z][a-z]?\d*){2,}",y)
        candidates=[suffix for w in words for i in range(min(len(w),8),1,-1) if (suffix:=w[-i:]) in x and suffix not in ("反应","物质","分子","结构","溶液","原子","有机","实验","离子","离子键","氢键")]
        if candidates: links[letter]=max(candidates,key=len)
    missing=[k for k in options if k not in links]
    if len(missing)<2: return None
    unrelated=[]
    for k in missing:
        s=norm(options[k])
        if (len(s)>=4 and re.search(r"均|全部|都是|是|有|含|属于|为|发生|不|更|导电|溶于|构成|形成|结合|大于|小于|高于|低于|属于|只能|容易|易|能|硬度|氧化|分解|生成|无法|由|呈|活泼|沸点",s)
                and not re.match(r"^(?:[0-9]|\d|无|可以|会|均|都|属于|不含|有|含|易|难|与|能|反应|熔点|沸点|密度|使用)",s)):
            unrelated.append(k)
    if len(unrelated)<2: return None
    explicit=[k for k in unrelated if re.search(r"^(?:(?:稀|浓)?(?:[\u4e00-\u9fff]{0,6}(?:酸|碱|醇|酮|酚|醛|酯|气|水|烷|烃|烯|炔|糖|单质|盐|氧化[一-龥]|化[一-龥]|酸[一-龥]))|(?:[A-Z][a-z]?\d*){2,}|铜|氨|铁|氧|钠|硫|金刚石|石墨|炭黑|干冰|明矾)",norm(options[k]))]
    if not links:
        if len(explicit)<3 or not re.search("关于该|关于此|研究对象|图示给出|关于它|此装置|该装置|此实验",x): return None
        return "各项均未明确指回题设对象，"+ "、".join(explicit)+" 项分别另述其他物质，请核对能否直接凭常识作答"
    if len(unrelated)==2 and not re.search("研究对象|关于|该分子|该物质|该样品|样品[甲乙丙丁]|[A-Z]的结构",x): return None
    if not known and not any(norm(k) in x for k in links.values()) and len(explicit)<2: return None
    return "仅 "+"、".join(links)+" 项直接指向“"+str(next(iter(links.values())))[:16]+"”，"+"、".join(unrelated)+" 项另述其他对象"


SHAPE=r"弯曲(?:型|形)|V字(?:型|形)|折角(?:型|形)|(?:原子|分子|三点)(?:均|在一条直线上|处于|在同一条直线上)?(?:共线|同在一条直线上)|原子(?:均)?在同一(?:条)?直线上|直线(?:型|形)|线(?:型|形)|直线|V(?:型|形)|折线(?:型|形)|角形|平面三角(?:型|形)|三角锥(?:型|形)?|正?四面体(?:型|形)?|平面正方(?:型|形)|正?八面体(?:型|形)?|键角(?:为|是|等于)?180(?:°|度)"
SUBJECT=r"\[[A-Z][^\]]{1,22}\][\d+-]*|(?:[A-Z][a-z]?\d*){2,}[+-]?|[甲乙丙丁](?=分子|离子|的空间)|[\u4e00-\u9fff]{1,4}(?:烷|醛|醇|烯|酚|酸|酮|水分子|氨分子|离子)"
KINDS=r"水解|缩聚|加聚|发酵|加成|酯化|消去|氧化|还原|取代|聚合|裂解|裂化"


def same_subject(x,y):
    """先比代号和化学式。省略主语时才回指题干；显式的另一物质不能回指。"""
    molecule=r"\[[A-Z][^\]]{1,22}\][\d+-]*|(?<![A-Za-z0-9])(?:[A-Z][a-z]?\d*){2,}[+-]?|[甲乙丙丁](?=分子|离子|的空间|的几何)|(?:一|二|三|四|五|六|七|八)?(?:氧|氯|溴|碘|氟|硫)化(?:二|三|四)?[一-龥]|氨(?:气|分子)|水分子"
    a,b=(set(re.findall(molecule,q)) for q in (x,y))
    if b: return bool(a&b)
    name=re.match(r"([一-龥]{1,10}?)(?:分子|离子|的空间|的几何|呈|为|是)",y)
    if name and name[1] not in ("某","此","该","它","该配","此配","上述配","这种","上述","其","分子","离子","该分子","该离子","其分子","分子的空间构型","分子的空间结构","分子空间构型","中心原子","其空间构型"):
        if not re.match("分子|离子|它|该|其|此|上述",y): return name[1] in x
    return bool(a) or bool(re.search(r"某分子|该分子|分子构型|分子[呈为]|分子的空间|分子的几何",x))


def transformations(s):
    # 只对同一反应一侧并列的物质排序，不改变反应方向、先后、反应类型及限定词。
    out=[]
    def side(words):
        return tuple(sorted(re.split(r"[、和与及]",words)))
    s=re.sub(r"经(?=催化(?:氧化|加氢|裂化))","",s)
    for bit in re.split(r"[,;。①-⑨]",s):
        bit=re.sub(r"^(?:\d+[.、])?(?:\(\d+分\))?(?:已知:?)?","",bit)
        if re.search(r"不能|不发生|仅|只|并非|未|不会|不可能|可能|是否|若|假设|认为|检验",bit): continue
        bit=bit.replace("在一定条件下","")
        bit=re.sub(r"^(.{1,14}?)(?:是|为)由(.+?)(?:的)?$",r"\1由\2",bit)
        m=re.fullmatch(r"(.{1,14}?)(?:可|能)?(?:则)?由(.{1,14}?)(?:发生|进行|经|彻底|完全)*("+KINDS+r")(?:反应)?(?:制得|得到|获得|制成|产生|生成|而成)?(?:的)?",bit)
        if m:
            out.append((side(m[2]),m[3],side(m[1])))
            continue
        m=re.fullmatch(r"("+KINDS+r")(.{1,12}?)(?:可|能)?(?:制得|得到|产生|生成)(.{1,18})",bit)
        if m:
            out.append((side(m[2]),m[1],side(m[3])))
            continue
        m=re.fullmatch(r"(.{1,17}?)(?:可|能|经|被|发生|进行|彻底|完全|的|进一步)*("+KINDS+r")(?:反应)?(?:的?最终产物(?:是|为)|的?产物(?:是|为)|生成了|生成|可得|制得|得到|得|产生|制成|可生成|后生成|为|成)(.{1,20})",bit)
        if m: out.append((side(m[1]),m[2],side(m[3])))
    return out


def type_clue(given,prompt):
    """已知把 X 到 Y 的反应类型也写明时，问同一转化没有新增判断。"""
    def alias(s):
        s=re.sub(r"[—–\-]?(?:NO2|硝基)","硝基",norm(s))
        return re.sub(r"[—–\-]?(?:NH2|氨基)","氨基",s)
    a,b=alias(given),alias(prompt)
    if not re.search(r"反应(?:的)?(?:类型|类别|种类)|属于什么反应|还原|氧化|取代|加成|消去|酯化|水解|缩聚",b): return ""
    if re.search(r"如何|依据|解释|原因|为什么|配平|方程式|转移|价态|化合价|哪种试剂|反应条件|反应机理",b): return ""
    a=re.sub(r"(?:可以|能够|能使)","可",a)
    a=re.sub(r"被[A-Za-z0-9/()·.]{1,15}(?=还原|氧化)","被",a)
    # 需同一官能团与转化方向。保留反应条件，只比较原文已经揭示的反应类型。
    a=re.sub(r"硝基(?:有机|芳香)?化合物(?=.{0,20}还原)","硝基",a)
    a=re.sub(r"硝基((?:在.{1,14}下|经|被|可|催化加氢|加氢)*)还原(?:成|为)芳香胺",r"硝基\1还原为氨基",a)
    a=re.sub(r"催化加氢(?=还原)","",a)
    for match in re.finditer(r"(硝基|氨基|醛基|羟基|羧基|碳碳双键|酯基|卤素原子)(?:可|能|在.{0,10}?下|经|被|先|发生|进行|充分|完全)*("+KINDS+r")?(?:反应)?(?:转化|转变|变|生成|得到|变为|转为|转|还原|氧化)?(?:为|成|生成|得到)?(硝基|氨基|醛基|羟基|羧基|碳碳单键|酯基)",a):
        if re.search("未发生|不能|未能|不一定|未知|假设|认为|有同学|若|是否发生",a[:match.start()].split("。")[-1][-18:]): continue
        start,kind,end=match.groups()
        if start==end or start not in b: continue
        if not kind and start=="硝基" and end=="氨基": kind="还原"
        if not kind: continue
        if re.search(rf"{start}.{{0,17}}?(?:{kind}|{end}.{{0,8}}?(?:反应类型|属于什么反应|反应的类别))",b):
            return f"已知已指明{start}到{end}的转化，直接提示{kind}判断，需核对剩余推理"
    return ""


def cause(stem,option):
    x,y=norm(stem),norm(option)
    if re.search(r"摘录|摘抄|直接从材料|原文表述|复述",x): return ""
    if len(y)>=6 and y in x and re.search(r"具有|属于|导致|发生|性质|反应|转化|生成|制得|降低|提高|浓度为|构型",y):
        before=x[:x.index(y)]
        if not re.search(r"未|不|否认|能否|是否|下列|若|假设|判断|认为",before.split("。")[-1][-7:]): return "已知中能直接找到完整判断"
    if re.search(SHAPE,y) and re.search(r"构型|形状|立体|空间|[呈为是](?:"+SHAPE+")",y) and not re.search("价层电子对|电子域|推断依据|杂化原因|不能确定",y+x):
        for bit in re.split(r"[;。]",x):
            if "," in bit:
                chunks=bit.split(",")
                scoped=[]
                for j,phrase in enumerate(chunks):
                    if not re.search(SHAPE,phrase): continue
                    if j and re.match(r"(?:其|该分子|分子中|其中|该离子|它)?(?:键角|空间构型|呈|为|三原子|分子呈|三点)",phrase):
                        phrase=chunks[j-1]+","+phrase
                    if same_subject(phrase,y): scoped.append(phrase)
                bit="。".join(scoped)
            if (re.search(SHAPE,bit) and not re.search("并非|不是|不呈|无法确定|不是指|假设|若|可能|判断|键角小于|键角大于",bit)
                    and same_subject(bit,y)):
                return "题面已给出同一对象的形状或直接等价的键角，足以判断该项"
    if re.search(r"正[,、和与]?逆反应速率(?:相等|相同|一样|一致)",x) and re.search(r"正[,、和与]?逆反应速率(?:之|的)?比(?:值)?(?:为|是|=)?(?:一比一|1[∶:比/]1|1$)",y):
        return "正逆速率相等与速率比为一比一表意相同"
    if (re.search(r"(?:该|此|所得|溶液|液体|气体).{0,6}(?:无色|不显色)",x)
            and not re.search(r"混合|加入|反应后|通入|变化后|滴入|稀释后",x)
            and re.search(r"无色|不显(?:任何)?颜?色|看不到颜色",y)):
        return "同一对象的颜色仅换了说法"
    if (re.search(r"反应(?:为|是|属于|会|能)?(?:放热|吸热|吸收热量|放出热量)",x)
            and re.search(r"吸热|放热|吸收热量|放出热量",y) and not re.search(r"逆反应|改变|另一个|反向|催化剂",y+x)):
        return "题面已说明热效应，正反措辞能直接判定该项"
    if re.search(r"(?:降低|减少|下降)(?:了)?一半|减半",x) and re.search(r"原来|原先|变化前",x) and re.fullmatch(r"50(?:\.0+)?%|0\.50*|1/2|一半",y):
        return "题面给出的减半与候选比例相同"
    if re.search(KINDS,y):
        chain=transformations(y)
        if chain and len(chain)==len(re.findall(KINDS,y)):
            given=transformations(x)
            stream=iter(given)
            if all(a in stream for a in chain): return "已知已列出相同的反应物、转化方式和产物"
    return type_clue(stem,option)


def result_clue(raw,stem=""):
    main=norm(stem)
    s=norm(raw)
    # 题干可能在上一行或在第一问之前，不能将其他小问的选项当作已知。
    if main and main!=s: s=main+"。"+s
    if main and re.search("反应类型|属于什么反应|反应的类别",norm(raw)):
        info=type_clue(main,norm(raw))
        if info: return info
    ask=r"(?:写出|指出|填出|推断|给出|列出|推测|判断|试写|回答|请写|请问|(?:这|该)(?:两|三)?种(?:生成物|产物))"
    direct_ask=r"(?:反应\d+|该反应|上述反应|[甲乙丙丁A-Z])(?:经|的)?(?:水解|电离|氧化|还原)?(?:得到的(?:两种)?物质|(?:的)?(?:产物|生成物))(?:分别)?(?:是|为)(?:▲|什么|哪些|[?？])"
    for q in re.finditer(ask+r"([^。;？?]{1,60})|"+direct_ask,s):
        prompt=q[0]
        source=re.sub(r"(?:\(\d+\))?[①-⑨]?(?:请|试)?$","",s[:q.start()]).rstrip(",。:")[-160:]
        info=type_clue(source,prompt)
        if info: return info
        if not re.search("产物|生成|所得|得到的|名称|电离|反应式|方程式|化学式|结构简式",prompt): continue
        if re.search("配平|按题意补齐|只考|翻译|转写|改写|物质的量|分子个数|可能|假设|判断下列|检验|鉴别|实验方法|反应条件|解释|原因|实验方案|质量|浓度|体积|定量",prompt): continue
        # 第一条使用句末事实；只越过可逆性等旁注，绝不跨步骤匹配不同物质。
        source=re.sub(r"[,。](?:反应(?:体系)?可逆|该反应可逆|此过程可逆|请|如图所示)$","",source)
        prior=re.split(r"[。;]",source)[-1]
        for token in (r"反应\d+",r"[甲乙丙丁A-Z](?=(?:经|的)?(?:水解|电离|还原|氧化))"):
            a,b=re.findall(token,prior),re.findall(token,prompt)
            if a and b and not set(a)&set(b): break
        else: a=b=[]
        if a and b: continue
        match=re.search(r"(?:生成物(?:为|是)|生成|得到|产生|制得|产物(?:为|是)|转化为|电离出)([^。,;:]{1,42})(?:,?请)?$|([^,。;:]{2,37})(?:是|为)[^。,;]{1,32}(?:产物|离子|生成物)$|(?:反应后|最终)(?:仅有|只有|有)?([^,。;:]{2,35})(?:生成|析出|产生)$",source)
        if not match: continue
        excerpt=match[0]
        if re.search(r"未知|哪些|何种|什么|怎样|是否|可能|包括|下列|分别是|不能|未能|并未|未生成|可否|设为|▲|\[图\]|^[A-D]$|假设|认为",excerpt) or re.search("认为|假设|若|可能|未能|未|不能|是否|并非|没有",source[:match.start()].split("。")[-1][-12:]): continue
        if re.search(r"(?:正|负|阴|阳)极|电极反应",prompt) and not re.search("电极|阳极|阴极|正极|负极",source): continue
        if re.search("方程式|反应式|电离",prompt):
            if not re.search(r"离子|[+\-]|(?:和|及|与).{1,15}|[+⇌→]",excerpt): continue
        elif not re.search("产物|生成|所得|得到的|生成物|水解|该(?:物质|烃)",prompt): continue
        if re.search(KINDS,prompt) and re.search(KINDS,source) and not set(re.findall(KINDS,prompt))&set(re.findall(KINDS,source)): continue
        return "“"+excerpt[:46]+"”已给出所求产物或离子，核对“"+q[0][:30]+"”是否仍需推断"
    return ""


def purpose(source,question):
    """比较完整的操作、所在阶段和功能。只对先给出功能、另一问再索取该功能发信号。"""
    q=norm(question)
    if not re.search(r"目的|作用|原因|为何|为什么|意图|用意|好处|意义|理由",q): return None
    steps=r"趁热过滤|冷水洗涤|热水洗涤|洗涤|加沸石|水浴|冷凝|回流|抽滤|分液|缓慢滴加|通入氮气|加过量|振荡|搅拌|静置|蒸馏|冷却|萃取|过滤|重结晶|减压蒸馏"
    def actions(s):
        x=re.sub(r"(?:投入|加入|放入|加|投放)(?:少量|几粒|数粒|几颗|少许|几片)?(?:沸石|碎瓷片|素烧瓷片|多孔瓷片)","加沸石",s)
        x=re.sub(r"过滤(?:时|过程中)?(?:要|需|应)?(?:维持|保持)(?:较高温度|高温|热态)|在较高温度下过滤|(?<!趁)热过滤","趁热过滤",x)
        x=re.sub(r"(?:冰水|低温的?水|冷的?水)(?:进行|充分|反复)?洗涤","冷水洗涤",x)
        return set(re.findall(steps,x))
    for clause in re.split(r"[。;]",norm(source)):
        if not re.search(r"目的是|使得|便于|为了|有利于|防止|避免|以便|用于|从而|以(?:控制|除去|减少|增大|防止|维持)|(?:可|能|有助于)(?:减少|降低|提高|增加|去除|除去|促进|防止|避免|增大)",clause): continue
        shared=actions(q)&actions(clause)
        if len(shared)!=1: continue
        phases=lambda x:set(re.findall("配制|蒸发|转移|萃取|结晶|溶解|反应|加热|滴定|收集",x))
        a,b=phases(clause.split("以便")[0].split("可减少")[0]),phases(q)
        if a and b and not a&b: continue
        return clause[:56],next(iter(shared))+"的目的"
    return None


def action(s):
    x=norm(s)
    for pattern,value in ((r"低温的?水|冰冷的?水|冷的水|冰水","冷水"),(r"倒入|加进|掺入|加入|向.{1,6}中加","加"),(r"反应液中|反应后|混合液中",""),(r"并将|且将","并")):
        x=re.sub(pattern,value,x)
    return x


def indirect(parts):
    """检查非选择问间直接给出量值、名称、判据的情形，正向和回填均查。"""
    for n,prompt in parts.items():
        q=norm(re.split(r"(?m)^\s*[A-D][.．、]",prompt)[0])
        for other,block in parts.items():
            if n==other: continue
            x=norm(block)
            intro=re.split(r"(?m)^\s*[A-D][.．、]",block)[0]
            clue=purpose(intro,q)
            if clue: yield other,n,*clue
            for prop in ("物质的量浓度","质量分数","溶解度","电离度","转化率","产率","质量浓度","摩尔质量","浓度","pH","焓变","质量","体积","物质的量"):
                if prop not in q or not re.search(r"多少|求|计算|为[▲?？]|为$|是多少|写出",q): continue
                attr=r"(?:物质的量)?浓度" if prop in ("物质的量浓度","浓度") else prop
                match=re.search(r"([\u4e00-\u9fffA-Za-z0-9]{1,10}?)的?"+attr+r"(?:为|是|=|已知为|约为)([+-]?\d+(?:\.\d+)?[^,。;]{0,10})",x)
                if not match: continue
                shared=re.sub(r"已算出|已知|测得|溶液中|样品中|其中|原液中|给定|(?:的)?$","",match[1])
                if (len(shared)>=2 or re.fullmatch(r"[甲乙丙丁A-Z]",shared)) and shared in q and not re.search("稀释后|改变后|反应后|混合后|另一|不同",q):
                    yield other,n,match[0],prop
                    break
            if re.search(r"官能团(?:的)?(?:名称|种类|是什么|有哪些)",q):
                group=re.search(r"(?:仅含|只含|含有|存在|只有)(?:有)?(?:一[个种])?(羟基|羰基|醛基|羧基|酯基|硝基|氨基|醚键|碳碳双键|碳碳三键)",x)
                if group and (set(re.findall(r"[A-Z甲乙丙丁]",q))&set(re.findall(r"[A-Z甲乙丙丁]",x))) and re.search(r"唯一|只含|仅含|只有",x):
                    yield other,n,group[0],"官能团名称"
