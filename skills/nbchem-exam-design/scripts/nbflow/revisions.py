"""题型改口只影响数量与配分核算。原话、权限、教师引用和改动记录均保留原文。"""
from __future__ import annotations

from dataclasses import dataclass, replace
from fractions import Fraction
import re

from . import allocation as A
from .quantities import NUM, num
from .store import Stop

ACTION = r"(?:改成|改为|改到|改作|调为|调整为|调整成|调整到|改回|换成|换为|变更为|减到|增加到|改至|最终定为|最后定为|最后改定为|最终采用|最终用|定稿用|最终以|最终按|改用|现定为)"
CHANGE = re.compile(ACTION+r"\s*[:：]?\s*(?:出|做|安排)?\s*$")
NAMED = re.compile(rf"(?<![非单多])({A.TYPE})\s*(?:的?(?:题量|数量|题数))?\s*(?:也|再|均)?\s*(?:(?:由|从)\s*({NUM})\s*(?:道|题|个))?\s*({ACTION})\s*({NUM})\s*(?:道|题|个)(?!\s*{A.TYPE})")
NEG = re.compile(r"不要|不必|不能|不想|不用|不准|不得|不是|并非|禁止|切勿|无需|别(?!的)|勿|不再|不打算|不考虑|不建议|能否|可否|是否|考虑|能不能|要不要|可以|建议|例如|比如|举例|如果|若是?|假如|假设|要是|暂不|不$")
QUERY = re.compile(r"\s*(?:[，,]\s*)?(?:[?？]|呢[?？]?|吗|如何|怎么样|可以吗|好不好|行不行|供参考|仅供参考|只是例子|不采用|作废|只是举例|为例)")
UNITS = re.compile(r"(?:(?:其中|任选|挑选|至少|至多|不少于|最多|不超过|其余|余下|剩下|以外|还有|其他|另外|另有|或是|或者|二选一|待定)|方案[一二AB])")
RETIRED = re.compile(r"(?:别|不要|不用|不再|不)(?:再)?(?:按|用|照|沿用)(?:之前|原来|先前|刚才|这个|上面|前面|原)(?:的)?(?:数量|分组|方案|安排|数字)(?:了)?[。；;，,]")
BRANCH = re.compile(r"(?:至少|至多|不少于|最多|不超过|其中|包括|或者|二选一|任选|选做|备选|方案[一二AB])")


@dataclass(frozen=True)
class Entry:
    kind: str
    qty: int
    rate: int | None
    start: int
    end: int
    marker: int | None = None
    named: bool = False
    before: int | None = None


@dataclass(frozen=True)
class Plan:
    text: str
    sequence: str
    active: tuple[Entry, ...]
    replaced: tuple[Entry, ...]
    closed: bool

    def verify(self, groups, count, words, quote=""):
        """对照模型给出的新清单，绝不把原话或模型提交替换成程序推测的方案。"""
        if self.closed and count != sum(x.qty for x in self.active):
            raise Stop("题数与更正后生效的分组不符，请逐组核对最新要求")
        # 不让已排除的“例如”一词使现行清单的核对也被跳过。
        if self.closed:
            flex=re.search(r"头尾|补到前面|加在前面|前面再加|置于最前|不要排|调换|顺序不限|打乱|混排|穿插|随意|随机|倒序|反过来|顺序你定",words)
            A.check(self.sequence+("。顺序不限" if flex else ""),groups,count)
        else:
            A.check(self.text,groups,count)
        if quote:
            # 允许长引文和多轮分句。仅引已撤回的旧清单不能证明本次分组。
            i=words.rfind(quote)
            if i>=0 and any(i<=x.start<i+len(quote) for x in self.replaced) and not any(i<=x.start<i+len(quote) for x in self.active):
                raise Stop("分组依据仅引用了已被更正的内容，请引用现行分组")
        for g in groups:
            ref=g.get("依据")
            if not ref: continue
            i=words.rfind(ref)
            if i<0: continue
            def places(rows):
                return any(i<=x.start<i+len(ref) and A.compatible(x.kind,g["题型"]) for x in rows)
            if places(self.replaced) and not places(self.active):
                raise Stop("组内依据引用了旧清单，请核对现行题型和数量")


