"""独立盲做：只看学生卷从头做一遍，先交答案，再由程序和答案表比。题面改过的题要重做，没改的不用。"""
import hashlib, json, os, re
from . import checks, text as T
from .store import Stop, load_json, now, key, digest, write_json
from . import evidence


def shown(doc, a):
    """答案是图（或“见答案图 1”）时，从图的来源标记里读出结构，给判的人对照。"""
    import stamp
    m = T.IMG.search(a); f = m.group(2) if m else None
    n = re.search(r"见(?:答案)?图\s*(\d+)", T.plain(a))
    if not f and n:
        prefix="答案图" if "见答案图" in T.plain(a) else "(?:答案)?图"
        f=next((x.group(2) for x in T.IMG.finditer(doc.key + doc.tea) if re.fullmatch(rf"{prefix}\s*{n.group(1)}",x.group(1))),None)
    from .store import Task
    p = Task(os.path.dirname(doc.path)).path(f) if f else None
    s = stamp.read(p) if p and os.path.isfile(p) else None
    if not s or not s.get("结构"): return a
    # 以说明书中的箭头、加号和转折还原连接顺序，避免把共同反应物说成中间体。
    from . import figures
    import json
    text = T.IMG.sub("",a).strip()
    S=[x.get("SMILES",x.get("标签","图示")) for x in s["结构"]]
    if s.get("类型")=="scheme":
        from pathlib import Path
        import draw
        for spec in sorted(Path(p).parent.glob("*.json")):
            try: data=load_json(str(spec))
            except Stop: continue
            if stamp.canon(data)!=s.get("源"): continue
            raw=draw.versions(data,True)[0]; stream=iter(S); words=[]
            def conditions(a, fields):
                out=[]
                for k in fields:
                    v=a.get(k)
                    if v: out.extend(str(x) for x in (v if isinstance(v,list) else [v]))
                return "【"+"、".join(out)+"】" if out else ""
            for i,row in enumerate(raw["rows"]):
                if i:
                    turn=raw["turns"][i-1]
                    words.append(("⇌" if turn.get("rev") else "→")+conditions(turn,("arrow","right","below","left")))
                for node in row:
                    if "plus" in node: words.append("+")
                    elif "arrow" in node:
                        arrow="⇌" if node.get("rev") else "→"
                        words.append(arrow+conditions(node,("arrow","below")))
                    else: words.append((str(node["系数"]) if node.get("系数") else "")+next(stream,"图示"))
            return text+"（图中结构 "+" ".join(words)+"）"
    return text+"（图中结构 "+"，".join(S)+"）"


def keys(doc):
    """→ [(键, 题号, 标准答案)]，键如“3”“18（4）②”。"""
    out = []
    for it in doc.items:
        if it.kind == "选择": out.append((it.no, it.no, doc.letters.get(it.no, ""))); continue
        n = {}
        for b in it.blanks:
            k = it.no + b["label"]; n[k] = n.get(k, 0) + 1
            out.append((k + (f"第{n[k]}空" if n[k] > 1 else ""), it.no, b["ans"]))
        have = {b["label"] for b in it.blanks}
        for r in doc.rows:
            if r["no"] == it.no and r["label"] not in have and not any(h.startswith(r["label"]) for h in have): out.append((it.no + r["label"], it.no, r["ans"]))
    return out


def mark(task, doc, it):
    """题面、对应的正确答案与教师图变化时，需要重做。"""
    visible = checks._edition(it.text)
    answers = [b["ans"] for b in it.blanks]
    rows = [(r["label"],r["ans"],r["score"],r["rule"]) for r in doc.rows if r["no"]==it.no]
    imgs = [m.group(2) for m in T.IMG.finditer(it.text + "\n" + "\n".join(r[1] for r in rows))]
    # 教师专用行在 it.text 中不可见，按学生图的同源教师图以及“见图 n”补全。
    for path in imgs[:]:
        for old, new in (("-学生.png","-教师.png"),(".png","-答案.png")):
            if path.endswith(old):
                f = path[:-len(old)]+new
                if f in doc.images(True): imgs.append(f)
    links = set(re.findall(r"见(?:答案)?图\s*(\d+)", "".join(answers+[r[1] for r in rows])))
    if links:
        imgs += [m.group(2) for m in T.IMG.finditer(doc.tea) if any(re.search(rf"图\s*{n}(?!\d)",m.group(1)) for n in links)]
    return key(visible, answers, rows, doc.letters.get(it.no,""), task.prints(sorted(set(imgs))))


def batch(task,doc,numbers):
    return {it.no:mark(task,doc,it) for it in doc.items if it.no in numbers}


def todo(task, doc):
    """还没有做、或者题面改过的题号。"""
    B = task.get("盲做", {}); return [it.no for it in doc.items if B.get(it.no, {}).get("指纹") != mark(task, doc, it)]


