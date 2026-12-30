"""教师侧独立数值复算。只在单位、适用条件与选项语义可确定时作自动判定。"""
from __future__ import annotations
from fractions import Fraction as F
import re
import unicodedata
from pathlib import Path
from . import text as T

NUMBER=r"(?:\d+(?:\.\d+)?|\.\d+)"
SCALE={
    "kg":("质量",1000),"g":("质量",1),"mg":("质量",F(1,1000)),"μg":("质量",F(1,10**6)),
    "L":("体积",1),"mL":("体积",F(1,1000)),"μL":("体积",F(1,10**6)),"cm3":("体积",F(1,1000)),"dm3":("体积",1),"m3":("体积",1000),
    "mol":("物质的量",1),"mmol":("物质的量",F(1,1000)),"μmol":("物质的量",F(1,10**6)),
    "mol/L":("物质的量浓度",1),"mol/m3":("物质的量浓度",F(1,1000)),"mmol/L":("物质的量浓度",F(1,1000)),
    "μmol/L":("物质的量浓度",F(1,10**6)),"mmol/mL":("物质的量浓度",1),"mol/mL":("物质的量浓度",1000),
    "mg/L":("质量浓度",F(1,1000)),"g/L":("质量浓度",1),"g/mL":("质量浓度",1000),
    "g/mol":("摩尔质量",1),"kg/mol":("摩尔质量",1000),
    "kJ":("能量",1000),"J":("能量",1),"kJ/mol":("摩尔能量",1000),"J/mol":("摩尔能量",1),
    "kPa":("压强",1000),"MPa":("压强",10**6),"Pa":("压强",1),"°C":("摄氏温度",1),"K":("绝对温度",1),
    "%":("数值",F(1,100)),"‰":("数值",F(1,1000)),"":("数值",1),
}
UNITS="(?:"+"|".join(map(re.escape,sorted([k for k in SCALE if k],key=len,reverse=True)))+")"
QUANTITY=re.compile(rf"([+-]?{NUMBER})(?:(?:[×*x]10\^?|[eE])([+-]?\d{{1,2}}))?({UNITS})")
RATIO=rf"({NUMBER})[∶:比/]({NUMBER})"


def norm(x):
    s=unicodedata.normalize("NFKC",T.norm(x)).replace("−","-").replace("⁻","-").replace("∶",":").replace("／","/")
    s=s.replace("毫升","mL").replace("毫摩尔","mmol").replace("毫克","mg").replace("千克","kg")
    s=re.sub(r"(?<=\d)升","L",s)
    s=re.sub(r"(?<=\d)克","g",s)
    return re.sub(r"(?:[•·⋅.]?)(mL|L|mol|m3)-1",r"/\1",s)


def measure(match):
    amount,exp,unit=match.groups()
    kind,factor=SCALE[unit or ""]
    return kind,F(amount)*F(10)**int(exp or 0)*factor


def number(raw):
    s=norm(raw)
    m=QUANTITY.fullmatch(s)
    if m: return measure(m)
    if re.fullmatch("[+-]?"+NUMBER,s): return ("数值",F(s))
    m=re.fullmatch(RATIO,s)
    if m and F(m[2]): return ("数值",F(m[1])/F(m[2]))
    m=re.fullmatch(rf"([+-]?{NUMBER})(?:[×*x]10\^?|[Ee])([+-]?\d{{1,2}})",s)
    if m: return ("数值",F(m[1])*F(10)**int(m[2]))
    return None


def equation(raw):
    """只比同一状态、相同方向与条件的反应式。保留电荷、上下标角色和析出标记。"""
    import chemcheck as chem
    if re.search(r"[一-龥]|[\[\]](?:加热|点燃)|Δ[HG]|[;；，:：]",raw): return None
    s=re.sub(r"ce\{((?:[^{}]|\{[^{}]+\})+)\}",r"\1",raw).replace("＝","=")
    sides=re.split(chem.ARROW,s)
    if len(sides)!=2: return None
    arrow=re.search(chem.ARROW,s)[0]
    direction="可逆" if arrow in ("⇌","⇋","⟷","⇄") else "正向"
    if re.search(r"[↑↓]|\((?:s|l|g|aq)\)",s):
        # 写法有差异可能正是要考的点，不能删掉物态再认定等价。
        return None
    try:
        parts=[chem.split_side(v) for v in sides]
        if not all(parts): return None
        for side in parts:
            for coefficient,species in side:
                if coefficient<=0: return None
                chem.parse(species)
        scale=sum(q for q,sp in parts[0])
        return direction,tuple(tuple(sorted((sp,q/scale) for q,sp in side)) for side in parts)
    except (ArithmeticError,TypeError,ValueError,KeyError): return None


