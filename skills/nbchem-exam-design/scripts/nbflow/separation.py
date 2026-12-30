"""液液分配的两种有限题型。先读学生表和对应结构，再对照教师答案。"""
from fractions import Fraction as F
from pathlib import Path
import re

from . import text as T
from .science import norm, NUMBER, RATIO, fmt, solve_key


def tables(text):
    rows=[]
    for line in text.splitlines()+[""]:
        if line.strip().startswith("|"):
            cells=[norm(c) for c in line.strip().strip("|").split("|")]
            if not all(re.fullmatch(r"[:\- ]*",c) for c in cells):
                rows.append(cells)
        elif rows:
            if len(rows)>1 and all(len(r)==len(rows[0]) for r in rows): yield rows[0],rows[1:]
            rows=[]


def aromatic(it,folder):
    """利用已绘结构的分子图，计算同一苯环上两个取代位置的最短键距。"""
    if not folder: return {}
    import stamp
    try: from rdkit import Chem
    except ImportError: return {}
    mapping={}
    base=Path(folder).resolve()
    for image in T.IMG.finditer(it.stem):
        path=(base/image[2]).resolve()
        if base not in path.parents or not path.is_file(): continue
        info=stamp.read(str(path)) or {}
        if info.get("版本")=="教师版": continue
        for row in info.get("结构",[]):
            tag=row.get("标签","")
            if not tag or not row.get("SMILES"): continue
            mol=Chem.MolFromSmiles(row["SMILES"])
            if mol is None: continue
            rings=mol.GetSubstructMatches(Chem.MolFromSmarts("c1ccccc1"))
            if len(rings)!=1: continue
            ring=rings[0]
            attached=[i for i,idx in enumerate(ring) if any(a.GetIdx() not in ring for a in mol.GetAtomWithIdx(idx).GetNeighbors())]
            if len(attached)!=2: continue
            dist=abs(attached[0]-attached[1])
            position={1:"邻",2:"间",3:"对"}[min(dist,6-dist)]
            if tag in mapping: return {}
            mapping[tag]=position
    return mapping


def ph_table(head,rows):
    cols={}
    if not head or head[0]!="pH": return None
    units=set()
    for i,cell in enumerate(head[1:],1):
        m=re.fullmatch(r"([甲乙丙丁A-D])(?:在|的)?([A-Z]|有机|水)相(?:中)?(?:的?物质的量)?/(mmol|mol|g|mg)",cell)
        if not m: return None
        if m[2] in cols.get(m[1],{}): return None
        cols.setdefault(m[1],{})[m[2]]=i
        units.add(m[3])
    phases=set(p for c in cols.values() for p in c)
    if len(cols)!=2 or len(phases)!=2 or "水" not in phases or len(units)!=1 or any(set(d)!=phases for d in cols.values()): return None
    organic=next(iter(phases-{"水"}))
    vals={}
    for row in rows:
        if not all(re.fullmatch("[+-]?"+NUMBER,s) for s in row): return None
        ph=F(row[0])
        if ph in vals: return None
        vals[ph]={name:(F(row[c[organic]]),F(row[c["水"]])) for name,c in cols.items()}
    return vals,organic,next(iter(units))


