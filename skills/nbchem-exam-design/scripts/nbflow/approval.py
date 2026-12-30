"""流程验收、独立性声明、教师决定分列。只登记收到的明确指令，绝不代签或发送试卷。"""
from pathlib import Path
import os
import re

from .store import instructions, Stop, now, load_json, key, write_json

DECISIONS=("采用","退回","保留草稿")
SUMMARY="审定摘要.md"
PDF="审定摘要.pdf"


def formal(t):
    if t.get("任务") not in ("命题","专题","改题","组卷","文献改题","解析") or t.get("仅排版"): return False
    raw=t.get("原话","")+" "+" ".join(t.get("教师补述",[]))+" "+" ".join(x["原话"] for x in t.get("约束",[]) if x.get("后加") and not x.get("撤销"))
    raw=raw.replace("联合考试","联考")
    raw=re.sub(r"(?:不是|不用作|不用于|不作|不做|并非|不属于|无需|非)(?:正式)?(?:考试|月考|联考|模拟(?:考|卷)|期[中末](?:考试|卷|考)?|统考)|(?:期[中末]|月考|联考|模拟考)(?:前|后|风格|复习|题型|样式|备考)(?=.{0,9}(?:作业|练习|周练|题))","日常练习",raw)
    raw=re.sub(r"非正式(?:考试|发卷)?|不(?:用于|作|是|做)(?:正式考试|月考|联考|模拟考)|仿(?:照)?(?:月考|联考|模拟考)(?:题型|风格|样式)|模拟数据","",raw)
    actual=t.get("基础需求",{}).get("用途","")
    stated=bool(re.search(r"正式(?:考试|发卷|月考|用卷|卷|测验)|月考|联考|期[中末](?:考试|卷|考)?|模拟(?:考|卷)|正式模考|适应性考试|统一考试|统考",raw))
    if stated: return True
    if re.search(r"周练|练习|作业|非正式|模拟数据|只作|只供|诊断小卷|校本诊断",raw): return False
    return bool(re.search("月考|联考|期中|期末|选考模拟|正式考试|联合考试",actual))


def independence(t):
    checks=[("试做",v.get("作答人","")) for v in t.get("盲做",{}).values()]
    rec=t.get("逐题审查",{})
    if rec.get("记录",{}).get("核问"): checks.append(("逐问",rec["记录"]["核问"]["角色"]))
    if t.get("复核"): checks.append(("复核",t["复核"].get("复核人","")))
    if not checks: return "未记录独立复核"
    independent=[r for r in checks if r[1] in ("独立会话","教师")]
    if not independent: return "同一会话自查，未记录独立复核"
    actors="、".join(dict.fromkeys(x+"由"+y+"完成" for x,y in independent))
    source=t.get("复核",{}).get("来源","同源性未核")
    return actors+"（自报，"+source+"，无法据此证明跨模型）"+("，其余为自查" if len(independent)<len(checks) else "")


def label(t,code="",ready=False):
    if not formal(t): return "无需正式签发"
    decisions=t.get("审定历史",[])
    if not ready: return "有未决项，不可签发"
    if not decisions: return "待教师审定"
    last=decisions[-1]
    if last["版本码"]!=code: return "旧版决定已失效，待重新审定"
    if last["决定"]=="采用": return "教师已审定（"+last["审校人"]+"，据所录原话）"
    return "教师决定"+last["决定"]+"，不可发卷"


def _short(s,n=85):
    text=re.sub(r"\s+"," ",str(s)).replace("|","｜").replace("<","＜").replace(">","＞").strip()
    return text if len(text)<=n else text[:n-1]+"…"


def confirmed_goals(t):
    from . import trial
    try:
        rec=t["逐题审查"]
        result=trial._read(t,rec,"目标")["逐问"]
        if all(isinstance(row,dict) and all(row.get(n) for n in ("用途","最短解法","采分点","自推关系","可见条件原句")) for row in result.values()): return result
    except (Stop,ValueError,KeyError,TypeError,AttributeError,OSError): pass
    return {}


