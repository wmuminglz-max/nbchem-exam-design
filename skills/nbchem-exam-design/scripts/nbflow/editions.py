"""师生两版分别登记用途、页数和交付内容。只从教师原话提取限制。"""
import re

from . import text as T
from .quantities import NUM, num
from .store import Stop

STUDENT, TEACHER = "学生版", "教师版"
BOTH = (STUDENT,TEACHER)
PAPERS = ("命题","组卷","专题","文献改题","改题","解析")
BOTH_WORDS = r"师生两?[版卷]|师生两份|两[版卷]|学生(?:版|卷)?[、和与及]教师[版卷]|教师(?:版|卷)?[、和与及]学生[版卷]"
SCOPE_SUFFIX=rf"(?=\s*(?:[：:]|至多|至少|最多|控制|不超|限|不限|(?:只|仅)(?:给|要|需|提供|保留|答案)|{NUM}\s*(?:页|面)))"
TARGET = re.compile(rf"(?P<both>{BOTH_WORDS})|(?P<teacher>教师(?:用|详解|解析)?[版卷]|老师[版卷]|教师用书|教师详解|教师稿|答案版|解析版|(?:教师|老师){SCOPE_SUFFIX})|(?P<student>学生[版卷稿]|学生用[版卷]|学生作业|课后作业|作业纸|练习卷|学案|(?:学生|作业){SCOPE_SUFFIX})")
LIMIT = re.compile(rf"(?<![第A-Za-z0-9])({NUM})\s*(?:个\s*)?(?:[Aa]4\s*(?:纸|的)?)?(?:版面|页面?|面(?!体|心|积|向|图|对角|角|上|下|内的原子))")
MAXIMUM = r"最多|至多|控制在|不多于|不超|别超|不(?:得|要|能|可以?|允许)超|上限|限于|限$|压到|压缩到|≤|<="
NO_LIMIT = r"(?:不限|不设上限|取消限制|不要求页数|按需(?:要)?(?:增页|排版|排)|自然分页|篇幅自由|自由增页|(?<!不)(?:可以|允许|可以适当|可)超(?:过|出))"
RETRACT = r"(?:不(?:用|必|需|需要|要|能|得|许|再|应|要求)|无需|未要求|取消|撤回)(?:再|也)?(?:限(?:制|定)?|压(?:到|成|缩)|控制|固定|按|沿用|设为|要求)"
ONLY_KEY = re.compile(r"(?:只|仅)(?:需|要|用|给我|给|出|写|留|保留|提供|交|列|附|做|含|有|放|印|排|带|需要|包含|显示|输出)*(?:一份)?(?:简明|简短|参考|标准)?答案(?:表|版|页)?(?!解析|与|和|及|、|加|跟)")
KEY_END = re.compile(r"(?m)^[ \t]*(?:#+\s*)?(?:命题档案|(?:试题|逐题|逐项)?解析|详细推导|讲评建议|易错分析|教材出处|命题依据|教师说明|补充说明)\s*.*$")
KEY_START = re.compile(r"(?m)^[ \t]*(?:#+\s*)?(?:[一二三四五六]、)?\s*(?:参考答案|标准答案|答案(?=与|及|[：:]|[ \t]*$))")


