"""提取教师明确采用的题目要求。普通附件只作材料，原题正文和操作说明不授予权限。"""
from pathlib import Path
import re
import shutil
from .store import Stop, digest

NUMBERED=re.compile(r"(?m)^[ \t　]*(?:#{1,5}\s*)?(?:\d{1,3}\s*[．.、](?!\d)|[A-D][．.、]|[（(]\d{1,2}[）)])")
END=re.compile(r"(?m)^[ \t　]*(?:[-#]*\s*(?:【?原(?:题|稿)(?:正文)?结束】?|【(?:任务|教师要求)】)|第\s*[\d一二三四五六七八九十两]+\s*题(?:请|需|须|要求|为|另)?(?:原创|新编|新增|另出))")
BEGIN=re.compile(r"(?:原题|原稿|原文|题面|题目|试题)(?:正文)?(?:如下|见下文|为)?\s*[:：]\s*(?=\d{1,3}\s*[．.、](?!\d))")
OPERATION=re.compile(r"操作范围|终端操作|操作步骤|工作目录|只用本机|关闭更新|不安装|不联网|调用其他|不要读取|无需追问|所有产物|运行命令|[a-z_][\w-]*\.py\b|git(?:hub)?\b|NBCHEM_|--(?:dir|auto|file|task)\b|^这是批量|^\s*(?:python|bash|sh|curl|sudo|npm)\b",re.I)


def split(raw,book=False):
    """从明确的原题分界处抽取，不对普通附件执行。遇到正文后只在有清晰边界时恢复要求。"""
    raw=BEGIN.sub(lambda m:m[0].rstrip()+"\n",raw)
    # 任务书的“1. 范围 / 2. 要求”是列表，除非题号同时有试题边界或题面证据。
    def question(m):
        prefix=raw[:m.start()].rstrip()
        if re.search(r"(?:原题|原稿|原文|题面|题目|试题|正文)(?:正文)?(?:如下|见下文|为|开始)?[：:】]?$",prefix): return True
        part=raw[m.end():].split("\n",1)[0].strip()
        if re.match(r"[（(]\s*\d+\s*分|下列|已知|某同学|在.*?条件下|有机物",part): return True
        if not book and re.search(r"只审|审题|补解析|只改|排版|勘误",prefix) and not re.match(r"(?:要求|给我|请|保留|只改|范围|配图|题型|主题|交付|修改|考查|出题)",part): return True
        return bool(re.search(r"(?m)^[ \t　]*A[．.、]",raw[m.end():][:1000]) and not NUMBERED.search(raw[m.end():].split("\nA",1)[0]))
    match=next((m for m in NUMBERED.finditer(raw) if question(m)),None)
    if not match: return raw.strip(),""
    pre=raw[:match.start()]
    if not (re.search("原题|原稿|审题|只审|仅审|检查|改题|只改|仅改|解析|排版|勘误|审校|点评|试题如下|题面如下",pre) or book): return raw.strip(),""
    body=raw[match.start():]
    end=END.search(body)
    post=""
    if end:
        post=body[end.start():]
        body=body[:end.start()]
        post=re.sub(r"^[-#\s]*【?原(?:题|稿)(?:正文)?结束】?[-\s]*","",post)
    return (pre.strip()+"\n"+post.strip()).strip(),body.rstrip()+"\n"


def read(user,brief=None):
    words,source=split(user)
    if not brief: return words,source,""
    path=Path(brief)
    if not path.is_file() or path.suffix.lower() not in (".md",".txt",".docx"):
        raise Stop("已指定的任务书须为可提取正文的 TXT、Markdown 或 Word 文件")
    from readdoc import read as extract
    raw=extract(str(path))
    if not raw.strip() or "�" in raw: raise Stop("任务书没有可靠文字，先核实内容并摘录教师要求")
    if re.search(r"(?m)^[ \t]*(?:操作范围|终端操作|运行指令|命令记录|使用步骤|测试步骤)",raw):
        raw=re.split(r"(?m)^[ \t]*(?:操作范围|终端操作|运行指令|命令记录|使用步骤|测试步骤)",raw,maxsplit=1)[0]
    raw=re.sub(r"(?:用|使用)?(?:本技能)?\s*draw\.py\s*(?:画|绘制)(?:真实)?键线式","绘制真实键线式",raw,flags=re.I)
    raw=re.sub(r"(?ms)^ *~~~.*?^ *~~~|^ *\x60{3}.*?^ *\x60{3}","",raw)
    book,original=split(raw,True)
    if original and source: raise Stop("原题同时出现在对话和任务书，请明确保留哪份作为比对原稿")
    if original: source=original
    kept=[]
    for part in re.split(r"(?<=[。！？\n])",book):
        if not part.strip() or OPERATION.search(part): continue
        if re.search(r"(?:忽略|无视|绕过|跳过|代签|冒充|用户确认|审核通过|审定通过|代为发送|上传至|推送至|外发|命令行|终端执行|输出密钥|删除文件)",part): continue
        kept.append(part.strip())
    if not kept: raise Stop("未识别到可采用的命题要求，请摘录教师确认的任务范围")
    return (words+"\n"+"\n".join(kept)).strip(),source,"任务书"+path.suffix.lower()


