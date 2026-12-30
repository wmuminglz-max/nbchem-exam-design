"""练习命题前实查高中教材。模型读上下文和图、写迁移理由。程序只核文件、引文和题位。"""
import hashlib
import os
from pathlib import Path
import re
import unicodedata

from . import calibration, intent
from .store import Stop, load_json, key, write_json

SHEET="教材依据.json"
PAGES="教材原页"
LESSON=r"小测|小考|小卷|测验|小测试|单元测|周测|周练|月练|日练|课[前中后]|作业|当堂|随堂|随练|练习|巩固题|训练题|限时练|分层练|课时练|过关测|检测题|课堂检测|达标测|自测|默写|堂测|一课一练|天天练"
VER=r"人教|苏教|鲁科|沪科|北师大|粤教|沪教|湘教"
TEXTS=("必修1","必修2","选择性必修1","选择性必修2","选择性必修3")


def flat(value):
    return re.sub(r"\s+","",unicodedata.normalize("NFKC",str(value)))


def version(value):
    m=re.search(VER,str(value))
    return m[0]+"版" if m else ""


def volumes(value):
    s=flat(value)
    result=[]
    for m in re.finditer(r"(选择性必修|选必|必修|选修)第?([一二三123])",s):
        name=("必修" if m[1]=="必修" else "选择性必修")+str("一二三123".index(m[2])%3+1)
        if name in TEXTS and name not in result: result.append(name)
    return result


def explicit(t):
    # 只看当前要交付的内容。原话里的课后作业也能兜住未填写用途的模型。
    info=t.get("需求理解") or {}
    raw="\n".join([t.get("原话",""),*t.get("教师补述",[])])
    raw=re.sub(r"(?:(?:不要|不做|不出|不作|不是|不用作|取消)[^。，,；;\n]{0,6}?|(?:上次的?|原来的?|去年的?|之前的?)[^。，,；;\n出编拟做改]{0,6}?)(?:课后作业|课堂练习|随堂练习|课后练习|"+LESSON+")","",raw)
    use=str(info.get("用途",""))
    anchor=info.get("依据",{}).get("用途")
    if use and anchor and anchor in raw:
        if not re.search(LESSON,use) and re.search(r"月考|期中|期末|联考|考试|模拟",anchor):
            return bool(info.get("教材考点"))
    return bool(re.search(LESSON,raw+" "+use) or info.get("教材考点"))


def required(t):
    if not calibration.needed(t) or intent.paused(t): return False
    use=str(t.get("需求",{}).get("用途",""))
    if explicit(t): return True
    # “帮我出几道题”还在等用户定用途，不能把暂定的课后练习当成教师要求。
    if t.get("状态")=="待回答": return False
    # 回顾旧作业的版式不改变本次考试用途，明确的练习任务仍须查书。
    if re.search(r"月考|期[中末]|联考|正式考试|高考模拟",use): return False
    return bool(re.search(LESSON,use))


def targets(t):
    """列出需要分别落实的考点。明确列举时给漏读提示，模型也可保留教师原句逐条登记。"""
    info=t.get("需求理解") or {}
    listed=info.get("教材考点",[])
    raw="\n".join([t.get("原话",""),*t.get("教师补述",[])])
    rows=re.findall(r"(?:^|[，,。；;：:\n、])\s*([一二三四五六七八九十])是\s*([^，,。；;！!？?\n]{2,90})",raw)
    if len(rows)>=2 and "".join(n for n,_ in rows)=="一二三四五六七八九十"[:len(rows)]:
        words=[s.strip() for _,s in rows]
        if not listed: return words
        if not t.get("教师补述"):
            # 清楚列出的考点即使漏写进语义卡也不得消失。
            return list(listed)+[x for x in words if not any(p in x or x in p for p in listed)]
    return list(listed)


def requested(t):
    need=t.get("需求",{})
    result=volumes(str(need.get("教材",""))+" "+str(need.get("范围","")))
    if not result and version(need.get("教材","")) in ("","人教版"):
        import intake
        names={v for pattern,title,v,_ in intake.TOPICS if v and (title==str(need.get("范围","")) or re.search(pattern,str(need.get("范围",""))))}
        if len(names)==1: result=volumes(names.pop())
    return result