def _entries(raw):
    found=[]
    for m in A.FACT.finditer(raw):
        before=raw[:m.start()].rstrip()
        if re.search(r"(?:第|每|[–—~～\-至到])\s*$",before): continue
        if re.match("以上|以下|以内|之中|中选|任选",raw[m.end():]): continue
        marker=CHANGE.search(before)
        found.append((m,A.label(m[2] or m[3] or m[5]),num(m[1] or m[4] or m[6]),
                      marker.start() if marker else None,False,None))
    for m in NAMED.finditer(raw):
        if any(a.start()<m.end() and a.end()>m.start() for a,*_ in found): continue
        found.append((m,A.label(m[1]),num(m[4]),m.start(3),True,num(m[2]) or None))
    # 只在分组更正上下文读取“单选和填空各五题”。两个题型共用原文位置。
    for m in re.finditer(rf"(?<![非单多])({A.TYPE})\s*(?:和|与|、)\s*({A.TYPE})\s*(?:原本|原来|之前)?各(?:有|出)?\s*({NUM})\s*(?:道|题|个)",raw):
        if any(a.start()<m.end() and a.end()>m.start() for a,*_ in found): continue
        marker=CHANGE.search(raw[:m.start()].rstrip())
        for i in (1,2):
            found.append((m,A.label(m[i]),num(m[3]),marker.start() if marker and i==1 else None,False,None))
    for m,kind,n,marker,named,prior in sorted(found,key=lambda r:r[0].start()):
        if not n: continue
        rate=A.EACH.match(raw,m.end())
        yield Entry(kind,n,num(rate[1] or rate[2]) if rate else None,m.start(),
                    rate.end() if rate else m.end(),marker,named,prior)


def _merge(old,new,entire):
    """整组改口沿用新顺序。只改某类时在原位置更新，保留未提及的类和原有单价。"""
    old_names=[x.kind for x in old]
    new_names=[x.kind for x in new]
    whole=(entire or set(old_names)<=set(new_names)
           or len(old)==len(new)==1 and not new[0].named
           or len(old)==len(new)>1 and sum(x.qty for x in old)==sum(x.qty for x in new))
    adjusted=[]
    for x in new:
        previous=[a for a in old if a.kind==x.kind]
        if x.before and (len(previous)!=1 or x.before!=previous[0].qty):
            raise Stop("改口中提到的原数量与先前分组不符，请复核 "+x.kind)
        rates={a.rate for a in previous}
        if not x.rate and len(rates)==1 and new_names.count(x.kind)==1:
            x=replace(x,rate=next(iter(rates)))
        adjusted.append(x)
    if whole: return adjusted
    if len(set(new_names))!=len(new_names) or any(old_names.count(k)!=1 for k in new_names):
        raise Stop("部分改口涉及重名或新增题型，请按教师原话核对保留的各组及完整新清单")
    update={x.kind:x for x in adjusted}
    return [update.get(x.kind,x) for x in old]


def resolve(words):
    """仅处理有明确新旧数量的更正。题号区间、总数更正和不完整枚举仍走各自核算。"""
    if not re.search(ACTION+r"|不是之前|不是原先|不是原来",words) and not re.search(r"(?:加|减|增加|减少|增|减去)\s*"+NUM,words):
        # 明确撤回旧数并另给定稿时，兼容只传原话的入口。其他隐含改口仍由模型摘引。
        retired=RETIRED.search(words)
        if retired and re.match(r"\s*(?:我)?(?:就)?(?:用|要|按|采用|出)",words[retired.end():]):
            return selected(words,words[retired.end():].strip())
        return None
    raw=A.without_examples(words)
    if A.RANGES.search(raw) or A.REVERSE.search(raw): return None
    if BRANCH.search(raw.replace("其中","")): return None
    rows=list(_entries(raw))
    if "其中" in raw and any(x.kind in ("非选择题","选择题","大题") for x in rows): return None
    if not any(x.marker is not None for x in rows):
        denied=re.search("不是之前的?|不是原先的?|不是原来的?",raw)
        if denied:
            current=[x for x in rows if x.end<=denied.start()]
            past=[x for x in rows if x.start>=denied.end()]
            if current and sorted(x.kind for x in past)==sorted(x.kind for x in current):
                return _compose(raw,rows,current,past,[])
        return _short(raw,rows)
    parts=[[]]
    for x in rows:
        if x.marker is not None: parts.append([])
        parts[-1].append(x)
    active=parts[0]
    if not active: return None
    masked=[]
    replaced=[]
    declined=False
    prev_end=active[-1].end
    for batch in parts[1:]:
        first,last=batch[0],batch[-1]
        front=re.split(r"[，,。；;！？!?\n]",raw[:first.marker])[-1].strip()
        after=raw[last.end:]
        # “不要改成”“改成……吗”均不能授权更换分组。同一改口里的其他题型一起处理。
        follow=declined and first.named and re.fullmatch(r"[，,、及和与\s]*",raw[prev_end:first.start])
        declined=follow or NEG.search(front) or QUERY.match(after)
        prev_end=last.end
        if declined:
            replaced.extend(batch)
        else:
            entire=bool(re.search(r"全卷|整卷|整个方案|整套|全部题型|所有题型|题型分组|整个分组|原方案作废",front))
            provisional=_merge(active,batch,entire)
            replaced.extend(x for x in active if x not in provisional)
            active=provisional
        masked.append((first.marker,first.start if not first.named else first.end))
    # 仅供计数与计分的副本。其余信息照原文检查，原始摘录和原始顺序永不覆写。
    return _compose(raw,rows,active,replaced,masked)


