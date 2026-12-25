"""约束台账：把老师原话里的每条要求记下来，一直跟到交付。能由程序核的由程序核，核不了的必须拿成品里的原句来对。"""
import os, re
from . import text as T

CN = dict(zip("一二三四五六七八九十", range(1, 11)), 两=2)
def num(s): return int(s) if s.isdigit() else CN.get(s, 0) if len(s) == 1 else 10 + CN.get(s[1:], 0) if s[0] == "十" else 0


N = r"[0-9]{1,3}|[一二两三四五六七八九十]"
RULES = [   # (类, 正则, 取值)
    ("步数上限", rf"(?:不超过|不多于|至多|最多|最长(?:路径)?(?:为)?|控制在|缩短到|压到|改成|改为|(?<![不无])限(?:定为|于)?)?\s*({N})\s*步(?:以内|之内|内|以下)", lambda m: num(m.group(1))),
    ("步数上限", rf"(?:不要超过|不超过|不多于|至多|最多|别超过|最长(?:路径)?(?:为)?|(?<![不无])限(?:定为|于)?)\s*({N})\s*步", lambda m: num(m.group(1))),
    ("总分", rf"(?<!每题)(?<!每小题)(?<!每题 )({N})\s*分(?!钟|析|子|布|散|离|液|别|之|数|问|开|段|步|为|成|类|值|档|层|级)(?:的)?", lambda m: num(m.group(1))),
    ("空数", rf"({N})\s*个?空(?!间|气)", lambda m: num(m.group(1))),
    ("题干字数", r"(?:题干|题面)[^，。；]{0,8}?(\d{2,4})\s*字(?:以内|之内|内|以下)?|(\d{2,4})\s*字(?:以内|之内|内)", lambda m: int(m.group(1) or m.group(2))),
]
SPOT = rf"第\s*({N})\s*题\s*第?\s*[（(]?\s*({N})\s*[）)]?\s*(?:小?问|小题|空)|第\s*[（(]?\s*({N})\s*[）)]?\s*(?:小?问|小题|空)|(最后一?(?:小?问|小题|空)|末[问空])|第\s*({N})\s*题|([A-D])\s*(?:选项|项)|(题干|题面|设问)"
MARK = r"要|必须|别|不能|不得|不可|避免|用|以|按|体现|包含|包括|结合|围绕|突出|保留|保持|至少|最好|尽量|注意|确保|只|换|改|加|删|贴近|联系|考查|设计|推断|参考|仿照|统一|放在|控制|每"
NOISE = r"帮我|给我|麻烦|请你?|谢谢|你好|老师|一下|吧|呢|啊|哦|可以吗|好吗|我想要?|我要|需要|的|了|出|来|道|题|个|份|套|做|写|命制?|编"


def spots(t):
    """“只改第（6）问”一类说法点到的位置 → ["（6）", "18（3）", "末问", "题18", "C项", "题干"]"""
    out = []
    t = re.sub(r"(?:根据|利用|结合|读懂|依据|参考|保留|沿用|不动|不改)(?:原有|原来|已有|原)?(?:题干|题面)(?:中|给出|信息|已知)*|(?:题干|题面)(?:条件|信息|已知|不动|不改|保持|不变|照旧|原样|给出)", "", t)
    for m in re.finditer(SPOT, t):
        a, b, c, d, e, f, g = m.groups(); v = f"{num(a)}（{num(b)}）" if a else f"（{num(c)}）" if c else "末问" if d else f"题{num(e)}" if e else f"{f}项" if f else g
        if v not in out: out.append(v)
    return out