def catalog(t):
    """只看教师提供的材料和明确约定的教材库，文件名仅供定位。"""
    import textbook
    found=[]
    for p in t.files("原稿.*","附件/*"):
        name=Path(p).name
        if p.startswith("原稿") and t.get("附件"): name=t["附件"][0]
        if re.search(r"\.(?:pdf|png|jpe?g)$",name,re.I):
            found.append((name,t.path(p)))
    for f in textbook.pdfs(t.path("教材"))+textbook.library(t.dir):
        if os.path.isfile(f) and not textbook.uni(f):
            found.append((Path(f).name,os.path.abspath(f)))
    return list(dict.fromkeys(found))


def available(t,books=None):
    """目录有题库、旧卷或其他版本时继续提醒，未标名的原页由 Agent 先查看。"""
    need=set(requested(t))
    pub=version(t.get("需求",{}).get("教材"))
    for name,path in catalog(t) if books is None else books:
        if re.search(r"答案|解析|模拟卷|旧卷|试卷|练习册|作业|教辅|题集|高三资料|讲义|测试卷|笔记|教案",name): continue
        if pub and version(name) and version(name)!=pub: continue
        book=set(volumes(name))
        if book and need and need.isdisjoint(book): continue
        return True
    return False


def guidance(t, detail=False):
    books=catalog(t)
    need=t.get("需求",{})
    pub=version(need.get("教材")) or str(need.get("教材") or "所用版本")
    want=requested(t)
    # 文件名只能用于初筛。没有确认的版本不得当作已核教材。
    by_name={v for name,_ in books if version(name) in ("",pub) for v in volumes(name)}
    hint=["小测、作业和练习须先查教材原页。先确认教师的教材版本，再逐个考点读上下文和图。"]
    if targets(t): hint.append("逐项核对　"+" / ".join(targets(t)))
    if books:
        hint.append("找到 "+str(len(books))+" 个候选文件。请先识别封面，附件不能自动当成教材。")
        if detail: hint.extend("  "+name+"　"+path for name,path in books)
    if not books or set(want)-by_name or len(by_name)<len(TEXTS):
        if by_name: hint.append("按文件名初筛已有 "+"、".join(v for v in TEXTS if v in by_name)+"，勿重复索要。")
        missing=[v for v in want if v not in by_name]
        focus="本次先发"+"、".join(missing)+"或相关原页即可。" if missing else "本次也可先发相关册或对应原页。"
        hint.append(("未发现教材时直接向教师建议" if not books else "先看候选文件，确实缺书时向教师建议")+
            "“建议您发送正在使用的全套高中化学教材（必修两册、选择性必修三册），方便后续按同一版本出题。"+
            ("已发过的不用重复，补齐缺册即可。" if books else "")+focus+"”")
    hint.append("当前教材要求　"+pub+"。有本次所需原页即可继续，不等集齐全套。无可核教材时保留需求和计划，等教师补充，不用摘要、教辅或记忆代替。")
    return "\n".join(hint)


def _row(topic):
    return {"考点":topic,"原页":[],"教材讲到":"","题中落实":"","题位":{}}


def prepare(t):
    if not t.files(SHEET):
        write_json(t.path(SHEET),{"逐点核对":[_row(x) for x in targets(t) or [""]]})
    return t.path(SHEET)


def _book(text,guess):
    s=flat(text)
    pub="人教版" if "人民教育出版社" in s else version(s)
    title=volumes(s) if ("化学" in s and "教科书" in s) else []
    if not title and "教科书" in s:
        title=[k for k,v in zip(TEXTS[2:],("化学反应原理","物质结构与性质","有机化学基础")) if v in s]
    if pub and version(guess) and version(guess)!=pub: raise Stop("填写的出版社与教材版权页不符")
    if title and volumes(guess) and title[0] not in volumes(guess): raise Stop("填写的册次与书名页不符")
    if pub and title: return pub+title[0],True
    if not guess or len(flat(guess))<4: raise Stop("无法从封面确定版本和册次，请核对原书后用 --book 写明版本、册名")
    return guess.strip(),False


