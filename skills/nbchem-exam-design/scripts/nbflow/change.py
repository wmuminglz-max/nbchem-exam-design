"""原稿对照。编辑权限按教师指定的位置绑定，改动说明和附件正文不增加权限。"""
import re
from difflib import SequenceMatcher
from . import text as T, needs
from .store import load_json, Stop, digest


def required(task):
    return task.get("任务") in ("改题","解析") or any(
        x.get("类") in ("只改","限改待定位") and not x.get("撤销") for x in task.get("约束",[]))


def blocks(raw):
    """位置保留题号、所在小问与选项。使用插入顺序查调序。"""
    raw=re.split(T.KEY,raw)[0]
    raw=re.sub(r"(?m)^%space\s+\d+\s*$|^---\s*$|^=== 第\d+页 ===$","",raw)
    raw=re.sub(r"⟦\d+⟧","▲",raw)
    raw=re.split(r"(?m)^\s*#*\s*(?:参考答案|标准答案|答案与|答案及|答案\s*$|评分细则|解析\s*$)",raw)[0]
    out={}
    cur="卷首"
    no=sub=""
    for line in raw.splitlines():
        if not line.strip(): continue
        item=T.ITEM.match(line)
        part=T.SUB.match(line)
        option=re.match(r"^\s*([A-D])\s*[．.、]",line)
        if item:
            no=str(int(item[1])); sub=""
            cur=no+"题干"
        elif part:
            sub="（"+str(int(part[1]))+"）"
            cur=no+sub
        elif option: cur=no+sub+option[1]+"项"
        if (item or part or option) and cur in out:
            raise Stop("原稿或新稿的位置重复，无法逐项确认 "+cur,4)
        out[cur]=out.get(cur,"")+line+"\n"
    return out


def clean(s):
    # 保留正负、有效位数和上下标方向。图片与空格的相对位置也是题面内容。
    s=T.IMG.sub("[图]",s)
    s=re.sub(r"_{3,}|⟦\d+⟧","▲",s)
    s=re.sub(r"</?(?:b|i|u|em|h|k)>|\*\*|^\s*#+\s*","",s)
    s=re.sub(r"ce\{((?:[^{}]|\{[^{}]*\})*)\}",r"\1",s)
    s=re.sub(r"(?<=\d)\s+(?=\d)","·数间隔·",s)
    s=re.sub(r"\s+","",s)
    s=s.translate(str.maketrans("－−＋＝（），；：","--+=(),;:"))
    return s


def target(spot,B):
    K=list(B)
    subs=[k for k in K if re.fullmatch(r"\d*（\d+）",k)]
    spot=str(spot).replace("(","（").replace(")","）")
    if spot.endswith("末问"):
        p=spot[:-2]
        chosen=[k for k in subs if not p or k.split("（")[0]==p]
        return chosen[-1:]
    if spot.startswith("题") and spot[1:].isdigit(): return [k for k in K if re.match(rf"{spot[1:]}(?!\d)",k)]
    if spot in ("题干","题面","设问"): return [k for k in K if k.endswith("题干")] if spot!="设问" else subs
    if spot.endswith("题面"): spot=spot[:-2]+"题干"
    return [k for k in K if k==spot or (not spot[:1].isdigit() and k.endswith(spot))]


def compare(old,new):
    A,B=blocks(old),blocks(new)
    out=[]
    for k in dict.fromkeys([*A,*B]):
        a,b=clean(A.get(k,"")),clean(B.get(k,""))
        if a!=b: out.append((k,A.get(k,"").strip(),B.get(k,"").strip(),SequenceMatcher(None,a,b,autojunk=False).ratio()))
    return out


def permissions(task):
    """旧版曾把‘第1题B项’拆为‘题1、B项’。只能从明确原话收窄，绝不推成并集。"""
    only=[]
    for c in task.get("约束",[]):
        if c.get("撤销"): continue
        if c["类"]=="限改待定位": raise Stop("请说明只改的题号、小问或选项，未定位前不能验收",4)
        if c["类"]!="只改": continue
        parts=str(c["值"]).split("、")
        if any(re.fullmatch(r"题\d+",x) for x in parts) and any(re.fullmatch(r"[A-D]项",x) for x in parts):
            raw=c.get("原话","") if c.get("后加") else task.get("原话","")
            recovered=needs.spots(raw)
            if not recovered or not re.search(needs.LIMIT,raw) or any(re.fullmatch(r"题\d+|[A-D]项",x) for x in recovered):
                raise Stop("旧权限有歧义，请回看原话并明确题号与选项",4)
            parts=recovered
        only.extend(parts)
    return list(dict.fromkeys(only))