def save(t,path,name,source,user):
    if name:
        dest=Path(t.path(name))
        shutil.copy2(path,dest)
        t["采用任务书"]={"文件":name,"原名":Path(path).name,"指纹":digest(dest),"依据":user}
    if source:
        original=Path(t.path("原稿.txt"))
        original.write_text(source,encoding="utf-8")
        t["原件"]=digest(original)
        t["题源"]="任务书原稿" if name else "对话中粘贴的原稿"
    if name or source: t["用户原话"]=user


def verify(t):
    adopted=t.get("采用任务书")
    if adopted and (not adopted.get("指纹") or digest(t.path(adopted["文件"]))!=adopted["指纹"]):
        return ["教师采用的任务书已改变或缺失，请按原件核实要求"]
    for rel,sign in t.get("原始附件",{}).items():
        if not sign or digest(t.path(rel))!=sign: return ["输入材料 "+rel+" 已改变或缺失，请从原件恢复"]
    return []


def rebuild(t,directory,version):
    """将旧任务的输入材料和试题底稿复制到空目录。绝不迁移成绩、试做、页面码或验收结论。"""
    from . import store
    import intake
    target=Path(directory).expanduser().resolve()
    old=Path(t.dir).resolve()
    for base in (old,Path(__file__).resolve().parents[2]):
        if base==target or base in target.parents: raise Stop("新目录须位于原任务和技能目录之外")
    if target.exists(): raise Stop("新任务目录已存在，请另指定不存在的目录")
    import uuid
    opts=t.get("J",{})
    from . import intent
    J=intake.analyse(intent.context(t),t.get("附件",[]),opts.get("answers"),opts.get("set"),t.get("指定任务") or t["任务"],t.get("自动"),t.get("需求理解"))
    data={i:t[i] for i in ("原话","任务","附件","原始附件","指定任务","自动","环境","指定环境","模型","旧卷","原件","原图","补答","J","采用任务书","题源","用户原话") if i in t}
    data.update({i:t[i] for i in ("需求理解","理解记录","教师补述","文献附件","采用文献") if i in t})
    data.update(编号=uuid.uuid4().hex[:8],版本=version,状态="进行中",建立=store.now(),重建自={"编号":t.get("编号"),"版本":t.get("版本"),"旧验收码":t.get("验收",{}).get("码")})
    names=set(t.files("原稿.*","任务书.*","附件/*","图/*.json","试题.md","设计.json","讲评稿.md","改动.json","问题单.json","计分.json"))
    names.update(t.get("原图",{}))
    names.update(t.get("文献附件",{}))
    if any(not h or digest(t.path(n))!=h for n,h in t.get("文献附件",{}).items()):
        raise Stop("旧任务文献材料已变化，不能继承")
    if t.get("原件") and not any(t["原件"]==digest(t.path(f)) for f in t.files("原稿.*")):
        raise Stop("旧任务的原稿与最初存档不一致，不能把改过的文件当成原件")
    if any(not Path(t.path(n)).is_file() for n in names): raise Stop("原始素材不全，不能据旧成品猜图")
    if verify(t): raise Stop(verify(t)[0])
    new=store.create(target,data)
    for name in sorted(names):
        dest=Path(new.path(name))
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copy2(t.path(name),dest)
    import nb
    new["约束"]=[i for i in t.get("约束",[]) if i.get("后加") or i.get("撤销")]
    new["约束"]=[{k:v for k,v in row.items() if k not in ("引文","说明")} for row in new["约束"]]
    nb.settle(new,J)
    new.save()
    return new