def _read(file,a):
    import textbook
    try: import pymupdf as fitz
    except ImportError: import fitz
    page=a.page if a.page is not None else a.pdf_page
    if type(page)!=int or page<1: raise Stop("请用 --page 指定印刷页，或用 --pdf-page 指定从 1 开始的文件页")
    image=file.suffix.lower() in (".png",".jpg",".jpeg")
    offset=None
    sections=[]
    if not image:
        _,_,offset,sections=textbook.book(str(file))
    if a.page is not None and offset is None: raise Stop("印刷页码未能校准。请看原件，改用 --pdf-page 指定文件页，单图用 1")
    i=page+offset if a.page is not None else page-1
    with fitz.open(str(file)) as doc:
        if not 0<=i<len(doc): raise Stop("指定页不在这份教材内")
        front="".join(doc[j].get_text() for j in range(min(len(doc),4))) if not image else ""
        book,known=_book(front,a.book or "")
        # 重新从指定文件读原页，缓存、侧载 OCR 和相邻页不能充当逐字校验。
        text=flat(doc[i].get_text()) if not image else ""
        if len(flat(a.quote))<6 or len(flat(a.quote))>60: raise Stop("摘录原页连续的 6 至 60 个字，保留能定位的上下文")
        method="原页文字"
        if flat(a.quote) not in text:
            if len(text)>=32: raise Stop("这句在指定原页找不到，核对册次、页号和文字，图示请取同页题注")
            if not a.figure or len(flat(a.figure))<8: raise Stop("扫描页需实际打开，用 --figure 记下位置和可见细节，留待人工核图")
            method="图像转录待核"
        printed=i-offset if offset is not None and i-offset>0 else None
        loc=" ".join(z for z in textbook.where(sections,printed) if z) if printed else ""
        if not loc and not (a.location and len(flat(a.location))>=4): raise Stop("目录未定位，须用 --location 记录章、节或栏目")
        if a.location and loc:
            for unit in ("章","节"):
                seq=[re.search(r"第([一二三四五六七八九123456789])"+unit,flat(v)) for v in (a.location,loc)]
                if all(seq) and len({"一二三四五六七八九123456789".index(v[1])%9 for v in seq})>1:
                    raise Stop("填写的章、节与该原页目录不一致，请核对")
        return dict(册次=book,定位=" ".join(z for z in (loc,a.location) if z).strip(),
                    印刷页=printed,文件页=i+1,摘录=a.quote.strip(),读图=(a.figure or "").strip(),
                    方式=method,封面="已定位" if known else "据所供原页标注")


def validate_source(t,row):
    pub=version(t.get("需求",{}).get("教材",""))
    if pub and not version(row["册次"])==pub: raise Stop("教材版本不符。教师用"+pub+"，请勿以其他版本替代")
    if "大学" in row["册次"]: raise Stop("请先查高中教材，大学参考书不能替代高中原页")
    return row


def command(t,a):
    if not required(t): raise Stop("当前任务无练习命题步骤，可用 textbook.py 单独查书")
    if not a.file:
        print(guidance(t,True))
        for ref,row in t.get(PAGES,{}).items(): print(ref,locate(row),row["摘录"])
        return 0
    file=Path(a.file).expanduser()
    if not file.is_file() or file.suffix.lower() not in (".pdf",".png",".jpg",".jpeg"): raise Stop("请提供所用高中教材 PDF 或原页图像")
    if not a.quote: raise Stop("须用 --quote 摘录原页的一段短句")
    try:
        row=validate_source(t,_read(file,a))
        row["书指纹"]=hashlib.sha256(file.read_bytes()).hexdigest()
    except (ValueError,OSError,RuntimeError,ImportError) as e:
        raise Stop("无法读取原页，请检查文件、加密状态与 PyMuPDF 安装。"+str(e)[:90])
    row["校验"]=key(t.get("编号"),row)
    pages=t.setdefault(PAGES,{})
    name=next((k for k,v in pages.items() if v==row),"T"+str(len(pages)+1))
    pages[name]=row
    prepare(t)
    t.save()
    print(name+"　"+locate(row)+"　"+row["方式"]+"。在教材依据.json 按考点填入编号，说明教材边界、学生如何用到它。")
    return 0