def number(loc):
    m=re.match(r"\d+",loc)
    return m[0] if m else ""


def gate(task,doc,need):
    from readdoc import read
    sources=task.files("原稿.docx","原稿.md","原稿.txt","原稿.pdf")
    if len(sources)!=1: return ["请提供唯一的原稿文件，才能核实没有改动未授权位置"],[]
    src=sources[0]
    if task.get("原件") and digest(task.path(src))!=task["原件"]: return ["任务里的原稿已变动，请从老师原件恢复"],[]
    old=read(task.path(src))
    if task.get("仅排版"):
        from . import typeset
        import build_paper
        original=typeset.from_original(task)
        try: old=build_paper.edition(original,False)
        except SystemExit as exc: raise Stop(str(exc)) from exc
    elif src.endswith((".md",".txt")) and ("[[" in old or "%t{" in old): old=T.Doc(task.path(src)).stu
    must,ask=typeset.compare(task,doc) if task.get("仅排版") else [],[]
    if src.endswith(".pdf") or "�" in old:
        ask.append("原稿为 PDF 或有无法识别的文字，需逐页对照原题、角标、图序和空位")
    if not clean(old) or not re.search(r"(?m)^\s*(?:#+\s*)?(?:\d+\s*[．.、]|[（(]\d+[）)]|[A-D]\s*[．.、])",old):
        return must,ask+["原件未能可靠分题，需人工对照原题及所有选项"]
    try:
        only=permissions(task)
        B=blocks(old); new=blocks(doc.stu)
        D=compare(old,doc.stu)
    except Stop as exc:
        if exc.code==4: return [],[str(exc)]
        raise
    frozen=task.get("任务")=="解析" or task.get("仅排版")
    mixed=task.get("任务") in ("命题","组卷","专题","文献改题","改题") and only and not frozen
    okay=set()
    if not frozen:
        for spot in only:
            matches=target(spot,B)
            if not matches: must.append(f"原稿未定位到 {spot}，先核实题号和分问编号")
            if ((len(matches)>1 and not re.fullmatch(r"题\d+",spot)) or
                spot=="末问" and len({number(k) for k in B if k.endswith("）")})>1):
                must.append(f"有多个位置匹配 {spot}，请写明具体题号、小问与选项")
                continue
            okay.update(matches)
            for loc in matches:
                if loc.endswith("）"):
                    okay.update(k for k in B if k.startswith(loc))
    additions=set()
    if mixed:
        raw=task.get("原话","")+" "+" ".join(c["原话"] for c in task.get("约束",[]) if c.get("后加") and not c.get("撤销"))
        oldnos={number(k) for k in B if number(k)}
        newnos={number(k) for k in new if number(k)}-oldnos
        import intake
        allowed=intake.positive_actions(raw)
        verb=intake.NEW_ACTION
        named={str(intake.num(n)) for n in re.findall(r"第\s*("+needs.NUM+r")\s*题(?:请|要|为|另)?\s*"+verb,allowed)}
        named.update(str(intake.num(n)) for n in re.findall(verb+r"\s*第\s*("+needs.NUM+r")\s*题",allowed))
        if named and newnos!=named: must.append("新增题号与原话不符，允许新增第 "+"、".join(sorted(named))+" 题")
        count=re.search(verb+r"\s*("+needs.NUM+r")\s*(?:道|题)",allowed)
        if count and len(newnos)!=intake.num(count[1]): must.append("新增数量与原话不一致")
        total=re.search(r"(\d+)\s*题",need.get("题量",""))
        if named or count or total and int(total[1])==len(oldnos)+len(newnos) and re.search(verb,allowed):
            additions={k for k in new if number(k) in newnos}
        if additions and "卷首" not in B:
            header=new.get("卷首","")
            # 允许混编后新增必要卷首，不能利用说明区改题或给出提示。
            if all(re.match(r"^\s*(?:%(?:title|subject|exam|time|score)\b|[一二三四五六七八九十]+、|(?:单项|多项)?选择题|每(?:题|小题)|共\s*\d+\s*题|注意事项)",line)
                   and not re.search("答案|正确项|提示|线索|解题思路|不要选|应选|解法",line)
                   for line in header.splitlines() if line.strip()):
                additions.add("卷首")
    D=[row for row in D if row[0] not in additions]
    if not D and not frozen: must.append("未识别到题面变化。仅重画图片时用配图任务。")
    locked=bool(only or frozen)
    if locked and [k for k in B if k in new]!=[k for k in new if k in B]: must.append("题号、小问或选项顺序发生变化")
    for f,v in task.get("原图",{}).items():
        if digest(task.path(f))!=v: must.append(f"原图 {f} 有变化，应保留原图，给修改后的图另取名称")
    cursor=0
    for k,v in B.items():
        count=v.count("[图]")+len(T.IMG.findall(v))
        indices=list(range(cursor+1,cursor+count+1)); cursor+=count
        if not locked or k in okay: continue
        curr=new.get(k,"")
        if count!=len(T.IMG.findall(curr))+curr.count("[图]"): must.append(f"{k} 的图片数发生变化，未要求修改此处")
        if count and src.endswith(".docx") and not task.get("仅排版"):
            actual=[re.fullmatch(r"图/原图-(\d+)\.[^/]+",x[1]) for x in T.IMG.findall(curr)]
            if [int(m[1]) for m in actual if m]!=indices or any(x[1] not in task.get("原图",{}) for x in T.IMG.findall(curr)):
                must.append(f"{k} 请保持对应原图及顺序，不可调换或替代")
        elif count:
            names=[x[1] for x in T.IMG.findall(v)]
            if names!=[x[1] for x in T.IMG.findall(curr)]: must.append(f"{k} 的图片引用发生了变化")
            if any(f not in task.get("原图",{}) for f in names) or "[图]" in v: ask.append(f"{k} 原图无法可靠匹配，请人工确认")
    for k,a,b,_ in D:
        if locked and k not in okay:
            msg="仅可补解析或调整版式" if frozen else "老师点名改 "+"、".join(only)
            must.append(f"{msg}，{k} 也被动过：原文“{a[:45]}”，现在“{b[:45]}”。请恢复原文或取得明确授权")
    if frozen: return must,ask
    try: L = load_json(task.path("改动.json"), "改动说明 改动.json")
    except Exception as e: return must + [str(e)], ask
    L = L if isinstance(L, list) else L.get("改动", []) if isinstance(L, dict) else []
    N = [(str(x.get("位置", "")), x) for x in L if isinstance(x, dict)]
    for k, a, b, r in D:
        hit = [x for p, x in N if p and (k in target(p,B) or k in target(p,blocks(doc.stu)) or k == p.replace("(", "（").replace(")", "）").replace("第", "").replace("问", "").replace("题", "").strip())]
        if not hit: must.append(f"{k} 改过了，改动.json 里没有说明"); continue
        x = hit[0]
        if not (x.get("原来") and x.get("现在")): must.append(f"改动.json 里 {k} 的原来、现在都要摘录短句")
        if len(str(x.get("原因", ""))) < 6: must.append(f"改动.json 里 {k} 没有写清原因")
        if x.get("原来") and T.norm(x["原来"]) not in T.norm(a): must.append(f"改动.json 里 {k} 的“原来”在原稿中找不到，照抄原稿")
        if x.get("现在") and T.norm(x["现在"]) not in T.norm(b): must.append(f"改动.json 里 {k} 的“现在”在新稿中找不到")
    return must, ask


