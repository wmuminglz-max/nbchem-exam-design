"""教师侧证据。图上画了什么、哪些结论有条件限制、教材定位分开核对。"""
import re
from functools import lru_cache
from pathlib import Path

import stamp
from . import figures, text as T
from .store import digest, load_json, write_json

BOOKS = Path(__file__).resolve().parents[2]/"references"/"textbook"
RECORD = "教师核验/结构.json"
DIGITS = "〇一二三四五六七八九十"
NUM = r"[一二三四五六七八九十1-9]"
CITE = re.compile(r"(选择性必修|选必|必修)第?("+NUM+r")册?(?:[《“][^》”\n]{1,20}[》”])?第?("+NUM+r")章")
SECTION = re.compile(r"第?("+NUM+r")节")
def _int(s):
    return int(s) if s.isdigit() else DIGITS.index(s)


@lru_cache(None)
def index():
    data = {}
    for file in sorted(BOOKS.glob("pep-*.md")):
        book = file.stem.split("-")[-1]
        for line in file.read_text(encoding="utf-8-sig").splitlines():
            m = re.match(r"## ((?:[一二三四五六七八九十]·\d+、?)+)\s+(.+?)(?:（p.*|$)", line)
            if not m: continue
            for chapter,section in re.findall(r"(.)·(\d+)",m[1]):
                data[book,_int(chapter),int(section)] = m[2].strip()
    return data


def citations(text, where="教材落点"):
    """只判定明确、可定位的册章/节名。压缩写法、页码、印次与其他版本不猜。"""
    data = index()
    if not data: return [],["随包教材索引不可读，教材出处待核"]
    must,ask=[],[]
    for line in str(text).splitlines():
        line=re.sub(r"[\s*]","",line)
        if re.search(r"鲁科|苏教|沪科|粤教|旧版",line):
            ask.append(f"{where} 涉及另一教材版本，另核册章和印次")
            continue
        for ref in CITE.finditer(line):
            book=("bx" if ref[1]=="必修" else "xb")+str(_int(ref[2]))
            chapter=_int(ref[3])
            tail=re.split(r"[。；;\n]|(?:选择性必修|必修|选必)|第?"+NUM+"章",line[ref.end():],maxsplit=1)[0][:94]
            for match in SECTION.finditer(tail):
                n=_int(match[1])
                title=data.get((book,chapter,n))
                named=re.split(r"[，,；;。:：()（）“”《》【】]|第?"+NUM+"节",tail[match.end():].lstrip("《“"),maxsplit=1)[0]
                original=named
                named=re.sub("[、与和及]","",named)
                key=ref[0]+match[0]
                if not title:
                    ask.append(f"{where} 的{key}未在随包人教版索引中定位，核实版本")
                    continue
                if not named: continue
                def normalize(s): return re.sub(r"[\s、与和及]","",s)
                def names(t):
                    al={"醇 酚":["醇","酚"],"羧酸 羧酸衍生物":["羧酸酯","羧酸衍生物","酯","羧酸"],
                        "铁及其化合物":["铁的化合物"]}
                    return {normalize(x) for x in [t]+al.get(t,[])}
                if named in names(title): continue
                other=[(c,s,t) for (b,c,s),t in data.items() if b==book and named in names(t)]
                if len(other)==1:
                    c,s,t=other[0]
                    must.append(f"{where} 的{key}《{original}》与随包人教版索引不符，该节是《{title}》，《{t}》在第{c}章第{s}节。其他版本另核")
                elif re.match(r"[《“]",tail[match.end():]) and named not in normalize(title):
                    ask.append(f"{where} 的{key}写作《{original}》，随包节名是《{title}》，请核对简称或版本")
    return list(dict.fromkeys(must)),list(dict.fromkeys(ask))


def describe(smiles):
    from rdkit import Chem
    from rdkit.Chem.rdMolDescriptors import CalcMolFormula
    import orgchem
    m=Chem.MolFromSmiles(smiles)
    if m is None: raise ValueError("分子结构无法解析")
    groups=orgchem.groups(m)
    uses,notes=orgchem.usage(m)
    oxygen={}
    for a in m.GetAtoms():
        if a.GetSymbol()!="O": continue
        role="其他氧"
        if a.GetTotalNumHs()==1: role="羟基氧"
        elif any(b.GetBondTypeAsDouble()==2 and b.GetOtherAtom(a).GetSymbol()=="C" for b in a.GetBonds()): role="羰基氧"
        elif a.GetDegree()==2 and all(x.GetSymbol()=="C" for x in a.GetNeighbors()):
            if any(b.GetBondTypeAsDouble()==2 and b.GetOtherAtom(c).GetSymbol()=="O" for c in a.GetNeighbors() for b in c.GetBonds()):
                role="酰氧单键氧" if groups.get("酸酐") else "酯基单键氧"
            else: role="醚氧"
        oxygen[str(a.GetIdx()+1)]=role
    # 氢氧化钠核算限简单中性分子；酰胺、卤代烃等只作线索。
    simple=all(x.GetSymbol() in ("C","H","O") and not x.GetFormalCharge() for x in m.GetAtoms()) and "." not in smiles
    simple=simple and not (groups.get("酸酐") or set(oxygen.values())-{"羟基氧","羰基氧","酯基单键氧","醚氧"})
    return {"规范结构":Chem.MolToSmiles(m),"分子式":CalcMolFormula(m),"官能团":groups,"氧原子数":len(oxygen),
            "氧位点（按输入原子序号）":oxygen,"充分碱性水解并中和时每摩尔净耗NaOH（mol）":uses.get("NaOH",0) if simple and groups.get("酯基") else None,
            "限度":notes+["仅按高中常用模型计算，需核对实际条件、计量对象与副反应"]}