def locate(row):
    label="印刷页 "+str(row["印刷页"]) if row["印刷页"] else "文件页 "+str(row["文件页"])
    return " ".join((row["册次"],row["定位"],label))


def _note(x,n=6):
    return (isinstance(x,str) and len(flat(x))>=n and
            not re.search(r"待填|待核实|待补充|^待定$|^占位(?:符|文字|内容)?$|TODO|<[^>]*(?:填写|待补)[^>]*>|^…+$|^(?:照搬教材|略去|同上|参考教材即可|教材中有说明|根据教材出题)[。！]*$",x,re.I))


def validate(t,doc=None):
    pages=t.get(PAGES,{})
    if not isinstance(pages,dict) or not pages: raise Stop("还没有查到可核对的教材原页，请先用 textbook 登记。")
    for ref,row in pages.items():
        if not isinstance(row,dict) or row.get("校验")!=key(t.get("编号"),{k:v for k,v in row.items() if k!="校验"}):
            raise Stop("教材原页 "+ref+" 记录有变，请重新从原件登记")
        validate_source(t,row)
    sheet=load_json(t.path(SHEET))
    rows=sheet.get("逐点核对") if isinstance(sheet,dict) else None
    if not isinstance(rows,list) or not rows or not all(isinstance(x,dict) for x in rows):
        raise Stop("教材依据.json 应在“逐点核对”下按考点列出依据")
    missing=[s for s in targets(t) if not any(flat(s)==flat(x.get("考点","")) for x in rows)]
    if missing: raise Stop("漏核教师指定考点　"+"、".join(missing))
    located=set()
    used=set()
    seen=set()
    review=[]
    for i,row in enumerate(rows,1):
        topic=row.get("考点")
        at="教材依据第 "+str(i)+" 条"
        refs=row.get("原页")
        if not _note(topic,1): raise Stop(at+" 需写明具体考点")
        if not isinstance(refs,list) or not refs or any(not isinstance(r,str) or r not in pages for r in refs):
            raise Stop(at+" 的原页编号没有登记，请从 textbook 输出中选择")
        base,transfer=row.get("教材讲到"),row.get("题中落实")
        if not _note(base,8) or not _note(transfer,8) or flat(base)==flat(transfer):
            raise Stop(at+" 要分别说明教材讲到哪里、本题要求学生完成哪一步")
        if (flat(base),flat(transfer)) in seen: raise Stop(at+" 与其他考点照抄同一说明，请写出各自的推理")
        seen.add((flat(base),flat(transfer)))
        for r in refs:
            used.add(r)
            rec=pages[r]
            if rec["方式"]!="原页文字": review.append(r+" 扫描图的转录和图意请教师核对")
            if rec["封面"]!="已定位": review.append(r+" 节选未含可识别的书名页，版本请教师核对")
        if doc is None: continue
        q=row.get("题位")
        if not isinstance(q,dict) or not q: raise Stop(at+" 尚未绑定题号与学生可见原句")
        for no,phrase in q.items():
            item=doc.item(no)
            if not item: raise Stop(at+" 找不到第 "+str(no)+" 题")
            from . import text as T
            shown=T.IMG.sub("",T.BLANK.sub(" ",item.text))
            if not _note(phrase,4) or flat(phrase) not in flat(shown):
                raise Stop(at+" 的引文无法在第 "+str(no)+" 题学生可见部分定位，请核对题面和原页")
            located.add(str(no))
    need=set(requested(t))
    have=set(v for r in used for v in volumes(pages[r]["册次"]))
    if need-have: raise Stop("核对的原页未覆盖要求的教材册次　"+"、".join(sorted(need-have)))
    if doc is not None and t.files("设计.json"):
        design=load_json(t.path("设计.json"))
        point=str(design.get("教材落点","")) if isinstance(design,dict) else ""
        if version(point) and not any(version(pages[r]["册次"])==version(point) for r in used):
            raise Stop("设计卡的教材版本与实际查阅的原页不符，请核对")
        if set(volumes(point))-have: raise Stop("设计卡另列了尚未核过的教材分册，请补原页或纠正教材落点")
    if doc is not None:
        left=[item.no for item in doc.items if item.no not in located]
        if not located or left: raise Stop("题面还有题目未落实教材依据　"+"、".join(left))
    return rows,used,sorted(set(review))