def _compose(raw,rows,active,replaced,masked):
    body=list(raw)
    for a,b in masked+[(x.start,x.end) for x in rows]:
        body[a:b]=" "*(b-a)
    rest="".join(body)
    sequence="，".join(f"{x.qty}道{x.kind}"+(f"每题{x.rate}分" if x.rate else "") for x in active)
    closed=not UNITS.search(rest) and not re.search(r"部分|只规定|未定|剩余|另加|再追加|后续再|其[它他]题型",rest)
    return Plan(rest+"。"+sequence+"。",sequence,tuple(active),tuple(replaced),closed)


def arithmetic(text):
    """可直接复算的二段等分、余数、数量乘以单价。位置和单位不明时不构造约束。"""
    if not re.search(r"各(?:一)?半|[×xX*✕]|余下|其余|剩下|后面全部",text): return None
    if re.search(ACTION,text) or BRANCH.search(text) or re.search(r"顺序不限|随机|穿插|部分自选|或者|反过来|另加|增加|另出|删[掉去]|再[加出]|[？?]|举例|例如|比如|假设|如果|上次|旧卷",text): return None
    raw=A.clean(text)
    if A.RANGES.search(raw) or A.REVERSE.search(raw): return None
    body=list(raw)
    def mask(m):
        body[m.start():m.end()]=" "*(m.end()-m.start())
    def entry(m,kind,n,rate=None):
        mask(m)
        return Entry(A.label(kind),n,rate,m.start(),m.end())
    def result(rows):
        if not rows or any(x.qty<1 or x.qty>999 for x in rows): return None
        rest="".join(body)
        if A.direct(rest) or re.search(rf"{NUM}\s*(?:道|题|个)\s*(?:为|是)?\s*{A.TYPE}",rest): return None
        sequence="，".join(f"{x.qty}道{x.kind}"+(f"每题{x.rate}分" if x.rate else "") for x in rows)
        return Plan(rest+"。"+sequence+"。",sequence,tuple(rows),(),True)
    # 两组以上均明确写出“题型 数量×分值分”才视为完整乘法清单。
    mult=list(re.finditer(rf"(?<![非单多])({A.TYPE})\s*[:：]?\s*({NUM})\s*(?:道|题)?\s*[×xX*✕]\s*({NUM})\s*{A.POINTS}",raw))
    if len(mult)>=2:
        return result([entry(m,m[1],num(m[2]),num(m[3])) for m in mult])
    totals=list(re.finditer(rf"(?:^|[，。；,;\s]|[小试全]卷|一共|共计|总计|合计|题量|做|出|共)\s*({NUM})\s*(?:道题|题)(?!型|号|图|[是为])",raw))
    if len(totals)>1: return None
    total=num(totals[0][1]) if totals else 0
    if totals: mask(totals[0])
    half=re.search(rf"(?<![非单多])({A.TYPE})\s*(?:和|与|、)\s*({A.TYPE})\s*各一?半",raw)
    if half and total and re.search("按此顺序|按上述顺序|依次排列",raw):
        if total%2: raise Stop("两种题型各半，整卷题量必须是偶数")
        base=[entry(half,half[i],total//2) for i in (1,2)]
        for i,ref in enumerate(("前者","后者")):
            rates=list(re.finditer(ref+A.EACH.pattern,raw))
            if len(rates)>1: return None
            if rates:
                r=rates[0]; mask(r)
                base[i]=replace(base[i],rate=num(r[1] or r[2]))
        return result(base)
    first=re.search(rf"(?:头|前)\s*({NUM})\s*(?:道题|道|题)(?:{A.EACH.pattern})?\s*[,，]?\s*(?:都|均|全)?(?:是|为)\s*({A.TYPE})",raw)
    last=re.search(rf"(?:余下|其余|剩下|后面)\s*(?:({NUM})\s*(?:道题|道|题))?\s*(?:全部|都|均|全)?(?:是|为)\s*({A.TYPE})(?:{A.EACH.pattern})?",raw)
    if first and last and last.start()>=first.end():
        n=num(first[1]); k=num(last[1]) if last[1] else total-n
        if total and k>0 and n+k!=total: raise Stop("首组与剩余组的题数合计和明示总量不符")
        post=A.EACH.match(raw,first.end())
        value=num(first[2] or first[3]) or None
        if post:
            if value and value!=num(post[1] or post[2]): raise Stop("首段分值有冲突，请核对")
            value=num(post[1] or post[2])
            mask(post)
        return result([entry(first,first[4],n,value),
                       entry(last,last[2],k,num(last[3] or last[4]) or None)])
    fixed=re.search(rf"(?<![非单多])({A.TYPE})\s*在([前后])\s*[，,]?\s*共\s*({NUM})\s*(?:道题|道|题)",raw)
    if fixed and total and last and fixed.end()<=last.start() and not last[1]:
        n=num(fixed[3])
        front=entry(fixed,fixed[1],n)
        rest=entry(last,last[2],total-n,num(last[3] or last[4]) or None)
        rates=list(re.finditer(rf"每(?:道|题)\s*({A.TYPE})\s*({NUM})\s*{A.POINTS}",raw))
        for m in rates:
            if A.label(m[1]) not in (front.kind,rest.kind): return None
            if A.label(m[1])==front.kind: front=replace(front,rate=num(m[2]))
            else: rest=replace(rest,rate=num(m[2]))
        return result([front,rest] if fixed[2]=="前" else [rest,front])
    return None


def _short(raw,rows):
    """“改成 7+3”要有唯一且有序的两组。加减仅作用于点名的同一组。"""
    if not rows or len(set(x.kind for x in rows))!=len(rows): return None
    edge=rows[-1].end
    tail=raw[edge:]
    pair=re.search(ACTION+rf"\s*[:：]?\s*({NUM})\s*(?:[+＋]|加)\s*({NUM})(?=\s*(?:[，。；,;！？!?]|$))",tail)
    if pair and len(rows)==2:
        if NEG.search(re.split("[，。；,;！!？?\n]",tail[:pair.start()])[-1]) or QUERY.match(tail[pair.end():]): return None
        new=[replace(x,qty=num(pair[i]),start=edge+pair.start(i),end=edge+pair.end(i)) for i,x in enumerate(rows,1)]
        if any(x.qty<=0 for x in new): return None
        return _compose(raw,rows,new,rows,[(edge+pair.start(),edge+pair.end())])
    delta=re.compile(rf"(?<![非单多])({A.TYPE})\s*(?:再)?(减去|减少|减|增加|加|增)\s*({NUM})\s*(?:道题|道|题)(?!型|号)")
    factor=re.compile(rf"(?<![非单多])({A.TYPE})\s*(?:改为|改成|调整到)原来(?:的)?(\d{{1,3}}(?:\.\d{{1,4}})?)倍")
    changes=list(delta.finditer(tail))+list(factor.finditer(tail))
    if not changes or len({A.label(x[1]) for x in changes})!=len(changes): return None
    if NEG.search(tail) or re.search("[?？吗]",tail): return None
    active=list(rows)
    masked=[]
    for m in changes:
        where=next((i for i,x in enumerate(active) if x.kind==A.label(m[1])),None)
        if where is None: return None
        old=active[where]
        if m.re is factor:
            value=old.qty*Fraction(m[2])
            if value.denominator!=1: raise Stop("调整倍数后题数不是整数，请先明确数量")
            n=int(value)
        else:
            n=old.qty+(-1 if "减" in m[2] else 1)*num(m[3])
        if not 1<=n<=999: raise Stop("增减后数量不在 1 至 999 之间，请明确是否取消该题型")
        active[where]=replace(old,qty=n,start=edge+m.start(),end=edge+m.end())
        masked.append((edge+m.start(),edge+m.end()))
    return _compose(raw,rows,active,[x for x in rows if x not in active],masked)


def selected(text,quote):
    """模型从含蓄的表述中摘出定稿。限同一总数、相同题型的两张完整表，不因单独一句话消去其他约束。"""
    if not quote or text.count(quote)!=1 or BRANCH.search(text): return None
    raw=A.without_examples(text)
    if quote not in raw or A.RANGES.search(raw) or A.REVERSE.search(raw): return None
    entries=list(_entries(raw))
    start=raw.index(quote)
    end=start+len(quote)
    old=[x for x in entries if x.end<=start]
    new=[x for x in entries if start<=x.start and x.end<=end]
    if len(new)<2 or len(old)!=len(new) or len(old)+len(new)!=len(entries): return None
    if sorted(x.kind for x in old)!=sorted(x.kind for x in new) or len({x.kind for x in old})!=len(old): return None
    if sum(x.qty for x in new)!=sum(x.qty for x in old): return None
    window=raw[old[-1].end:]
    # 对旧方案的明确撤回和对新方案的否定分开。不得忽略问句、追加或备选。
    if NEG.search(RETIRED.sub("",window)) or re.search(r"增加|加上|再出|追加|另[外加出]|再来|补充|[?？吗]|草案|备选|仅供|不采纳|作废的是|还要",window): return None
    if not RETIRED.search(window) and not re.search(r"定稿|确定用|就用|按.{0,32}(?:来|做|执行)|采用|照.{0,30}(?:来|做)|以.{0,40}为准|换为|不照|不沿用|作废",window): return None
    return _compose(raw,entries,_merge(old,new,True),old,[])


def numbered(text):
    """更换完整区间时，旧表与新表均应从第 1 题连续到同一个末题号。"""
    if not re.search(ACTION,text) or not (A.RANGES.search(text) or A.REVERSE.search(text)): return None
    if BRANCH.search(text) or re.search(r"如果|例如|比如|假设|可否|能否|是否|不要改|请勿|(?:别|不)改|[？?]",text): return None
    for marker in reversed(list(re.finditer(ACTION,text))):
        before,after=text[:marker.start()],text[marker.end():]
        if NEG.search(re.split(r"[，,。；;！？!?\n]",before)[-1]) or QUERY.match(after): continue
        if not re.match(rf"\s*[:：]?\s*(?:{A.SPAN}|{A.TYPE}\s*第?{NUM})",after): continue
        left,right=A.ranges(before),A.ranges(after)
        if not left or not right or left[-1][1]!=right[-1][1]: continue
        if any(s[0][0]!=1 or any(x[1]+1!=y[0] for x,y in zip(s,s[1:])) for s in (left,right)): continue
        if A.direct(before) or A.direct(after): continue
        for *_,span in left:
            if before.count(span)!=1: return None
            before=before.replace(span," "*len(span),1)
        return before+" "*len(marker[0])+after
    return None

def simple_answer(task,words):
    """兼容没有附带结构化增量的明确整组更正。复杂补答仍交给当前会话理解。"""
    prior=task.get("需求",{}).get("题型分组",[])
    if not prior or task.get("任务") not in ("命题","组卷","专题"): return None
    matches=list(_entries(words))
    if len(matches)!=len(prior) or matches[0].marker is None: return None
    if not re.fullmatch(r"\s*(?:请|现在|随后|最后|然后|这次|最终|再|就|直接)*\s*",words[:matches[0].marker]): return None
    if any(m.named or m.rate or m.qty>999 for m in matches): return None
    if any(not re.fullmatch(r"[\s、，,；;以及和与＋+]+",words[left.end:right.start]) for left,right in zip(matches,matches[1:])): return None
    if not re.fullmatch(r"[\s。.!！]*",words[matches[-1].end:]): return None
    rates={A.label(g["题型"]):g.get("每题") for g in prior}
    if len(rates)!=len(prior) or {x.kind for x in matches}!=rates.keys(): return None
    groups=[[x.kind,x.qty,rates[x.kind]] for x in matches]
    return A.compact({"任务":task["任务"],"组":groups,"依据":{"题型分组":words.strip()}})
