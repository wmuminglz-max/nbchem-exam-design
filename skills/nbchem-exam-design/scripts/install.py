#!/usr/bin/env python3
"""将同一份 NBchem 源码复制到选定宿主。默认预览。不会下载依赖、删除其他技能或写入账户配置。"""
import argparse
import datetime
import filecmp
import os
from pathlib import Path
import shutil
import sys
import tempfile

NAME = "nbchem-exam-design"
SOURCE = Path(__file__).resolve().parents[1]
PLACES = {"workbuddy": ".workbuddy", "claude": ".claude", "codex": ".agents"}
LABELS = {"workbuddy":"WorkBuddy", "claude":"Claude Code", "codex":"Codex"}
IGNORE = shutil.ignore_patterns(".DS_Store", "._*", "__pycache__", "*.pyc", ".git", "Thumbs.db")
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")


def files(root):
    for p in sorted(root.rglob("*")):
        rel=p.relative_to(root)
        if any(IGNORE("",[part]) for part in rel.parts): continue
        if p.is_symlink(): raise ValueError("发现软链接，保留原目录并停止安装 "+str(p))
        if p.is_file(): yield rel


def same(left,right):
    manifest=list(files(left))
    return manifest==list(files(right)) and all(filecmp.cmp(left/f,right/f,shallow=False) for f in manifest)


def plan(home, names):
    if not (SOURCE/"SKILL.md").is_file() or not (SOURCE/"scripts"/"nb.py").is_file():
        raise ValueError("请先完整解压安装包")
    todo=[]
    for name in dict.fromkeys(names):
        place=home/PLACES[name]/"skills"
        target=place/NAME
        if target.is_symlink() or any(p.is_symlink() for p in (place,place.parent)):
            raise ValueError("目标含软链接，当前目录保持不变 "+str(target))
        if target.exists() and not target.is_dir():
            raise ValueError("技能位置有同名文件 "+str(target))
        if SOURCE in target.resolve().parents or target.resolve() in SOURCE.parents:
            raise ValueError("源目录和目标目录不能互相包含")
        status="已有相同内容" if target.is_dir() and same(SOURCE,target) else "需备份旧版" if target.exists() else "新安装"
        print(f"{LABELS[name]}  {status}  {target}")
        if status!="已有相同内容": todo.append((name,target,status))
    return todo


def install(home, todo):
    """先复制、逐文件核对，再逐个就地换入。失败时尽量还原本轮替换。"""
    staged=[]
    changed=[]
    try:
        for name,dest,status in todo:
            parent=dest.parent
            parent.mkdir(parents=True,exist_ok=True)
            holder=Path(tempfile.mkdtemp(prefix=".nbchem-stage-",dir=parent))
            staged.append((name,dest,status,holder))
            shutil.copytree(SOURCE,holder/NAME,ignore=IGNORE)
            if not same(SOURCE,holder/NAME): raise ValueError("复制校验失败 "+name)
        for name,dest,status,holder in staged:
            if dest.is_symlink() or dest.exists()!=(status=="需备份旧版"):
                raise ValueError("安装过程中目标状态发生变化 "+name)
            backup=None
            if dest.exists():
                parent=dest.parent.parent/"nbchem-backups"
                if parent.is_symlink(): raise ValueError("备份路径不能为软链接")
                parent.mkdir(parents=True,exist_ok=True)
                stamp=datetime.datetime.now().strftime("%Y%m%d-%H%M%S-")
                backup=Path(tempfile.mkdtemp(prefix=stamp,dir=parent))/NAME
                dest.rename(backup)
                print("旧版已备份 "+str(backup))
            changed.append((dest,backup,holder))
            (holder/NAME).rename(dest)
            if not same(SOURCE,dest): raise ValueError("换入后校验失败 "+name)
        print("安装完成。请在新会话调用 NBchem。")
    except (OSError,ValueError,KeyboardInterrupt):
        for dest,backup,holder in reversed(changed):
            if dest.is_dir() and not (holder/NAME).exists(): dest.rename(holder/NAME)
            if backup and not dest.exists(): backup.rename(dest)
        raise
    finally:
        for _,_,_,holder in staged: shutil.rmtree(holder,ignore_errors=True)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets",nargs="+",choices=list(PLACES),default=list(PLACES),help="默认三端")
    parser.add_argument("--base",type=Path,default=Path.home(),help="默认用户目录，也可指定空的测试目录")
    parser.add_argument("--apply",action="store_true",help="授权本次写入")
    parser.add_argument("--backup-existing",action="store_true",help="同名旧版先移到各宿主的 nbchem-backups，再换入新副本")
    a=parser.parse_args(argv)
    home=a.base.expanduser().resolve()
    try:
        todo=plan(home,a.targets)
        if not todo:
            print("现有内容一致，无需写入。")
            return 0
        if not a.apply:
            print("当前仅预览。需要安装时加 --apply。有同名旧版时再加 --backup-existing。")
            return 0
        if any(x[2]=="需备份旧版" for x in todo) and not a.backup_existing:
            print("未改动任何安装目录。有同名旧版，请确认后加 --backup-existing。")
            return 2
        install(home,todo)
        return 0
    except (ValueError,OSError) as e:
        print("安装未完成，请核查上面列出的安装和备份路径。"+str(e),file=sys.stderr)
        return 1


if __name__=="__main__": sys.exit(main())