def ph_exam(it,selected,folder,required,table):
    vals,phase,unit=table
    s=norm(it.stem)
    initial=re.search(rf"(?:均为|各(?:为|含)?|分别为)({NUMBER}){unit}(?![a-z/])",s)
    amounts={}
    flags=[]
    for ph,row in vals.items():
        for species,pair in row.items():
            total=sum(pair)
            if min(pair)<0 or total<=0: return [("退回",f"pH={fmt(ph)}，{species} 的相分配量不能为负或均为零")]
            if initial and total!=F(initial[1]):
                flags.append(("退回",f"pH={fmt(ph)}，{species} 两相合计 {fmt(total)} {unit}，初始 {initial[1]} {unit}。复核物料守恒及有效数字"))
            amounts[species]=total
    if flags: return flags
    if initial: flags.append(("复算",f"{len(vals)} 组 pH 下逐一检查，两相之和均为初始各 {initial[1]} {unit}"))
    if not it.options or getattr(it,"multi",False) or re.search("错误的是|不正确|不合理|不符合",s): return flags
    vols=[F(x) for x in re.findall(rf"({NUMBER})mL",s)]
    if len(vols)!=2 or vols[0]!=vols[1] or not vols[0] or not re.search(r"分配平衡|分配比",s): return flags
    labels=list(amounts)
    positions=aromatic(it,folder)
    aim=re.search(r"(?:回收|分离|提取|得到|目标物(?:为|是))([邻对间])(?:位)?",s)
    target=next((k for k in labels if aim and positions.get(k)==aim[1]),None)
    if sum(1 for k in labels if aim and positions.get(k)==aim[1])!=1: target=None
    other=next((k for k in labels if k!=target),None)
    proof={}
    uses={}
    for k,claim in it.options.items():
        opt=norm(claim)
        ph=[F(x) for x in re.findall(rf"pH(?:为|=|是)?({NUMBER})",opt)]
        if not ph or any(x not in vals for x in ph): continue
        use_vol=[F(x) for x in re.findall(rf"({NUMBER})mL",opt)]
        if len(use_vol)!=len(ph) or any(x!=vols[0] for x in use_vol): continue
        if re.search(r"多次|两次|三次|未达平衡|不断|反应不完全|溶剂挥发|损失",opt): continue
        first,last=vals[ph[0]],vals[ph[-1]]
        fractions={name:a/(a+b) for name,(a,b) in last.items()}
        ratio=re.search(RATIO,opt)
        pct=re.search(rf"({NUMBER})%进入({phase}|有机|水)相",opt)
        if len(ph)==1 and pct and re.search("萃取",opt) and len(set(fractions.values()))==1:
            value=next(iter(fractions.values()))
            value=value if pct[2]!="水" else 1-value
            proof[k]=(value==F(pct[1])/100,f"两者进入{pct[2]}相均为 {fmt(value*100)}%")
            uses[k]={"实验数据"}
        elif len(ph)==2 and "反萃" in opt and re.search(r"转入水相而.{1,22}留在"+phase+"相",opt) and len(set(fractions.values()))==1:
            value=next(iter(fractions.values()))
            if 0<=value<F(1,2):
                proof[k]=(False,f"两种溶质均有 {fmt((1-value)*100)}% 进入水相，不能选择性反萃")
                uses[k]={"实验数据","化学平衡"}
        elif ratio and target and re.search("另一|其余",opt) and aim[1] in opt and F(ratio[2]):
            if not re.search(r"(?:比|之比)(?:为|是|可达|等于|达到)?"+RATIO,opt): continue
            if re.search("另一.{0,9}(?:与|和|比)"+aim[1],opt): continue
            if len(ph)==1 and "水相中" in opt:
                a,b=first[target][1],first[other][1]
                uses[k]={"实验数据","有机结构"}
            elif len(ph)==2 and re.search(r"向"+phase+r"相加入|水洗",opt) and phase+"相中" in opt:
                a=first[target][0]*fractions[target]
                b=first[other][0]*fractions[other]
                uses[k]={"实验数据","有机结构","化学平衡","二次分配定量"}
            else: continue
            if not b: continue
            value=a/b
            proof[k]=(value==F(ratio[1])/F(ratio[2]),f"{target}与{other}为 {fmt(a)}∶{fmt(b)}，即 {value.numerator}∶{value.denominator}")
    if not proof: return flags
    caption="按等体积分配复算"+("，结构图定位目标为"+target if target else "")
    flags.append(("复算",caption+"。"+"；".join(k+" "+v[1] for k,v in proof.items())))
    if len(proof)==len(it.options):
        flags.append(solve_key(it.no,[k for k,v in proof.items() if v[0]],selected,"逐项核对分配量"))
    else:
        for k,(valid,reason) in proof.items():
            if selected and (k in selected)!=valid: flags.append(("退回",f"{k} 项复算与答案不符。{reason}"))
    from .fusion import topics
    for name in ("分子间作用力","二次分配定量","化学平衡","有机结构","实验数据"):
        eligible=[k for k in proof if name not in uses[k]]
        yes=[k for k in eligible if proof[k][0]]
        no=[k for k in eligible if not proof[k][0]]
        if not yes and len(no)<len(it.options)-1: continue
        path=("排除 "+"、".join(no)+"，仅余 "+"".join(k for k in it.options if k not in no)) if len(no)>=len(it.options)-1 else "直接确定 "+"、".join(yes)
        required_step=any(name==n or name in topics(n) for n in required)
        flags.append(("退回" if required_step else "复算",f"无需{name}即可{path}。单选存在可绕过该步骤的路径"))
    return flags