def constraints(text, purpose=""):
    """按分句与最近的版别绑定。教材页码、几何面数、历史作业及假设不形成限页。"""
    rows = {}
    current = None
    for clause in re.split(r"([，,。；;！!？?\n])",text):
        if len(clause)==1 and clause in "。；;！!？?\n":
            current = None
            continue
        raw = clause.strip()
        if not raw or raw in "，,": continue
        past=re.search(r"如果|假如|假设|比如|举例|是否|能否|可不可以|上次|原来|此前|之前|旧版|上一版|曾经|太多|太少|太长|太短",raw) and not re.search(r"改为|改成|这次|本次",raw)
        # 陈述旧稿的错误不能成为纠错任务的新要求。
        if re.search(r"自行(?:添加|增加|附加|设定)|误(?:加|设|读|限)|擅自|错误地|错把|不是我的要求",raw):
            continue
        items = list(TARGET.finditer(raw))
        sections = [(0,None)] + [(m.start(),m) for m in items]
        for i,(pos, target) in enumerate(sections):
            part = raw[pos:sections[i+1][0] if i+1<len(sections) else None]
            if not part: continue
            if target:
                current = BOTH if target["both"] else (TEACHER,) if target["teacher"] else (STUDENT,)
            if past: continue
            negate = re.search(r"(?:不要|不需要|不必|禁止|没有要求|未要求|不要求|不能|不允许|无需|不希望|取消|别)(?:给|把|将|让|要求)?$",raw[:pos])
            scopes = current or (STUDENT,)
            if i+1 < len(sections) and re.search(r"(?:页|面)(?:只|仅)?(?:是|指|针对|用于|限制|要求|给)$",part):
                next_role=sections[i+1][1]
                scopes=BOTH if next_role["both"] else (TEACHER,) if next_role["teacher"] else (STUDENT,)
            if TEACHER in scopes or not current and "答案" in part:
                if not negate and ONLY_KEY.search(part) and not re.search(r"(?:不|别|未|无需|除非)[^，,。]{0,7}(?:只|仅)",part):
                    rows[TEACHER,"教师内容"] = ("仅答案",raw)
                elif re.search(r"(?:完整|保留|附上|包含)(?:原题|原文|题干)|详解版|详细解析|不要只给答案|恢复详解",part):
                    rows[TEACHER,"教师内容"] = ("详解",raw)
            # 无标签的作业页数只属于学生。其他数字必须有明确排版上下文。
            unit = re.sub(r"\s","",part)
            unit = re.sub(r"[Aa]4(?:纸)?(?="+NUM+r"(?:页|面|版面))","",unit)
            if re.search(r"教材|原书|文献|课本|讲义第|参见|参照|读取|参考第|见第|每页|页码|第[零一二三四五六七八九十\d]+(?:页|面)",unit):
                continue
            if not current and not re.search(r"作业|学案|练习|试卷|限|页数|篇幅|版面|拼印|排成|控制在|A[34]|不超过|最多|以内|压到",purpose+part,re.I) and not LIMIT.fullmatch(unit):
                continue
            if re.search(r"题量|难度|题数|字数|时间|题型|分数|数量|行数|分值|题材|范围|内容",unit) and not (re.search("页|篇幅|版面|A3",unit,re.I) or LIMIT.search(unit)): continue
            if negate and not re.search(r"限|压|页数|篇幅",unit): continue
            if negate or re.search(RETRACT+"|"+NO_LIMIT,unit):
                for role in scopes: rows[role,"页数"] = (None, raw)
            elif not re.search(r"(?:不(?:要|是|用|必|再|要求|需要)|未要求|取消|撤回)(?:定为|限定为|限制在|限制为|压到|压成|限制)?"+NUM+r"(?:页|面)", unit):
                for m in LIMIT.finditer(unit):
                    n = num(m[1])
                    before, after = unit[:m.start()], unit[m.end():]
                    if not n or re.search(r"[\d一二两三四五六七八九十~—-]$|[\d一二两三四五六七八九十][至到]$|第$",before): continue
                    if re.match(r"(?:留白|空白|为例|纸张|左右|上下|[~至到—-])",after): continue
                    if re.search(r"(?:晶体|晶胞|几何|正|有|的|含|共有)$",before) and not "页" in m[0]: continue
                    op = "至多" if re.search(MAXIMUM,before) or re.match(r"(?:以|之)?内|以下|封顶",after) else (
                         "至少" if re.search("至少|不少于|不低于|≥|>=",before) or after.startswith("以上") else "恰好")
                    for role in scopes: rows[role,"页数"] = (dict(口径=op,页数=n),raw)
            if STUDENT in scopes and re.search("A3",unit,re.I) and re.search("双面|拼印|拼版",unit) and not re.search("不要|不用|不需|取消|无需",unit):
                rows[STUDENT,"拼版"] = ("A3双面",raw)
    result=[]
    for (role,k),(value,raw) in rows.items():
        row=dict(类=k,值=value,位置=role,原话=raw,核法="程序")
        if k=="拼版":
            count=re.search(rf"({NUM})\s*张\s*(?:横向)?\s*A3",raw,re.I)
            if count: row["张数"]=num(count[1])
            if re.search(r"第\s*[四4]\s*[面页]\s*(?:保持|要|须)?(?:留白|空白|留空)",text):
                row["第四面留白"]=True
        result.append(row)
    return result


