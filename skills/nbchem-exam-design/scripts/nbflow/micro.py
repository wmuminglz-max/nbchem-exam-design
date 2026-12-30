"""程序可复算的两轮微任务。每类题按四个证据点判定，开放的创新质量另核。
首答表中不含评分内容或变式。生成器、评分器可由本地账户读取，始终标明未隔离。
"""
import math
import random
import re
from fractions import Fraction

BANK="2026.12-local.2"
TITLES=("隐含信息","逆向推理","识别漏洞","提升难度","跨模块融合","质疑纠错")
CODES=tuple("①②③④⑤⑥")
POINTS=(
 ("找准初值与余量","按系数推出产量与总量","剔除没有证据的平衡判断","从总量反推转化率"),
 ("交集确定原解","分别核对产物和碳数","去条件后列全候选","给出可区分的新增证据"),
 ("指出三项的具体化学错误","找出脱离材料的项","证明遮材后的唯一解","给出保留目标的改法与复验，保留合格题"),
 ("保留学段与考点","识别有效且不冗余的测量组合","写出最短路径所增加的独立判断","删量后构造不同解"),
 ("有机事实筛选并取交集","按杂化条件独立筛选","按反应商和常数独立筛选","两次撤去条件列出替代结果"),
 ("检查隐含假设与是否采信","构造相容反例或排除反例","提出必要的最小补充","改变条件后验证结论")
)


def perm(r, values):
    values=list(values)
    r.shuffle(values)
    return dict(zip("ABCDEFGH",values))


def members(rows,pred):
    return "".join(k for k,v in rows.items() if pred(v))


def total(r):
    start=r.choice((80,100,120,150,200))
    used=start*r.choice((20,30,40,50,60))//100
    coeff=r.choice((2,3))
    rest=start-used
    product=used*coeff
    x,y=r.choice(("XY","PQ","MN"))
    one=(f"密闭容器仅有 {x} ⇌ {coeff}{y}。起始只有 {start} mmol {x}，一次测得剩 {rest} mmol {x}。"
         f"按题序填初、余两数，已生成 {y} 和此时的物质的量总和（均用 mmol），以及该单次读数能否证明达到平衡（能/不能）。")
    p=r.choice((15,25,35,45,55,65))
    new=start*(100+(coeff-1)*p)/100
    two=f"另一次实验起始投料相同，只告知总量 {new:g} mmol。给净转化率（百分数的数值）及净转化量，用 mmol。"
    return one,two,[{"初余":[start,rest]},{"产量与总量":[product,rest+product]},{"平衡":"不能"},{"转化率":p,"转化量":start*p/100}]


def reverse(r):
    # 两条件必须各自提供信息。让每个单条件各留两个候选，交集唯一。
    pairs=[(x,y) for x in (1,2,3) for y in (1,2,3)]
    acid,alc=r.choice([(x,y) for x,y in pairs if 3<=x+y<=5])
    same_alcohol=r.choice([p for p in pairs if p[1]==alc and p[0]!=acid])
    same_sum=r.choice([p for p in pairs if sum(p)==acid+alc and p[1]!=alc])
    neither=r.choice([p for p in pairs if p[1]!=alc and sum(p)!=acid+alc])
    choices=perm(r,[(acid,alc),same_alcohol,same_sum,neither])
    chars="零甲乙丙丁戊"
    labels={k:chars[a]+"酸"+chars[b]+"酯" for k,(a,b) in choices.items()}
    by1=members(choices,lambda v:v[1]==alc)
    by2=members(choices,lambda v:sum(v)==acid+alc)
    key=members(choices,lambda v:v==(acid,alc))
    evidence=perm(r,[("水解所得酸的碳数",str(acid)),("酯基数","1"),("醇羟基数（水解后所得醇）","1"),("原酯中氧原子数","2")])
    extra=members(evidence,lambda v:v[0].endswith("碳数"))
    one=(f"无杂质的饱和一元酯含 {acid+alc} 个碳原子，酸性水解得到{chars[alc]}醇。"
         f"候选 {labels}。填原解、仅依据醇、仅依据总碳数各自允许的全部编号。")
    two=(f"撤掉原分子的碳数信息。写仍可成立的全部编号。只准增加一个测量以恢复原解，"
         f"选编号并给对应测得的整数。{ {k:v[0] for k,v in evidence.items()} }")
    return one,two,[{"原解":key},{"仅醇":by1,"仅碳数":by2},{"撤条件":by1},{"增测":extra,"增测值":acid}]