def sheet(task, doc, numbers):
    """按学生题面重新导出中性图名。只带本批图片，保留像素，不带 PNG 中的路径和结构元数据。"""
    import stamp
    from pathlib import Path
    d = Path(task.path("盲做"))
    d.mkdir(exist_ok=True)
    body = "\n\n".join(it.text for it in doc.items if it.no in numbers)
    body = re.sub(r"⟦\d+⟧", "▲", checks._edition(body))
    body = re.sub(r"(?m)^%space\s+(\d+)\s*$", lambda m: "（作答处）\n" * int(m.group(1)), body)
    body = re.sub(r"(?m)^%\w+.*\n?", "", body)
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    images = {}
    def neutral(m):
        src = Path(task.path(m.group(2)))
        if src not in images:
            if not src.is_file():
                raise Stop("试做题图缺失，请先修正配图。")
            data = src.read_bytes()
            if (stamp.read(data) or {}).get("版本") == "教师版":
                raise Stop("试做题面混入教师图，请检查学生卷插图。")
            if data.startswith(stamp.SIG):
                data = stamp.SIG + b"".join(data[a:b] for kind,_,a,b in stamp.chunks(data)
                                           if kind not in (b"iTXt",b"tEXt",b"zTXt",b"eXIf"))
                ext = ".png"
            elif data.startswith(b"\xff\xd8"):
                ext = ".jpg"
            else:
                raise Stop("试做只接收学生版 PNG 或 JPEG，请核对题图。")
            name = f"题图-{len(images)+1:02}{ext}"
            images[src] = name
            target = Path(task.path("盲做", name))
            temp = Path(task.path("盲做", name + ".tmp"))
            temp.write_bytes(data)
            os.replace(temp, target)
        return f"![题图]({images[src]})"
    body = T.IMG.sub(neutral, body)
    path = Path(task.path("盲做", "题面.md"))
    tmp = Path(task.path("盲做", "题面.md.tmp"))
    tmp.write_text("<!-- 只依据本页和本页引用的题图独立作答。 -->\n"+body+"\n",encoding="utf-8")
    os.replace(tmp,path)
    task["试做材料"] = task.prints(["盲做/题面.md", *("盲做/"+n for n in images.values())])


def intact(task):
    expected=task.get("试做材料",{})
    return bool(expected and "盲做/题面.md" in expected and expected==task.prints(expected))


def prepare(task, doc, everything=False):
    """写出只含学生卷的题面和空白答卷。"""
    N = [it.no for it in doc.items] if everything else todo(task, doc)
    if not N: return None
    sheet(task,doc,N)


    S = {"作答人": "同一会话", "说明": "由没看过答案的会话或子代理来做时，把作答人改成“独立会话”", "答卷": {k: {"答案": "", "怎么得到的": "", "遮住图能否作答": ""} for k, n, _ in keys(doc) if n in N}}
    p = task.path("盲做.json")
    tag=batch(task,doc,N)
    if task.get("待做")!=tag or not os.path.exists(p):
        if os.path.exists(p): os.replace(p,task.path("盲做","前次填写.json"))
        write_json(p,S)
    task["待做"]=tag
    return N


def submit(task, doc):
    """→ (不一致, 待判, 提醒)。先收答卷，再和答案表比。"""
    d = load_json(task.path("盲做.json"), "答卷 盲做.json")
    if not isinstance(d,dict) or not isinstance(d.get("答卷"),dict): raise Stop("盲做.json 应保留答卷对象和每一个空号。")
    who=evidence.who(d,"作答人")
    A=d["答卷"]; K={k:(n,a) for k,n,a in keys(doc)}; N=todo(task,doc)
    if not K or not N: raise Stop("没有待判的答卷。请运行 next。")
    if task.get("待做")!=batch(task,doc,N): raise Stop("本轮作答时题目已变动，请运行 next 刷新题面。")
    if not intact(task): raise Stop("试做题面或图片有改动，请重新取得题面后作答。")
    if set(A)!={k for k,(n,_) in K.items() if n in N} or not all(isinstance(v,dict) for v in A.values()):
        raise Stop("答卷的空号有增减或格式不对。每个空号下都要写答案、怎么得到的、遮住图能否作答。")
    for k,v in A.items():
        n=K[k][0]
        if T.IMG.search(doc.item(n).text) and str(v.get("遮住图能否作答","")).strip() not in ("能","不能","可以","不可以","否","是"):
            raise Stop(f"{k} 的“遮住图能否作答”请明确写能或不能。")
        if doc.item(n).kind=="选择" and not re.fullmatch(r"[A-Da-d]",str(v.get("答案","")).strip()):
            raise Stop(f"{k} 是单选题，答案只能有一个 A–D 字母。")
        if str(v.get("答案","")).strip() in ("略","见图","参考答案","不知道","做不出","不确定","TODO","同上","见答案"): raise Stop(f"{k} 尚无可判定的答案，请核实题面是否给足条件。")


    miss = [k for k, (n, _) in K.items() if n in N and not str((A.get(k) or {}).get("答案", "")).strip()]
    if miss: raise Stop(f"答卷没有做完，还缺：{'、'.join(miss[:12])}。每空写上答案和“怎么得到的”")
    thin = [k for k, (n, _) in K.items() if n in N and not evidence.valid(A[k].get("怎么得到的", ""),8)]
    if thin: raise Stop(f"{'、'.join(thin[:8])} 没有写清“怎么得到的”。写出用到题面哪个条件、哪一步推理")
    if len(A) >= 2 and len({T.norm(A[k]["怎么得到的"]) for k in K if k in A and K[k][0] in N}) <= len([k for k in K if K[k][0] in N]) / 2: raise Stop("多处“怎么得到的”写得一模一样。逐空写")
    bad, wait, tip = [], [], []; B = task.setdefault("盲做", {})
    for it in doc.items:
        if it.no not in N: continue
        R = {}
        for k, (n, a) in K.items():
            if n != it.no: continue
            x = str(A[k]["答案"]); img = str(A[k].get("遮住图能否作答", "")).strip() in ("能","可以","是")
            st = ("一致" if x.strip().upper() == a else "不一致") if it.kind == "选择" else "一致" if checks.equal(x, a) and not re.search("见(?:答案)?图|!\\[",a) else "待判"
            R[k] = {"答": x, "标": shown(doc, a) if (T.IMG.search(a) or "图" in a) else T.plain(a), "判": st, "绕图": img, "依据": str(A[k]["怎么得到的"]), "判法":"自动" if st!="待判" else "待判"}
        B[it.no] = {"指纹": mark(task, doc, it), "作答人": who, "时间": now(), "空": R}
        if it.kind == "选择" and T.IMG.search(it.text) and R[it.no]["绕图"]: tip.append(f"第 {it.no} 题遮住图也能选出答案，图没有参与作答")
        elif T.IMG.search(it.text) and all(v["绕图"] for v in R.values()): tip.append(f"第 {it.no} 题每一空都不用看图")
    return state(task, doc) + (tip,)


