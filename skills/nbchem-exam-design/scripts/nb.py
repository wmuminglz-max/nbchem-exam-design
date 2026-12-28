#!/usr/bin/env python3
"""NBchem 流程入口。一条命令走到底：反复运行 next，它会检查上一步、说清当前这一步，全部通过才放行交付。
  nb.py update [--check | --on | --off] [--json]             查新版或开关自动检查，不安装
  nb.py start "老师的原话" [--file 试卷.docx …] [--auto]     开工：问清需求，建任务文件夹
  nb.py answer "1A 2C" [--set 范围=选必1第三章]               老师回答以后
  nb.py next                                                检查刚做的，给出下一步（平时只用这一条）
  nb.py add "老师后来提的要求"　drop C3 --why "老师撤回"         要求有变化
  nb.py confirm C3 --quote "成品里的原句"                     说明某条要求落实在哪里
  nb.py make　check                                         重画、重排、重查全部
  nb.py look --cannot　blind --judge "18（2）=一致|取代位置和连接次序相符"　review --after "改了什么"
  nb.py status　deliver [--draft]　audit                      进度、交付、重算验收单
  nb.py probe　level 逐步|标准|自主|自动                        校准或指定引导档（可选）
WorkBuddy、Claude Code 和 Codex 共用这一份，环境自动识别。任务记录存在任务文件夹的 任务.json 里，不要手改。"""
import argparse, json, os, re, shutil, subprocess, sys, uuid, shlex, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import nbenv, stamp
from nbflow import VERSION, adapt, blind, checks, design, figures, finds, gates, host, look, needs, probe, report, review, store, publish, text as T
from nbflow.gates import BAD, MAN, NOT, OK, OLD
from nbflow.store import Stop

STEPS = {"设计": ["设计"], "配图": ["配图"], "写题": ["题面", "一致", "方程式", "范围", "结构", "配图"], "改稿": ["改动", "题面", "一致", "方程式", "范围", "结构", "配图"], "成品": ["嵌图", "泄答", "版面", "新意"], "要求": ["要求"], "盲做": ["盲做"], "看图": ["看图"], "复核": ["复核"], "问题单": ["问题单"], "文稿": ["文稿", "方程式", "版面"]}
FLOW = {"改题": ["改稿", "成品", "要求", "盲做", "看图", "复核"], "解析": ["写题", "成品", "要求", "盲做", "看图", "复核"], "审题": ["看图", "问题单", "要求"], "配图": ["配图", "要求", "看图"], "讲评": ["文稿", "要求", "看图"]}
FULL = ["设计", "配图", "写题", "成品", "要求", "盲做", "看图", "复核"]


def q(s):
    if os.name=="nt": return "'" + s.replace("'","''") + "'" if re.search(r"[^a-zA-Z0-9_.:/\\-]",s) else s
    return shlex.quote(s)


def cmd(*a):
    """给出能直接复制的命令，解释器和脚本都用绝对路径。"""
    p = [q(sys.executable), q(os.path.join(HERE, "nb.py")), *a]; amp = "& " if os.name == "nt" and p[0][0] in ("'",chr(34)) and not os.environ.get("PROMPT") and not os.environ.get("MSYSTEM") else ""
    return amp + " ".join(p)
def go(task, *a): return cmd(*a, "--dir", q(task.dir))


def card(name, tier):
    """步骤卡：assets/steps/<名>.md。自主档只给“做什么”“过关”，标准档加“写法”，逐步档再加“细做”。"""
    p = os.path.join(HERE, "..", "assets", "steps", name + ".md")
    with open(p, encoding="utf-8") as f: P = re.split(r"(?m)^## ", f.read())[1:]
    want = {"自主": ("做什么", "过关"), "标准": ("做什么", "写法", "过关"), "逐步": ("做什么", "写法", "细做", "过关")}[tier]; out = []
    for x in P:
        h, _, b = x.partition("\n")
        if h.strip() in want: out.append((f"【{h.strip()}】\n" if h.strip() != "做什么" else "") + b.strip())
    return "\n".join(out).replace("{SKILL}", os.path.normpath(os.path.join(HERE, "..")))


def show(items, tier, head="要改"):
    X = list(dict.fromkeys(items))
    if not X: return
    k = 1 if tier == "逐步" else 12; print(f"\n{head} {len(X)} 条" + ("，先改这一条，改完再运行 next：" if tier == "逐步" and len(X) > 1 else "："))
    for i, x in enumerate(X[:k], 1): print(f"  {i}. {x}")
    if len(X) > k and tier != "逐步": print(f"  另有 {len(X) - k} 条，改完这些再看")


def write(path, x):
    with open(path, "w", encoding="utf-8") as f: f.write(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, indent=1) + "\n")


# ---------------------------------------------------------------- 开工
def recalc(task):
    active=[c for c in task["约束"] if not c.get("撤销")]
    caps=[c["值"] for c in active if c["类"]=="步数上限"]
    task["步数上限"]=min(caps) if caps else None
    if "基础需求" not in task: task["基础需求"]=dict(task.get("需求",{}))
    task["需求"]=dict(task["基础需求"])
    for name in ("配图","难度"):
        values=[x["值"] for x in active if x["类"]==name]
        if values: task["需求"][name]=values[-1]
        elif any(x["类"]==name for x in task["约束"]): task["需求"].pop(name,None)
    if any(x["类"]=="排除" for x in task["约束"]): task["需求"]["排除"]="、".join(x["值"] for x in active if x["类"]=="排除")
    if task["状态"] not in ("待回答","进行中"): task["状态"]="进行中"


