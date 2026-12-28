"""检查项的登记、执行与失效判断。结果连同当时的文件指纹一起存；文件变了，原来的“通过”自动作废。"""
import json, hashlib, os, re
from . import adapt, blind, change, checks, design, figures, finds, look, needs, review, scope, text as T
from .store import Stop, digest, now, key

OK, BAD, NOT, OLD, MAN, NA = "通过", "未通过", "未执行", "已失效", "待人工", "不适用"
FULL = ["设计", "配图", "结构", "题面", "方程式", "一致", "范围", "嵌图", "泄答", "版面", "新意", "要求", "盲做", "看图", "复核"]
PLAN = {   # 任务 → 要过的检查项
    "命题": FULL, "文献改题": FULL, "专题": FULL, "组卷": FULL,
    "改题": ["改动", *[g for g in FULL if g not in ("设计", "新意")]],
    "解析": [g for g in FULL if g not in ("设计", "新意")],
    "审题": ["看图", "问题单", "要求"], "配图": ["配图", "要求", "看图"], "讲评": ["文稿", "方程式", "版面", "要求", "看图"]}
WHAT = {"设计": "目标、三个方案、设问级别、误区、图的用处", "配图": "图全部画成，是现在这份说明书画的，都用上了", "结构": "有机物画真实结构，教师版画全，学生版留空", "题面": "分值、空数、采分点、算式、设问写法",
        "方程式": "原子和电荷守恒", "一致": "题面、答案表、解析、分值互相对得上", "范围": "没有超出课标、进度和老师的排除项", "嵌图": "Word 里放的就是现在这几张图", "泄答": "学生版的正文、批注、属性、图名不露答案",
        "版面": "题干或选项与单个方程式优先同行、图文中线、离子角标、字下着重号、反应条件、字体、题号、单位", "新意": "与自带样例、老师旧卷不撞题", "要求": "老师的每条要求都有着落", "盲做": "只看学生卷重做一遍，结果与答案一致", "看图": "打开成品逐页看过", "复核": "事实来源、唯一答案、捷径、台阶、推理、细则",
        "改动": "没点到的地方没动，改了的逐条说明", "问题单": "每条意见有原句、有改法、有依据，程序查出的不遗漏", "文稿": "讲评稿写完，没有空话占位"}
DEPS = {"设计": ["设计.json"], "配图": ["图/*.json", "图/*.png", "图/*.svg", "试题.md","设计.json","图/*.jpg","图/*.jpeg"], "结构": ["图/*.json", "图/*.png", "试题.md"], "题面": ["试题.md"], "方程式": ["试题.md", "讲评稿.md","图/*.json"], "一致": ["试题.md","设计.json","图/*.png"], "范围": ["试题.md"],
        "嵌图": ["试题.md", "图/*.png", "成品/*"], "泄答": ["试题.md", "成品/*"], "版面": ["成品/*"], "新意": ["试题.md"], "要求": ["试题.md", "图/*.json", "成品/*", "设计.json", "问题单.json", "讲评稿.md", "改动.json"], "改动": ["试题.md", "改动.json", "原稿.*","图/原图*"],
        "问题单": ["问题单.json", "原稿.*"], "文稿": ["讲评稿.md"], "盲做": [], "看图": [], "复核": []}


class Ctx:
    def __init__(self, task):
        self.task, self.need, self._doc = task, task.get("需求", {}), None; self.kind = task["任务"]
        self.main = {"讲评": "讲评稿.md", "审题": "审题单.md"}.get(self.kind, "试题.md")
    @property
    def doc(self):
        p = self.task.path("试题.md")
        if self._doc is None and os.path.exists(p): self._doc = T.Doc(p)
        return self._doc
    def product(self): return {k: next((self.task.path(f) for f in self.task.get("排版",{}).get("成品",{}) if k in f and f.endswith(".docx") and os.path.isfile(self.task.path(f))), None) for k in ("学生版", "教师版")}
    def pictures(self):
        if not os.path.exists(self.task.path(self.main)): return {}
        with open(self.task.path(self.main),encoding="utf-8-sig") as h:
            names=sorted(set(m.group(2) for m in T.IMG.finditer(h.read())))
        return self.task.prints(names)

    def old(self):
        p=self.task.get("排版")
        return bool(p) and (p.get("源")!=digest(self.task.path(self.main)) or p.get("图")!=self.pictures()
            or p.get("程序")!=code() or p.get("页脚")!=(self.task.get("页脚") or "化学")
            or not p.get("成品") or any(digest(self.task.path(f))!=h for f,h in p.get("成品",{}).items()))


