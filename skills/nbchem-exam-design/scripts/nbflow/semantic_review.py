"""让当前 Agent 先读学生卷。只检查可核实的题位、引用、问题关联，不按词频判定真假。"""
import re

from . import evidence, reasoning, text as T
from .store import Stop

GUIDE=(
    "先只读学生可见的图文，逐题填写逐问初审。先找不看图或不读材料也能得分的路径，再检查其是否真的成立。",
    "六类逐一想过。情境脱节、选项形式不符、直接或反向泄答、反应结果或路线提前给出、跨问照抄、表面融合。",
    "每问摘一处本问原句，作答依据写可核实的最短解或仍缺的条件。跨问双向读，候选说法先辨真伪。不能把未能算出当成可能成立。",
    "结论写保留或待核。发现问题时同时填问题列表，结论填对应序号数组，例如 [1,2]。无需先有机检编号。一个问题也没有时清空问题列表。",
    "仅审不改，原稿不动。先交初审再运行 next，机检提示出现后补核其余字段。无图、缺页或缺细则时写明缺口，勿推测。"
)

def units(raw):
    # 学生版切分独立于机检是否命中。题号重复的两卷不能互相覆盖。
    out={}
    for it in reasoning._chunks(raw):
        for n,body in (it.parts or {0:it.text}).items():
            k=it.no+(f"（{n}）" if n else "")
            base=k
            i=2
            while k in out:
                k=f"{base}·{i}"
                i+=1
            out[k]=body
    return out or ({"全文":raw} if raw.strip() else {})


def initial(raw):
    return {"初审说明":list(GUIDE),
            "逐问初审":{k:{"原句":"","作答依据":"","结论":""} for k in units(raw)}}


def _plain(s):
    return re.sub(r"[\s|，,。．、：:；;？?“”]|(?<!\d)\.(?!\d)", "", T.norm(s)) if isinstance(s,str) else ""


def _inside(q,body):
    quote=_plain(q)
    return bool(quote) and len(quote)>=min(3,len(_plain(body))) and quote in _plain(body)


def validate(raw,sheet):
    expected=units(raw)
    rows=sheet.get("逐问初审")
    problems=sheet.get("问题")
    if not expected: return ["没有可核实的学生文字，请读取图像并补充可核对的逐字转录，原件保留。"],[]
    if not isinstance(rows,dict) or set(rows)!=set(expected):
        return ["逐问初审须逐项覆盖学生卷，请核对题号和分问。"],[]
    if not isinstance(problems,list) or any(not isinstance(x,dict) for x in problems):
        return ["问题须为逐条列出的列表"],[]
    errors,pending,seen=[],[],set()
    for k,body in expected.items():
        r=rows[k]
        if not isinstance(r,dict) or not _inside(r.get("原句"),body):
            errors.append(k+" 初审引文须取自本问学生原文")
            continue
        reason=r.get("作答依据")
        if not evidence.valid(reason,8) or _plain(reason)==_plain(r.get("原句")):
            errors.append(k+" 说明实际可得的答案、尚需判断的条件或替代解法")
        elif (_plain(r["原句"]),_plain(reason)) in seen:
            errors.append(k+" 初审引文和说明与别问完全重复，请按题位分开核实")
        else:
            seen.add((_plain(r["原句"]),_plain(reason)))
        v=r.get("结论")
        if v=="待核":
            pending.append(k+" 初审待核。"+str(reason))
        elif v!="保留":
            if not isinstance(v,list) or not v or any(type(i) is not int or not 1<=i<=len(problems) for i in v):
                errors.append(k+" 结论填保留、待核或问题列表中从 1 起的序号数组")
            elif len(set(v))!=len(v):
                errors.append(k+" 同一条意见不能重复登记")
            else:
                for i in v:
                    defect=problems[i-1]
                    if not _inside(defect.get("原文"),raw) or not evidence.valid(defect.get("依据"),8):
                        errors.append(f"{k} 第 {i} 条请补原卷引文及具体依据")
    return errors,pending


def _locate(raw,position,own):
    # 明确题号、分问和选项时，每一级都需实际存在。
    items=reasoning._chunks(raw)
    if not isinstance(position,str) or not position.strip(): raise Stop("请给出明确的来源题位")
    place=re.sub(r"\s+","",position).replace("(","（").replace(")","）")
    match=re.fullmatch(r"(?:第?(\d+)题?)?(?:第?(?:（(\d+)）|(\d+)问))?(?:第?([A-D])项?|题干|已知|材料|图表|题面|设问)?",place)
    if not match: raise Stop("来源题位请写成题干、第1题（2）或第1题（2）C项")
    no=match[1] or own
    candidates=[q for q in items if q.no==str(no)]
    if len(candidates)!=1: raise Stop("来源题号未唯一对应学生卷")
    it=candidates[0]
    sub=match[2] or match[3]
    part=it.parts.get(int(sub),"") if sub else it.text
    if place.endswith("题干"):
        part=re.split(r"(?m)^\s*A[.．、]",part)[0] if sub else it.stem
    if match[4]:
        opts=T.Item(it.no,part).options
        return opts.get(match[4],""),True
    return part,False


def transfer(p,row,doc,code):
    """判为泄答后核对三处可观测关系。原文存在并不自动证明免除了某个判断。"""
    source,option=_locate(doc.stu,row["来源题位"],p["题号"])
    cited=row["来源原句"]
    if not _inside(cited,source): raise Stop(code+" 来源原句与所报题号、分问或选项不符")
    target,_=_locate(doc.stu,re.sub(r"第\d+空$|[①-⑨]","",code),p["题号"])
    if not _inside(row.get("设问原句"),target):
        raise Stop(code+" 补本问学生可见的设问原句，核对受影响的采分点")
    fragment=row.get("提示片段")
    if not isinstance(fragment,str) or not _plain(fragment) or _plain(fragment) not in _plain(cited):
        raise Stop(code+" 提示片段须摘自来源原句，指出具体泄露了什么")
    kind=row.get("来源性质")
    if kind not in ("已知","设问","候选项","图表"): raise Stop(code+" 来源性质请标明已知、设问、候选项或图表")
    if option and kind!="候选项": raise Stop(code+" 候选项不能直接当作已知")
    if not option and any(_inside(cited,s) for s in T.Item(p["题号"],source).options.values()) and kind!="候选项":
        raise Stop(code+" 选项中的提示须标为候选项并另核真假")
    if kind=="候选项" and not evidence.valid(row.get("候选项核实"),8):
        raise Stop(code+" 先判断候选陈述是否成立、能否照搬。仅有提示不等于直接泄答")
    if not evidence.valid(row.get("免去的判断"),8):
        raise Stop(code+" 写出已被代答的判断及仍需完成的步骤")