def ledger(task, J):
    F=J["已说清"]; task["基础需求"]={**J["默认"],**F}; task["需求卡"]=J.get("需求卡","")
    C=needs.extract(task["原话"],F,J["任务"])
    prior=task.get("约束",[])
    old={(x["类"],str(x["值"])):x for x in prior if not x.get("后加")}
    seq=max([int(x["编号"][1:]) for x in prior]+[0])
    for c in C:
        prev=old.get((c["类"],str(c["值"])))
        if prev: c.update(prev)
        else: seq+=1; c["编号"]=f"C{seq}"
    task["约束"]=C+[x for x in prior if x.get("后加")]
    recalc(task)


def start(a):
    import intake
    text = intake.load(a.text); J = intake.analyse(text, [os.path.basename(f) for f in a.file], a.answers, a.set, a.task, a.auto); d = a.dir or os.path.join(os.getcwd(), "NBchem-" + store.slug(J["任务"] + re.sub(intake.NEW + "|帮我|给我|请", "", text)))
    if not a.dir:
        b, i = d, 2
        while os.path.exists(os.path.join(d, store.NAME)): d = f"{b}-{i}"; i += 1
    for f in a.file + a.old:
        if not os.path.isfile(f): raise Stop(f"找不到附件 {f}。写完整路径")
    if (os.path.realpath(d)+os.sep).startswith(os.path.realpath(os.path.join(HERE, "..")) + os.sep): raise Stop("任务文件夹不能放在 Skill 自己的目录里。先切换到老师的工作目录，或用 --dir 指定")
    h = a.host or host.name(); t = store.create(d, dict(编号=uuid.uuid4().hex[:8], 版本=VERSION, 原话=text, 任务=J["任务"], 附件=[os.path.basename(f) for f in a.file], 指定任务=a.task, 自动=a.auto, 环境=h, 指定环境=a.host or "", 模型=a.model or "", 状态="待回答", 建立=store.now(), 旧卷=[os.path.abspath(x) for x in a.old]))
    materials(t, a.file); t["J"] = {"answers": a.answers, "set": a.set}; settle(t, J); t.save(); print(f"任务文件夹：{t.dir}　环境：{h}"); opening(t, J)


def materials(t, files):
    """老师的附件拷进任务文件夹（原件不动）。试卷另抽出图片，并转成能直接改的 试题.md。"""
    n = 0
    t["原图"]={}
    for f in files:
        e = os.path.splitext(f)[1].lower(); first = e in (".docx", ".pdf", ".md", ".txt") and not t.files("原稿.*"); dst = t.path("原稿"+e) if first else t.path("附件",os.path.basename(f))
        os.makedirs(os.path.dirname(dst),exist_ok=True)
        if os.path.exists(dst): raise Stop(f"附件重名 {os.path.basename(f)}，请给不同文件使用不同名称")
        shutil.copy2(f,dst)
        if first: t["原件"]=store.digest(dst)
        if first and e in (".txt",".md"):
            with open(dst,encoding="utf-8-sig",errors="replace") as h: raw=h.read()
            for rel in dict.fromkeys(m.group(2) for m in T.IMG.finditer(raw)):
                if not re.fullmatch(r"图/[^/\\]+\.(?:png|jpg|jpeg)",rel,re.I): continue
                source=os.path.join(os.path.dirname(f),rel)
                if os.path.isfile(source) and not os.path.islink(source):
                    shutil.copy2(source,t.path(rel)); t["原图"][rel]=store.digest(t.path(rel))
        if not first or e != ".docx": continue
        for x in stamp.in_docx(dst):
            n += 1; ext = os.path.splitext(x["名"])[1].lower() or ".png"
            rel=f"图/原图-{n}{ext}"
            with open(t.path(rel), "wb") as h: h.write(x["字节"])
            t["原图"][rel]=store.digest(t.path(rel))


def draft(t):
    """改题、写解析：由原稿生成 试题.md 初稿，图片换成原图的引用。"""
    from readdoc import read
    f = next(iter(t.files("原稿.docx", "原稿.md", "原稿.txt", "原稿.pdf")), None)
    if not f: return False
    s = read(t.path(f))
    if f.endswith(".md") and "%t{" in s and re.search(T.KEY,s):
        write(t.path("试题.md"),s); return True
    I = iter(sorted(t.files("图/原图-*.*"),key=lambda x:int(re.search(r"原图-(\d+)",x).group(1)) if re.search(r"原图-(\d+)",x) else 0)); s = re.sub(r"\[图\]", lambda m: (lambda x: f"![]({x}){{cm=6}}" if x else "[图]")(next(I, None)), s); s = re.sub(r"\n=== 第\d+页 ===\n", "\n", s)
    m = re.search(r"(?m)^\s*(?:[一二三四五六]、)?\s*(?:参考答案|答案与|答案及|标准答案|答案\s*$)", s); q_, k = (s[:m.start()], s[m.end():]) if m else (s, "")
    write(t.path("试题.md"), q_.strip() + "\n%t{\n---\n## 参考答案与评分细则\n" + (k.strip() or "| 空 | 答案 | 分 | 细则 |\n|---|---|---|---|\n| （1）① | <填> | 1 | |") + "\n## 解析\n<填>\n%t}\n"); return True


def settle(t, J):
    t["状态"] = "进行中" if J["可以开工"] else "待回答"; t["要问"] = J["要问"]; t["任务"] = J["任务"]; ledger(t, J)


def start_picture(t):
    """新任务可完整套用模板时先出图。续做、带附件和定制要求由原绘图流程处理。"""
    import intake
    if t.get("附件") or t.get("旧卷") or t.files("图/*"):
        print("按附件和原话直接配图。保留原图和已有配置，按需在 图/ 另写 JSON 后运行 next。")
        return
    what = t["需求"].get("画什么","")
    subject = intake.drawing_target(what)
    if subject is None and what != t["原话"]: subject=what
    exact = figures.starter(subject) if subject else None
    if not exact:
        print("直接按要求绘图。在 图/ 写入相应 JSON 后运行 next，保留标注、读数和学生留空等要求。")
        return
    title,data=exact
    path=t.path("图",store.slug(title)+".json")
    store.write_json(path,data)
    for name,ok,detail in figures.draw_all(t,only=path):
        if not ok:
            raise Stop(f"{name} 未生成正式图。修正配置后运行 next。\n"+"\n".join(detail))
    outputs=figures.deliverables(t)
    if not outputs: raise Stop("还没有生成有效图片。请检查图配置并运行 next。")
    print("已出图，接下来按原话核图。")
    for f in outputs: print("  "+t.path(f))