def _summary(t,k,ready,manual,left,failures):
    from . import gates,trial
    doc=gates.Ctx(t).doc
    need=t.get("需求",{})
    fields=["年级","范围","用途","难度"]
    if need.get("进度") not in ("以范围为界，不用后面的内容","按高三已学内容"):
        fields.insert(1,"进度")
    overview=" · ".join(_short(need[field],27) for field in fields if need.get(field))
    if doc: overview+=f" · {len(doc.items)} 题 · "+(f"共 {doc.total:g} 分" if doc.total else "总分待核")
    state="验收通过" if ready else "待人工" if manual and not left and not failures else "草稿"
    lines=[("范围与版本",overview or "见教师需求卡"),("程序核验",state+"。版本码 "+k),("独立复核",independence(t)),
           ("教师决定",label(t,k,ready)+"。只对应本版，不触发发送")]
    if t.get("审定历史") and t["审定历史"][-1]["版本码"]==k:
        last=t["审定历史"][-1]
        lines.append(("审定依据",_short(last["原话"],90)))
    if t.get("争议裁定"):
        loc=t["争议裁定"]
        lines.append(("局部裁定",_short("题位 "+"、".join(loc["题位"])+" 由"+loc["审校人"]+" 裁定（转录）。只对应所列版本，见核问记录",105)))
    pending=[]
    for g in left+manual:
        row=t.get("检查",{}).get(g,{})
        pending.append(g+" "+(row.get("应改") or [row.get("说明","未完成")])[0])
    pending+=list(failures)
    lines.append(("未决事项",_short("。".join(pending),150) if pending else "当前流程无未决项。独立性以填报为准，化学判断和适用性由审校人把关"))
    lines.append(("本版改动",_short(t.get("版本差异","首次建稿，原稿调整详见改动说明" if t.files("改动.json") else "首次建稿"),120)))
    rec=t.get("逐题审查",{})
    if rec.get("记录",{}).get("目标"):
        goals=confirmed_goals(t)
        weights=trial._points(doc) if doc else {}
        core=sorted(goals.items(),key=lambda pair:(pair[1]["用途"]=="基础",-weights.get(pair[0],0)))
        if core and not any(row.get("参照卷和题位") or row.get("参照") for _,row in core):
            lines.append(("真题参照","本版未指定逐问参照卷或题位，不能据此断定等值难度"))
        for n,row in core[:5]:
            ref=row.get("参照卷和题位") or row.get("参照")
            mark=f" · {weights[n]:g} 分" if weights.get(n) else ""
            pos=f"第 {n} 题" if n.isdigit() else n
            evidence=(_short(ref,26).rstrip("。；，")+"。" if ref else "")+row["用途"]+" · "
            route=_short(row["最短解法"],66).rstrip("。；，")
            lines.append((pos+mark,evidence+route+("" if route.endswith(("？","！","…")) else "。")+"采分看"+_short(row["采分点"],38)))
        if len(core)>5: lines.append(("其余题位",f"另 {len(core)-5} 个采分点见教师逐题记录及验收单"))
        scores=rec.get("分值核对",{})
        if any(scores.values()): lines.append(("分值与用时","，".join(x+" "+str(v)+(" 分钟" if x=="用时预估" else " 题位" if x=="对标题数" else " 分") for x,v in scores.items() if v)))
    lines.append(("使用范围","学生仅收本版学生文件。教师卷、核验记录、命题短测和内部说明仅供教师使用"))
    return lines