def extract(text, F, kind, start=1):
    """原话 + 已识别的字段 → 台账条目。"""
    C, used = [], []
    # 去掉调用入口的前缀，完整原话仍单独保存在任务里。避免要求在试题中引用技能名。
    text=re.sub(r"^\s*(?:请(?:你)?\s*)?(?:(?:调用|使用|启用|用|按|根据)\s*)?[$/]?nbchem-exam-design(?:\s*(?:skill|技能))?[\s，,。:：]*","",text,flags=re.I)
    text=text.replace("学生卷","学生版").replace("教师卷","教师版")
    text = re.sub(r"(?:无需|不用|不需要|不要|不出|不生成|不交付|不必)(?:提供|输出|生成|导出)?\s*(?:PDF|DOCX|Word)", "", text, flags=re.I)
    exam = kind not in ("配图","审题","讲评")
    S = spots(text) if kind == "改题" else []
    local = [v for v in S if "（" in v or v=="末问"]
    def add(k, v, raw, how="程序"): C.append(dict(编号=f"C{start + len(C)}", 类=k, 值=v, 原话=raw, 核法=how))
    for k, r, f in RULES:
        if not exam and (k != "步数上限" or kind != "配图"): continue
        for m in re.finditer(r, text):
            if any(a < m.end() and m.start() < b for a, b in used) or not f(m): continue
            if k == "总分" and (f(m) < 2 or re.search(r"(?:细则|每[空题问小].{0,3}|扣|给|得)$", text[:m.start()])): continue
            if k == "总分" and len(local)==1 and not re.search(r"(?:整题|全题|全卷|总分|共|满分)[为是计约 ：:]*$", text[:m.start()]):
                add("小问分值", f(m), local[0] + " " + m.group().strip().rstrip("的"))
                C[-1]["位置"] = local[0]
            else: add(k, f(m), m.group().strip().rstrip("的"))
            if k=="步数上限":
                total=re.search(r"(?:合计|总计|总共|总(?:转化|反应)?(?:次数|数|步数)|累计)(?:控制在|为|应|要)?\s*$",text[:m.start()])
                if total:
                    C[-1]["口径"]="合计"
                    C[-1]["原话"]=total.group().strip()+C[-1]["原话"]
            used.append(m.span())
            if k != "总分" or not local: break
            # 修改末问时，单独保留整题总分和指定小问分值。
            if sum(c["类"] in ("总分","小问分值") for c in C)>=2: break
    if F.get("题量") and kind in ("命题", "专题", "文献改题"): add("题量", F["题量"], F["题量"])
    if exam and F.get("题型"): add("题型", F["题型"], F["题型"])
    for x in re.split("、", re.sub(r"（[^）]*）", "", F.get("排除", ""))): x and add("排除", x, f"不考{x}")
    if kind not in ("审题","讲评") and F.get("配图") in ("不配图", "要配图"): add("配图", F["配图"], F["配图"])
    elif kind not in ("审题","讲评") and "真实结构" in F.get("配图",""):
        add("结构图", "结构图", "有机物显示真实结构")
    # “学生版只留 B”“把 B、C 留空”要能与成图中的遮挡直接核对。
    group=r"([A-Z]\d?'?(?:\s*(?:、|和|与|，|,|及)\s*[A-Z]\d?'?)*)"
    mask=re.search(r"(?:只留(?:空)?|隐藏|遮住|设空|挖空|留空)\s*"+group+r"(?![A-Za-z0-9])",text)
    if not mask: mask=re.search(r"(?:把|将|让|仅|只)\s*"+group+r"\s*(?:处)?(?:留空|设空|隐藏|挖空|遮住)",text)
    if mask and kind not in ("审题","讲评"):
        add("路线设空", sorted(set(re.findall(r"[A-Z]\d?'?",mask.group(1)))),mask.group())
        C[-1]["精确"]=bool(re.search(r"只|仅",mask.group()))
    if kind == "改题" and "真实结构" in F.get("配图","") and re.search("路线|合成|保护", text):
        add("原题边界", "路线", "核对原料、目标、分值和已知的使用位置")
    if exam and re.search("学生版|教师版", text) and not re.search("只要学生版|只要教师版|不出教师版|不出学生版",text): add("交付", "学生版教师版分开", "学生版、教师版分开")
    for w in (() if kind=="配图" else ("Word", "PDF")):
        if re.search(w if w == "PDF" else r"word|docx", text, re.I): add("交付", w, w)
    if S: add("只改", "、".join(S), "改动位置 " + "、".join(S) + ("（其余不动）" if re.search(r"只|其余|其他|别的", text) else ""))
    # 没有被程序接住的要求，逐句列为“引文”：去掉已由字段接住的说法，还剩实在内容的，就是要求
    import intake
    cut = [r for _, r, _ in RULES] + ([SPOT] if kind == "改题" else []) + [r"(?:不要|不考|不含|别出|别考|避开|去掉|除了|排除)[^，。；]*", r"学生版|教师版|word|docx|pdf|分开|都要", r"高[一二三123]|学考|选考|高考|浙江卷?",
           r"选择性必修\s*\S?|选必\s*\S?|必修第?\s*\S册?|第\S章|第\S节", r"不要太难|别太难|简单[点些]?|中等|中档|难度\S{0,4}|由易到难|有?梯度|拔高|压轴", r"(?:不要|要|带|有|配)图|配图",
           rf"(?:{N})\s*[道个套份]\s*\S{{0,4}}?题", r"只改|其余|其他|不要?动|不变|只动|别的"] + [p for _, p in intake.TYPES + intake.USES]
    for cl in re.split(r"[，,。；;！!？?\n]", text):
        s = cl.strip()
        if not s or not re.search(MARK, s): continue
        rest = s
        for r in cut: rest = re.sub(r, "", rest, flags=re.I)
        rest = re.sub(NOISE + "|" + MARK + r"|[\s、：:“”\"'（）()]", "", rest)
        if kind == "配图" and re.search("画|图|结构|路线",s) and not re.search("必须|保留|标明|标注|显示|只留|隐藏|设空",s): continue
        if kind=="改题" and re.search("修改意见|不(?:是)?(?:很|太)?满意",s) and not re.search("保留|体现|保护|要求|利用",s): continue
        if mask and mask.group() in s and len(s.replace(mask.group(),"").replace("学生版","").strip())<5: continue
        if kind=="改题" and S and re.fullmatch(r"(?:有机)?(?:合成)?路线(?:设计)?",rest): continue
        if len(rest) >= 3: add("其他", s, s, "引文")
    return C