def plan(fields, rows):
    use = fields.get("用途") or "试题"
    student = "课后作业" if re.search("作业|课后",use) else "课堂学案" if "学案" in use else use
    policy = {STUDENT:dict(用途=student,页数=None,内容="题目、必要提示与作答空间"),
              TEACHER:dict(用途="独立备课与讲评",页数=None,内容="详解")}
    if fields.get("仅排版"):
        for role in BOTH: policy[role]["内容"]="保留原稿"
    for item in rows:
        if item.get("撤销"): continue
        k, where = item["类"], item.get("位置")
        if where not in BOTH: continue
        if k=="页数":
            policy[where].pop("口径",None)
            policy[where].update(item["值"] or dict(页数=None))
            policy[where]["页数依据"]=item["原话"]
        elif k=="教师内容" and (not fields.get("仅排版") or item["值"]=="仅答案"):
            policy[TEACHER]["内容"]=item["值"]
        elif k=="拼版": policy[where]["拼版"]=item["值"]
    return policy


def record(text, fields, info=None, defaults=None):
    attrs={**(defaults or {}),**fields}
    rows=constraints(text,attrs.get("用途") or "")
    policy=plan(attrs,rows)
    # 模型整理的版式要求不能凭空给另一版添限页，也不能把详解缩为答案。
    info=info or {}
    for phrase in (info.get("版式要求"),info.get("交付"),*info.get("补充要求",[])):
        if not phrase: continue
        for row in constraints(phrase,attrs.get("用途") or ""):
            role, val = row["位置"], row["值"]
            if row["类"]=="页数" and val and any(policy[role].get(k)!=v for k,v in val.items()):
                raise Stop(f"{role}的页数或限页方式没有对应的教师原话，请分版核对")
            if row["类"]=="教师内容" and val=="仅答案" and policy[TEACHER]["内容"]!="仅答案":
                raise Stop("教师没有明确要求仅答案，保留完整原题与解析")
    fields["分版要求"]=policy


def mode(task):
    teacher=task.get("需求",{}).get("分版要求",{}).get(TEACHER,{})
    if teacher.get("内容")=="仅答案": return "answers"
    return "source" if task.get("仅排版") else "full"


def descriptions(fields):
    labels=[]
    for role, config in fields.get("分版要求",{}).items():
        if fields.get("排版版别") in BOTH and role!=fields["排版版别"]: continue
        length = (config["口径"]+" "+str(config["页数"])+" 页") if config["页数"] else "不限页"
        content = config["内容"]
        if content == "详解": content="完整原题与题图、答案、推导、易错分析、讲评建议、评分细则"
        if config["用途"]=="课堂学案" and content!="保留原稿": content="按课堂目标安排引导、探究与作答空间"
        labels.append(role+"　"+"，".join(filter(None,[config["用途"], length, config.get("拼版"), content])))
    return labels


def answers(text):
    """从已核验的完整底稿裁出答案。对照题号留答案图，去掉评分列和解析。"""
    import build_paper
    start = KEY_START.search(text)
    if not start: raise Stop("仅答案模式需在教师区标出「## 参考答案」，不得将原题误作答案")
    section = KEY_END.split(text[start.start():],maxsplit=1)[0]
    out = []
    short = False
    for i,line in enumerate(section.splitlines()):
        if not i:
            out.append("# 参考答案")
            if re.search(r"[:：].+",line): out.append(re.split("[:：]",line,maxsplit=1)[1])
            continue
        if line.strip().startswith("|"):
            cells = build_paper.cells(line)
            if len(cells)>=3 and "答案" in cells[1] and re.search("分|细则","".join(cells[2:])): short=True
            if re.match(r"题\s*号",cells[0]) and not "答案" in cells[1:2]: short=False
            if cells[0] in ("分值","分数","赋分"): continue
            if short: line="| "+" | ".join(cells[:2])+" |"
        else: short=False
        if re.match(r"^\s*(?:>\s*)?(?:评分|教材来源|命题依据|取材说明|等价列式|其他合理|合理答案|给分|每空|每题)",line): continue
        if re.search(r"(?:解析|推导|易错点|讲评建议|评分细则)[：:]",line):
            raise Stop("仅答案模式请把解析和评分单列在答案表后，避免把讲解误印进简答版")
        out.append(line)
    while out and out[-1].strip() in ("","---"): out.pop()
    if len(out)<2: raise Stop("仅答案模式找不到答案内容，请核实教师区")
    return "\n".join(out)


def teacher(doc,task):
    return answers(doc.tea) if mode(task)=="answers" else doc.tea


def pagination(task, rule, files):
    label, limit=rule["位置"],rule["值"]
    if not limit: return "通过",label+"按内容自然分页"
    pdf = original(files,label)
    if not pdf: return "未执行",f"缺少{label}实际 PDF，不能从源稿推断页数"
    try:
        import pymupdf
        with pymupdf.open(task.path(pdf)) as doc: actual=len(doc)
    except (ImportError,RuntimeError,OSError,ValueError): return "待人工",label+"无法读取实际页数"
    n, op = limit["页数"], limit["口径"]
    good = {"恰好":actual==n, "至多":actual<=n, "至少":actual>=n}[op]
    return ("通过" if good else "未通过"),f"{label}为 {actual} 页，要求{op} {n} 页"


