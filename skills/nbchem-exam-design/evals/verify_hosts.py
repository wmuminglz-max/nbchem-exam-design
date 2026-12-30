"""在临时目录执行三端安装与续做测试。需要支持绘图、Word 和 PDF 的本地环境。"""
import json,shutil,subprocess,sys,os,hashlib,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/"strength"))
import replay

def main_test():
    root=Path(__file__).resolve().parents[1]
    if not __debug__: sys.exit("请勿以 -O 运行验证脚本")
    temp=tempfile.TemporaryDirectory(prefix="nbchem-hosts-")
    target=Path(temp.name)/"试运行"
    base=target/"模拟用户 中文路径"
    target.mkdir(parents=True,exist_ok=False)
    script=root/"scripts/install.py"
    main=sys.executable
    env=os.environ.copy()
    for k in ("CLAUDECODE","CODEX_THREAD_ID","CODEBUDDY_SESSION_ID","WORKBUDDY_SESSION_ID","NBCHEM_HOST","NBCHEM_HOP","NBCHEM_PYTHON"):
        env.pop(k,None)
    env["PYTHONDONTWRITEBYTECODE"]="1"
    env["NBCHEM_OFFLINE"]="1"
    env["NBCHEM_TEXTBOOKS"]=str(target/"未提供教材")
    env["NBCHEM_UPDATE_CHECK"]="0"  # 隔离测试不联网，不碰实际版本缓存
    def load(p):return json.loads(p.read_text(encoding="utf-8"))
    def filemap(path):
        return {a.relative_to(path).as_posix():hashlib.sha256(a.read_bytes()).hexdigest()
                for a in path.rglob("*") if a.is_file() and not (set(a.parts)&{"__pycache__",".git",".DS_Store","Thumbs.db"}) and not a.name.startswith("._") and a.suffix!=".pyc"}
    def run(f,*args,want=0):
        r=subprocess.run([main,"-B",str(f),*map(str,args)],cwd=target,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding="utf-8",errors="replace",env=env,timeout=180)
        if r.returncode!=want or "Traceback" in r.stdout:
            print(f.name,args[:2],r.returncode,"EXPECTED",want,r.stdout[-1900:])
            raise RuntimeError("执行与预期不符")
        return r.stdout
    def note(s): print(s,flush=True)
    source=filemap(root)
    run(script,"--base",base)
    assert not base.exists()
    note("预览不写入。")
    run(script,"--base",base,"--apply")
    first=filemap(base)
    answer=run(script,"--base",base,"--apply")
    assert "无需写入" in answer and first==filemap(base)
    note("三目录首次安装成功。重复安装未改动文件。")
    projects={"WorkBuddy":".workbuddy","Claude Code":".claude","Codex":".agents"}
    entry={}
    for h,d in projects.items():
        pkg=base/d/"skills"/"nbchem-exam-design"
        assert filemap(pkg)==source
        f=entry[h]=pkg/"scripts/nb.py"
        output=run(f,"doctor")
        assert h in output
        smp=pkg/"evals/验收样题/第18题"
        assert "复算记录一致" in run(f,"audit","--dir",smp)
        assert "仅供查看" in run(f,"next","--dir",smp,want=2)
        assert filemap(pkg)==source
        note(h+"　目录识别正确，源码相同，样题 audit 返回 0，内置原件保持只读。")
    sm=root/"evals/验收样题/第18题"
    task=load(sm/"任务.json")
    draft=target/"跨端 18题"
    wb,cl,cx=entry.values()
    def v():return load(draft/"任务.json")
    def step(f,*a,want=1):
        r=run(f,*a,"--dir",draft,want=want)
        if a[0]!="start":
            assert v()["编号"]==firstid and v()["原话"]==task["原话"]
        return r
    step(wb,"start",task["原话"],"--auto",want=0)
    firstid=v()["编号"]
    assert len(v()["约束"])==len(task["约束"]) and v()["环境"]=="WorkBuddy"
    msg=step(wb,"next",want=3)
    assert "全套" in msg and not (draft/"试题.md").exists()
    assert "全套" in step(wb,"ask",want=0)
    # 用实际登记过的短句合成临时测试页，只验证读书步骤，不复制原书，也不继承其他任务的登记号。
    try: import pymupdf as fitz
    except ImportError: import fitz
    fixture=target/"跨端教材接口测试.pdf"
    with fitz.open() as pdf:
        for key,rec in task["教材原页"].items():
            pg=pdf.new_page()
            pg.insert_text((22,48),"测试节选 普通高中教科书 化学 选择性必修3 人民教育出版社",fontname="china-s")
            pg.insert_text((22,95),rec["摘录"],fontname="china-s")
        pdf.save(fixture)
    for i,(key,rec) in enumerate(task["教材原页"].items(),1):
        msg=step(wb,"textbook","--file",fixture,"--pdf-page",i,"--quote",rec["摘录"],
                 "--location",rec["定位"],want=0)
        assert key+"　" in msg and "原页文字" in msg
    shutil.copyfile(sm/"教材依据.json",draft/"教材依据.json")
    assert v()["教材原页"]["T1"]["校验"]!=task["教材原页"]["T1"]["校验"]
    note("缺书时提示教师提供全套并暂停。以临时节选测试页模拟补书，六处重新登记后继续。")
    step(wb,"next")
    def save(p,o):p.write_text(json.dumps(o,ensure_ascii=False,indent=1),encoding="utf-8")
    def reproduce(name):
        src=load(next((sm/"逐题").glob("*-"+name+".json")))
        out=next((draft/"逐题").glob("*-"+name+".json"))
        d=load(out)
        if "试作" in name:
            for key,item in d["题"].items(): item["填写"]=src["题"][key]["填写"]
        else:
            for role in ("作答人","复核人"):
                if role in d: d[role]="同一会话"
            for key,item in d["逐问"].items():
                item.update({k:v for k,v in src["逐问"][key].items() if k!="题面"})
        d["提交"]=True
        save(out,d)
    q1=next((draft/"短测").glob("*-首答.json"))
    saved=q1.read_bytes()
    step(wb,"next")
    assert q1.read_bytes()==saved and not list((draft/"短测").glob("*-变式.json"))
    save(draft/"校准.json",replay.tool((draft/"工具题.txt").read_text(encoding="utf-8"),"看不了"))
    replay.fill(q1)
    step(wb,"next")
    kept=q1.read_bytes()
    replay.fill(next((draft/"短测").glob("*-变式.json")),q1)
    step(wb,"next")
    assert q1.read_bytes()==kept
    assert (draft/"设计.json").is_file()
    shutil.copyfile(sm/"设计.json",draft/"设计.json")
    step(wb,"next")
    reproduce("试作-01")
    step(wb,"next")
    note("WorkBuddy 路径启动新任务，识别原始要求，回放两轮客观题和首题试作，工具看图据实记未看。")
    assert "Claude Code" in step(cl,"status",want=0) and v()["环境"]=="WorkBuddy"
    for i in (sm/"图").glob("*.json"): shutil.copyfile(i,draft/"图"/i.name)
    r=step(cl,"next")
    if not (draft/"试题.md").exists():print(r[-2000:])
    assert len(list((draft/"图").glob("*.png")))==6 and (draft/"试题.md").exists()
    assert v()["环境"]=="Claude Code"
    note("Claude Code 路径沿用任务，5 个图配置重绘出 6 张图，生成试题骨架。")
    shutil.copyfile(sm/"试题.md",draft/"试题.md")
    r=step(cx,"next")
    assert v()["环境"]=="Codex"
    for c in task["约束"]:
        if c.get("引文"):step(cx,"confirm",c["编号"],"--quote",c["引文"],want=0)
    r=step(cx,"next")
    for name in ("目标","遮材"):
        reproduce(name)
        r=step(cx,"next")
    if not (draft/"盲做.json").exists(): print(r[-1600:])
    assert (draft/"盲做.json").is_file()
    assert len(list((draft/"成品").glob("*.pdf")))==2 and len(list((draft/"成品").glob("*.docx")))==2
    note("Codex 路径沿用原编号和要求，补录 2 条引文，排出 2 份 Word、2 份 PDF。")
    assert (draft/"盲做/题面.md").read_bytes()==(sm/"盲做/题面.md").read_bytes()
    sheet=load(sm/"盲做/已交答卷.json")
    sheet["作答人"]="同一会话"
    (draft/"盲做.json").write_text(json.dumps(sheet,ensure_ascii=False),encoding="utf-8")
    step(cx,"next")
    judge="；".join(f"{n}={d['判']}|{d['判据']}" for b in task['盲做'].values() for n,d in b['空'].items() if d.get("判据"))
    r=step(cx,"blind","--judge",judge)
    reproduce("核问")
    r=step(cx,"next")
    assert (draft/"看图.json").is_file()
    r=step(cx,"look","--cannot","隔离复验未提供页面读取工具")
    if not (draft/"审题.json").is_file():print(r[-1300:])
    assert (draft/"审题.json").is_file()
    shutil.copy2(sm/"审题.json",draft/"审题.json")
    r=step(cx,"next",want=4)
    assert "待人工" in r and "待人工" in step(wb,"audit",want=4)
    assert task["原话"]==v()["原话"] and v()["约束"]==task["约束"]
    note("用同一题的既有答卷和复核数据回放。模拟无法看图，next 与跨端 audit 均为 4，明确待人工。")
    assert filemap(base)==first and filemap(root)==source
    # 在隔离目录模拟有旧版、未批准换入、带备份换入三种情况。
    existing=base/".workbuddy/skills/nbchem-exam-design"
    (existing/"旧版示意.txt").write_text("保留",encoding="utf-8")
    older=filemap(existing)
    run(script,"--base",base,"--apply",want=2)
    assert filemap(existing)==older
    run(script,"--base",base,"--apply","--backup-existing")
    backups=list((base/".workbuddy/nbchem-backups").glob("*/nbchem-exam-design"))
    assert len(backups)==1 and filemap(backups[0])==older and filemap(existing)==source
    note("旧版不会被静默覆盖，带备份更新后新旧内容逐文件相符。")
    note("使用真实本地命令行和隔离目录。全程未更改实际安装目录，也未调用平台模型。")
    temp.cleanup()


if __name__=="__main__": main_test()
