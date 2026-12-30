"""在任务内临时排版，成功后才更新成品。优先从 Word 导出 PDF，缺少本机转换程序则由浏览器排 PDF。"""
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from . import gates, store, rendering, editions

HERE = Path(__file__).resolve().parent.parent


def run(args,env=None):
    try:
        result = subprocess.run([str(x) for x in args], capture_output=True, encoding="utf-8",
                                errors="replace", timeout=180,env={**os.environ, "PYTHONIOENCODING":"utf-8",**(env or {})})
        return result.returncode==0, (result.stderr.strip() or result.stdout.strip())[-350:]
    except (OSError,subprocess.TimeoutExpired) as e: return False, str(e)[:240]


def valid(path):
    if not path.is_file() or not path.stat().st_size: return False
    if path.suffix==".pdf":
        with open(path,"rb") as f: return f.read(5)==b"%PDF-"
    try:
        with zipfile.ZipFile(path) as z: return "word/document.xml" in z.namelist() and z.testzip() is None
    except (OSError,zipfile.BadZipFile): return False


def active(t):
    if t["任务"]=="配图":
        from .figures import deliverables
        return deliverables(t)
    return [n for n,h in t.get("排版",{}).get("成品",{}).items() if store.digest(t.path(n))==h]


def render(t, src, names, say=print, force=False):
    """只输出本次清单中的对象，保留上次成功文件和在 Word 里手工改过的副本。"""
    c=gates.Ctx(t)
    before=t.get("排版",{}).get("成品",{})
    settings=editions.settings(t)
    needed=any((x["类"]=="交付" and x["值"]=="PDF" or x["类"] in ("页数","拼版") and x["值"]) and not x.get("撤销") for x in t.get("约束",[]))
    if not force and before and not c.old() and all(store.digest(t.path(f))==h for f,h in before.items()):
        if any(f.endswith(".pdf") for f in before) or not needed:
            return []
    with tempfile.TemporaryDirectory(prefix=".排版-",dir=t.dir) as tmp:
        d=Path(tmp)
        docs=[d/(Path(x).name+".docx") for x in names]
        pdfs=[x.with_suffix(".pdf") for x in docs]
        def generate(a):
            return run([sys.executable,"-B",HERE/"build_paper.py",src,"-o",*a,"--footer",t.get("页脚") or "化学",
                        "--teacher-mode",settings["教师内容"]])
        good,msg=generate(docs)
        if not good or not all(map(valid,docs)):
            return ["Word 排版未完成，未替换原有成品。"+msg]
        engine=""; reason=""; attempts=[]
        def accepted():
            nonlocal reason
            if not all(map(valid,pdfs)):
                reason="缺少有效文件 "+"、".join(p.name for p in pdfs if not valid(p))+"。"+reason
                return False
            for pdf,doc in zip(pdfs,docs):
                issue=rendering.pdf_problem(pdf,doc)
                if issue:
                    reason=issue
                    say("此版 PDF 未采用。"+issue)
                    return False
            return True
        office=rendering.office()
        if office:
            from .option_equations import office_source
            try:
                inputs = [office_source(doc, d) for doc in docs]
            except (ImportError, OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
                reason = "准备 PDF 排版副本失败。"+str(exc)[:180]
                say(reason)
            else:
                ok,reason=run([office,"-env:UserInstallation="+rendering.paper_profile(d).as_uri(),"--invisible","--headless","--norestore",
                            "--convert-to",rendering.pdf_filter(),"--outdir",d,*inputs],env=rendering.font_env(d))
                if ok and accepted(): engine="LibreOffice 从 Word 导出"


        if not engine:
            attempts.append("LibreOffice "+((reason or "转换未完成") if office else "未找到可执行文件"))
            say(attempts[-1]+"。尝试浏览器独立排版，保留浏览器沙箱。")
            for p in pdfs:
                if p.exists(): p.unlink()
            ok,reason=generate(pdfs)
            if ok and accepted(): engine="浏览器按同一份源稿另排，Word 分页可能有差异"
            else:
                attempts.append("浏览器 "+(reason or "未完成，检查 Chrome 或 Edge"))
                reason="。".join(attempts)
        if not engine:
            say("PDF 未生成，缺 "+"、".join(p.name for p in pdfs)+"。"+reason+"。修复后运行 make 重试。")
            pdfs=[]
        if needed and not engine and before and any(f.endswith(".pdf") for f in before):
            return ["要求 PDF，生成未完成，保留上次成品。"+reason]
        if engine and settings["学生拼版"]=="A3双面":
            from . import impose
            student=next((p for p in pdfs if p.stem.endswith("学生版")),None)
            if not student: return ["需要学生版 A4 原卷才能进行 A3 双面拼印"]
            sheet=student.with_name(student.stem+"-A3双面.pdf")
            try: impose.create(student,sheet)
            except (ImportError,OSError,ValueError,RuntimeError,IndexError) as exc:
                return ["拼版未完成，保留上次成品。"+str(exc)[:140]]
            status,note=impose.verify(student,sheet)
            if status!="通过": return [note]
            say(note)
            pdfs.append(sheet)
        ready={"成品/"+x.name:x for x in docs+pdfs}
        for name in set(before)|set(ready):
            dest=Path(t.path(name))
            if not dest.is_file() or name in ready and before.get(name)==store.digest(dest): continue
            # 确保用户手改版或不同文件名的旧版不会被静默删除。
            history=Path(t.path("历史成品"))
            history.mkdir(exist_ok=True)
            backup=history/(dest.stem+"-"+store.digest(dest)+dest.suffix)
            if name not in ready: os.replace(dest,backup)
            elif not backup.exists(): shutil.copy2(dest,backup)
        for rel,p in ready.items(): os.replace(p,t.path(rel))
        t["排版"]={"源":store.digest(src),"图":c.pictures(),"成品":t.prints(list(ready)), "程序":gates.code(),"分版":settings,
                   "时间":store.now(),"PDF":engine or "未生成","导出诊断":attempts,"页脚":t.get("页脚") or "化学"}
        t.save()
        say("已排版 " + "、".join(ready))
        return ["要求 PDF，生成没有成功。"+reason] if needed and not engine else []
