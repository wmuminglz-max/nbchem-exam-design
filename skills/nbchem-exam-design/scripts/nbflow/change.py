"""改题：没有点到的地方一字不动，改了的地方逐条说明。拿老师原稿和新稿逐问比对。"""
import os, re
from difflib import SequenceMatcher
from . import text as T
from .store import load_json, Stop, digest


def blocks(raw):
    """学生卷文字 → {位置: 文字}：题号、题干、各问、各选项。"""
    raw = re.split(T.KEY, raw)[0]; raw = re.sub(r"(?m)^%\w+.*$", "", raw); raw = re.sub(r"⟦\d+⟧", "▲", raw); out, cur, last = {}, "", None; no = ""
    for l in raw.split("\n"):
        m = T.ITEM.match(l)
        if m and (last is None or last < int(m.group(1)) <= last + 3): last = int(m.group(1)); no = str(last); cur = no + "题干"
        elif re.match(r"^\s*#*\s*(?:参考答案|答案|解析|评分细则)", l): cur = "答案部分"
        elif cur != "答案部分":
            s = T.SUB.match(l); o = re.match(r"^\s*([A-D])\s*[．.、]", l)
            if s: cur = f"{no}（{int(s.group(1))}）"
            elif o and "（" not in cur: cur = f"{no}{o.group(1)}项"
        out[cur or "题干"] = out.get(cur or "题干", "") + l + "\n"
    return out


def clean(s):
    # 先统一 Word 的 [图] 和 Markdown 图片，再处理句尾标点。图片数量与顺序另行核对。
    return T.norm(re.sub(r"▲|_{3,}|\[图\]", "", T.IMG.sub("", s)))


def target(spot, B):
    """台账里的位置 → 新旧稿的键。"""
    K = list(B); subs = [k for k in K if "（" in k]
    if spot == "末问": return subs[-1:]
    if spot.startswith("题") and spot[1:].isdigit(): return [k for k in K if re.match(rf"{spot[1:]}(?!\d)", k)]
    if spot in ("题干", "题面", "设问"): return [k for k in K if k.endswith("题干")] if spot != "设问" else subs
    return [k for k in K if k == spot or (not spot[:1].isdigit() and k.endswith(spot))]


def compare(old, new):
    A, B = blocks(old), blocks(new); out = []
    for k in list(dict.fromkeys(list(A) + list(B))):
        if k == "答案部分": continue
        a, b = clean(A.get(k, "")), clean(B.get(k, ""))
        if a != b: out.append((k, A.get(k, "").strip(), B.get(k, "").strip(), SequenceMatcher(None, a, b, autojunk=False).ratio()))
    return out


def gate(task, doc, need):
    from readdoc import read
    src = next(iter(task.files("原稿.docx", "原稿.md", "原稿.txt", "原稿.pdf")), None)
    if not src: return ["还没有原稿。把老师的原题存为 原稿.docx 或 原稿.md，放进任务文件夹，才能证明没有点到的地方没动"], []
    old = read(task.path(src)); must, ask = [], []
    if src.endswith(".md") and ("[[" in old or "%t{" in old): old = T.Doc(task.path(src)).stu
    D = compare(old, doc.stu); only = [s for c in task.get("约束", []) if c["类"] == "只改" and not c.get("撤销") for s in str(c["值"]).split("、")]; B = blocks(old); okay = {k for s in only for k in target(s, B)} | {k for s in only for k in target(s, blocks(doc.stu))}
    if not D: must.append("未识别到题面变化。仅重画图片时用配图任务。")
    for k in only:
        before = target(k,B)
        if not before: must.append(f"原稿未定位到 {k}，先核实题号和分问编号")
        if k.startswith("（") and len(before)>1: must.append(f"有多道题含 {k}，请写明具体题号")
    if task.get("原件") and digest(task.path(src))!=task.get("原件"): must.append("任务里的原稿已变动，请从老师原件恢复")
    for f, v in task.get("原图",{}).items():
        if digest(task.path(f))!=v: must.append(f"原图 {f} 有变化，应保留原图，给修改后的图另取名称")
    positions={}; cursor=0
    if src.endswith(".docx"):
        # 原图按文档中的实际使用顺序编号。相同数量的图片对调也属于改题。
        for k,v in B.items():
            indices=[]
            for _ in range(v.count("[图]")):
                cursor+=1
                indices.append(cursor)
            positions[k]=indices
    for k, v in B.items():
        if k=="答案部分" or k in okay or not only: continue
        curr=blocks(doc.stu).get(k,"")
        count = len(T.IMG.findall(v))+v.count("[图]")
        if count!=len(T.IMG.findall(curr))+curr.count("[图]"): must.append(f"{k} 的图片数发生变化，未要求修改此处")
        if count and src.endswith(".docx"):
            actual=[re.fullmatch(r"图/原图-(\d+)\.[^/]+",x[1]) for x in T.IMG.findall(curr)]
            if ([int(m.group(1)) for m in actual if m]!=positions.get(k,[]) or
                    any(value[1] not in task.get("原图",{}) for value in T.IMG.findall(curr))):
                must.append(f"{k} 请保持对应原图及顺序，不可调换或替代")
        if src.endswith(".md") and [x[1] for x in T.IMG.findall(v)]!=[x[1] for x in T.IMG.findall(curr)]: must.append(f"{k} 的图片引用发生了变化")
    if only:
        for k, a, b, r in D:
            if k not in okay: must.append(f"老师点名改 {'、'.join(only)}，{k} 也被动过：原文“{a[:28]}”，现在“{b[:28]}”。恢复原文；确实要连带改的，先问老师，同意后运行 add")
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
    from . import evidence, figures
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