def judge(task, doc, text):
    """逐空对照等价表述。示例 “18（4）②=一致|键的连接和取代位置都与答案图吻合” 。"""
    if not doc or todo(task,doc): raise Stop("先完成当前题面的盲做，再逐空判定。")
    check = {}
    for n,b in task.get("盲做",{}).items():
        if doc.item(n): check.update(b["空"])
    done = set()
    for item in re.split("[；;]",text):
        m=re.fullmatch(r"\s*([^=；;\s]+)\s*=\s*(不一致|一致)\s*[|｜]\s*(.+)",item.replace("(","（").replace(")","）"))
        if not m: raise Stop("格式为 空号=一致|具体依据 或 空号=不一致|具体差异，每空写出评分依据。")
        name, decision, reason=m.groups()
        if name in done or name not in check or check[name]["判"]!="待判": raise Stop(f"{name} 不是当前唯一待判的空，不能改判。")
        if not evidence.valid(reason,8): raise Stop(f"{name} 需写出两个答案的对应关系或具体差异。")
        done.add(name)
        check[name].update({"判":decision,"判法":"人工比对","判据":reason})
    return state(task, doc)


def state(task, doc):
    bad, wait = [], []; live = {it.no for it in doc.items}
    for n, b in task.get("盲做", {}).items():
        if n not in live: continue
        for k, r in b["空"].items():
            if r["判"] == "不一致": bad.append(f"{k}：盲做得“{r['答'][:30]}”，答案是“{r['标'][:30]}”")
            elif r["判"] == "待判": wait.append((k, r["答"], r["标"]))
    return bad, wait


def gate(task, doc):
    """→ (状态, 说明, 应改)"""
    if not task.get("盲做"): return "未执行", "还没有盲做", []
    t = todo(task, doc)
    if not doc.items or not keys(doc): return "未通过","没有可供盲做的题目",["请补齐题面和答案"]
    if t: return "已失效", f"第 {'、'.join(t)} 题盲做之后改过，要重做这几题", []
    if not intact(task): return "已失效","试做题面或图片有变，请运行 blind --redo",["需重新核对试做材料"]
    if not task.get("答卷记录") or task["答卷记录"]!=digest(task.path("盲做","已交答卷.json")):
        return "已失效","已交答卷有变，请运行 blind --redo",["需重新核对答卷和当前题面"]
    for it in doc.items:
        exp={k for k,n,a in keys(doc) if n==it.no}
        done=task["盲做"][it.no].get("空",{})
        if not exp or set(done)!=exp or any(v.get("判") not in ("待判","一致","不一致") or not evidence.valid(v.get("依据")) for v in done.values()):
            return "已失效","记录不完整，请重新盲做",["运行 blind --redo 重填"]
    bad, wait = state(task, doc); who = {b["作答人"] for n, b in task["盲做"].items() if doc.item(n)}
    if bad: return "未通过", "盲做结果和答案对不上", bad
    if wait: return "未执行", f"还有 {len(wait)} 空没有判定是否一致", []
    fig = [f"第 {it.no} 题的图没有参与作答：盲做时每一空都不用看图" for it in doc.items if T.IMG.search(it.text) and all(r["绕图"] for r in task["盲做"][it.no]["空"].values())]
    if fig and task.get("任务") not in ("解析", "改题"): return "未通过", "图没有参与作答", fig
    return "通过", f"{sum(len(b['空']) for n, b in task['盲做'].items() if doc.item(n))} 空与答案一致，作答人：{'、'.join(sorted(who))}", []