def imposed(path):
    return str(path).endswith("-学生版-A3双面.pdf")


def _parts(text):
    """按题对照题面。答案表中再次出现题号、题图不能补偿原题缺失。"""
    parts = {"": ([], [])}
    current = ""
    for line in text.splitlines():
        s = line.strip()
        if KEY_START.match(s) or re.match(T.ANA,s) or re.match(T.ARC,s): break
        if not s or s==":::" or s.startswith(("%space","%id","%title","%intro","%secret","%subject","%note")): continue
        if s=="---":
            parts[current][1].append(None)
            continue
        match=T.ITEM.match(s)
        if match:
            current=match[1]
            parts.setdefault(current, ([],[]))
        elif s.startswith("#") and not T.SUB.match(s): continue
        if not current and not (T.SUB.match(s) or T.IMG.search(s) or s.startswith(("|",">","%mass"))): continue
        lines,pics=parts[current]
        for img in T.IMG.finditer(s):
            # 同一说明书导出的两张配图允许显示不同的设空状态。
            path=re.sub(r"-(?:教师|学生|答案)(?:版)?(?=\.[^./]+$)","",img[2])
            pics.append(path)
            if img[1] and ("$" in img[1] or "√" in img[1] or "\\(" in img[1]): lines.append(img[1])
        s=T.IMG.sub("",s).removeprefix(":::")
        if re.fullmatch(r"[-|:\s]*",s): continue
        s=re.sub(r"</?\w+>|\*\*|\s+", "",s)
        lines.append(s)
    return parts


def missing(student_text,teacher_text):
    """保留同一题的数据、分值、选项与图位，教师可在空内加答案、在题后加解析。"""
    a,b=_parts(student_text),_parts(teacher_text)
    errors=[]
    if len(a)>1 and list(a)!=list(b):
        errors.append("教师详解版的原题题号或顺序与学生版不一致。题干放在共享区，只有答题空间和学生专用分页才用 %s")
    for n,(lines,pics) in a.items():
        label=f"第 {n} 题" if n else "卷首材料"
        if n not in b:
            errors.append(f"教师详解版缺少{label}原题")
            continue
        text,figures=b[n]
        body="\n".join(text)
        pos=0
        for line in lines:
            for piece in re.split(r"⟦\d+⟧|▲|_{3,}",line):
                if not piece: continue
                i=body.find(piece,pos)
                if i<0:
                    errors.append(f"教师详解版{label}题干、数据、分值或图注不一致，请核对「{piece[:32]}」")
                    break
                pos=i+len(piece)
            else: continue
            break
        pos=0
        page=set()
        previous=set()
        for pic in pics:
            if pic is None:
                previous.update(page)
                page.clear()
                continue
            # 跨页为方便学生重读同一题的图，不要求教师版重复印。表内重复图仍逐张计。
            repeated=pic in previous and pic not in page
            page.add(pic)
            try: pos=figures.index(pic,pos)+1
            except ValueError:
                if not repeated:
                    errors.append(f"教师详解版{label}题图缺失或次序不同，请核对 {pic}")
                    break
    return errors


def check(task,doc):
    if mode(task)=="source":
        if any(c["类"]=="教师内容" and c["值"]=="详解" and not c.get("撤销") for c in task.get("约束",[])):
            return missing(doc.stu,doc.tea)
        return []
    errors=[]
    if mode(task)=="full": errors.extend(missing(doc.stu,doc.tea))
    else:
        try: answers(doc.tea)
        except Stop as exc: errors.append(str(exc))
    student=task.get("需求",{}).get("分版要求",{}).get(STUDENT,{})
    if student.get("用途")=="课后作业":
        for title in re.findall(r"(?m)^\s*(?:#+\s*|【|>\s*)?(例题讲解|例题解析|解题示范|详细推导|易错(?:分析|提醒|提示)|讲评建议|教学建议|课堂导入|课堂探究)(?=[】\s：:]|$)",doc.stu):
            if not re.search(r"(?:学生版|学生卷|作业)[^，。；\n]{0,12}(?<!不)(?:加入|附上|需要|保留|要有|包含|给出)"+title,task.get("原话","")):
                errors.append(f"课后作业学生版出现「{title}」，请移至教师区，学生只留必要提示与作答空间")
    return errors


