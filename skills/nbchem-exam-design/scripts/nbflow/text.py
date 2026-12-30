"""把 试题.md 读成有结构的内容：题、分问、空、选项、答案表、解析。检查程序都从这里取，不各写一套。"""
import os, re
from .store import Stop
from .option_equations import join_lines
from .reading import PUNCT

IMG = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)(?:\{cm=([\d.]+)\})?")
BLANK = re.compile(r"\[\[(.+?)(?:\|\|(\d+))?\]\](?!\])")
ITEM = re.compile(r"^\s*(?:#+\s*)?(\d{1,2})\s*[．.、]\s*(?!\d)")
SUB = re.compile(r"^\s*(?:#+\s*)?[（(]\s*(\d{1,2})\s*[）)]")
CIRC = "①②③④⑤⑥⑦⑧⑨"
KEY = r"(?m)^#+\s*(?:[一二三四五六]、)?\s*(?:参考答案|答案与|答案及|标准答案)[^\n]*$"
ANA = r"(?m)^#+\s*(?:[一二三四五六]、)?\s*(?:试题)?(?:逐个?[项题问])?解析[^\n]*$"
ARC = r"(?m)^#+\s*(?:[一二三四五六]、)?\s*命题档案[^\n]*$"
ORG = re.compile(r"有机|结构简式|键线式|官能团|同分异构|合成路线|酯化|芳香|苯环|烯烃|炔烃|醇羟基|酚羟基|羧基|醛基|酯基|卤代烃|单体")


def norm(s):
    """比对用：去掉标记、空白和不影响意思的写法差别。"""
    s = IMG.sub("[图]", str(s)); s = re.sub(r"</?\w+>|\*\*|ce(?=\{)|[_^{}\s\u00a0\u2002]|\|\|\d+", "", s)
    for a, b in ("−-", "–-", "－-", "＝=", "══", "（(", "）)", "，,", "；;", "：:", "＋+", "×*", "·•"): s = s.replace(a, b)
    return s.replace("[[", "").replace("]]", "").strip("。. ;,")


def plain(s): return re.sub(r"</?\w+>|\*\*|ce(?=\{)|[_^{}]", "", IMG.sub("", s))


def width(s): return sum(1 if ord(c) > 0x2e00 else .5 for c in norm(s))


def letters(value):
    """只处理选择题标记。不把分子式、步骤顺序或结构标签当成无序集合。"""
    s=re.sub(r"[\s,，、和与及]","",plain(str(value))).upper()
    if re.fullmatch("[A-D]{1,4}",s) and len(s)==len(set(s)): return "".join(sorted(s))
    return ""


def size_limits(stem):
    """只承认题面明写的项数上下限。‘至少两项’不能被解释成‘恰好两项’。"""
    from .quantities import num
    s=re.sub(r"\s","",stem)
    unit=r"(?:个选项|个说法|项|个)"
    digit=r"([一二两三四1234])"
    condition=r"(?:是|为|的)?(?:正确|错误|符合题意|不正确|满足要求)"
    pair=re.search(r"(?:有|选出|选择)"+digit+unit+r"?(或|或者|到|至|[-～~—])"+digit+unit+condition,s)
    if pair:
        a,b=num(pair[1]),num(pair[3])
        return sorted({a,b}) if pair[2] in ("或","或者") else list(range(a,b+1))
    lower=re.search(r"(?:不少于|最少|至少|不低于)(?:有|选|选出)?"+digit+unit+condition,s)
    upper=re.search(r"(?:至多|最多|不多于|不超过)(?:有|选|选出)?"+digit+unit+condition,s)
    if not lower: lower=re.search(r"(?:有|选出)"+digit+unit+r"(?:或|及|或者)?(?:以上|更多)(?:个)?(?:选项|说法|项)?"+condition,s)
    if not lower:
        lower=re.search(r"(?:有|选出)"+digit+unit+r"(?:或|及|或者)\1"+unit+r"以上(?:的)?(?:选项|答案|说法)?"+condition,s)
    if lower or upper: return list(range(num(lower[1]) if lower else 1,(num(upper[1]) if upper else 4)+1))
    if re.search("有多个(?:选项|说法)"+condition,s): return [2,3,4]
    return None


def choice_count(stem):
    sizes=size_limits(stem)
    if sizes is not None: return sizes[0] if len(sizes)==1 else None
    s=re.sub(r"\s+","",stem)
    m=re.search(r"(?:恰有|恰好有|只有|有且仅有|有|选出)([一二两三123])(?:个选项|个说法|项|个)(?:是|为|的)?(?:正确|错误|符合题意|不正确|满足要求)|(?:符合题意|正确|错误)(?:的)?(?:选项|说法)?(?:恰有|只有|有且仅有|有|共|为)([一二两三123])(?:个|项)(?!或|以上|以下)",s)
    if not m: return None
    from .quantities import num
    return num(m[1] or m[2])


