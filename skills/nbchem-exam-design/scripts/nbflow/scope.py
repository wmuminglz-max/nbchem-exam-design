"""教学范围检查：超出课标的概念、学生还没学到的内容、老师排除的内容。词表在 assets/data/scope.csv，依据 references/curriculum.md
第五节和五册要点的“界限”条目。它只能发现写出来的词，隐含的超纲（不给词却要用到）仍要靠复核。"""
import csv, os, re
from . import text as T

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "data", "scope.csv")
HINT = r"已知|提示|资料|信息[:：]|定义|是指|指的是|称为|公式|表达式|注[:：]"


def table():
    with open(FILE, encoding="utf-8") as f: return list(csv.DictReader(f))


def ban(need):
    """老师排除的内容 → [(说法, 正则)]"""
    import intake
    out = []
    for x in re.split(r"[、，,；;]", re.sub(r"（[^）]*）", "", need.get("排除", ""))):
        x = x.strip()
        if not x: continue
        r = next((p for p, name, v, c in intake.TOPICS if re.search(p, x) and v), None); out.append((x, r or re.escape(x)))
    return out


def learned(need):
    """学生已学到的选择性必修册号；None 表示不按进度限制。"""
    g, p = need.get("年级", ""), need.get("进度", "")
    import intake
    ids=intake.elective_ids(p)
    if g in ("高一","学考") or intake.compulsory_only(p): ok=set()
    elif re.search(intake._NOTDONE,p): ok=set("123")-ids if ids else set()
    else: ok=ids or None
    if ok is not None and need.get("确认:超进度")=="学生已经学过，照常出":
        # 教师只确认了本次指定范围，不表示其他模块都已学完。
        scope=need.get("范围","")
        ok.update(intake.elective_ids(scope))
        ok.update(v[-1] for regex,name,v,_ in intake.TOPICS if v and v.startswith("选择性必修") and
                  (re.search(regex,scope) or name in scope))
    return ok


def around(t, m):
    """词所在的句子及前一句，判断是否给了台阶。"""
    a = max(t.rfind("。", 0, max(0, m.start() - 1)), t.rfind("\n\n", 0, m.start())); a = max(t.rfind("。", 0, max(0, a)), 0); b = t.find("。", m.end())
    return t[a:b if b > 0 else len(t)]


def check(doc, need):
    must, ask = [], []; ok = learned(need); stu = "\n".join(l for l in doc.stu.split("\n") if not l.startswith("%")); rest = "\n".join([T.flat(doc.q), doc.key, doc.ana])
    strip = lambda s: re.sub(r"</?\w+>|\*\*", "", T.IMG.sub("", s)); stu, rest = strip(stu), strip(rest)
    import intake
    p=re.sub(r"\s+","",need.get("进度",""))
    m=re.search(r"(?:选择性必修|选必)第?([一二三123])册?第([一二三四五1-5])章",p)
    bound=(intake.num(m[1]),intake.num(m[2])) if m else None
    for r in table():
        lv = r["最早"]
        later=lv.startswith("选必") and bound and bound[0]==int(lv[2]) and bound[1]<int(lv[-1])
        if lv != "不要求" and not later and (ok is None or lv[2] in ok): continue
        a, b = re.search(r["词"], stu), re.search(r["词"], rest)
        if not a and not b: continue
        m, t = (a, stu) if a else (b, rest); w = m.group(); where = "题面" if a else "答案或解析"
        step = any(re.search(HINT, around(stu, x)) for x in re.finditer(r["词"], stu))
        if lv == "不要求": (ask if step else must).append(f"{where}用到“{w}”（{r['名']}），课标不要求。{r['说明']}" + ("。题面已有说明，请核对说明是否够用" if step else ""))
        elif later: (ask if step else must).append(f"{where}用到“{w}”（{r['名']}），属于选择性必修{lv[2]}第{lv[-1]}章，超过已说明的进度{p}")
        elif (r.get("必修") or "").strip(): ask.append(f"{where}用到“{w}”（{r['名']}），必修只在{r['必修'].strip()}出现，属于了解内容。{r['说明']}")
        else: (ask if step else must).append(f"{where}用到“{w}”（{r['名']}），属于选择性必修{lv[2]}，{need.get('年级') or '学生'}按需求卡还没有学到。{r['说明']}")
    for x, p in ban(need):
        m = re.search(p, stu) or re.search(p, rest)
        if m: must.append(f"老师说过不考“{x}”，{'题面' if re.search(p, stu) else '答案或解析'}里出现了“{m.group()}”")
    return must, ask