def _pdf(t,lines):
    try: import pymupdf as fitz
    except ImportError: return False
    doc=fitz.open()
    try:
        page=doc.new_page(width=595,height=842)
        # 内置中文字体将英文也排成全角，版本号和化学单位难以抄读。中西文分段量宽，保持数字、单位、版本码成组。
        def runs(s):
            return re.findall(r"[ -~]+|[^ -~]+",s)
        def width(s):
            return sum(fitz.get_text_length(piece,fontname="helv",fontsize=1) if piece.isascii()
                       else len(piece) for piece in runs(s))
        def write(x,y,s,size,color):
            for piece in runs(s):
                page.insert_text((x,y),piece,fontname="helv" if piece.isascii() else "china-s",fontsize=size,color=color)
                x+=width(piece)*size
        def wrap(value):
            parts=[]
            line=""
            for part in re.findall(r"\d+(?:\.\d+)? ?(?:mmol|mol|mL|kg|g|L)(?:/L)?|[0-9A-Za-z.+\-/%()]+|.",re.sub(r"\s+"," ",str(value))):
                if width(part)>36: part=_short(part,35)
                if line and (width(line+part)>38 or part in "（《“" and width(line)>36):
                    if part in "，。？！）》”、" and width(line+part)<=38.75:
                        line+=part
                        continue
                    parts.append(line.strip())
                    line=""
                line+=part
            if line.strip(): parts.append(line.strip())
            return parts or [""]
        dark=(.08,.18,.26)
        accent=(.02,.35,.36)
        write(40,49,"NBchem   /   教师用",10,accent)
        write(40,84,"化学试题审定摘要",22,dark)
        page.draw_line((40,100),(555,100),color=accent,width=1.3)
        rows=[]
        for title,value in lines:
            rows.append((title,wrap(value)))
        height=sum(len(p) for _,p in rows)
        pitch=min(16, (665-7*len(rows))/max(1,height))
        if pitch<10: return False
        size=min(10.6,pitch*.78)
        y=124
        for title,parts in rows:
            write(40,y,_short(title,14),min(size,9.7,96/max(1,width(_short(title,14)))),accent)
            for piece in parts:
                write(143,y,piece,size,dark)
                y+=pitch
            page.draw_line((40,y-5),(555,y-5),color=(.84,.9,.91),width=.45)
            y+=7
        write(40,813,"仅供教师审阅   /   对应验收单中的当前版本码",9,accent)
        path=Path(t.path(PDF))
        tmp=t.path(PDF+".tmp")
        doc.save(tmp,garbage=3,deflate=True)
        os.replace(tmp,path)
    finally: doc.close()
    return True


def summary(t,k,ready,manual,left,failures):
    if t.get("任务") not in ("命题","专题","改题","组卷","文献改题","解析") or t.get("仅排版"): return {}
    lines=_summary(t,k,ready,manual,left,failures)
    path=Path(t.path(SUMMARY))
    tmp=Path(t.path(SUMMARY+".tmp"))
    tmp.write_text("# 化学试题审定摘要\n\n"+"\n\n".join(f"**{a}**　{b}" for a,b in lines)+"\n",encoding="utf-8")
    tmp.replace(path)
    files=[SUMMARY]
    if _pdf(t,lines): files.append(PDF)
    elif Path(t.path(PDF)).exists(): Path(t.path(PDF)).rename(t.path(PDF+".旧"))
    return t.prints(files)


def _reworking(t):
    from . import calibration
    return t.get("任务")=="改题" and calibration.needed(t)


def scheme(t):
    """仅对教师明确要求选方案或看蓝图的任务开启。"""
    return t.get("需求",{}).get("选案")=="老师选定" and (t.get("任务") in ("命题","组卷","文献改题","专题") or _reworking(t))


def _scheme_id(t):
    d=load_json(t.path("设计.json"))
    return key(t["编号"],instructions(t),t.get("需求"),d.get("三案"),d.get("目标"),d.get("题"),d.get("选"),d.get("教材落点"))[:12]


def selected(t):
    if not scheme(t): return True
    d=load_json(t.path("设计.json"))
    return bool(t.get("选案决定",{}).get("版本")==_scheme_id(t) and d.get("选定")=="老师选定")


