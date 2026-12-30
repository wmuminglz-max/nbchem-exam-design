"""单点变更复验。所有变动和教师决定都只在临时副本里模拟，原件逐字节比对。"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"evals/strength"))
from support import cli,put
from nbflow import store,approval,report,blind,trial

def snapshot(folder):
    return {p.relative_to(folder).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.rglob("*") if p.is_file()}


def call(d,*args,expect=0):
    status,msg=cli(d,*args)
    if status!=expect or "Traceback" in msg: raise AssertionError(f"{args[0]} 实际 {status}，应为 {expect}。{msg[-360:]}")
    return msg


def audit(d,want=0):
    before=snapshot(d)
    msg=call(d,"audit",expect=want)
    assert snapshot(d)==before,"audit 不应有任何写入"
    if want==1: assert "验收单对不上" in msg,msg[-140:]
    return msg


def write_record(d,fn):
    t=store.read(d)
    fn(t)
    put(d/"任务.json",dict(t))


def add_one(d,pattern):
    p=next(d.glob(pattern))
    with p.open("ab") as f: f.write(b"\n")


def replace_file(d,pattern,src):
    shutil.copyfile(next(d.glob(src)),next(d.glob(pattern)))


def changes():
    for name,pattern in (("化学首答","短测/*-首答.json"),("变式","短测/*-变式.json"),("化学判据","评审/化学-*.json"),("工具校准","校准.json"),
                         ("工具题","工具题.txt"),("工具判据","评审/工具-*.json"),("校准图","校准图.png"),("试作","逐题/*-试作-*.json"),
                         ("逐问目标","逐题/*-目标.json"),("遮材表","逐题/*-遮材.json"),("核问依据","逐题/*-核问.json"),
                         ("遮材题面","遮材/*/题面.md"),("结构记录","教师核验/结构.json"),("审定摘要","审定摘要.md"),("摘要PDF","审定摘要.pdf")):
        yield name,lambda d,p=pattern:add_one(d,p)
    yield "改教材依据",lambda d:add_one(d,"教材依据.json")
    yield "改原页定位",lambda d:write_record(d,lambda t:t["教材原页"]["T1"].update(印刷页=991))
    yield "删除教材原页",lambda d:write_record(d,lambda t:t.pop("教材原页"))
    def append_material(d):
        p=d/"遮材"/"另一轮"
        p.mkdir()
        put(p/"提示.txt","误放的材料")
    yield "另加一轮材料",append_material
    yield "给盲做夹添加答案",lambda d:put(d/"盲做/提示.txt","第18题答案见教师版")
    yield "给遮材夹添加答案",lambda d:put(next((d/"遮材").iterdir())/"答案.txt","参考答案")
    yield "改原始计分",lambda d:write_record(d,lambda t:t["命题短测"]["分项"]["③"].update(已得=0))
    yield "改批次标识",lambda d:write_record(d,lambda t:t["命题短测"].update(批次="changed"))
    yield "自报已隔离",lambda d:write_record(d,lambda t:t["命题短测"].update(隔离="已隔离"))
    yield "改有效档",lambda d:write_record(d,lambda t:t["命题短测"]["建议"].update(起始="S"))
    yield "伪造调档事件",lambda d:write_record(d,lambda t:t.update(逐题表现=[{"题位":"18","类别":"③","来源":"教师","现档":"S"}]))
    yield "删除核问",lambda d:write_record(d,lambda t:t["逐题审查"]["记录"].pop("核问"))
    yield "改试作计划",lambda d:write_record(d,lambda t:t["试作"]["计划"][0].__setitem__(0,"S"))
    yield "改记录角色",lambda d:write_record(d,lambda t:t["逐题审查"]["记录"]["核问"].update(角色="教师"))
    yield "改计分汇总",lambda d:write_record(d,lambda t:t["逐题审查"]["分值核对"].update(有机主线分=99))
    yield "冒充审定",lambda d:write_record(d,lambda t:t.update(审定历史=[{"决定":"采用"}]))
    yield "更换学生PDF",lambda d:replace_file(d,"成品/*学生版.pdf","成品/*教师版.pdf")
    yield "错放教师图",lambda d:replace_file(d,"图/路线-学生.png","图/路线-教师.png")
    yield "换结构图",lambda d:replace_file(d,"图/备选原料.png","图/B.png")
    yield "损坏逐问表",lambda d:put(next((d/"逐题").glob("*-目标.json")),"{")
    def score(d):
        p=d/"试题.md"
        raw=p.read_text(encoding="utf-8")
        new=raw.replace("12 分","13 分",1)
        assert new!=raw
        put(p,new)
    yield "卷首改分",score
    yield "缺记录",lambda d:write_record(d,lambda t:t["验收"].pop("指纹"))


def test_sample(src):
    initial=snapshot(src)
    assert "复算记录一致" in audit(src)
    print("PASS 原样只读复算")
    n=1
    for name,modify in changes():
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)/"题面 一处改动"
            shutil.copytree(src,d)
            modify(d)
            assert snapshot(d)!=initial,name
            audit(d,1)
            n+=1
            print("PASS 拒绝变更且只读",name,flush=True)
    assert initial==snapshot(src)
    print(f"新增复算变更及原样 {n}/{n}")


def test_formal(src):
    original=snapshot(src)
    assert "待教师审定" in audit(src)
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)/"模拟审定"
        shutil.copytree(src,d)
        code=store.read(d)["验收"]["码"]
        def decide(decision,quote,status=0,by="模拟审校员",c=code):
            return call(d,"approve",decision,"--code",c,"--quote",quote,"--by",by,expect=status)
        for bad in ("","你决定","不采用","先别采用","可以采用吗","采用方案2","考虑采用本版","修改后采用","采用草稿还是退回"):
            decide("采用",bad,2)
        decide("退回","退回，5点再说",2)
        decide("采用","采用本版",2,c="0"*16)
        decide("采用","采用本版",2,by="自动助手")
        assert snapshot(d)==original
        print("PASS 含混回复、否定、选案、代签、错版本、未指定题位均不登记")
        assert "退回" in decide("退回","退回第1题，重新检查选项")
        assert "不可发卷" in audit(d)
        assert "保留草稿" in decide("保留草稿","保留草稿")
        assert "不可发卷" in audit(d)
        assert "未发送" in decide("采用","采用本版。")
        assert "教师已审定" in audit(d)
        decide("采用","采用本版。",2)
        assert store.read(d)["验收"]["码"]==code
        print("PASS 临时副本三种模拟决定，绑定同一版，拒绝重复，不触发发送")
        entries=sorted((d/"审定").glob("*.json"))
        assert len(entries)==3
        for name in [entries[0],entries[-1],d/"试题.md",d/"审定摘要.pdf",next((d/"成品").glob("*学生版.docx"))]:
            old=name.read_bytes()
            name.write_bytes(b"{}" if name.suffix==".json" else old+b"\n")
            audit(d,1)
            decide("采用","本版采用",2)
            name.write_bytes(old)
            assert "已审定" in audit(d)
        print("PASS 改决定、题面、摘要和学生成品均失效，原件恢复后可复算")
        # 改变约束得到新版本，旧决定不能自动延用。
        call(d,"add","第1题3分")
        assert "教师已审定" not in call(d,"status")
        assert "待重验" in call(d,"status")
        audit(d,1)
        decide("采用","本版采用",2)
        print("PASS 改动需求旧签发即失效")
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)/"待确认"
        shutil.copytree(src,d)
        call(d,"look","--cannot","本用例模拟当前会话无法打开成品页面",expect=4)
        assert "待人工" in audit(d,4)
        c=store.read(d)["验收"]["码"]
        call(d,"approve","采用","--by","模拟审校员","--code",c,"--quote","采用本版。",expect=2)
        assert not store.read(d).get("审定历史")
        print("PASS 未见成品时 next 和 audit 仅待人工，不能签发")
    assert original==snapshot(src)


def test_legacy(src):
    old=snapshot(src)
    assert "版本" in audit(src,1)
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)/"旧档"
        shutil.copytree(src,d)
        for cmd in ("next","deliver","make"):
            assert "只读" in call(d,cmd,expect=2)
        assert old==snapshot(d)
        r=d.parent/"当前版本"
        call(d,"rebuild","--to",r)
        t=store.read(r)
        assert t["重建自"]["版本"]==store.read(d)["版本"]
        assert not any(k in t for k in ("验收","看图","复核","逐题审查","校准","命题短测"))
        assert not t.files("成品/*","看图/*","审题.json","盲做/*","验收单.md","评审/*")
        assert t.files("试题.md") and t.files("图/*.json")
        assert old==snapshot(d)
        print("PASS 旧版重验失效，归档保持原样，重建隔离历史证据")
    assert old==snapshot(src)


if __name__=="__main__":
    if not __debug__: sys.exit("请勿关闭断言")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample",type=Path,default=ROOT/"evals/验收样题/第18题")
    parser.add_argument("--legacy",type=Path)
    parser.add_argument("--formal",type=Path)
    parser.add_argument("--only-extra",action="store_true")
    args=parser.parse_args()
    if args.legacy: test_legacy(args.legacy)
    if args.formal: test_formal(args.formal)
    if not args.only_extra: test_sample(args.sample)