def multiple(stem):
    return any(x>1 for x in (size_limits(stem) or [])) or (choice_count(stem) or 0)>1 or bool(re.search(r"多项选择|多选题|[（(【]多选|有(?:多个|两[个项]|两项或|一个或多|一项或多)|不定项选择|选出所有",stem))


class Item:
    def __init__(self, no, text):
        self.no, self.text = no, text; self.options, self.parts, self.blanks = {}, {}, []
        for l in join_lines(text.split("\n")):
            m = re.match(r"^\s*([A-D])\s*"+PUNCT+r"\s*(.*)$", l)
            if m and m.group(1) not in self.options: self.options[m.group(1)] = m.group(2)
        n = None; circ = ""
        for l in text.split("\n"):
            m = SUB.match(l)
            if m and int(m.group(1)) >= 1: n = int(m.group(1)); circ = ""; self.parts[n] = ""
            if n: self.parts[n] += l + "\n"
            for x in re.finditer(r"[①②③④⑤⑥⑦⑧⑨](?=[^①②③④⑤⑥⑦⑧⑨])|" + BLANK.pattern, l):
                if x.group()[0] in CIRC and (l[max(0, x.start() - 1):x.start()] in ("第", "和", "与", "、") or re.match(r"[步个号种处]", l[x.end():x.end() + 1])): continue
                if x.group()[0] in CIRC: circ = x.group()[0] if (m and x.start() <= m.end() + 1) or not l[:x.start()].strip() or l[:x.start()].rstrip().endswith(("。", "；", "]]")) else circ
                else:
                    k = re.search(r"(?<![第和与、])([①②③④⑤⑥⑦⑧⑨])(?![步个号种处])[^①②③④⑤⑥⑦⑧⑨\[\]]{0,8}$", l[:x.start()])          # “图中①是 [[…]]，②是 [[…]]”
                    self.blanks.append(dict(label=(f"（{n}）" if n else "") + (circ or (k.group(1) if k else "")), ans=x.group(1), line=l))
        if len(self.options) < 3: self.options = {}
        self.kind = "选择" if self.options and not self.blanks else "大题"
        m = re.search(r"[（(]\s*(\d{1,2})\s*分\s*[）)]", text.split("\n")[0]); self.score = int(m.group(1)) if m else None

    @property
    def stem(self):
        t = re.split(r"(?m)^\s*(?:A\s*"+PUNCT+r"|[（(]\s*1\s*[）)])", self.text)[0]; return t


def label(s):
    """“18(4)②”“（4） ②” → ("18", "（4）②")"""
    s = re.sub(r"\s", "", plain(s)).replace("(", "（").replace(")", "）"); m = re.match(r"^(?:第)?(\d{1,2})?(?:题)?((?:（\d{1,2}）)?[①②③④⑤⑥⑦⑧⑨]?)", s)
    return (m.group(1) or "", m.group(2)) if m else ("", "")