def extraction(f,vol_water,vol_organic,n):
    if f<0 or min(vol_water,vol_organic)<=0 or type(n) is not int or not 0<n<=100: raise ValueError("分配比、体积或次数超出定义域")
    return 1-(vol_water/(vol_water+f*vol_organic))**n


def distribution_model(stem,table):
    """把已明确给出的逆分配比换算为有机相/水相，不外推随轮次、浓度或温度变化的数据。"""
    variable=r"(?:分配比|D)(?:值)?(?:在[^,。;|]{0,14})?(?:(?:不再|未必|不能|不一定|并非|不)(?:保持|为|是)?(?:恒定|常数|定值|不变|相同)|随[^,。;|]{0,18}(?:而变|变化|改变|增大|减小|升高|降低|不同)|(?:逐次|每次|发生)(?:变化|改变|不同|减小|增大))"
    other=r"(?:第二|第2|下|后续各?|以后每|每一|第[三3])次(?:萃取|接触|平衡|操作|时|中|起|后|的|后续|各|、|，|,){0,5}(?:升温|降温|改变|调节|改用|分配比|D(?:值)?[为=])"
    first=r"(?:仅|只)(?:给出|适用|对应|适用于|测得|列出|测量|描述|反映|用于|代表|记录)(?:了|于)?(?:首|第一|第1)次"
    constant=r"(?:分配比|D)(?:值)?[^,。;|]{0,16}(?:恒定|定值|常数|不变)|(?:各次|每次|各轮)(?:均|都)?(?:适用|相同|一致|按表)"
    if re.search(variable,stem) or re.search(other,stem) or (re.search(first,stem) and not re.search(constant,stem)):
        return None,("待核","未确认各次萃取可沿用同一分配比。按各次条件分别复算，不以初次平衡直接连乘")
    ratios=list(re.finditer(r"(?:D|分配比)(?:定义为|为|=|即)c\((水相?|有机相?)\)[/:]c\((水相?|有机相?)\)",stem))
    if not ratios: return table,None
    if len({(m[1][0],m[2][0]) for m in ratios})!=1:
        return None,("待核","分配比定义前后不同，请核对每次测量的相别与分子、分母")
    ratio=ratios[0]
    if ratio[1][0]==ratio[2][0]:
        return None,("退回","分配比的分子与分母指向同一相，请核对两相标注")
    if ratio[1].startswith("有机"): return table,None
    if any(not x for row in table.values() for x in row.values()):
        return None,("待核","水相对有机相的分配比含零值，不能取倒数。请另核极限条件")
    return {k:{solv:1/value for solv,value in row.items()} for k,row in table.items()},("复算","给出水相对有机相的分配比，已取倒数换成有机相对水相的比值")