def chosen(quote):
    """只登记完整、直接且无歧义的选案原话，其他措辞请教师确认。"""
    if not isinstance(quote,str): return None
    s=re.sub(r"\s+","",quote).translate(str.maketrans("一二三ABCabc１２３ＡＢＣａｂｃ","123123123123123123"))
    s=re.sub(r"[。！!]$","",s)
    explicit=r"(?:(?:方案|蓝图|案)第?([123])号?|第?([123])(?:号|套|个)?(?:方案|案|蓝图)|第([123])套)"
    action=r"(?:我|本人)?(?:最后|最终)?(?:确认|决定|确定)?(?:换成|改选|选(?:择|定|用)?|同意|采用|确定|就用|就按|按|通过|确认|用|我的选择是)"
    # 题号后必须明说“方案”或“蓝图”，避免记录普通选项。
    m=re.fullmatch(r"第[0-9零〇四五六七八九十百两]+题"+action+explicit,s)
    if not m: m=re.fullmatch(r"(?:"+action+r")?(?:"+explicit+r"|([123]))",s)
    if not m: m=re.fullmatch(action+explicit+r"吧",s)
    if m: return int(next(x for x in m.groups() if x))
    return None


def selection(t,option,quote):
    if not scheme(t) or not t.files("设计.json"): raise Stop("没有待选择的三案或蓝图")
    d=load_json(t.path("设计.json"))
    if not isinstance(d.get("三案"),list) or len(d["三案"])<3 or option not in (1,2,3): raise Stop("请先完成三案，再登记教师选择")
    if chosen(quote)!=option:
        raise Stop("请原样记录教师明确选择第几案的回复，不得猜选")
    if not all(isinstance(row,dict) and all(str(row.get(k,"")).strip() for k in ("给什么","建立什么关系","得到什么")) for row in d["三案"][:3]):
        raise Stop("三案还没有写完整，不能登记选择")
    d["选定"]="老师选定"
    d["选"]=option
    write_json(t.path("设计.json"),d)
    t["选案决定"]={"版本":_scheme_id(t),"选":option,"原话":quote,"时间":now()}
    t.save()


def verify(t):
    chain=t.get("审定历史",[])
    complaints=[]
    if len(t.files("审定/*.json"))!=len(chain): complaints.append("审定记录数量不符")
    for i,record in enumerate(chain):
        p=t.path(f"审定/{i+1:03}.json")
        if not Path(p).is_file() or load_json(p)!=record or record.get("前序")!=key(chain[:i]): complaints.append("教师审定历史被改动")
    if key(chain)!=t.get("验收",{}).get("审定指纹",key([])): complaints.append("审定版本与验收单不符")
    return complaints