class Doc:
    def __init__(self, path):
        if not os.path.exists(path): raise Stop(f"还没有 {os.path.basename(path)}。")
        import build_paper
        with open(path, encoding="utf-8-sig") as f: self.src = f.read()
        self.path = path
        try: self.stu, self.tea = build_paper.edition(self.src, False), build_paper.edition(self.src, True)
        except SystemExit as e: raise Stop(str(e)) from e
        # 题面：学生看到的部分，保留 [[答案]]
        L, only = [], None
        for l in self.src.split("\n"):
            s = l.strip()
            if s in ("%t{", "%s{"): only = s[1]; continue
            if s in ("%t}", "%s}"): only = None; continue
            m = re.match(r"%([ts])\s+(.*)$", s)
            if (only or (m and m.group(1))) == "t": continue
            L.append(m.group(2) if m else l)
        self.q="\n".join(L)
        headers=[m.start() for r in (KEY,ANA,ARC) for m in [re.search(r,self.q)] if m]
        self.leak=bool(headers)
        if headers: self.q=self.q[:min(headers)]
        t = "\n".join(re.sub(r"^\s*%t\s+", "", l) for l in self.src.split("\n") if l.strip() not in ("%t{", "%t}", "%s{", "%s}"))
        P = [(n, m) for n, r in (("key", KEY), ("ana", ANA), ("arc", ARC)) for m in [re.search(r, t)] if m]; P.sort(key=lambda x: x[1].start()); self.key = self.ana = self.arc = ""
        for i, (n, m) in enumerate(P): setattr(self, n, t[m.end():P[i + 1][1].start() if i + 1 < len(P) else len(t)])
        self.items = self._items()
        section=""
        for it in self.items:
            start=re.search(rf"(?m)^\s*(?:#+\s*)?{it.no}\s*[．.、]",self.q)
            if start:
                headers=re.findall(r"(?m)^.*(?:单项选择|单选题|多选题|多项选择|不定项选择|非选择题|只有一项|只有一个选项|有多个选项).*$",self.q[:start.start()])
                section=headers[-1] if headers else ""
            local=size_limits(it.stem)
            override=local is not None or choice_count(it.stem) or re.search("单选|只有一个|只有一项|多选|不定项",it.stem)
            it.sizes=local if override else size_limits(section)
            it.fixed=choice_count(it.stem) if override else choice_count(section)
            it.multi=it.kind=="选择" and (multiple(it.stem) or (multiple(section) and it.fixed!=1 and not re.search("单选|只有一个|只有一项",it.stem)))
        # 合写答案与推导的教师稿也逐题核，严格沿用解析长度、内容和选项覆盖要求。
        if not self.ana.strip() and re.search(r"(?m)^#+\s*(?:参考)?答案(?:与|及)(?:解析|核算|解答|详解)\s*$",t):
            self.ana=self.key
        self._key(); self._ana()

    def _items(self):
        out, cur, last = [], None, None
        for l in self.q.split("\n"):
            m = ITEM.match(l)
            if m: last = int(m.group(1)); cur = [l]; out.append([str(last), cur]); continue
            # --- 只表示换页。长题可跨页，直到新题号或章节标题才结束，不能漏掉后页的图和分问。
            if re.match(r"^\s*##", l): cur = None; continue
            if cur is not None: cur.append(l)
        if not out and SUB.search(self.q.replace("\n", "\n")): out = [["1", self.q.split("\n")]]
        return [Item(n, "\n".join(b)) for n, b in out]

    def item(self, no): return next((x for x in self.items if x.no == str(no)), None)

    def _key(self):
        self.letters, self.rows = {}, []; no = self.items[0].no if len(self.items) == 1 else ""; nums = []
        self.points,self.key_issues={},[]
        def record(mapping,n,v,what):
            if n in mapping and mapping[n]!=v: self.key_issues.append(f"第 {n} 题的{what}有两种记录")
            mapping[n]=v
        for l in self.key.split("\n"):
            s = l.strip()
            if s.startswith("|"):
                import build_paper
                C = build_paper.cells(s)
                if re.match(r"^[:\-\s|]+$", s): continue
                if re.match(r"题\s*号", C[0]) and any(c.isdigit() for c in C[1:]): nums = C[1:]; continue
                # 表头可加冒号、强调和题型/每题分值说明。不能把“答案解析”等任意前缀当作答案行。
                heading=norm(C[0]).replace("：",":")
                answer_head=re.fullmatch(r"(?:参考)?答案(?:\((?:[单双多]选题?|选择题|每(?:小)?题\d+(?:\.\d+)?分)\))?:?",heading)
                if answer_head and nums:
                    if len(C)!=len(nums)+1: self.key_issues.append("答案表的题号与答案列数不同")
                    for n,c in zip(nums,C[1:]):
                        if letters(c): record(self.letters,n,letters(c),"答案")
                    continue
                if re.fullmatch("分值|分数|赋分|分",C[0]) and nums:
                    if len(C)!=len(nums)+1: self.key_issues.append("答案表的题号与分值列数不同")
                    for n,c in zip(nums,C[1:]):
                        v=re.fullmatch(r"(\d+(?:\.\d+)?)\s*分?",plain(c))
                        if v: record(self.points,n,float(v[1]),"分值")
                        else: self.key_issues.append(f"第 {n} 题的分值无法核对")
                    continue
                if C[0].isdigit() and len(C)>1 and letters(C[1]) and (not self.item(C[0]) or self.item(C[0]).kind=="选择"):
                    record(self.letters,C[0],letters(C[1]),"答案")
                    if len(C)>2 and re.fullmatch(r"\d+\s*分?",C[2]): record(self.points,C[0],int(C[2].rstrip("分")),"分值")
                    continue
                a, b = label(C[0]); a = a or no
                if (b or a and re.match(r"^\d", C[0])) and len(C) >= 3 and not re.search("空|题号", C[0]):
                    p = re.search(r"\d+(?:\.\d+)?", C[2]); self.rows.append(dict(no=a, label=b, ans=C[1], score=float(p.group()) if p else None, rule=C[3] if len(C) > 3 else ""))
                continue
            for m in re.finditer(r"(?<![\d.])(\d{1,2})\s*[．.、]\s*([A-D](?:[、,， ]*[A-D]){0,3})(?![A-Za-z])", s): self.letters.setdefault(m.group(1), letters(m.group(2)))
            m = re.match(r"^(?:#+\s*)?(?:第\s*)?(\d{1,2})\s*(?:题|[．.、])", s)
            if m and self.item(m.group(1)): no = m.group(1)

    def _ana(self):
        self.why = {}; cur = self.items[0].no if len(self.items) == 1 else None
        for l in self.ana.split("\n"):
            m = re.match(r"^\s*(?:#+\s*)?(?:<b>)?(?:第\s*)?(\d{1,2})\s*(?:题|[．.、])(?!\d)", l)
            if m and self.item(m.group(1)): cur = m.group(1)
            if cur: self.why[cur] = self.why.get(cur, "") + l + "\n"

    def images(self, teacher): return [m.group(2) for m in IMG.finditer(self.tea if teacher else self.stu)]
    @property
    def organic(self): return len(set(ORG.findall(self.q))) >= 2 or bool(re.search(r"有机合成|有机推断|合成路线|有机物|键线式",self.q))
    @property
    def total(self):
        S = [x.score for x in self.items]
        if S and all(S): return sum(S)
        total=0
        for it in self.items:
            scores=[r["score"] for r in self.rows if r["no"]==it.no]
            if it.score: total+=it.score
            elif scores and all(scores): total+=sum(scores)
            else: return None
        return total or None
    def has(self, quote): q = norm(quote); return len(q) >= 4 and q in norm(self.src)