def opening(t, J):
    for n in J["提醒"]: print("提醒：" + n)
    if not J["可以开工"]:
        print(f"\n要问 {len(J['要问'])} 项。{host.way(t['环境'])['ask']}。不要边问边做。\n" + "─" * 40); print(J["发给用户"]); print("─" * 40)
        print(f"老师回答后运行：\n  {go(t, 'answer', chr(34) + '1A 2B' + chr(34))}\n老师用自己的话回答的，加 --set 字段=值"); return
    if t["任务"]=="配图":
        start_picture(t)
        print(f"核图并交付，运行 {go(t, 'next')}")
        return
    print("\n" + J["需求卡"].rsplit("\n", 1)[0]); print(("\n写在回复开头：" if not t.get("自动") else "\n写在交付物开头：") + J["发给用户"].replace("\n", " "))
    C = [c for c in t["约束"] if not c.get("撤销")]
    if C:
        print("\n老师的要求记成台账，交付时逐条对照：")
        for c in C: print(f"  {c['编号']}　{c['原话']}" + ("　（程序核对）" if c["核法"] == "程序" else "　（做完后用 confirm 指出落实在哪一句）"))
    L = needs.loose(t["原话"], C)
    if L: print("没有记进台账的话：" + "；".join(L[:6]) + "。其中若有要求，运行 add 补上")
    print(f"\n下一步，运行：\n  {go(t, 'next')}")


def answer(t, a):
    import intake
    k = t.get("J", {}); k["answers"] = a.text or k.get("answers"); k["set"] = list(k.get("set") or []) + a.set; J = intake.analyse(t["原话"], t["附件"], k["answers"], k["set"], t.get("指定任务"), t.get("自动")); t["J"] = k; settle(t, J); t.save(); opening(t, J)


def add(t, a):
    import intake
    _, F, _, _ = intake.read(a.text, []); n = max([int(c["编号"][1:]) for c in t["约束"]] + [0]) + 1; C = needs.extract(a.text, F, t["任务"], n) or [dict(编号=f"C{n}", 类="其他", 值=a.text, 原话=a.text, 核法="引文")]
    for c in C: c["后加"] = store.now(); print(f"已记下 {c['编号']}　{c['原话']}")
    if F.get("难度"):
        C.append(dict(编号=f"C{n+len(C)}",类="难度",值=F["难度"],原话=a.text,核法="引文",后加=store.now()))
    t["约束"]+=C; recalc(t)
    t.save(); print(f"已更新要求。继续：\n  {go(t,'next')}")


def drop(t, a):
    c = next((c for c in t["约束"] if c["编号"] == a.id), None)
    if not c: raise Stop(f"台账里没有 {a.id}")
    if len(a.why) < 4: raise Stop("写明为什么撤销，例如 --why \"老师说不用了\"。只有老师能撤销要求")
    c["撤销"] = a.why
    recalc(t)


    t.save(); print(f"{a.id} 已撤销，验收单里会写明原因：{a.why}")


def confirm(t, a):
    c = next((c for c in t["约束"] if c["编号"] == a.id and not c.get("撤销")), None)
    if not c: raise Stop(f"台账里没有 {a.id}")
    if c["核法"] != "引文": raise Stop(f"{a.id} 由程序核对，不用确认")
    if a.teacher and len(a.teacher.strip())<6: raise Stop("请说明需要人工核对的具体位置和原因。")
    if a.teacher: c["说明"] = a.teacher; c.pop("引文", None); recalc(t); t.save(); print(f"{a.id} 记为请老师看：{a.teacher}"); return
    if not a.quote: raise Stop("加 --quote \"成品里落实这条要求的原句\"；确实没有原句可引，用 --teacher \"请老师看什么\"")
    c.pop("说明",None); c["引文"] = a.quote; s, m = needs._one(t, c, gates.Ctx(t).doc, t["需求"], {})
    if s != OK: c.pop("引文"); raise Stop(f"“{a.quote[:40]}”在 试题.md 里找不到。照抄成品里的原句，至少 4 个字")
    if t["状态"]!="待回答": t["状态"]="进行中"
    t.save(); print(f"{a.id} 已对上：{m}")


# ---------------------------------------------------------------- 出成品
def build(t, say=print, force=False):
    """画图、排版。返回要说明的问题。"""
    bad = []
    for n, ok, L in figures.draw_all(t,force=force):
        if ok and L: say(f"✓ {n}"); [say("   " + x) for x in L if not x.startswith("已生成")]
        elif not ok: bad += [f"{n} 没有画成：{'；'.join(L)}"]
    c = gates.Ctx(t); src = t.path(c.main)
    if c.kind == "审题" and os.path.exists(t.path("问题单.json")):
        errors,_=finds.gate(t)
        if errors: return bad+errors
        finds.sheet(t)
    if c.kind == "配图" or not os.path.exists(src): return bad
    if c.main == "试题.md":
        miss = [f for f in c.doc.images(False) + c.doc.images(True) if not os.path.exists(t.path(f))]
        if miss: return bad + [f"试题.md 用到的 {f} 还没有画出来" for f in dict.fromkeys(miss)]
        names = [f"成品/{base(t)}-{e}版" for e in ("学生", "教师")]
    else: names = [f"成品/{base(t)}-{'审题单' if c.kind == '审题' else '讲评稿'}"]
    if bad: return bad
    nbenv.need("docx")
    c.pictures()
    return publish.render(t,src,names,say,force)