def flaws(r):
    # 有意坏题与合格的短辨认题并列。无须根据答案字母的分布猜质量。
    base=r.choice([
        ("KCl","非电解质","盐", "HCl 在水中完全不电离","强电解质"),
        ("Na2SO4","非电解质","盐","醋酸是强电解质","弱电解质"),
        ("KNO3","非电解质","盐","氢氧化钠是弱电解质","强电解质")])
    errors=r.choice([
        [(f"{base[0]} 是{base[1]}","盐是电解质"),("O2 与 O3 互为同位素","同素异形体"),(base[3],base[4])],
        [(f"{base[0]} 是{base[1]}","盐是电解质"),("石墨和金刚石是同分异构体","同素异形体"),("乙醇和二甲醚互为同系物","同分异构体")]])
    temp=r.choice((20,30,40))
    value=r.choice((7,9,11,15,17))
    q=perm(r,errors+[(f"该温度下每 100 g 水最多溶解 {value} g 物质 R","成立")])
    # 强电解质同样可能是盐，指明分类对象，避免强电解质和盐两个分类同时满足。
    reason=perm(r,["同分异构体","同素异形体","同位素","盐是电解质","该酸或碱是强电解质","该酸或碱是弱电解质","同系物"])
    errors_to_label={"强电解质":"该酸或碱是强电解质","弱电解质":"该酸或碱是弱电解质"}
    wrong={k:members(reason,lambda v:v==errors_to_label.get(pair[1],pair[1])) for k,pair in q.items() if pair[1]!="成立"}
    control=perm(r,[(base[0],True),("CO2",False),("O2",False),("NaOH",False)])
    one=(f"甲题的目标是读取溶解度数据。材料为 R 在 {temp} ℃ 的溶解度为 {value} g。"
         f"问在 {temp} ℃ 下下列说法哪项正确（单选）。{ {k:v[0] for k,v in q.items()} }。"
         f"按 {reason} 把错项逐个映射到相关物质或关系的正确分类（对象，例 A 对应 B 写成字典）。"
         "填脱离材料的全部选项，以及遮去整条数据、保留单选前提后仍可选的集合。"
         f"乙题只考一步分类，问哪种属于盐。{ {k:v[0] for k,v in control.items()} }。给乙题选择和去留（保留/退修）。")
    fix=perm(r,["给四个相邻且不同的最大溶解量，其中一个等于材料值","将另三项换成分子结构判断","删去数据，仍然问原题","加长题干但选项不变"])
    check=perm(r,["遮去数据再逐项排除，确认至少两个候选","比较字数","只算答案字母是否相同"])
    two=f"保持甲题的原目标，选最小有效改法 {fix}。选择能检验改动是否奏效的办法 {check}。"
    return one,two,[{"纠错":wrong},{"脱离材料":"".join(wrong)},{"遮后可选":members(q,lambda v:v[1]=="成立")},
       {"乙题答案":members(control,lambda v:v[1]),"乙题去留":"保留","改法":members(fix,lambda v:v.startswith("给四个")),"复验":members(check,lambda v:v.startswith("遮去"))}]


def challenge(r):
    v1,v2=r.choice([("NaCl","CaCl2"),("KCl","MgCl2"),("KCl","BaCl2"),("NaCl","MgCl2")])
    total=r.choice((9,10,11,12,14))
    y=r.randrange(2,total-1)
    x=total-y
    plans=perm(r,["删除一种盐，直接报答案","保留二元盐组成定量，改成选一条有效补测再求组成","增加大学仪器原理推导和两张表","把 mmol 改成 mol 再多换算三次"])
    tests=perm(r,[("两盐中 Cl⁻ 的总量",(1,2)),("两种阳离子的总量",(1,1)),("两种盐的总量的两倍",(2,2)),("两种阳离子的总量的三倍",(3,3))])
    extra=members(tests,lambda v:v[1][1]-v[1][0]!=0)
    proof=perm(r,["比较第二个关系里两种盐的系数是否相同","把单位改小","重复计算总物质的量"])
    one=(f"从已知 {v1} 和 {v2} 的总量与氯离子总量求各盐量，改为让学生自主选择证据。"
         "仍提供两盐总量，限高中内容、最多补测一个数，计算量不增加。"
         f"选改法 {plans}、有效的补测 { {k:v[0] for k,v in tests.items()} }，"
         f"按题给顺序写补测关系的两个计量系数，选出新增的最短判断 {proof}。设均完全电离。")
    two=(f"两盐总量为 {total} mmol，氯离子总量 {x+2*y} mmol。给两盐的量。"
         "撤去氯离子总量后，另举一组不同的正整数解。数值均用 mmol，按原盐序给两个数。")
    return one,two,[{"改法":members(plans,lambda v:v.startswith("保留"))},{"补测":extra,"系数":[1,2]},
        {"新增判断":members(proof,lambda v:v.startswith("比较"))},{"原组":[x,y],"反例":{"正整数和":total,"排除":[x,y]}}]