def flat(raw):
    """[[答案]] 换成答案本身，用于扫描方程式。"""
    return BLANK.sub(lambda m: m.group(1), raw)


ARR = r"(?:→|⟶|⟹|—+>|-+>|=+>)"
def chains(t):
    """用文字箭头连成的路线：一行里至少两个箭头，中间没有标点。带条件的单个箭头 →[…]→ 算一个。"""
    out = []
    for l in t.split("\n"):
        if l.lstrip().startswith(("|--", "|:")): continue
        s = re.sub(r"→\[[^\]]*\]→", "⟶", IMG.sub("", l))
        m = re.search(rf"[^，。；、：:|→⟶]{{1,40}}{ARR}[^，。；、|]{{1,60}}?{ARR}[^，。；、|]{{1,40}}", s)
        if m: out.append(m.group().strip())
    return out


def sketch(t):
    """字符画、mermaid、LaTeX 一类排不出来的写法。"""
    out = []
    if re.search(r"```|(?m:^\s*(?:graph|flowchart)\s+(?:TD|LR|TB|RL))", t): out.append("有代码块或 mermaid，排不进试卷。图用 图/*.json 画")
    if re.search(r"\\ce\{|\$[^$\n]{2,}\$|\\(?:frac|text|rightarrow|mathrm)", t): out.append("有 LaTeX 写法。化学式写 ce{…}，上下标写 _{…}、^{…}")
    if re.search(r"(?m)^\s*[|/\\\s_\-+=<>O]{0,20}[/\\|]{1,}[\s/\\|_\-]{2,}[|/\\]\s*$", re.sub(r"(?m)^\s*\|.*\|\s*$", "", t)): out.append("像是用字符拼的结构或装置，改用程序画图")
    m = re.search(r"[^\n]{0,16}(?<![<!\-])(?:-{1,2}>|=>|<-{1,2}(?![>\-]))[^\n]{0,16}", re.sub(r"<!--.*?-->", "", t, flags=re.S))
    if m: out.append(f"“{m.group().strip()}”用了键盘箭头，排出来仍是“->”。方程式写“ = ”或 =[条件]=，可逆写 ⇌，带条件的转化写 →[条件]→，文字里写“A→B”；路线画成图")
    m = re.search(r"[（(]\s*[1-5]\s*级\s*[）)]|(?:设问)?级别\s*[:：]?\s*[1-5](?!\d)|(?<![\d.])[1-5]\s*级(?:设问|难度|推理)", t)
    if m: out.append(f"“{m.group().strip()}”是设计卡里的设问级别，只给命题人看，不要写进试题、答案和解析")
    return out


HOLE = r"待填|待补|待定|TODO|XXX|xxx|（此处|\[此处|（题干）|（设问）|此处插入|……(?=\s*(?:\n|$))|<填|＜填|〔填"
def holes(t):
    M = list(re.finditer(HOLE, t))
    if not M: return []
    m = M[0]; s = f"“{t[max(0, m.start() - 10):m.end() + 14].replace(chr(10), ' ').strip()}”"
    return [f"{len(M)} 处，第一处在 {s}" if len(M) > 1 else s]