def check_decision(decision,by,code,quote):
    if not isinstance(by,str) or len(by.strip())<2 or len(by.strip())>60 or re.search("系统|自动|模型|同一会话|未知|待定|不详|我自己|助手|机器人|assistant|codex|chatgpt|^\\s*AI(?:\\s*代理)?\\s*$|[\\n\\r]",by,re.I):
        raise Stop("需记录教师或指定审校人，系统不能代签")
    words=re.sub(r"\s+","",str(quote or ""))
    if decision not in DECISIONS or not words or decision not in words or sum(v in words for v in DECISIONS)!=1:
        raise Stop("须明确登记一项教师决定")
    supplied=re.findall(r"(?<![0-9a-fA-F])[0-9a-fA-F]{16}(?![0-9a-fA-F])",words)
    if any(v.lower()!=code.lower() for v in supplied): raise Stop("审定原话提到另一版本码")
    # 整条回复必须是一项明确决定。只删除与当前版一致的完整版本标识。
    if code and re.fullmatch(r"[0-9a-fA-F]{16}",code):
        stamp=r"(?:版本码[：:]?)?"+re.escape(code)
        words=re.sub(r"^(?:"+stamp+r")[，,：:]?", "",words,flags=re.I)
        words=re.sub(r"(?:（"+stamp+r"）|\("+stamp+r"\)|[，,]?"+stamp+r")(?=[。！!]?$)", "",words,flags=re.I)
    words=re.sub(r"^(?:(?:审定意见|审定决定|审定结果)[：:]|我的决定是)","",words)
    if decision=="采用": words=re.sub(r"^(?:审定通过[，,]|(?:已)?核对完了[，,]请)","",words)
    words=re.sub(r"[。！!]$","",words)
    subject=r"(?:我|本人)?"
    edition=r"(?:本版整卷|本版全卷|本版|此版|这版|该版|这一版|本卷|此卷|整卷|全卷|这份试卷|这份卷子|本套试题|本次试卷|本份试卷)"
    assent=r"(?:确认|批准|决定|同意|通过|可以|予以|准予|审定|就)?(?:正式|直接)?"
    if decision=="采用":
        # 只容许附加存档请求，包含引述、否定、撤回、条件或局部指令的句子须再确认。
        valid=subject+r"(?:"+edition+r")?"+assent+r"采用(?:"+edition+r")?(?:[，,。]请?保留(?:本次|此次)?记录)?"
    elif decision=="退回":
        # 退回后常附有重查对象。限定到题位和审校动作，不把任意后缀当成决定。
        pos=r"(?:第?(?:[1-9][0-9]{0,2}|[一二三四五六七八九十百两零]+)(?:题|问)|全卷|整卷)"
        obj=r"(?:[A-D]项|[A-D]?选项|题干|题面|设问|答案|解析|图表|插图|配图|版式|单位|条件|数据|分值|计分|评分(?:细则|标准)?)"
        work=r"(?:重做|重排|复核|重新检查|检查|核对|重审|修改|重新命题|重新排版)(?:"+obj+r"(?:[、和与及]"+obj+r")*)?"
        valid=subject+r"(?:确认|同意|决定|请)?退回"+pos+r"(?:[、和]"+pos+r")*(?:[，,]请?"+work+r"(?:后再看|后再审)?)?"
    else:
        valid=subject+r"(?:"+edition+r")?(?:决定|同意|确认|请)?先?保留草稿"
    if not re.fullmatch(valid,words):
        raise Stop("须完整记录对本版的直接决定，请教师澄清引述、条件或不明确的内容")


def record(t,decision,by,code,quote):
    from . import report
    if not formal(t): raise Stop("日常任务不要求全卷签发")
    if not code or code!=t.get("验收",{}).get("码"): raise Stop("请按本版审定摘要核实版本码")
    check_decision(decision,by,code,quote)
    errors=report.audit(t)
    if errors or t["验收"].get("待人工") or t["验收"].get("草稿"): raise Stop("材料有变化或未决事项，不能登记签发。"+"。".join(errors[:2]))
    chain=t.setdefault("审定历史",[])
    if chain and all(chain[-1][k]==v for k,v in (("版本码",code),("决定",decision),("审校人",by.strip()),("原话",quote))):
        raise Stop("该决定已登记，无需重复")
    statement={"版本码":code,"决定":decision,"审校人":by.strip(),"原话":quote,"时间":now(),"前序":key(chain),
               "依据":"操作者转录的教师决定，离线无法认证签署人身份，不触发发送"}
    Path(t.path("审定")).mkdir(exist_ok=True)
    path=t.path(f"审定/{len(chain)+1:03}.json")
    if Path(path).exists(): raise Stop("已有同名历史，不覆盖")
    write_json(path,statement)
    chain.append(statement)
    report.write(t,t["检查"])
    if code!=t["验收"]["码"] or report.audit(t): raise Stop("登记后复算不符，需要重新核验，本版不可发卷")
    print(label(t,code,True)+"。未发送。")