def base(t):
    """成品文件名：命题-第18题、组卷-第1-20题、审题单。"""
    if t.get("题名"): return store.slug(t["题名"])
    d = gates.Ctx(t).doc if os.path.exists(t.path("试题.md")) else None; n = [x.no for x in d.items] if d else []
    return t["任务"] + (f"-第{n[0]}题" if len(n) == 1 else f"-第{n[0]}-{n[-1]}题" if n else "")


# ---------------------------------------------------------------- 逐步推进
def flow(t): return FLOW.get(t["任务"], FULL)


def scaffold(t, step):
    """这一步要填的文件还没有，就先放一份骨架。返回新建的文件名。"""
    if step == "设计" and not os.path.exists(t.path("设计.json")):
        m = re.findall(r"\d+", t["需求"].get("题量", "1")); ty = t["需求"].get("题型", ""); one = re.search("单选|(?<!非)选择", ty) and not re.search("大题|搭配|推断|流程|说理|路线", ty)
        card0=design.skeleton(t["需求"], min(int(m[0]) if m else 1, 99), "选择" if one else "大题")
        if len(card0["题"])==1:
            score=next((x["值"] for x in t["约束"] if x["类"]=="总分" and not x.get("撤销")),None)
            if score: card0["题"][0]["分值"]=score
        if t["需求"].get("配图")=="不配图": card0["图"]=[]
        write(t.path("设计.json"),card0); return "设计.json"
    if step == "写题" and not os.path.exists(t.path("试题.md")):
        if t["任务"] == "解析" and draft(t): return "试题.md（由原稿转成）"
        write(t.path("试题.md"), paper(t)); return "试题.md"
    if step == "改稿":
        new = []
        if not os.path.exists(t.path("试题.md")):
            if not draft(t): raise Stop("还没有老师的原题。存为任务文件夹里的 原稿.docx 或 原稿.md，再运行 next")
            new.append("试题.md（由原稿转成，直接在上面改）")
        if not os.path.exists(t.path("改动.json")):
            places=[x["值"] for x in t.get("约束",[]) if x["类"]=="只改" and not x.get("撤销")]
            edits={"改动":[{"位置":places[0] if places else "", "原来":"", "现在":"", "原因":"", "连带改动":""}]}
            if any(x["类"]=="原题边界" and not x.get("撤销") for x in t["约束"]):
                edits["路线核对"]={"原料":"","目标":"","原分值":0,"已知":[{"编号":"","原文":"","用在":"","理由":""}]}
            write(t.path("改动.json"),edits); new.append("改动.json")
        return "、".join(new)
    if step == "问题单" and not os.path.exists(t.path("问题单.json")):
        sheet=finds.skeleton()
        sheet["机检提示"]=[{"编号":n,"级别":level,"内容":x} for n,level,x in finds.machine(t)]
        write(t.path("问题单.json"),sheet)
        return "问题单.json"
    if step == "文稿" and not os.path.exists(t.path("讲评稿.md")): write(t.path("讲评稿.md"), "# 讲评稿\n## 一、总体情况\n<填>\n## 二、重点题\n<填>\n## 三、补偿练习\n<填>\n"); return "讲评稿.md"
    return ""


def paper(t):
    """按设计卡生成 试题.md 骨架。"""
    try: d = store.load_json(t.path("设计.json"))
    except Stop: d = {"题": [{"题号": "1", "类型": "大题", "分值": 14, "设问": [{"问": "（1）"}]}]}
    L, K, A, X = [], [], [], [("题号", "答案")]; F = figures.specs(t); I = []; only = []
    teachers={x.get("文件") for x in d.get("图",[]) if isinstance(x,dict) and x.get("仅教师版")}
    for i0,n in enumerate(F,1):
        x = store.load_json(t.path(n)); o = figures.outputs(n, x); s, k = o.get("学生"), o.get("教师")
        if not s or n in teachers: only.append(f"![答案图 {len(only) + 1}]({k}){{cm=12}}"); continue
        I += [f"%s ![图 {i0}]({s}){{cm=12}}", f"%t ![图 {i0}]({k}){{cm=12}}"] if s != k else [f"![图 {i0}]({s}){{cm=10}}"]
    for i, x in enumerate(d["题"]):
        n = x.get("题号", str(i + 1))
        if x.get("类型") == "大题":
            L += [f"{n}．（{x.get('分值', 0)} 分）<填题干：情境、数据、已知>"] + (I if i == 0 else []) + ["请回答："]
            for u in x.get("设问", []): L.append(f"{u['问']}<填设问：{u.get('学生要做什么', '')}>[[<填答案>]]。"); K.append(f"| {n if len(d['题']) > 1 else ''}{u['问']} | <填答案> | 2 | <填细则：……1 分；……1 分> |")
        else: L += [f"{n}．（{x.get('分值',3)} 分）<填题干>，下列说法正确的是"] + (I if i == 0 else []) + [f"{o}．<填选项>" for o in "ABCD"]; X.append((n, "<填字母>"))
        A.append(f"{n}．<填解析：意图、教材来源、逐项或逐问说明" + ("，末句写“故选 X”" if x.get("类型") != "大题" else "") + ">")
    T_ = ["| " + " | ".join(r) + " |" for r in zip(*X)] if len(X) > 1 else []
    return "\n".join(L + ["%t{", "---", "## 参考答案与评分细则"] + ([T_[0], "|" + "---|" * len(X), T_[1], ""] if T_ else []) + (["| 空 | 答案 | 分 | 细则 |", "|---|---|---|---|"] + K if K else []) + only + ["", "## 解析"] + A + ["", "## 命题档案", "<填：目标、教材落点、三案与取舍、最短路径、难度依据、证据与来源、待核实>", "%t}"]) + "\n"


