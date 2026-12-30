#!/usr/bin/env python3
"""离线复查本地技能。默认跑四套单元测试与样题只读复算，加 --full 实绘并在隔离目录试装三端。"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time


ROOT=Path(__file__).resolve().parents[1]
SAMPLE="evals/验收样题/第18题"


def snapshot():
    return {f.relative_to(ROOT).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()
            for f in ROOT.rglob("*") if f.is_file() and not set(f.parts)&{".git","__pycache__"} and f.name!=".DS_Store"}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full",action="store_true",help="追加公式实排、分版、实绘、改动复算和三端试装与接力")
    parser.add_argument("--logs",type=Path,help="另存详细输出。须为技能目录外尚不存在的新目录")
    opt=parser.parse_args()
    if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
        parser.error("请启用断言，不要使用 -O 或 PYTHONOPTIMIZE")
    folder=opt.logs.resolve() if opt.logs else None
    if folder:
        if folder==ROOT or ROOT in folder.parents or folder.exists(): parser.error("日志请另存到技能目录以外的新目录")
        folder.mkdir(parents=True)
    tasks=[
        ("原回归",["-m","unittest","discover","-s","evals/regression","-v"],r"Ran 476 tests?\b"),
        ("强化回归",["-m","unittest","discover","-s","evals/strength","-v"],r"Ran [1-9]\d+ tests?\b"),
        ("语义与文献",["-m","unittest","discover","-s","evals/semantic","-v"],r"Ran [1-9]\d+ tests?\b"),
        ("命题质量",["-m","unittest","discover","-s","evals/quality","-v"],r"Ran [1-9]\d+ tests?\b"),
        ("验收样题",["scripts/nb.py","audit","--dir",SAMPLE],r"复算记录一致"),
    ]
    if opt.full:
        tasks.extend([
            ("公式与分版",["evals/verify_math.py"],r"原生公式、可见横线与分版隔离均通过"),
            ("实际绘图",["scripts/draw.py","--selftest"],r"共 70 个样例，0 个有问题"),
            ("基础改动检测",["evals/verify_release.py",SAMPLE],r"18 组，0 组异常"),
            ("强化改动检测",["evals/verify_strength.py"],r"新增复算变更及原样 38/38"),
            ("三端试装与续做",["evals/verify_hosts.py"],r"明确待人工"),
        ])
    start=time.monotonic()
    failures=[]
    before=snapshot()
    with tempfile.TemporaryDirectory(prefix="nbchem-offline-") as tmp:
        env=dict(os.environ,NBCHEM_OFFLINE="1",NBCHEM_UPDATE_CHECK="0",PYTHONDONTWRITEBYTECODE="1",
                 PYTHONIOENCODING="utf-8",MPLBACKEND="Agg",MPLCONFIGDIR=str(Path(tmp)/"mpl"))
        for k,(name,args,pattern) in enumerate(tasks,1):
            print(f"[{k}/{len(tasks)}] {name}",flush=True)
            try:
                sub=subprocess.run([sys.executable,"-B",*args],env=env,cwd=ROOT,timeout=1200,
                                   stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding="utf-8",errors="replace")
                output=sub.stdout
                observed=re.search(pattern,output)
                ok=(sub.returncode==0 and bool(observed) and not re.search(r"(?m)^OK \(skipped=|^FAILED \(",output))
            except (subprocess.TimeoutExpired,OSError) as exc:
                ok=False
                output=str(exc)
            if folder: (folder/f"{k:02}-{name}.log").write_text(output,encoding="utf-8")
            if not ok:
                failures.append(name)
                print("  未通过或有跳过项，保留相应日志。\n"+output[-1300:],flush=True)
            else:
                print("  通过　"+observed[0],flush=True)
    after=snapshot()
    changed=sorted(n for n in set(before)|set(after) if before.get(n)!=after.get(n))
    if changed:
        failures.append("原件有变化")
        print("技能内发生变化的文件　"+"、".join(changed[:5]))
    else: print("原技能文件均未变动。")
    print(f"耗时 {time.monotonic()-start:.1f} 秒。"+("未通过　"+"、".join(failures) if failures else "全部完成。"))
    return int(bool(failures))


if __name__=="__main__":
    sys.exit(main())