def loose(text, C):
    """原话里没有收进台账的句子，交给模型判断是不是要求。"""
    n = lambda s: re.sub(r"[\s、，,]", "", s)
    return [s.strip() for s in re.split(r"[，,。；;！!？?\n]", text) if len(s.strip()) > 5 and not any(n(s) in n(c["原话"]) or n(c["原话"]) in n(s) for c in C)]


def evaluate(task, doc, need, extra):
    """→ [(条目, 状态, 说明)]；状态：通过 / 未通过 / 未执行 / 待人工"""
    out = []
    for c in task.get("约束", []):
        if c.get("撤销"): continue
        out.append((c, *_one(task, c, doc, need, extra)))
    return out


def _one(task, c, doc, need, extra):
    k, v = c["类"], c["值"]
    if c["核法"] == "引文":
        q = c.get("引文")
        if c.get("说明") and not q: return "待人工", c["说明"]
        if not q: return "未执行", f"运行 confirm {c['编号']} --quote \"成品里落实这条要求的原句\""
        if len(T.norm(q)) < 4: return "未通过", "引文至少四个有效字符"
        body = doc.has(q) if doc else False
        if not doc:
            files = {"审题":["审题单.md"],"讲评":["讲评稿.md"],"配图":["图/*.json"]}.get(task["任务"],[])
            for f in task.files(*files):
                with open(task.path(f),encoding="utf-8-sig") as stream:
                    if T.norm(q) in T.norm(stream.read()): body=True; break
        return ("通过", f"见“{q[:40]}”") if body else ("未通过", f"原来引用的“{q[:30]}”在成品里已经找不到，重新确认")
    if k == "结构图":
        import stamp
        from . import figures
        from .store import load_json
        N = []
        for name in figures.specs(task):
            spec = load_json(task.path(name))
            if not isinstance(spec,dict): continue
            f = figures.outputs(name, spec).get("教师")
            if f and (not doc or f in doc.images(True)) and os.path.isfile(task.path(f)):
                mark = stamp.read(task.path(f)) or {}
                if mark.get("结构") and not mark.get("空框"): N.append(f"{os.path.basename(f)} 有 {len(mark['结构'])} 个结构")
        if N: return "通过", "，".join(N)
        if doc and any(os.path.basename(f).startswith("原图") for f in doc.images(True)):
            return "待人工", "沿用原稿图，需对照原图核实结构"
        return "未通过", "没有核实到教师版的实际结构图，完成 图/*.json 后运行 next"
    if k=="路线设空":
        import stamp
        from . import figures
        active=figures.current(task)
        included=doc.images(False) if doc else active
        found=set()
        for name in active:
            if name not in included: continue
            tag=stamp.read(task.path(name)) or {}
            if tag.get("版本")=="学生版" and tag.get("类型")=="scheme": found.update(tag.get("空框",[]))
        ok=found==set(v) if c.get("精确") else set(v)<=found
        return ("通过" if ok else "未通过","学生图实际设空 "+("、".join(sorted(found)) or "无")+"，要求 "+"、".join(v))
    if k == "原题边界":
        from . import change
        if not doc: return "未执行", "请先填写改动.json 的路线核对"
        return change.route_contract(task,doc)
    if k == "步数上限":
        from . import network
        return network.assess(task,v,c.get("口径")=="合计")


    if k == "交付":
        if v == "聊天": return "通过", ""
        files=extra.get("成品") or []
        requests={x["值"] for x in task.get("约束",[]) if x["类"]=="交付" and not x.get("撤销")}
        both="学生版教师版分开" in requests or v=="学生版教师版分开"
        relevant=[name for name in files if v not in ("Word","PDF") or name.endswith(".docx" if v=="Word" else ".pdf")]
        if both:
            missing=[label for label in ("学生版","教师版") if not any(label in name for name in relevant)]
            if missing: return "未执行", "、".join(missing)+" 缺少"+(v if v in ("Word","PDF") else "成品")+"，请运行 make"
        if not relevant: return "未执行","成品还没有生成，运行 make"
        if v=="学生版教师版分开": return "通过","学生版和教师版各自成卷"
        return "通过","、".join(os.path.basename(x) for x in relevant)


    if k == "配图" and task["任务"]=="配图":
        from . import figures
        n = len(figures.specs(task))
        return ("通过",f"已写 {n} 份图说明") if n and v=="要配图" else ("未通过","请核对配图要求")
    if doc is None: return "未执行", "还没有 试题.md"
    if k == "小问分值":
        from . import change
        loc = change.target(c["位置"],change.blocks(doc.stu))
        if len(loc)!=1: return "未通过","无法唯一定位该小问，请写明题号和问号"
        score=sum(r["score"] or 0 for r in doc.rows if (r["no"] + r["label"]).startswith(loc[0]))
        return ("通过",f"{loc[0]} 采分点合计 {score:g} 分") if score==v else ("未通过",f"{loc[0]} 应为 {v} 分，实际为 {score:g} 分")
    if k == "总分":
        t = doc.total
        return ("通过", f"共 {t} 分") if v == t else ("未通过", f"要求 {v} 分，现在是 {t} 分")
    if k == "题量":
        m = [int(x) for x in re.findall(r"\d+", v)]; n = len(doc.items); lo, hi = (m[0], m[-1]) if m else (0, 99); hi = 99 if "以上" in v else hi
        return ("通过", f"{n} 题") if lo <= n <= hi else ("未通过", f"要求 {v}，现在 {n} 题")
    if k == "空数":
        from . import blind
        n = sum(1 for _,no,_ in blind.keys(doc) if doc.item(no).kind != "选择"); return ("通过", f"{n} 空") if n == v else ("未通过", f"要求 {v} 空，现在 {n} 空")
    if k == "题干字数":
        w = {x.no: len(re.sub(r"\s", "", T.plain(x.stem))) for x in doc.items}; bad = {a: b for a, b in w.items() if b > v}
        return ("未通过", "；".join(f"第 {a} 题题干 {b} 字" for a, b in bad.items()) + f"，要求 {v} 字以内") if bad else ("通过", "；".join(f"第 {a} 题 {b} 字" for a, b in w.items()))
    if k == "题型":
        kinds = {x.kind for x in doc.items}; w = set(); re.search("单选|(?<!非)选择", v) and w.add("选择"); re.search("大题|推断|流程|实验|说理|合成|填空", v) and w.add("大题")
        if not w: return "待人工", f"请按{v}核对题型和设问内容"
        miss = w - kinds; return ("未通过", f"要求{v}，现在没有{'、'.join(miss)}") if miss else ("通过", "、".join("选择题" if x=="选择" else "非选择题" for x in sorted(kinds)))
    if k == "排除":
        from . import scope
        bad = [x for x in scope.check(doc, {"排除": v})[0] if "说过不考" in x]; return ("未通过", bad[0]) if bad else ("通过", "题面、答案、解析里都没有出现")
    if k == "配图":
        n = len(doc.images(True)); return ("通过", f"{n} 处图") if (n == 0) == (v == "不配图") else ("未通过", f"{v}，现在有 {n} 处图")
    if k == "只改":
        m, a = extra.get("改动") or (["还没有做改动对照"], []); return ("未通过", m[0]) if m else ("通过", "未指定题段的规范化文字无差异，版式和图面另核")
    return "待人工", ""