def do(t, step, tier):
    """推进一步。返回 True 表示这一步已过。"""
    G = STEPS[step]; way = host.way(t["环境"]); new = scaffold(t, step)
    if new: head(t,step,tier,new); return False
    if step=="配图" and not figures.specs(t):
        head(t,step,tier,"")
        print("先在 "+t.path("图")+" 写入图说明书。")
        return False
    if step in ("配图", "成品", "文稿"):
        bad = build(t) if step != "配图" else [f"{n} 没有画成：{'；'.join(L)}" for n, ok, L in figures.draw_all(t) if not ok]
        if bad: adapt.record(t, "配图" if step == "配图" else "排版", False, store.key(t.prints(figures.specs(t)),bad), len(bad)); t.save(); head(t, step, tier, new); show(bad, tier); return False
    if step in ("写题", "改稿"):
        bad = [f"{n} 没有画成：{'；'.join(L)}" for n, ok, L in figures.draw_all(t) if not ok]
        if bad: adapt.record(t,"配图",False,store.key(t.prints(figures.specs(t)),bad),len(bad)); head(t,step,adapt.level(t)[0],new); show(bad,adapt.level(t)[0]); return False
    if step == "盲做": return do_blind(t, tier, way)
    if step == "看图": return do_look(t, tier, way)
    if step == "复核": return do_review(t, tier, way)
    R = gates.run(t, G); bad = [f"［{g}］{x}" if len(G) > 1 else x for g in G for x in R[g]["应改"]] + [f"［{g}］{R[g]['说明']}" for g in G if not gates.done(R[g]) and not R[g]["应改"]]
    if not bad: print(f"✓ {step}：" + "，".join(f"{g}{R[g]['状态']}" for g in G) + (f"（{sum(len(R[g]['请核']) for g in G)} 条请核，留到复核时答）" if any(R[g]["请核"] for g in G) else "")); return True
    head(t, step, adapt.level(t)[0], ""); show(bad, adapt.level(t)[0]); return False


def head(t, step, tier, new):
    F = flow(t); print(f"\n━━ 第 {F.index(step) + 1} 步，共 {len(F) + 1} 步：{step}　引导档：{tier} ━━")
    if t["任务"]=="配图" and step=="看图":
        print("打开每张图，核对原话、结构与文字。仪器图检查塞面遮挡、接管、液面和标注。看图.json 逐图填写灰条四位码、实际看到的细节及问题。")
    else:
        print(card(step, tier))
    active=[x["编号"]+" "+x["原话"] for x in t.get("约束",[]) if not x.get("撤销")]
    if active and step in ("规划","设计","写题","改稿","配图","要求","复核"):
        print("本轮仍须满足 "+" ｜ ".join(active))
    if step=="要求":
        for x in t.get("约束",[]):
            if not x.get("撤销") and x.get("核法")=="引文" and not x.get("引文") and not x.get("说明"):
                print("待对应 "+x["编号"]+" "+x["原话"])
    if new: print(f"\n已建好：{t.path(new) if '（' not in new and '、' not in new else new}。直接在里面填，不要另建文件")


def do_blind(t, tier, way):
    d = gates.Ctx(t).doc
    if not d: raise Stop("尚无可供盲做的题面。请运行 next。")
    left = blind.todo(t,d); path=t.path("盲做.json")
    if left:
        ready=t.get("待做")==blind.batch(t,d,left) and os.path.isfile(path) and blind.intact(t)
        if not ready:
            if t.get("待做")==blind.batch(t,d,left) and not blind.intact(t):
                t.pop("待做",None)
            blind.prepare(t,d); t.save()
        data=store.load_json(path)
        if not isinstance(data,dict) or not isinstance(data.get("答卷"),dict) or not all(isinstance(x,dict) for x in data["答卷"].values()):
            raise Stop("盲做.json 格式不对。答卷是对象，每个空号下保留三个填写项。")
        if not ready or not any(v.get("答案") for v in data["答卷"].values()):
            head(t,"盲做",tier,"")
            for image in list(t["试做材料"])[1:]: print("本轮题图 "+t.path(image))
            print(f"\n只看这份 {t.path('盲做','题面.md')}\n答案写进 {path}（第 {'、'.join(left)} 题）")
            return False
        try: bad,wait,tip=blind.submit(t,d)
        except Stop as e:
            adapt.record(t,"盲做",False,store.key(data),1); t.save(); show([str(e)],tier); return False
        os.replace(path,t.path("盲做","已交答卷.json"))
        t.pop("待做",None); t["答卷记录"]=store.digest(t.path("盲做","已交答卷.json")); t.save()
        if tip: show(tip,tier,"请核对图的作用")
    else: bad,wait=blind.state(t,d)
    s,m,more=blind.gate(t,d)
    if s in (OK,BAD): adapt.record(t,"盲做",s==OK,store.key(t.get("盲做")),len(more))
    if s==OLD:
        print(m+"。先核对作答记录，再运行 "+go(t,"blind","--redo")); return False
    if bad or more:
        t.save(); head(t,"盲做",tier,""); show(more or bad,tier,"对不上的")
        print("核对题面、答案和作答依据。改题后自动重做受影响的题。确属答错，用 blind --redo 重做。")
        return False
    if wait:
        print("\n下面各空请对照原图和评分细则判断。内部结构串仅供核对，不能放进正式卷。")
        for k,x,y in wait: print(f"  {k}\n    作答 {x}\n    标准 {y}")
        print("逐空运行 "+go(t,"blind","--judge",q(wait[0][0]+"=一致|写出结构、数据或计分点如何对应")))
        print("不同的写 不一致|具体差异。多空用中文分号隔开。"); return False
    if s!=OK: print(m); return False
    t.setdefault("检查",{}).pop("盲做",None); print(f"✓ 盲做  {m}"); t.save(); return True