def collect(task):
    rows=[]
    for name in figures.specs(task):
        raw=load_json(task.path(name))
        if not isinstance(raw,dict): continue
        paths=figures.outputs(name,raw)
        f=paths.get("教师")
        if not f or not Path(task.path(f)).is_file(): continue
        mark=stamp.read(task.path(f)) or {}
        for x in mark.get("结构",[]):
            if not isinstance(x,dict) or not x.get("SMILES"): continue
            line={"来源":name,"说明指纹":digest(task.path(name)),"教师图":f,"图指纹":digest(task.path(f)),
                  "学生图":paths.get("学生"),"标签":x.get("标签",""),"SMILES":x["SMILES"]}
            try: line.update(describe(x["SMILES"]))
            except (ImportError,ValueError,RuntimeError,TypeError) as e: line["待核"]=str(e)[:140]
            rows.append(line)
    return rows


def refresh(task):
    records=collect(task)
    path=Path(task.path(RECORD))
    if records or path.exists():
        path.parent.mkdir(exist_ok=True)
        package={"仅教师使用":True,"结构":records}
        if not path.exists() or load_json(path)!=package: write_json(path,package)


def _compare(it,doc,fact):
    must,ask=[],[]
    no=it.no
    tag=fact["标签"]
    why=T.norm(doc.why.get(no,""))
    if "待核" in fact: return [],[f"第 {no} 题 {tag} 结构无法核实，{fact['待核']}"]
    source=T.norm(it.text)
    unit=fact["充分碱性水解并中和时每摩尔净耗NaOH（mol）"]
    # 比对整分子计数与肯定式的正确项。故意设置的错误项、局部指代另核。
    bodies=[("解析",why)]+[("评分点",T.norm(r["ans"])) for r in doc.rows if r["no"]==no]
    if it.kind=="选择" and not re.search(r"不正确|错误|不合理|不能|不符合|不可能",it.stem):
        bodies.extend((k+"项",T.norm(it.options.get(k,""))) for k in doc.letters.get(no,""))
    if not tag or not re.fullmatch(r"[A-Z]\d?'?",tag): return must,ask
    for label,body in bodies:
        ctx=f"第 {no} 题{label}"
        if "碳骨架一端连有醇羟基" in body and fact["官能团"].get("醇羟基"):
            ask.append(ctx+" 的“碳骨架一端”定位含混，请明确羟基连接的碳及其邻位")
        if re.search(r"图中(?:两|2)个氧原子",body) and fact["氧原子数"]!=2:
            ask.append(ctx+f" 请区分局部两个氧和全分子 {fact['氧原子数']} 个氧")
        for piece in re.split(r"[。；;\n]",body):
            if not piece or re.search(r"误以为|不应|错在|错误|错把|误将|若|假设|并非|不是|而非|不等于|原稿|干扰项",piece): continue
            for m in re.finditer(rf"(?:{tag}(?:的)?(?:全)?分子中?|每个{tag}分子)(?:含有|共含|含|有|共有|中有)([一二两三四五六七八九十]|\d+)个氧原子",piece):
                if _int(m[1].replace("两","二"))!=fact["氧原子数"]:
                    must.append(ctx+f" “{m[0]}”与{fact['来源']}计算的全分子 {fact['氧原子数']} 个氧不符")
            for m in re.finditer(rf"{tag}的?分子式(?:是|为|[:：])([A-Z][A-Za-z0-9]+)",piece):
                if m[1]!=fact["分子式"]: must.append(ctx+f" “{m[0]}”与图中 {fact['分子式']} 不符")
            if unit is None or not re.search(r"NaOH|氢氧化钠",source): continue
            if not re.search(r"充分|完全|过量|最多|足量",source) or not re.search(r"水解",source):
                if "消耗" in piece and "NaOH" in piece: ask.append(ctx+" 请核实是否满足充分碱性水解条件，不能只按结构推定实际耗碱量")
                continue
            if not re.search(rf"(?<![\d.])1(?:\.0+)?mol{tag}(?![a-zA-Z])",piece+(T.norm(it.stem) if label.endswith("项") else "")): continue
            for m in re.finditer(r"(?:净耗|消耗|耗用|耗碱量为)(?:的)?(?:(?:NaOH|氢氧化钠)(?:为)?([\d.]+)mol|([\d.]+)mol(?:NaOH|氢氧化钠))",piece):
                try: amount=float(m[1] or m[2])
                except ValueError: continue
                if amount!=unit: must.append(ctx+f" “{m[0]}”与题给条件不符，按{fact['来源']}中 {tag} 的结构，1 mol 净耗 {unit} mol NaOH")
    return must,ask


