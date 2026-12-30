"""核对教师指定量。把题号、物质或实验标签、量纲和数值作为同一条记录。"""
import re
from pathlib import Path
from . import text as T
from .quantities import NUM, num

LOCK=r"数据.{0,6}(?:照用|按原|保持|照抄|不可|不得|不要|不许|不变|不能)|(?:用|采用|保留|按|依据|给定|使用|以下|原始|题给|固定)(?:下列|这些|所给|原始|我给的|教师给的|原题|原)?数据|(?:给定|固定|不得改动|不可改动|原样保留)(?:初始)?(?:浓度|体积|质量|温度|压强|投料量|物质的量)"
LABELS={"氯化钠":"NaCl","氢氧化钠":"NaOH","盐酸":"HCl","硝酸银":"AgNO3","硫酸":"H2SO4","硝酸":"HNO3","碳酸钠":"Na2CO3","碳酸氢钠":"NaHCO3","氯化钙":"CaCl2","氯化钾":"KCl","氢氧化钾":"KOH"}
TAG=re.compile(r"(?:[甲乙丙丁](?:醛|醇|烷|烯|炔|酸|苯|醚|腈|胺|酮|酯)|[甲乙丙丁](?!基|氧基)|(?:[A-Z][a-z]?\d*){2,}(?:\((?:[A-Z][a-z]?\d*)+\)\d*)*|(?<![A-Za-z])[A-DF-XZ](?![a-z])|"+"|".join(sorted(LABELS,key=len,reverse=True))+")")
LOCATION=re.compile(rf"第\s*({NUM})\s*题(?!型|图|共)")
OPTION=re.compile(r"^\s*(?:[A-DＡ-Ｄ][．.、)）]|[（(][A-DＡ-Ｄ][）)])")


def student_body(s):
    """教师区、答案占位和备选陈述均不能代替题给事实。"""
    out=[]
    in_options=False
    for row in s.splitlines():
        if OPTION.match(row): in_options=True
        if T.SUB.match(row) or T.ITEM.match(row): in_options=False
        if not in_options: out.append(re.split(r"\s+[A-D][．.、]",row)[0])
    return T.IMG.sub("",T.BLANK.sub("▲","\n".join(out)))


def records(source,no=""):
    from .science import quantities,norm
    at=no
    for line in source.splitlines():
        line=re.sub(r"^\s*(?:#+\s*)?\d{1,3}[．、.](?!\d)|^\s*\d{1,3}[．、]", "",line)
        parts=LOCATION.split(line)
        for i,text in enumerate(parts):
            if i%2:
                if not no: at=str(num(text))
                continue
            for phrase in re.split(r"[，,。;；!?！？]",text):
                vals=list(quantities(phrase))
                if not vals: continue
                s=norm(phrase)
                for token,_ in vals: s=s.replace(token,"※",1)
                tags=list(dict.fromkeys(LABELS.get(m[0],m[0]) for m in TAG.finditer(s) if m[0] not in ("pH","K","Pa")))
                ordered=len(tags)==len(vals)>1 and ("分别" in s or "依次" in s or re.search(r"※.+※",s))
                shared=len(tags)>1 and re.search(r"(?:均|各|每种)(?:为|取|有|含|是)?※",s)
                for pos,(spelling,value) in enumerate(vals):
                    targets=tags if shared or len(tags)==1 else [tags[pos]] if ordered else [""]
                    for who in targets: yield (at,who,spelling,value)


def inspect(t,doc):
    from . import checks,reading
    raw="\n".join([t.get("原话","")]+t.get("教师补述",[]))
    locked=t.get("需求",{}).get("固定数据",[])
    # “不要照用原始数据”与“原始数据不要改”方向相反。
    active=re.sub(r"(?:不要|不用|不必|无需|不能|不需|不要再|不允许|不得|禁止)(?:再|直接|原样)?(?:照用|使用|保留|照搬|照抄|依据|采用|用|按)(?:这些|这些给定的|以下|我给的|原始|原题|原卷|原|旧)?数据[^，,。；;！\n]*","",raw)
    enforced=bool(re.search(LOCK,active))
    if not locked and not enforced: return []
    sources=[]
    if enforced: sources.append(active)
    for quote in locked:
        # 引文在教师原话中可能不包括题号。只继承同一句内最近的题号。
        i=raw.find(quote)
        before=re.split(r"[。！？\n]",raw[:i])[-1] if i>=0 else ""
        anchors=LOCATION.findall(before)
        sources.append(("第"+anchors[-1]+"题" if anchors and not LOCATION.search(quote) else "")+quote)
    issues=[]
    if enforced and re.search("原题|原卷|附件|原稿",raw) and not t.get("独立预检") and hasattr(t,"files"):
        from readdoc import read
        for f in t.files("原稿.*","附件/*.txt","附件/*.docx","附件/*.md","附件/*.pdf"):
            if Path(f).suffix.lower() in (".txt",".md",".docx",".pdf"):
                contents=read(t.path(f))
                if f.lower().endswith(".md"): contents=checks._edition(contents)
                contents=re.split(r"(?m)^\s*#*\s*(?:参考答案|标准答案|试题解析|命题档案)",contents)[0]
                sources.append(student_body(reading.normalize(contents)))
    visible=[]
    for it in doc.items:
        s=student_body(checks._edition(it.text))
        visible.extend(records(s,it.no))
    if not doc.items: visible.extend(records(student_body(doc.stu)))
    targets=set()
    for s in dict.fromkeys(sources):
        rows=list(records(s))
        for at,who,token,value in rows:
            if (at,who,value) in targets: continue
            targets.add((at,who,value))
            matches=[r for r in visible if (not at or at==r[0]) and value==r[-1]]
            where=("第"+at+"题" if at else "")+who
            if not matches:
                issues.append(("退回",f"教师指定的{where} {token} 在对应题面无同量纲等值数据。选项和解析不能代替已知条件"))
            elif who and all(r[1]!=who for r in matches):
                if all(r[1] for r in matches) and any(r[1]==who and r[-1][0]==value[0] and (not at or at==r[0]) for r in visible):
                    issues.append(("退回",f"教师指定的{where} {token} 只出现在其他对象下。核对数值是否对调"))
                else:
                    issues.append(("待核",f"数值 {token} 可找到，但与{where}的对应关系未能确认。逐项对照原表"))
        if not rows and any(s.endswith(x) for x in locked):
            snippet=next(x for x in locked if s.endswith(x))
            if T.norm(snippet) not in T.norm(student_body(doc.stu)):
                issues.append(("退回","教师限定的原始数据片段在学生题面未找到 "+snippet[:42]))
    if not targets and not locked:
        issues.append(("待核","原始数据未能按单位提取，须对照原表、对象、条件和学生题面逐项复核"))
    return list(dict.fromkeys(issues))
