"""在临时目录复制第18题样题，并对每个副本只改一处。不会改实际交付文件。"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

SCRIPT=Path(__file__).resolve().parents[1]/"scripts"/"nb.py"


def snapshot(folder):
    return {p.relative_to(folder).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in folder.rglob("*") if p.is_file()}


def task_edit(folder, fn):
    f=folder/"任务.json"
    t=json.loads(f.read_text(encoding="utf-8"))
    fn(t)
    f.write_text(json.dumps(t,ensure_ascii=False,indent=1),encoding="utf-8")


def append(path):
    with path.open("ab") as f: f.write(b"\n")


def cases():
    def student(d,ext):
        return next((d/"成品").glob("*学生版."+ext))
    def teacher(d,ext):
        return next((d/"成品").glob("*教师版."+ext))
    return [
        ("原样对照",lambda d:None,0),
        ("改动试题源稿",lambda d:append(d/"试题.md"),1),
        ("用教师卷替换学生 Word",lambda d:shutil.copyfile(teacher(d,"docx"),student(d,"docx")),1),
        ("删去学生 PDF",lambda d:student(d,"pdf").unlink(),1),
        ("更换结构答案 B",lambda d:shutil.copyfile(d/"图/备选原料.png",d/"图/B.png"),1),
        ("删去路线图",lambda d:(d/"图/路线-教师.png").unlink(),1),
        ("改动绘图配置",lambda d:append(d/"图/路线.json"),1),
        ("改动设计卡",lambda d:append(d/"设计.json"),1),
        ("删去教师要求",lambda d:task_edit(d,lambda t:t["约束"].pop()),1),
        ("改写逐项结论",lambda d:task_edit(d,lambda t:t["检查"]["一致"].update(说明="已经检查，没有问题")),1),
        ("改动作答记录",lambda d:append(d/"盲做/已交答卷.json"),1),
        ("替换匿名题图",lambda d:shutil.copyfile(d/"图/B.png",d/"盲做/题图-01.png"),1),
        ("破坏看图记录格式",lambda d:(d/"看图.json").write_bytes(b"{"),1),
        ("删除预览页面",lambda d:next((d/"看图").glob("*.png")).unlink(),1),
        ("改动复核材料",lambda d:append(d/"审题.json"),1),
        ("手改验收单",lambda d:append(d/"验收单.md"),1),
        ("另添无关交付文件",lambda d:(d/"成品"/"旧答案.docx").write_bytes(b"old"),1),
        ("强制交付草稿",lambda d:call("deliver",d,"--draft",require=True),1),
    ]


def call(verb,d,*options,require=False):
    r=subprocess.run([sys.executable,"-B",str(SCRIPT),verb,*options,"--dir",str(d)],
                     stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding="utf-8",errors="replace",timeout=240)
    if require and r.returncode:
        raise RuntimeError(verb+" 未执行成功 "+r.stdout[-240:])
    return r


def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("task",type=Path,help="完整的第18题样题任务目录")
    task=a.parse_args().task.resolve()
    if not (task/"验收单.md").is_file():
        a.error("请选择含验收单的完整任务目录")
    bad=0
    for label,edit,expected in cases():
        with tempfile.TemporaryDirectory(prefix="nbchem-") as t:
            d=Path(t)/"验证 副本"
            shutil.copytree(task,d)
            edit(d)
            before=snapshot(d)
            r=call("audit",d)
            equal=before==snapshot(d)
            ok=(r.returncode==expected and equal and ("验收单对不上" if expected else "复算记录一致") in r.stdout)
            reason=next((x.lstrip()[1:].strip() for x in r.stdout.splitlines() if "✗" in x and "在验收后有改动" in x),
                        next((x.lstrip()[1:].strip() for x in r.stdout.splitlines() if "✗" in x),r.stdout.splitlines()[0] if r.stdout else ""))
            print("通过" if ok else "失败",label,"返回",r.returncode,"只读" if equal else "现场有写入",reason[:52],sep=" | ",flush=True)
            if not ok:
                bad+=1
                print(r.stdout[-450:])
                if not expected: break
    print(f"{len(cases())} 组，{bad} 组异常" if not bad else f"出现 {bad} 组异常")
    return int(bool(bad))


if __name__=="__main__":sys.exit(main())