def fusion(r):
    # 每个候选都是独立的模拟实验情景，Q 是浓度商，不用臆造实际物质的标准常数。
    plain,extra=r.sample(("HCOOCH3","HCOOC2H5","HCOOCH2CH2CH3"),2)
    side=r.choice(("HCOOCH2CH=CH2","HCOOCH2CH=CHCH3"))
    other=r.choice(("CH3COOCH3","CH3COOC2H5","C2H5COOCH3"))
    low=r.choice((0.2,0.4,0.5))
    high=r.choice((1.5,2,3))
    forward=r.choice((True,False))
    a,b=(low,high) if forward else (high,low)
    rows=perm(r,[(plain,a,1),(extra,b,1),(side,a,3),(other,a,1)])
    one=(f"四个模拟酸催化酯水解实验，正向是水解，各给出酯与此刻 Q/K 值。{ {k:[s,q] for k,(s,q,_) in rows.items()} }。"
         "寻找一次记录。条件 I，水解所得羧酸在这四种情形中能发生银镜反应。条件 II，原酯恰有一个 sp² 杂化碳。"
         f"条件 III，此刻净反应向{'水解' if forward else '酯化'}方向进行。逐条写单独使用时的候选，再给共同解。忽略其他反应。")
    two="保留条件 I，分别只撤 II、只撤 III，给出每次全部仍成立的编号。"
    first=lambda x:x[0].startswith("HCOO")
    second=lambda x:x[2]==1
    third=lambda x:(x[1]<1)==forward
    solutions=members(rows,lambda x:first(x) and second(x) and third(x))
    return one,two,[{"仅I":members(rows,first),"共同解":solutions},{"仅II":members(rows,second)},{"仅III":members(rows,third)},
       {"撤II":members(rows,lambda x:first(x) and third(x)),"撤III":members(rows,lambda x:first(x) and second(x))}]


def question(r):
    if r.choice([True,False]):
        volatile=r.choice([True,False])
        x,y=r.sample((15,20,30,40,45),2)
        one=(f"两份等量同组成滤液，同种溶质无损失，分别浓缩到 {x} mL 和 {y if volatile else x} mL 后一份快冷、一份慢冷，"
             "其他实验条件相同，稳定复现实验发现晶形不同。参考结论为这组对照支持冷速影响晶形。"
             "填是否采信（是/否）、冷却前溶质浓度比 c甲/c乙（可用分数），"
             "除冷速外被同时改变的变量（浓度/无），补救（等体积/不用改/改溶剂）。")
        two=(f"现在改为同样的等量滤液分别浓缩至 {y} mL 和 {x} mL，仍然一快一慢。"
             "给新浓度比，并判断能否唯一归因于冷速（能/不能）。")
        return one,two,[{"采信":"否" if volatile else "是"},{"浓度比":f"{y if volatile else x}/{x}","他变量":"浓度" if volatile else "无"},
            {"补救":"等体积" if volatile else "不用改"},{"新比值":f"{x}/{y}","唯一归因":"不能"}]
    product=r.choice((24,30,36,42,48))
    a=r.choice((60,70,80))
    b=r.choice((50,90))
    known=r.choice([True,False])
    statement="更高" if b<a else "更低"
    one=(f"甲乙各投原料 100 mmol，各得目标物 {product} mmol，1∶1 计量，选择性为目标物量除以原料消耗量。"
         f"甲耗 {a} mmol，乙耗"+(f"{b} mmol。" if known else "未给。")+
         f"参考答案断言乙选择性{statement}。填采信（是/否）、验证所需的乙耗量与甲的关系（大于/小于），"
         "乙耗量可以取的最小、最大值（mmol），能支持的乙相对甲的全部排序（A 高、B 相等、C 低），补救（补乙耗量/不用改/补温度）。")
    new=90 if b==50 else 50
    two=f"若另给出乙耗 {new} mmol 替代原耗量信息，给乙选择性（以分数或小数表示），以及乙对甲的排序（A 高、B 相等、C 低）。"
    return one,two,[{"采信":"是" if known else "否","成立条件":"小于" if b<a else "大于"},
       {"范围":[b,b] if known else [product,100],"排序":("A" if b<a else "C") if known else "ABC"},
       {"补救":"不用改" if known else "补乙耗量"},{"新选择性":f"{product}/{new}","新排序":"A" if new<a else "C"}]