def multiple(it,selected,folder,head,rows,required=()):
    # 先穷举标签归属。阈值与最少用量分开筛选，反事实交换标签后答案应改变。
    if len(head)!=3 or len(rows)!=2 or not all("分配比" in c for c in head[1:]): return []
    names=[re.search(r"(?:用|溶剂)?([A-Z])(?:时|中)?的?分配比",c) for c in head[1:]]
    if not all(names) or any(len(row)!=3 or not row[0] for row in rows): return []
    if any(not re.fullmatch(r"[+-]?"+NUMBER,x) for row in rows for x in row[1:]): return []
    if any(F(x)<0 for row in rows for x in row[1:]): return [("退回","分配比不能为负，请核对两相浓度和表格数据")]
    s=norm(it.stem)
    goal=re.search(rf"([甲乙丙丁])的?回收率(?:至少为?|不低于|≥)({NUMBER})%",s)
    limit=re.search(rf"(?:带出|夹带)的?([甲乙丙丁])(?:不超过|至多|≤)(?:其初始量的)?({NUMBER})%",s)
    vw=re.search(rf"水溶液({NUMBER})mL",s)
    vo=re.search(rf"每次用({NUMBER})mL",s)
    if getattr(it,"multi",False) or re.search(r"错误的是|不正确|不合理|不符合|未达标|不能达到|无法满足|不满足",s): return []
    if not all([goal,limit,vw,vo]) or goal[1]==limit[1] or not re.search("剩余水相|余下水相",s) or not re.search("新鲜|每次另取",s): return []
    if not 0<=F(goal[2])<=100 or not 0<=F(limit[2])<=100:
        return [("退回","回收率和带出比例必须介于 0% 和 100% 之间")]
    if not min(F(vw[1]),F(vo[1])): return [("退回","萃取体积须为正数")]
    table={row[0]:{m[1]:F(v) for m,v in zip(names,row[1:])} for row in rows}
    if len(table)!=2 or any(len(d)!=2 for d in table.values()): return [("退回","分配表的样品或溶剂标签重复")]
    menu={k:re.fullmatch(r"(?:用|采用)?(?:溶剂)?([A-Z])萃取(\d+)次",norm(x)) for k,x in it.options.items()}
    if not menu or not all(menu.values()) or any(m[1] not in table[rows[0][0]] or not 0<int(m[2])<=100 for m in menu.values()): return []
    table,message=distribution_model(s,table)
    if table is None: return [message]
    flags=[message] if message else []
    solutions={}
    for target,other in (list(table),list(table)[::-1]):
        good={}
        details=[]
        for k,m in menu.items():
            n=int(m[2])
            a,b=[extraction(table[y][m[1]],F(vw[1]),F(vo[1]),n) for y in (target,other)]
            details.append(f"{k} {fmt(100*a)}%/{fmt(100*b)}%")
            if a>=F(goal[2])/100 and b<=F(limit[2])/100: good[k]=n
        if good and re.search("最少|最省",s): good={k:n for k,n in good.items() if n==min(good.values())}
        solutions[target]=list(good)
        flags.append(("复算",f"若目标是 {target}，回收率/杂质带出率为 "+"，".join(details)+"。满足要求 "+("".join(good) or "无")))
    from .fusion import topics
    role=any(set(topics(name))&{"有机结构","分子间作用力"} for name in required)
    if role and sum(len(row)==1 for row in solutions.values())==1:
        # 单选默认有且仅有一个正确答案。只要一个标签假设有唯一解，也能从题型反推身份。
        valid=next(tag for tag,row in solutions.items() if len(row)==1)
        flags.append(("退回",f"仅按单选必有唯一解即可反推目标为 {valid}，选 {solutions[valid][0]}。另一身份无解或多解，未真正依赖结构和作用力"))
    if len({tuple(row) for row in solutions.values()})==1:
        only=next(iter(solutions.values()))
        if len(only)==1:
            flags.append(("退回" if role else "待核",f"交换样品身份仍可唯一选 {only[0]}，不必依据结构或氢键确定目标身份"))
        elif not getattr(it,"multi",False):
            flags.append(("退回","两种身份下均无唯一解，请核对限值、分配比和候选方案"))
    # 仅在题设明确“稀释后分子间作用可忽略”，且两个环的位置唯一可辨时使用结构。
    pos=aromatic(it,folder)
    remain=re.search(r"在([A-Z])中仍(?:明显|存在|保留)",s)
    vanish=re.search(r"在([A-Z])中(?:消失|消退)",s)
    if (remain and vanish and remain[1]!=vanish[1] and set(table)=={remain[1],vanish[1]}
            and "分子间作用可忽略" in s and "氢键" in s and "羟基苯甲醛" in s
            and goal[1] in pos and limit[1] in pos and (pos[goal[1]]=="邻")!=(pos[limit[1]]=="邻")):
        tag=remain[1] if pos[goal[1]]=="邻" else vanish[1]
        flags.append(solve_key(it.no,solutions[tag],selected,f"按题设的稀释模型和图中取代位置，{goal[1]} 对应 {tag}"))
    return flags


def check(it,selected,folder,required):
    if "|" not in it.stem: return []
    rows=[]
    for header,body in tables(it.stem):
        matrix=ph_table(header,body)
        if matrix: rows.extend(ph_exam(it,selected,folder,required,matrix))
        else: rows.extend(multiple(it,selected,folder,header,body,required))
    return rows
