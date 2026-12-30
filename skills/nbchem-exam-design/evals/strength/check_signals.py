"""纯文本评估。只统计信号命中，不把提示写成已证实的问题。"""
import json,sys
from pathlib import Path
import reasoning_samples
from support import ROOT
from nbflow.reasoning import signals


def measure():
    result={}
    records=[]
    for family,no,bad,text in reasoning_samples.cases():
        row=result.setdefault(family,{"缺陷":0,"检出":0,"对照":0,"对照提示":0,"漏检编号":[],"误提示编号":[]})
        found=signals(text)
        hit=any(m["类型"]==family for m in found)
        records.append({"类别":family,"编号":no,"含目标缺陷":bad,"线索":found})
        row["缺陷" if bad else "对照"]+=1
        if hit: row["检出" if bad else "对照提示"]+=1
        if bool(hit)!=bool(bad): row["漏检编号" if bad else "误提示编号"].append(no)
    return {"合成对照":result,"逐题":records}


if __name__=="__main__":
    data=measure()
    import followup_samples
    more=[]
    for r in followup_samples.results:
        found=signals(r["题段"])
        more.append({**r,"提示":found,"出现目标提示":any(v["类型"]==r["类别"] for v in found)})
    data["后续补测"]={"说明":"初测后已纳入回归，不据此估算真实试卷的检出率。",
          "目标数":sum(r["目标缺陷"] for r in more),
          "检出":sum(r["目标缺陷"] and r["出现目标提示"] for r in more),
          "对照数":sum(not r["目标缺陷"] for r in more),
          "对照提示":sum(not r["目标缺陷"] and r["出现目标提示"] for r in more),"逐题":more}
    import transfer_samples
    extra=[]
    for row in transfer_samples.pairs:
        found=signals(row["题段"])
        extra.append({**row,"提示":found,"出现目标提示":any(i["类型"]==row["类别"] for i in found)})
    data["换写复测"]={"说明":"2.3.0 安装后另编的变式，现已纳入回归。每组各有缺陷版与对照版。",
          "目标数":sum(r["应提示"] for r in extra),
          "检出":sum(r["应提示"] and r["出现目标提示"] for r in extra),
          "对照数":sum(not r["应提示"] for r in extra),
          "对照提示":sum(not r["应提示"] and r["出现目标提示"] for r in extra),"逐题":extra}
    if len(sys.argv)>1:
        hits=signals(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
        data["原样卷"]=hits
        data["原样卷已定位"]=[no for no,family in [("3","情境脱节"),("8","选项形式"),("9","题干复述"),("19","跨问提示")]
            if any(row["题位"]==no and row["类型"]==family and (no!="19" or "（2）C" in row["证据"] and "（4）" in row["证据"]) for row in hits)]
    print(json.dumps(data,ensure_ascii=False,indent=2))