def duplicates(it):
    seen={}
    for k,v in it.options.items():
        if not v.strip() or T.IMG.search(v): continue
        symbolic=bool(re.search("有效数字|有效位数|精确到|保留.{0,4}位|最简|最小整数|单位.{0,4}(?:规范|正确)|科学计数|化学计量数|化学计量系数|单位换算|哪种表示|表达方式",it.stem))
        val=None if symbolic else number(v) or equation(v)
        plain=re.sub(r"\s|</?\w+>|\*\*","",v).strip("。")
        signature=val or ("文字",plain)
        if signature in seen:
            yield seen[signature],k,"量值等价" if val and val[0] not in ("可逆","正向") else "同一反应的等比例写法" if val else "文字相同"
        seen[signature]=k


def fmt(q):
    return str(q.numerator) if q.denominator==1 else f"{float(q):.8g}"


def distillation(it):
    """两出口、未发生转化。馏出量上界不依赖分离效率。"""
    s=norm(it.stem)
    if not re.search(r"蒸馏|馏出液|馏分|蒸出",s) or re.search("发生反应|生成甲|生成乙|另加入|补加|物质转化",s): return []
    flags=[]
    for m in re.finditer(rf"(?:馏出(?:液|物|部分)?|馏分|蒸出(?:液|物)?)[^;。|]{{0,14}}?m\(([甲乙丙丁A-D])\):m\(([甲乙丙丁A-D])\)(?:为|是|=)?{RATIO}",s):
        a,b,x,y=m.groups()
        if a==b or not F(y): continue
        tag=rf"(?:{a}[、和与,]?{b}|{b}[、和与,]?{a})"
        if not re.search(tag+r"(?:的)?(?:初始|起始)?质量(?:均)?(?:相等|相同)|等质量(?:的)?"+tag,s): continue
        rest=re.search(rf"(?:残留液|釜液|残液|残留物|釜中|蒸馏瓶|留釜)[^;。|]{{0,12}}?([{a}{b}])(?:的)?(?:质量|剩余量)[^;。|]{{0,18}}?({NUMBER})%",s[m.end():])
        if not rest: continue
        residue=F(rest[2])
        if not 0<=residue<=100:
            flags.append(("退回","残留比例超出 0% 至 100%"))
            continue
        other=a if rest[1]==b else b
        if rest[1]==a and not F(x): continue
        ratio=F(x)/F(y) if rest[1]==b else F(y)/F(x)
        amount=(100-residue)*ratio
        premise="若只有馏出和残留两路，按各 100 份计，"
        details=f"{rest[1]}馏出 {fmt(100-residue)} 份，{other}须馏出 {fmt(amount)} 份"
        if amount>100:
            level="待核" if re.search("损耗|损失|未收集|滞留|另有|其他去向",s) and not re.search("忽略.{0,4}损失|无损失",s) else "退回"
            flags.append((level,premise+details+"，超过初始量。核对比例、回收率或交代其他去向"))
        else: flags.append(("复算",premise+details+"，未超过初始量"))
    return flags


def quantities(s):
    # 保留“CaCl₂ 10 mL”中的数字边界，不把下标 2 拼成 210 mL。
    clean=re.sub(r"(?<=[\d₀-₉}])\s+(?=[+\-]?\d)", "※",s)
    clean=re.sub(r"(?<=(?:mL|kg|mg))\s+(?=[+\-]?\d)", "※",clean)
    raw=norm(clean)
    for m in QUANTITY.finditer(raw):
        if m.start() and raw[m.start()-1] in "0123456789.": continue
        if re.match(r"[a-zA-Z0-9/]",raw[m.end():]) and not re.match(r"(?:(?:Na|Ca|Fe|Mg|Cu|H|K|C|O|N|Al|Ag)[A-Z0-9a-z]*|[A-Z]相)",raw[m.end():]): continue
        yield m[0],measure(m)
    for m in re.finditer(rf"(?<![a-zA-Z])pH(?:为|=|是)?({NUMBER})",raw):
        yield m[0],("pH",F(m[1]))


def originals(t,doc):
    from . import givens
    return givens.inspect(t,doc)


def solve_key(no,correct,selected,caption):
    if len(correct)!=1: return ("退回",f"{caption}，满足条件的选项为 {''.join(correct) or '空集'}，单选不唯一或无解")
    if selected and selected!=correct[0]: return ("退回",f"{caption}，独立复算应选 {correct[0]}，与答案表 {selected} 冲突")
    return ("复算",f"{caption}，唯一符合的是 {correct[0]}")