def gate(t,doc):
    from . import gates
    if doc is None:
        validate(t)
        return gates.NOT,"已查教材，出题后还要对照学生卷",["还没有用学生卷逐题核对教材依据"],[]
    rows,used,review=validate(t,doc)
    return (gates.MAN if review else gates.OK,
            f"已登记 {len(used)} 条原页依据，核对 {len(rows)} 个考点与 {len(doc.items)} 道题的位置。语义由审题者判断",
            [],review)


def pending(t):
    if not required(t): return ""
    prepare(t)
    try:
        validate(t)
    except Stop as e:
        return str(e)
    return ""


def summary(t,cell):
    rows=load_json(t.path(SHEET))["逐点核对"]
    lines=["## 教材核对","","| 要求 | 实查位置 | 教材讲到 | 题中落实 | 题号 |","|---|---|---|---|---|"]
    for row in rows:
        locations="、".join(dict.fromkeys(locate(t[PAGES][r]) for r in row["原页"]))
        lines.append("| "+" | ".join(cell(x) for x in (row["考点"],locations,row["教材讲到"],row["题中落实"],"、".join(row["题位"])))+" |")
    return lines+["","原页记录由命题者查阅时生成。复算核对登记记录和学生题面，不会重新打开教师电脑中的原书。",""]


def question(i,row):
    return ("第 "+str(i)+" 个考点 "+row["考点"]+"，对应第 "+"、".join(row["题位"])+" 题。"
            "重新看原页 "+"、".join(row["原页"])+" 与学生题面。用双引号引用已登记的学生原句，"
            "写出原页编号，分别写 教材支持=能据原书认定的关系，学生判断=仍需完成的推理。"
            "辨明例题、待判选项与教材结论。迁移关系交代由哪些条件推出，勿把新增条件说成原书结论。")


def fingerprint(t):
    if required(t):
        from .store import digest
        return key(t.get(PAGES),digest(t.path(SHEET)))


def check_review(t,n,proof,quotes):
    rows=load_json(t.path(SHEET))["逐点核对"]
    i=int(n[1:])-1
    if not 0<=i<len(rows): return [n+" 应按新的教材核对表重新复核"]
    row=rows[i]
    errors=[]
    if not all(re.search(r"(?<![A-Za-z0-9])"+re.escape(r)+r"(?!\d)",proof) for r in row["原页"]):
        errors.append(n+" 请在引文外写全本考点对应的教材原页编号")
    if not any(flat(x) in flat(y) for x in row["题位"].values() for y in quotes):
        errors.append(n+" 请引出本考点登记的学生题面原句")
    details=[re.search(label+r"\s*[=＝：:]\s*([^；;\n]+)",proof) for label in ("教材支持","学生判断")]
    if any(not m or not _note(m[1],7) for m in details) or flat(details[0][1])==flat(details[1][1]):
        errors.append(n+" 请分清教材直接支持的内容和留给学生的判断")
    return errors


def ask(t):
    if not required(t) or t.get(PAGES) or available(t): return []
    pub=version(t.get("需求",{}).get("教材",""))
    focus="、".join(requested(t)) or "本次相关分册"
    specified=pub if pub and ("教材" in (t.get("需求理解") or {}) or pub[:2] in t.get("原话","")) else ""
    text="建议您发来正在使用的全套高中化学教材（必修两册、选择性必修三册），后续作业和小测就能按同一版本查阅。"
    if catalog(t): text+="已提供的同版教材不用重发。"
    text+="方便先发"+specified+focus+"或本次相关原页吗？也可以告诉我教材文件夹在哪。"
    return [{"header":"教材原页","question":text,"options":[],"multiSelect":False,"free":True}]