def mass_prompts(doc):
    """只向复核者提示换算依据。给定摩尔质量、比例计算或不需绝对质量时可以说明保留。"""
    data=re.findall(r"(?m)^[ \t　]*(?:%mass\b|(?:可能用到的)?相对原子质量[为：:])([^\n]*)",doc.stu)
    supplied=set(re.findall(r"(?<![A-Za-z])([A-Z][a-z]?)\s*[=：:—-]?\s*\d", " ".join(data)))
    messages=[]
    used=False
    for item in doc.items:
        plain=T.plain(T.BLANK.sub("",item.text))
        units=r"(?:[kmgμ]?g(?![a-zA-Z])|毫克|千克|克)"
        grams=bool(re.search(r"\d\s*"+units,plain))
        amount=bool(re.search(r"(?:m?mol|物质的量|粒子数|分子数|原子数|阿伏加德罗|质量分数|摩尔质量)",plain))
        need=bool(re.search(r"相对分子质量|相对式量|摩尔质量",plain)) or grams and amount or bool(re.search(r"(?:称取|称量|需用|需要|质量为).{0,22}(?:多少|为|约|▲)\s*"+units,plain) and amount)
        used=used or need or grams or bool(re.search("质量分数|相对原子质量",plain))
        if not need: continue
        if re.search(r"(?:摩尔质量|相对(?:原子|分子|式)质量|M\s*[(（][^）)]+[）)])\s*(?:为|是|约为|=|：|:)\s*\d+|\d+\s*g\s*(?:/|·)\s*mol",plain): continue
        context=f"第 {item.no} 题"
        if not data:
            messages.append(context+"可能涉及质量换算，未见相对原子质量表。核对能否由题给量、比例或已知摩尔质量推出")
        elif supplied:
            symbols={v for formula in re.findall(r"ce\{([^{}\n]+)\}",T.BLANK.sub("",item.stem))
                      for v in re.findall("[A-Z][a-z]?",formula)}
            missing=sorted(symbols-supplied-{"X","R","M","Y","Z","A","D","T"})
            if missing:
                messages.append(context+"题干出现 "+"、".join(missing)+"，相对原子质量表未列。仅在确需换算时补充")
    if data and not used: messages.append("卷首给出相对原子质量，未定位到质量换算，确认是否精简")
    return messages


def check(task,doc):
    must,ask=citations(doc.ana+"\n"+doc.arc,"解析或命题档案")
    records=collect(task)
    if records:
        path=Path(task.path(RECORD))
        if not path.exists() or load_json(path)!={"仅教师使用":True,"结构":records}:
            must.append("教师核验/结构.json 缺失或与当前图不符，请重新 make")
    for it in doc.items:
        linked={figures.rel(m[2]) for m in T.IMG.finditer(T.BLANK.sub("",it.text))}
        relevant=[x for x in records if x["学生图"] in linked]
        if len(relevant)==1:
            m,a=_compare(it,doc,relevant[0])
            must+=m
            ask+=a
        elif any(x.get("待核") for x in relevant): ask.append(f"第 {it.no} 题有未核实的结构，请核对教师记录")
    ask+=mass_prompts(doc)
    return list(dict.fromkeys(must)),list(dict.fromkeys(ask))


def reference(name):
    """小范围的明确中文名称。保留异构体差别，不由分子式反猜结构。"""
    return {"乳酸乙酯":"CCOC(=O)C(O)C","乙酸乙酯":"CCOC(=O)C","乳酸甲酯":"COC(=O)C(O)C",
            "乳酸":"CC(O)C(=O)O","乙醇":"CCO","水杨酸":"O=C(O)c1ccccc1O","苯酚":"Oc1ccccc1"}.get(name)


def same_molecule(left,right):
    from rdkit import Chem
    def canon(x):
        mol=Chem.MolFromSmiles(x)
        return Chem.MolToSmiles(mol,isomericSmiles=False) if mol is not None else None
    return bool(canon(left) and canon(left)==canon(right))