def dilution(it,selected):
    """守恒稀释、等量溶液体积换算。二次反应以及分次取样不套此式。"""
    s=norm(it.stem)
    if not it.options or getattr(it,"multi",False) or not re.search(r"稀释(?:到|至)|加水定容(?:到|至)|加水至",s): return []
    if re.search(r"不正确|错误|再次|再取|分取|先后|反应生成|损失|混合后|蒸发|电离|水解|析出|pH",s): return []
    vals=list(quantities(T.ITEM.sub("",it.stem)))
    vols=[v for _,(k,v) in vals if k=="体积"]
    initial=[v for _,(k,v) in vals if k=="物质的量浓度"]
    opts={k:number(v) for k,v in it.options.items()}
    if len(vols)!=2 or len(initial)!=1 or not all(v and v[0]=="物质的量浓度" for v in opts.values()): return []
    if not re.search("稀释后.{0,20}浓度|所得.{0,20}浓度|浓度(?:约)?为|浓度是多少",s): return []
    first,end=re.split(r"稀释(?:到|至)|加水定容(?:到|至)|加水至",s,maxsplit=1)
    factor=1
    target=""
    if re.search(r"离子|[A-Za-z0-9)](?:\^?\d*)[+-](?!\d)|微粒|阴阳离子|水分子|粒子|各组分|原子|净增",end):
        # 仅处理单一可溶氯化物。默认高中稀溶液完全电离。多种物质及陌生离子不套算。
        raw=QUANTITY.sub(" ",first)
        salts=[(formula,metal,n,zh) for formula,metal,n,zh in
               (("NaCl","Na",1,"钠"),("KCl","K",1,"钾"),("CaCl2","Ca",2,"钙")) if formula in raw or "氯化"+zh in raw]
        if len(salts)==1 and not re.search(r"混合|多种|或|分别|另外|含有|部分|水解|沉淀|不完全|加入|滴加",first):
            _,metal,n,zh=salts[0]
            anion=bool(re.search("氯离子|Cl-",end))
            cation=bool(re.search(zh+"离子|"+metal+("2" if n==2 else "")+r"\+",end))
            if anion and not cation: target="氯离子";factor=n
            if cation and not anion: target=zh+"离子"
        if not target or re.search("总浓度|之和|差值|浓度比|所有|其他|其它|[两三]种|分别为",end):
            return [("待核","稀释后所问微粒可能与初始溶质不同，须先核实组成和电离关系")]
    elif len(set(re.findall(r"(?:[A-Z][a-z]?\d*){2,}",QUANTITY.sub(" ",s))))>1:
        return [("待核","出现不同物质，请核实目标溶质及换算关系")]
    a,b=vols
    if a<=0 or b<a: return [("退回","稀释前后总体积不成立，请检查定容和加入水的区别")]
    value=initial[0]*a/b*factor
    hits=[k for k,v in opts.items() if v[1]==value]
    if not hits and re.search("约|最接近|保留|有效数字",s): return [("待核","按定容复算为 "+fmt(value)+" mol/L，核实修约要求")]
    relation=f"按完全电离，{target}的量为溶质的 {factor} 倍，" if target else ""
    return [solve_key(it.no,hits,selected,f"按稀释前后溶质的量不变，{relation}浓度为 {fmt(value)} mol/L")]


def review(it,selected="",folder=None,required=()):
    from . import separation
    flags=[]
    for k,m,why in duplicates(it):
        flags.append(("退回",f"{k}、{m} 项{why}，核对有效数字、量纲与正确集合，重写重复项"))
    flags.extend(distillation(it))
    flags.extend(dilution(it,selected))
    flags.extend(separation.check(it,selected,folder,required))
    return [{"题位":it.no,"级别":kind,"内容":text} for kind,text in flags]


def inspect(t,doc):
    from . import fusion
    out=[{"题位":"原始数据","级别":level,"内容":msg} for level,msg in originals(t,doc)]
    from . import checks,trial
    card=trial._meta(t) if not t.get("独立预检") and hasattr(t,"files") else {}
    need=fusion.required(t)
    for it in doc.items:
        visible=T.Item(it.no,checks._edition(it.text))
        visible.multi=getattr(it,"multi",False)
        designated=fusion.for_item(t,it.no)
        meta=card.get(it.no,{})
        if not designated and (len(doc.items)==1 or meta.get("用途")=="融合" or any(q.get("用途")=="融合" for q in meta.get("设问",[]) if isinstance(q,dict))):
            designated=need
        out.extend(review(visible,doc.letters.get(it.no,""),Path(t.dir),designated))
    return out


def gate(t,doc):
    records=inspect(t,doc)
    def select(level):
        return [f"第 {r['题位']} 题科学性。"+r["内容"] if r["题位"].isdigit() else r["内容"] for r in records if r["级别"]==level]
    return select("退回"),select("待核")