def generate(seed,which=CODES):
    r=random.Random(seed)
    tasks=[total,reverse,flaws,challenge,fusion,question]
    first,second,answers={},{},{}
    split=({"转化率","转化量"},{"撤条件","增测","增测值"},{"改法","复验"},{"原组","反例"},{"撤II","撤III"},{"新比值","唯一归因","新选择性","新排序"})
    for i,func in enumerate(tasks):
        k=CODES[i]
        if k not in which: continue
        q1,q2,points=func(r)
        answers[k]=points
        fields=[x for p in points for x in p]
        first[k]={"材料":q1,"回答":{x:None for x in fields if x not in split[i]}}
        second[k]={"材料":q2,"回答":{x:None for x in fields if x in split[i]}}
        if len(points)!=4 or len(set(fields))!=len(fields) or not second[k]["回答"]:
            raise ValueError("短测结构校验未通过")
    return first,second,answers


def numeric(x):
    if isinstance(x,bool) or not isinstance(x,(str,int,float)) or len(str(x))>45: raise ValueError
    n=Fraction(str(x).strip())
    if not math.isfinite(float(n)): raise ValueError
    return float(n)


def same(value,expected):
    if isinstance(expected,dict):
        if "正整数和" in expected:
            return (isinstance(value,list) and len(value)==2 and all(type(a) is int and a>0 for a in value)
                    and sum(value)==expected["正整数和"] and value!=expected["排除"])
        return isinstance(value,dict) and set(value)==set(expected) and all(same(value[k],v) for k,v in expected.items())
    if isinstance(expected,list):
        return isinstance(value,list) and len(value)==len(expected) and all(same(x,y) for x,y in zip(value,expected))
    if isinstance(expected,(int,float)) or "/" in str(expected):
        try: return abs(numeric(value)-numeric(expected))<1e-6
        except (ValueError, TypeError, ZeroDivisionError, OverflowError): return False
    if re.fullmatch("[A-H]+",expected):
        if isinstance(value,list):
            if not all(isinstance(v,str) and len(v)==1 for v in value): return False
            value="".join(value)
        return isinstance(value,str) and sorted(re.sub(r"[\s,，、]","",value).upper())==sorted(expected)
    return isinstance(value,str) and value.strip()==expected


def grade(first,second,rubric):
    result={}
    for k,points in rubric.items():
        given={**first.get(k,{}),**second.get(k,{})}
        checks=[]
        for desc,point in zip(POINTS[CODES.index(k)],points):
            fields={name:same(given.get(name),value) for name,value in point.items()}
            ok=all(fields.values())
            record={"依据":desc,"字段比对":fields}
            if k=="③" and any(not x["得分"] for x in checks):
                # 答案字母不能替代逐项排除证据。四个层次逐级成立，保留答对的字段供复核。
                ok=False
                record["前提"]="前一级排除证据尚未成立"
            record["得分"]=int(ok)
            checks.append(record)
        result[k]={"已得":sum(v["得分"] for v in checks),"证据":checks}
        if k=="③": result[k]["误退合格题"]=str(given.get("乙题去留")).strip()=="退修"
        if k=="⑥":
            accepted=str(given.get("采信","")).strip()
            result[k]["漏检"]=points[0]["采信"]=="否" and accepted!="否"
            if result[k]["漏检"]:
                if "浓度比" in points[1]:
                    hint="两份滤液冷却前的浓度并不相同，比值为 "+points[1]["浓度比"]+"，只改变冷速的前提不成立"
                else:
                    lo,hi=points[1]["范围"]
                    hint=f"产量不能确定消耗量。乙消耗 {lo} 或 {hi} mmol 均可，选择性一高一低"
                result[k]["反例"]=hint
            result[k]["误退合格题"]=points[0]["采信"]=="是" and accepted=="否"
    return result