def do_look(t, tier, way):
    if not look.pages(t) and t["任务"]!="审题" and not t.get("看不了图"):
        look.cannot(t,"没有可读取的整页 PDF 或单图")
    if t["任务"]=="审题": source_pages(t)
    s,m,bad=look.gate(t)
    if s==NOT and t.get("看图") and os.path.isfile(t.path("看图.json")):
        d=store.load_json(t.path("看图.json"))
        if not isinstance(d,dict) or not all(isinstance(v,dict) for v in d.values()): raise Stop("请按看图.json 原结构逐页填写。")
        if any(v.get("码") and not t["看图"].get(k,{}).get("看过") for k,v in d.items()):
            miss,fix=look.submit(t)
            adapt.record(t,"看图",not (miss or fix),store.key(d),len(miss)+len(fix)); t.save()
            s,m,bad=look.gate(t)
            if miss:
                show(miss,tier)
                print(f"无法看图时据实运行 {go(t,'look','--cannot')}"); return False
    if s in (OK,MAN,gates.NA):
        print(f"{'△' if s==MAN else '✓'} 看图 {s}  {m}"); return True
    if s==BAD:
        show(bad,tier,"看图发现"); print("修正图或试题后运行 next。复查记录有笔误时可用 look --redo 重新核对全部页面。"); return False
    new=look.prepare(t); t.save()
    if not new:
        s,m,bad=look.gate(t); print(s+"  "+m); return s in (OK,MAN,gates.NA)
    head(t,"看图",tier,"")
    print(f"\n{way['look']}（{len(new)} 张）")
    for _,p in new: print("  "+p)
    print(f"看完把码和观察写进 {t.path('看图.json')}\n看不了图时运行 {go(t,'look','--cannot')}")
    return False


def source_pages(t):
    from nbflow import finds
    finds.original(t)
    if look.pages(t): return
    if t.files("原稿.md","原稿.txt") and not t.get("原图"): return
    look.cannot(t,"未能将原稿转换为可目视的页面。请对照原件")


def do_review(t, tier, way):
    d = gates.Ctx(t).doc; s, m, bad = review.gate(t, d); p = t.path("审题.json"); N = gates.notes(t); E = [list(x) for x in review.entries(t, d, N)]
    if s in (OK, MAN) and {x[2] for x in E} <= {x["查什么"] for x in t["复核"]["条目"]}: print(f"✓ 复核：{m}"); return True
    if not os.path.exists(p) or t.get("复核项") != E or not any(str(x.get("结论", "")).strip() for x in store.load_json(p).get("条目", []) if isinstance(x,dict)):
        kept = sum(bool(x["结论"]) for x in review.prepare(t, d, N)); t.save(); head(t, "复核", tier, ""); print(f"\n逐条写进：{p}（{len(E)} 条" + (f"，{kept} 条沿用上次所写，看看是否还成立" if kept else "") + "），再运行 next"); return False
    miss, wrong = review.submit(t, d); adapt.record(t, "复核", not (miss or wrong), store.digest(p), len(miss + wrong)); t.save()
    if miss: head(t, "复核", tier, ""); show(miss, tier); return False
    if wrong: show(wrong, tier, "复核发现"); print("改 试题.md，把对应条目的结论改为“已改”并写明改了什么，再运行 next。"); return False
    print(f"✓ 复核：{review.gate(t, d)[1]}"); return True


def next_(t, a=None):
    if t["状态"] == "待回答": raise Stop(f"老师还没有回答，先不要动手。回答后运行：\n  {go(t, 'answer', chr(34) + '1A 2B' + chr(34))}", 3)
    tier, why = adapt.level(t)
    if t["任务"]=="解析" and not t.files("原稿.*","试题.md"): raise Stop("请提供要解析的题面，原稿放入任务文件夹。")
    for s in flow(t):
        if s == "配图" and "写题" in flow(t) and os.path.exists(t.path("试题.md")): continue                 # 题已写成，配图并在写题里一起查
        if s == "配图" and "写题" in flow(t) and not design.figures(store.load_json(t.path("设计.json"))) and not figures.specs(t): print("✓ 配图：设计卡里没有图"); continue
        if s=="要求" and t["任务"]=="审题":
            problem=build(t)
            if problem: show(problem,tier); return 1
        if not do(t, s, tier):
            t.save()
            print(f"\n做完运行：\n  {go(t, 'next')}")
            return 1
        tier = adapt.level(t)[0]
    print("\n各步都已处理。交付前重跑全部检查。"); return deliver(t, argparse.Namespace(draft=False))


def check(t, a=None):
    bad = build(t,force=bool(a and a.cmd=="make")); R = gates.run(t); print(); [print(("✓" if gates.done(r) else "✗"), g, r["状态"], r["说明"]) for g, r in R.items()]
    X = bad + [f"［{g}］{x}" for g, r in R.items() for x in r["应改"]]; show(X, adapt.level(t)[0]); t.save(); left = [g for g, r in R.items() if not gates.done(r)]
    print(f"\n{len(R)} 项里 {len(R) - len(left)} 项有结果" + (f"，还差：{'、'.join(left)}。运行 next 逐项处理" if left else "")); return 1 if left or bad else 4 if any(r["状态"]==MAN for r in R.values()) else 0


def deliver(t, a):
    if t["状态"]=="待回答": raise Stop("缺少必要信息，请先确认任务要求",3)
    bad=build(t)
    t["检查"]={}; R=gates.run(t,log=False)
    left=[g for g,r in R.items() if not gates.done(r)]
    man=[g for g,r in R.items() if r["状态"]==MAN]
    files=publish.active(t)
    if t["任务"]!="配图" and gates.Ctx(t).old(): files=[]
    if (left or bad or not files) and not a.draft:
        adapt.trouble(t,"提前交付",store.key(left,bad,t.get("约束")))
        t["状态"]="进行中"; t.save(); print("还不能定稿")
        for g in left: print(f"  ✗ {g}  {R[g]['状态']}  {(R[g]['应改'] or [R[g]['说明']])[0]}")
        for x in bad: print("  ✗ "+x)
        print("继续运行 "+go(t,"next")); return 1
    t["状态"]="草稿" if a.draft else "待人工" if man else "已交付"
    p,k,left=report.write(t,R,a.draft,bad)
    label="草稿，仍需修改" if a.draft else "待人工确认，尚未正式验收" if man else "已完成流程验收"
    print(f"\n{label}。{host.way(t['环境'])['give']}")
    for f in files: print("  "+t.path(f))
    print("  "+p)
    print(f"检查 {len(R)} 项，校验码 {k}。"+("待人工确认 "+"、".join(man)+"。" if man else "")+("尚未通过 "+"、".join(left)+"。" if left else ""))
    return 0 if a.draft or not man else 4