_CODE = []
def code():
    """检查程序与内置数据的指纹。升级后重新核对。"""
    if not _CODE:
        h = hashlib.sha256(); r = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for d in (r, os.path.join(r, "nbflow"), os.path.join(r, "nbdraw")):
            for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
                if f.endswith(".py"):
                    with open(os.path.join(d, f), "rb") as x: h.update(x.read())
        for f in ("scope.csv", "reactions.csv", "molecules.csv","constants.csv","potentials.csv","thermo.csv"):
            p = os.path.join(r, "..", "assets", "data", f)
            if os.path.exists(p):
                with open(p, "rb") as x: h.update(x.read())
        _CODE.append(h.hexdigest()[:12])
    return _CODE[0]


def finger(task, g):
    F = task.files(*DEPS[g]) if DEPS[g] else []; d = task.prints(F); d["程序"] = code(); d["约束"] = hashlib.sha256(json.dumps([task.get("约束"), task.get("需求")], ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12] if g in ("要求", "范围", "设计", "配图", "改动","结构","题面") else ""
    if g in ("嵌图","泄答","版面","要求"):
        d["排版"]=key(task.get("排版"),Ctx(task).old())
    if g in ("问题单","改动","配图","结构"): d["原稿图"]=key(task.get("原件"),task.get("原图"))
    if g=="新意": d["旧卷"]=key([digest(p) for p in task.get("旧卷",[])])
    return d


def _run(g, c):
    """→ (状态, 说明, 应改, 请核)"""
    t, need = c.task, c.need; r = None
    if g == "设计": r = design.check(t.path("设计.json"), need, c.kind, bool(t.get("自动")))
    elif g == "改动": r = change.gate(t, c.doc, need) if c.doc else None
    elif g == "问题单": r = finds.gate(t)
    elif g == "文稿":
        p = t.path("讲评稿.md")
        if not os.path.exists(p): return NOT, "还没有 讲评稿.md", [], []
        with open(p, encoding="utf-8-sig") as f: s = f.read()
        r = [f"还有没写完的地方：{x}" for x in T.holes(s)[:6]] + T.sketch(s) + ([] if len(s) > 400 else ["讲评稿太短，没有展开"]), []
    elif g in ("盲做", "看图", "复核"):
        if g != "看图" and not c.doc: return NOT, "还没有 试题.md", [], []
        s, m, bad = blind.gate(t, c.doc) if g == "盲做" else look.gate(t) if g == "看图" else review.gate(t, c.doc); return s, m, bad, []
    elif g == "配图":
        m, a, _ = figures.gate(t, c.doc, need)
        if os.path.exists(t.path("设计.json")) and c.kind in PLAN and "设计" in PLAN[c.kind]:
            from .store import load_json
            d = load_json(t.path("设计.json")); m += [f"设计卡里的 {f} 还没有写" for f in design.figures(d) if not os.path.exists(t.path(f))]
        if c.kind == "配图" and not figures.specs(t): m.append("还没有写 图/*.json")
        if c.kind=="配图" and not m and a: return MAN,"图已生成，需另核 "+ "，".join(a),[],a
        r = m, a
    elif g == "要求": return _need(c)
    elif c.kind == "讲评" and g == "方程式":
        from chemcheck import scan
        with open(t.path("讲评稿.md"), encoding="utf-8-sig") as f: rows, _ = scan(T.flat(f.read()))
        r = [f"方程式 {s} {msg}" for _, s, ok, msg, _ in rows if not ok], []
    elif c.kind == "讲评" and g == "版面":
        P = t.files("成品/*.docx")
        if not P or c.old(): return NOT if not P else OLD, "还没有排版" if not P else "讲评稿改过以后没有重新排版", [], []
        import lint_paper; r = [], lint_paper.typography(t.path(P[0]))
    elif not c.doc: return NOT, "还没有 试题.md", [], []
    elif g == "结构": r = figures.structure(t, c.doc, need)
    elif g == "题面": r = checks.surface(c.doc, need, c.kind)
    elif g == "一致":
        m,a=checks.consistent(c.doc)
        if "设计" in PLAN[c.kind]: m.extend(design.match(t,c.doc))
        r=m,a
    elif g == "范围": r = scope.check(c.doc, need)
    elif g == "方程式":
        m,a,note=checks.equations(c.doc)
        import route
        from .store import load_json
        number=0
        for f in figures.specs(t):
            d=load_json(t.path(f))
            if isinstance(d,dict) and d.get("方程式"):
                route.prepare(d); number+=1
        if number:
            label=f"{number} 个结构方程式的原子数与电荷守恒"
            note=label if note=="可核 0 个，守恒 0 个" else note+"，另有 "+label
        if not number and note=="可核 0 个，守恒 0 个" and not m and not a: return NA,"题中无可解析的独立方程式，路线另核",[],[]
        return BAD if m else OK,note,m,a
    elif g=="新意":
        if any(not os.path.exists(x) for x in t.get("旧卷",[])): return NOT,"旧卷未找到，无法完成指定比对",[],[]
        r=checks.novel(c.doc.path, t.get("旧卷",[]))
    elif g in ("嵌图", "泄答", "版面"):
        p = c.product()
        if not t.get("排版") or not p["学生版"]: return NOT, "还没有排版，运行 make", [], []
        if c.old(): return OLD, "试题或图改过以后没有重新排版", [], []
        r = figures.embedded(t, c.doc, p) if g == "嵌图" else checks.leaks(c.doc, p["学生版"]) if g == "泄答" else checks.layout(p["学生版"], next((t.path(f) for f in t["排版"]["成品"] if "学生版" in f and f.endswith(".pdf")),None))
    if g=="版面" and r is not None:
        from .rendering import pdf_problem
        for name in (t.get("排版") or {}).get("成品",{}):
            if name.endswith(".docx"):
                import lint_paper
                defects = lint_paper.position_errors(t.path(name))
                for msg in defects:
                    if msg in r[1]: r[1].remove(msg)
                    r[0].append(os.path.basename(name) + " " + msg)
            if name.endswith(".pdf"):
                problem=pdf_problem(t.path(name),t.path(name[:-4]+".docx"))
                if problem: r[0].append(problem)
    if r is None: return NOT, "条件还不具备", [], []
    if g in ("问题单","文稿","版面") and "复核" not in PLAN[c.kind] and not r[0] and r[1]:
        return MAN,"，".join(r[1]),[],r[1]
    return (BAD if r[0] else OK), "", r[0], r[1]


def _need(c):
    out = change.gate(c.task, c.doc, c.need) if c.kind == "改题" and c.doc else None
    from .publish import active
    if c.kind in ("讲评","审题") and (not active(c.task) or c.old()): return NOT,"还没有生成当前版本的成品",[],[]
    R = needs.evaluate(c.task, c.doc, c.need, {"成品": active(c.task), "改动": out}); c.task["约束结果"] = [[x["编号"], s, m] for x, s, m in R]
    bad = [f"{x['编号']} {x['原话']}：{m}" for x, s, m in R if s == BAD]; un = [f"{x['编号']} {x['原话']}：{m}" for x, s, m in R if s == NOT]; man = [f"{x['编号']} {x['原话']}：{m}" for x, s, m in R if s == MAN]
    if bad: return BAD, f"{len(R)} 条要求，{len(bad)} 条没有落实", bad + un, man
    if un: return NOT, f"{len(R)} 条要求，{len(un)} 条还没有对上", un, man
    return MAN if man else OK, f"{len(R)} 条要求全部有着落" + (f"，其中 {len(man)} 条请老师看" if man else ""), [], man


def run(task, names=None, log=True):
    """执行检查；文件没有变过的直接用上次结果。→ {项: 记录}"""
    c = Ctx(task); S = task.setdefault("检查", {}); out = {}
    for g in names or PLAN[c.kind]:
        f = finger(task, g); old = S.get(g)
        if old and old.get("指纹") == f and old["状态"] in (OK, BAD) and DEPS[g] and g != "要求": out[g] = old; continue
        try: s, m, bad, ask = _run(g, c)
        except Stop as e:
            s, m, bad, ask = (NOT if "还没有" in str(e) else BAD), str(e), [str(e)], []
            if log and "不是合法的 JSON" in str(e): adapt.trouble(task, "JSON 写法", f)
        except Exception as e:                                # 检查程序自己出错，绝不能算通过
            if os.environ.get("NBCHEM_DEBUG"): raise
            s, m, bad, ask = NOT, f"检查程序出错，没有得出结果：{type(e).__name__} {e}", [f"“{g}”没有检查成：{type(e).__name__} {e}"], []
        S[g] = out[g] = dict(状态=s, 说明=m, 应改=list(dict.fromkeys(bad)), 请核=list(dict.fromkeys(ask)), 时间=now(), 指纹=finger(task, g) if g == "要求" else f)
        if log and s in (OK,BAD) and g not in ("要求","盲做","复核","看图") and not any("还没有写" in x or "还没有画成" in x or "还没有配图" in x for x in bad):
            adapt.record(task,g,s==OK,key(f,bad),len(bad))
    if log: task.save()
    return out


def notes(task):
    """各项的“请核”，去重，交给复核逐条回答。"""
    S = task.get("检查", {}); return [f"{g}：{x}" for g in PLAN[task["任务"]] if g not in ("要求", "复核", "盲做", "看图") for x in S.get(g, {}).get("请核", [])]


def done(r): return r["状态"] in (OK, MAN, NA)