def route_contract(task, doc):
    """把原题与新稿逐项相连。能核实摘录和结构时才勾选，原图不可解析则留人核。"""
    from . import evidence
    from readdoc import read
    src = next(iter(task.files("原稿.docx","原稿.md","原稿.txt","原稿.pdf")),None)
    if not src: return "未执行","请补充原题，不能把备选题写成原题修改稿"
    old = read(task.path(src))
    d = load_json(task.path("改动.json"))
    x = d.get("路线核对",{}) if isinstance(d,dict) else {}
    if not isinstance(x,dict) or not x: return "未通过","在改动.json 增加路线核对，填写原料、目标、原分值和已知"
    notes, manual = [], []
    req=task.get("原话","")+" "+" ".join(c["原话"] for c in task.get("约束",[]) if c.get("后加") and not c.get("撤销"))
    # 只在原题明确列出一组常规有机原料时核对全组，避免摘录一个词便漏掉另一种原料。
    original_student=T.Doc(task.path(src)).stu if src.endswith(".md") else re.split(r"(?m)^\s*#*\s*(?:参考答案|答案与|评分细则|解析)",old)[0]
    material_sets=re.findall(r"以([^，,。；\n]{2,55}?)(?:作[为]?|为)(?:唯一的?|仅有的?)?(?:有机)?原料",original_student)
    for field in ("原料","目标"):
        q = str(x.get(field,"")).strip()
        if q in ("见原图","见原稿图") and ("[图]" in old or T.IMG.search(old)):
            manual.append(field + "仅在原图出现"); continue
        if len(T.norm(q)) < 2 or T.norm(q) not in T.norm(old): return "未通过", field + "须逐字摘自原稿。只有图片时写“见原图”"
        if field=="原料":
            candidates=[group for group in material_sets if T.norm(q) in T.norm(group) and not re.search(r"\[图\]|![\[]|[或及]其|等|除|可选",group)]
            if len(candidates)==1:
                names=[n.strip() for n in re.split(r"和|与|、|以及|及",candidates[0]) if n.strip()]
                if len(names)>=2 and any(T.norm(n) not in T.norm(q) for n in names):
                    return "未通过","原题列出了多种有机原料，请完整摘录“"+candidates[0]+"”，不要遗漏共同反应物"
        if T.norm(q) not in T.norm(doc.stu):
            label="(?:原料|起始物)" if field=="原料" else "(?:目标|产物)"
            permission=re.search(rf"(?<![不未])(?:允许|同意|可以|可|请|要求)(?:把|将)?(?:更换|调整|改变|改用|替换|重新指定|换)?(?:有机)?{label}(?:改为|改成|换成|换为|可以变)?",req)
            if permission and (re.search("更换|调整|改变|改用|替换|指定|换|改为|改成|可以变",permission[0])):
                replacement=str(x.get("新"+field,"")).strip()
                if len(T.norm(replacement))<2 or T.norm(replacement) not in T.norm(doc.stu):
                    return "未通过",f"已授权调整{field}，请在路线核对中补录新{field}并与新稿核对"
                notes.append(f"{field}按授权由{q}改为{replacement}"); continue
            if T.IMG.search(doc.stu) and x.get("新"+field)=="见新图":
                manual.append(field+"改用结构图表示，请对照原题确认未改变"); continue
            return "未通过", f"新题面未保留{field}“{q}”。只改路线的主案不得擅换原料或目标，放宽条件另列备选"
        notes.append(q)
    if not isinstance(x.get("原分值"),int) or not 1 <= x["原分值"] <= 100: return "未通过","按原小问填整数原分值"
    spots = [k for c in task.get("约束",[]) if c["类"]=="只改" and not c.get("撤销") for k in str(c["值"]).split("、") if k=="末问" or "（" in k]
    if len(spots)==1:
        loc=target(spots[0],blocks(doc.stu))
        if len(loc)!=1: return "未通过","请核对指定小问"
        score=sum(r["score"] or 0 for r in doc.rows if (r["no"]+r["label"]).startswith(loc[0]))
        if score!=x["原分值"]: return "未通过", f"原分值 {x['原分值']} 分，新细则合计 {score:g} 分"
        before = blocks(old).get(loc[0],"")
        stated=re.search(r"[（(]\s*(\d+)\s*分\s*[）)]", before)
        if stated and int(stated.group(1))!=x["原分值"]: return "未通过","原分值与原题标注不符"
    K = x.get("已知")
    if not isinstance(K,list): return "未通过","已知写成列表，每项注明编号、原文、用在和理由"
    required = {v for m in re.findall(r"已知\s*[①-⑨、，和与及\s]+",req) for v in m if v in T.CIRC}
    if re.search("已知|题干信息",req) and not K: return "未通过","请交代题干信息用在何处，摘录题给原文"
    used=set()
    for c in K:
        if not isinstance(c,dict): return "未通过","已知列表每项要是对象"
        p, q, y = (str(c.get(k,"")).strip() for k in ("原文","用在","理由"))
        if p in ("见原图","见原稿图") and ("[图]" in old or T.IMG.search(old)):
            manual.append("已知"+str(c.get("编号",""))+"须对照原图")
        elif len(T.norm(p))<4 or T.norm(p) not in T.norm(old): return "未通过","已知的原文在老师原稿里找不到，请核对"
        if len(T.norm(q))<4 or not doc.has(q) or not evidence.valid(y): return "未通过","用在须引用新稿，理由须说明该信息如何限制选择"
        used.update(v for v in str(c.get("编号","")) if v in T.CIRC)
    if not required.issubset(used): return "未通过","尚未说明已知" + "、".join(sorted(required-used)) + "的用途"
    notes += [f"{x['原分值']} 分", f"已知 {len(K)} 条有摘录"]
    return ("待人工" if manual else "通过"), "，".join(notes+manual)