def status(t, a=None):
    tier, why = adapt.level(t)
    current=t.get("指定环境") or host.name()
    previous="（上次为"+t["环境"]+"）" if t["环境"]!=current else ""
    print(f"任务：{t['任务']}（{t['状态']}）　{t.dir}\n环境：{current}{previous}　引导档：{tier}（{why}）")
    c = gates.Ctx(t); S = t.get("检查", {})
    if t["状态"] == "待回答": print("在等老师回答"); return 0
    for g in gates.PLAN[t["任务"]]:
        r = S.get(g) or {}; s = r.get("状态", NOT)
        if g in ("盲做", "复核"): s = (blind.gate(t, c.doc) if g == "盲做" else review.gate(t, c.doc))[0] if c.doc else NOT
        elif g == "看图": s = look.gate(t)[0]
        elif r and r.get("指纹") != gates.finger(t, g): s = OLD
        print(f"  {g:<5}{s}")
    for x in t["约束"]: print(f"  {x['编号']} {x['原话']}" + ("（已撤销）" if x.get("撤销") else ""))
    return 0


def libs(argv, t):
    """当前 Python 缺库时，改用本机已经装好库的那个；都没有就给出装库命令。"""
    required=[]
    if argv[0]=="probe": required=list(host.LIBS[:-1])
    elif t.get("状态")!="待回答":
        if t.files("试题.md","讲评稿.md","问题单.json") or t["任务"]=="审题": required.append("docx")
        if t.files("原稿.pdf"): required.append("pymupdf")
        if t.files("图/*.json","图/*.png","成品/*.pdf") or t.get("需求",{}).get("配图","").startswith("有机"):
            required.extend(["PIL","matplotlib","numpy"])
            for spec in figures.specs(t):
                try: use=figures.rdkit_needed(store.load_json(t.path(spec)))
                except Stop: continue
                if use:
                    required.append("rdkit")
                    break
        if t.files("试题.md","讲评稿.md","问题单.json","成品/*.pdf") and not nbenv._found("pymupdf"):
            # 有条件优先选能看 PDF 的环境。若不可用，保留单图核对和待人工标记。
            p,ok=host.python(tuple(required+["pymupdf"]))
            if ok: required.append("pymupdf")
    if all(nbenv._found(m) for m in required) and (not os.environ.get("NBCHEM_PYTHON") or os.environ.get("NBCHEM_HOP") or not required): return None
    if not os.environ.get("NBCHEM_HOP"):
        p, ok=host.python(tuple(required))
        if ok and os.path.abspath(p)!=os.path.abspath(sys.executable):
            return subprocess.run([p,"-B",os.path.abspath(__file__),*argv],env={**os.environ,"NBCHEM_HOP":"1"}).returncode
    if argv[0] in ("probe","look") or not required: return None
    nbenv.need(*required)


def doctor(a):
    import platform
    where=a.host or host.name()
    py,ready=host.python()
    print(f"NBchem {VERSION} | {where} | {platform.system()}")
    if ready: print("可用 Python "+py)
    else:
        print("当前解释器缺少 "+"、".join(m for m in host.LIBS if not nbenv._found(m)))
        print("先运行下面这条装库，装好再开工：\n  " + " ".join([q(sys.executable), q(os.path.join(HERE, "setup_env.py"))]))
    from nbflow import rendering
    import build_paper
    office=rendering.office()
    print("PDF 导出 "+("LibreOffice" if office else "浏览器单独排版" if build_paper.browser() else "未找到本地导出程序"))
    if not host.complete(py,("pymupdf",)):
        print("未发现 PyMuPDF，PDF 页面的检查需另行完成。")
    print("看图能力由当前会话的 probe 和逐页核对确定。")
    return 0 if ready else 1


