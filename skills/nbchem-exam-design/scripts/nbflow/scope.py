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
    if g in ("高一", "学考"): return set()
    if g == "高二" and p:
        if re.search("必修两册|选必刚开始", p): return set()
        return {n for n in "123" if re.search(rf"(?:选择性必修|选必)[^必]*{n}", p)} or None


def around(t, m):
    """词所在的句子及前一句，判断是否给了台阶。"""
    a = max(t.rfind("。", 0, max(0, m.start() - 1)), t.rfind("\n\n", 0, m.start())); a = max(t.rfind("。", 0, max(0, a)), 0); b = t.find("。", m.end())
    return t[a:b if b > 0 else len(t)]


def check(doc, need):
    must, ask = [], []; ok = learned(need); stu = "\n".join(l for l in doc.stu.split("\n") if not l.startswith("%")); rest = "\n".join([T.flat(doc.q), doc.key, doc.ana])
    strip = lambda s: re.sub(r"</?\w+>|\*\*", "", T.IMG.sub("", s)); stu, rest = strip(stu), strip(rest)
    for r in table():
        lv = r["最早"]
        if lv != "不要求" and (ok is None or lv[2] in ok): continue
        a, b = re.search(r["词"], stu), re.search(r["词"], rest)
        if not a and not b: continue
        m, t = (a, stu) if a else (b, rest); w = m.group(); where = "题面" if a else "答案或解析"
        step = any(re.search(HINT, around(stu, x)) for x in re.finditer(r["词"], stu))
        if lv == "不要求": (ask if step else must).append(f"{where}用到“{w}”（{r['名']}），课标不要求。{r['说明']}" + ("。题面已有说明，请核对说明是否够用" if step else ""))
        elif (r.get("必修") or "").strip(): ask.append(f"{where}用到“{w}”（{r['名']}），必修只在{r['必修'].strip()}出现，属于了解内容。{r['说明']}")
        else: (ask if step else must).append(f"{where}用到“{w}”（{r['名']}），属于选择性必修{lv[2]}，{need.get('年级') or '学生'}按需求卡还没有学到。{r['说明']}")
    for x, p in ban(need):
        m = re.search(p, stu) or re.search(p, rest)
        if m: must.append(f"老师说过不考“{x}”，{'题面' if re.search(p, stu) else '答案或解析'}里出现了“{m.group()}”")
    return must, ask