def settings(task):
    policy=task.get("需求",{}).get("分版要求",{})
    return {"教师内容":mode(task),"学生拼版":policy.get(STUDENT,{}).get("拼版","")}


def handled(quote,rows):
    """已用页数、拼印成品或教师内容核验的单一指令，不再要求在试题中抄写指令。"""
    if not any(c["类"] in ("页数","拼版","教师内容") and c["原话"]==quote for c in rows): return False
    rest=TARGET.sub("",quote)
    rest=re.sub(MAXIMUM+"|"+NO_LIMIT+"|"+ONLY_KEY.pattern,"",rest)
    rest=re.sub(r"一张|[Aa][34]|"+NUM+r"|页数|页|面|版|个|全卷|篇幅|纸|要求|拼印|拼版|双|打印|印|控制|以内|之内|及以下|上限|详细解析|解析|详解|恢复|原题|原文|题干|题图|完整|保留|包含|附上|只给答案|按需|限定|限|恰好|正好|至少|用|要|做|在|占|都|仅|只|请|给|不|为|需|的|和|与|、|[:：\s]","",rest)
    return not rest


def original(files,role):
    return next((f for f in files if f.endswith(role+".pdf")),None) or next(
        (f for f in files if role in f and f.endswith(".pdf") and not imposed(f)),None)


def verify(task,rule,files):
    kind=rule["类"]
    if kind=="页数": return pagination(task,rule,files)
    if kind=="拼版":
        from . import impose
        src=original(files,STUDENT)
        ready=next((f for f in files if imposed(f)),None)
        if not src or not ready: return "未执行","还没有学生 A4 原卷与 A3 双面拼版"
        return impose.verify(task.path(src),task.path(ready),rule)
    if not any(f.endswith(TEACHER+".docx") for f in files): return "未执行","还没有教师版成品"
    settings_used=task.get("排版",{}).get("分版",{})
    if rule["值"]=="详解" and task.get("仅排版") and settings_used.get("教师内容")=="source":
        # 排版已有详解无需进入重新撰写流程。仍与原件逐字、逐图对照，防止丢失解析。
        from . import typeset
        doc=T.Doc(task.path("试题.md"))
        issues=typeset.compare(task,doc)+missing(doc.stu,doc.tea)
        if issues: return "未通过",issues[0]
        return "通过","教师卷逐题保留原稿已有内容与图序"
    if settings_used.get("教师内容")!=("answers" if rule["值"]=="仅答案" else "full"):
        return "未通过","教师版成品与明确要求的内容类型不符"
    return "通过","已按教师要求输出"+rule["值"]+"版"


def report(task):
    fields=task.get("需求",{})
    lines=descriptions(fields)
    files=task.get("排版",{}).get("成品",{})
    for i,line in enumerate(lines):
        role=line.split("　")[0]
        src=original(files,role)
        if not src: continue
        try:
            import pymupdf
            with pymupdf.open(task.path(src)) as doc: lines[i]+=f"。本次 PDF 实排 {len(doc)} 页"
        except (ImportError,RuntimeError,OSError,ValueError): lines[i]+="。未能读取 PDF 实际页数"
    return lines


def word_pair(student,teacher):
    """从最终两个 DOCX 重读原题，忽略布局空行和答案填充。图像字节及公式树另核。"""
    from readdoc import read
    def chunks(path):
        questions={}
        current=None
        for line in read(path).splitlines():
            line=line.strip()
            if KEY_START.match(line) or re.fullmatch(r"(?:试题|逐题)?解析|命题档案",line): break
            m=T.ITEM.match(line)
            if m:
                current=m[1]
                questions.setdefault(current,[])
            if current:
                s=re.sub(r"\[图\]|[|\s\u200b]|_{3,}","",line)
                if s: questions[current].append(s)
        return questions
    a,b=chunks(student),chunks(teacher)
    if list(a)!=list(b): return ["教师版 Word 缺少原题，或两版成品的题号顺序不同"]
    errors=[]
    for n,lines in a.items():
        body="".join(b[n])
        offset=0
        for part in (v for line in lines for v in line.split("▲")):
            if not part: continue
            # 允许加解说、答案图或提示，在相邻原题段之间插入文字。
            for token in re.split(r"(?<=[。，；！？])",part):
                if not token: continue
                pos=body.find(token,offset)
                if pos<0:
                    errors.append(f"第 {n} 题在师生 Word 中的原题或数据不一致，请核对「{token[:36]}」")
                    break
                offset=pos+len(token)
            else: continue
            break
    return errors