def main(argv=None):
    cli = argv is None  # 程序内显式传参调用时，由上层决定何时查新版
    argv = sys.argv[1:] if argv is None else argv; ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sp = ap.add_subparsers(dest="cmd", required=True, metavar="命令")
    def P(n, **k): x = sp.add_parser(n, **k); x.add_argument("--dir", help="任务文件夹；不写时自动找"); return x
    ap.add_argument("--version", action="version", version="NBchem " + VERSION)
    u = sp.add_parser("update", help="查正式版或开关自动检查，不安装")
    group = u.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="立即联网核对正式版（默认）")
    group.add_argument("--on", action="store_true", help="开启自动检查")
    group.add_argument("--off", action="store_true", help="关闭自动检查，仍可手动检查")
    u.add_argument("--json", action="store_true", help="以 JSON 输出")
    s=P("doctor"); s.add_argument("--host",choices=list(host.WAY))
    s = P("start"); s.add_argument("text"); s.add_argument("--file", nargs="*", default=[]); s.add_argument("--auto", action="store_true", help="不能提问的场合"); s.add_argument("--answers"); s.add_argument("--set", nargs="*", default=[]); s.add_argument("--task", choices=list(gates.PLAN)); s.add_argument("--host", choices=list(host.WAY)); s.add_argument("--model", help="只作记录"); s.add_argument("--old", nargs="*", default=[], help="老师的旧卷，用来查撞题")
    s = P("answer"); s.add_argument("text", nargs="?", default=""); s.add_argument("--set", nargs="*", default=[])
    s = P("add"); s.add_argument("text"); s = P("drop"); s.add_argument("id"); s.add_argument("--why", default=""); s = P("confirm"); s.add_argument("id"); s.add_argument("--quote"); s.add_argument("--teacher", metavar="请老师看什么")
    for n in ("next", "make", "check", "status", "audit", "ask"): P(n)
    s = P("blind"); s.add_argument("--judge"); s.add_argument("--redo", action="store_true"); s = P("look"); s.add_argument("--redo", action="store_true"); s.add_argument("--cannot", nargs="?", const="当前模型不能查看图片"); s = P("review"); s.add_argument("--after", default="")
    s = P("deliver"); s.add_argument("--draft", action="store_true"); s = P("probe"); s.add_argument("--submit", action="store_true"); s = P("level"); s.add_argument("tier", choices=[*adapt.TIERS, "自动"]); a = ap.parse_args(argv)
    try:
        if a.cmd == "update":
            from nbflow import updates
            return updates.command(a)
        if a.cmd in ("start", "next") and cli:
            from nbflow import updates
            updates.automatic()
        if a.cmd=="doctor": return doctor(a)
        if a.cmd == "start": start(a); return 0
        t = store.find(a.dir)
        if a.cmd not in ("audit","status","ask") and (os.path.realpath(t.dir)+os.sep).startswith(os.path.realpath(os.path.join(HERE, ".."))+os.sep):
            raise Stop("安装目录内的样题仅供查看和 audit 复算。请将整份样题复制到工作区，再在副本上练习。")
        if a.cmd in ("next","make","check","deliver","audit","look","blind","review","probe"):
            r = libs(argv,t)
            if r is not None: return r
        if a.cmd not in ("audit","status","ask"):
            t["环境"]=t.get("指定环境") or host.name()
            if t.get("版本")!=VERSION:
                import intake
                options=t.get("J",{})
                j=intake.analyse(t["原话"],t.get("附件",[]),options.get("answers"),options.get("set"),t.get("指定任务") or t["任务"],t.get("自动"))
                ledger(t,j); t["版本"]=VERSION; t["检查"]={}; t.pop("验收",None)
                t["盲做"]={}; t["看图"]={}; t.pop("复核",None)
                t.save(); print("沿用原题和设计，程序版本已更新，重新检查成品。")
        if a.cmd == "ask": print(json.dumps({"questions": [{k: x[k] for k in ("question", "header", "options", "multiSelect")} for x in t.get("要问", []) if x["options"]]}, ensure_ascii=False, indent=1)); return 0
        if a.cmd in ("answer", "add", "drop", "confirm"): {"answer": answer, "add": add, "drop": drop, "confirm": confirm}[a.cmd](t, a); return 0
        if a.cmd == "next": return next_(t, a)
        if a.cmd in ("make", "check"): return check(t, a)
        if a.cmd == "status": return status(t, a)
        if a.cmd == "deliver": return deliver(t, a)
        if a.cmd == "audit":
            bad=report.audit(t)
            if bad:
                print("验收单对不上\n"+"\n".join("  ✗ "+x for x in bad)); return 1
            manual=t["验收"].get("待人工",[])
            print("验收单、文件和复算记录一致。"+("仍待人工确认 "+"、".join(manual) if manual else ""))
            return 4 if manual else 0
        if a.cmd == "blind":
            d = gates.Ctx(t).doc
            if a.redo:
                B=t.get("盲做",{})
                retry=[n for n,b in B.items() if any(r["判"]=="不一致" for r in b["空"].values()) or b["空"] and all(r.get("绕图") for r in b["空"].values())]
                t["盲做"]={n:b for n,b in B.items() if n not in retry} if retry else {}
                t.pop("待做",None); t.save()
            if a.judge: blind.judge(t, d, a.judge); t.save()
            return next_(t, a)
        if a.cmd == "look":
            if a.redo:
                if not look.pages(t): raise Stop("未找到可以复查的图或页面。请先运行 make。")
                look.prepare(t,everything=True); t.save()
            if a.cannot: look.cannot(t, a.cannot); t.save(); print("已记为“待人工”。交付时要对老师说明：图和页面没有经过目视检查。")
            return next_(t, a)
        if a.cmd == "review":
            if a.after:
                miss, wrong = review.submit(t, gates.Ctx(t).doc, a.after); t.save(); show(miss + wrong, adapt.level(t)[0])
                if miss + wrong: return 1
            return next_(t, a)
        if a.cmd == "probe":
            if a.submit: R = probe.submit(t); t.save(); print("校准结果：" + "，".join(f"{k}{'通过' if v else '没通过'}" for k, v in R.items()) + f"。引导档：{adapt.level(t)[0]}" + ("。识图没有通过，看图那一步请用 look --cannot，不要猜" if not R["识图"] else ""))
            else: print(probe.start(t)); t.save(); print(f"填完运行：\n  {go(t, 'probe', '--submit')}")
            return 0
        if a.cmd == "level":
            g = t.setdefault("引导", {"起点": "标准", "变动": []}); g["固定"] = "" if a.tier == "自动" else a.tier; print("引导档：" + "，".join(adapt.level(t))); t.save(); return 0
    except Stop as e:
        if a.cmd not in ("audit","status","ask") and "不是合法的 JSON" in str(e):
            try: adapt.trouble(t, "JSON 写法", str(e)); t.save()
            except (NameError, UnboundLocalError): pass
        print(e, file=sys.stderr); return e.code
    except (ValueError,AttributeError,TypeError,KeyError,IndexError,OSError,zipfile.BadZipFile) as e:
        if os.environ.get("NBCHEM_DEBUG"): raise
        print(f"处理未完成，未判为通过。请检查文件格式、字段和权限。{type(e).__name__} {e}",file=sys.stderr)
        return 2


if __name__ == "__main__": sys.exit(main())
