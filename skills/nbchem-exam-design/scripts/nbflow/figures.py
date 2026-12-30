"""作图与嵌图：把 图/*.json 画成图，核对图片是不是现在这份说明书画的、放进 Word 的是不是这几张。"""
import contextlib, io, os, re
import stamp
from .store import Stop, digest, load_json


def rel(name):
    return os.path.normpath(name).replace("\\","/")


def kind(data):
    """route：有机路线，走 route.py；draw：其余图。"""
    return "route" if data.get("type") == "scheme" and not data.get("故意") and not data.get("通式") or "设空" in data else "draw"


def rdkit_needed(data):
    if isinstance(data,dict):
        if data.get("type") in ("scheme","structure","mechanism","ballstick","complex") or "smiles" in data: return True
        return any(rdkit_needed(v) for v in data.values())
    return isinstance(data,list) and any(rdkit_needed(v) for v in data)


def starter(subject):
    """只在整句能按图册或结构名称表还原时直接制图，不能吞掉附加条件。"""
    from nbdraw import labcatalog as lab
    s = re.sub(r"\s+", "", subject).strip("。！!？?，,")
    s = re.sub(r"^(?:(?:一?[套支个张幅件只根]|一台|台(?!式))|(?:标准|常规|普通的|完整|清晰|高清|黑白|(?:用于)?试卷用?|教材用|考试用)的?)+", "", s)
    s = re.sub(r"(?:，|,)?(?:请)?(?:给我|输出|导出|生成|保存为|格式为)?(?:PNG|SVG|JSON)(?:[、+和与,/，](?:PNG|SVG|JSON))*$", "", s, flags=re.I)
    s = re.sub(r"[,，]?(?:用在|用于|放在|供)(?:高[一二三123])?(?:化学)?(?:试卷|试题|第\d+题)(?:上|中|使用)?$", "", s)
    s = re.sub(r"[,，]?(?:黑白线稿|黑白线条图|黑白版|黑白图)$", "", s)
    s = re.sub(r"的?(?:黑白)?(?:示意图|线稿图?|装置图|仪器图|原理图|实物图|结构图|图)$", "", s)
    s = re.sub(r"^(?:试卷)?第[0-9一二三四五六七八九十]+题(?:中|里)?的?", "", s)
    s = re.sub(r"^(?:这道题|这份卷子|该题|本题)(?:中|里)?的", "", s)
    words = (s, re.sub(r"的?(?:实验)?装置图?$", "", s))
    for word in words:
        name = lab.resolve(word)
        if name in lab.CATALOG:
            return name,lab.preset(name)
    # 蒸馏装置可直接给无文字版，保留仪器、液面和导管。
    if re.fullmatch(r"(?:常压|简单)?蒸馏(?:实验)?(?:装置)?图?[,，]?(?:无字(?:版)?|(?:不要|不用|去掉|不加|无)(?:文字|文字标注|标注|标签|图例))",s):
        return "蒸馏",dict(type="apparatus",成套="蒸馏",标水向=False)
    # 蒸馏的常用明确设置。其余规格直接交绘图步骤，不套用不相符的默认图。
    m = re.fullmatch(r"(?:(电热套|酒精灯)(?:加热)?的?)?(?:简单|常压)?蒸馏(?:实验)?(?:装置)?(?:示意)?图?"
                     r"(?:[，,]?(?:用|使用)(电热套|酒精灯)(?:加热)?)?"
                     r"(?:[，,]?(标出|标明|标注|显示|不标|不标注|不显示)(?:冷却)?水(?:流方向|流向|进出方向|的进出方向|的流向))?",s)
    if m and not (m[1] and m[2]):
        data=lab.preset("蒸馏")
        if m[1] or m[2]: data["加热"]=m[1] or m[2]
        if m[3]: data["标水向"]=not m[3].startswith("不")
        return "蒸馏",data
    m = re.fullmatch(r"(?:竖直的?)?((?:球形|直形|蛇形)冷凝管)(?:图)?[，,]?(?:两个|两|上下两个)?水口(?:均|都)?(?:在|朝|向)(左|右)(?:边|侧)?",s)
    if m:
        data=lab.preset(m[1])
        data["items"][0].update(same_side=True,water_side=1 if m[2]=="右" else -1)
        return m[1],data
    if re.search(r"对照|并排", s):
        parts=re.split(r"[、和与及]",re.sub(r"的?(?:对照|并排)(?:图)?$", "",s))
        names=[lab.resolve(x) for x in parts]
        if 2<=len(set(names))==len(names)<=6 and all(n in lab.CATALOG and '成套' not in lab.CATALOG[n][1] for n in names):
            return "仪器对照",dict(type="apparatus",对照=names)
    name = re.sub(r"的?(?:分子结构|键线式|结构式|结构)$", "", s)
    if name and len(name)<=48:
        import csv
        path=os.path.join(os.path.dirname(__file__),"..","..","assets","data","molecules.csv")
        with open(path,encoding="utf-8",newline="") as fh:
            for row in csv.DictReader(fh):
                if name.replace(",","_").replace("，","_") in row["名称"].split("|"):
                    return name,dict(type="structure",mols=[{"名称":name,"分子式":row["分子式"]}])
    return None


def requests_apparatus(request):
    """只识别明确要求画仪器的分句。别处的“不要答案”等不应取消实物配图要求。"""
    command=r"(?:绘制|绘出|画出|画|补上|配上|配一张|配图|需要|提供|附上|重绘|给出)"
    picture=r"(?:(?:实验|制气|洗气|回流|分馏|抽滤|排水集气|蒸馏|管式炉|滴定|过滤|索氏提取)装置(?:图)?|仪器(?:对照|辨认|识别|实物|线稿)?图|(?:球形冷凝管|直形冷凝管|蛇形冷凝管|洗气瓶|量筒|滴定管|温度计|恒压滴液漏斗|三颈烧瓶)(?:读数图|实物图|结构图|线稿|图|$))"
    for part in re.split(r"[，。！？；,;\n]",request):
        if re.search(r"(?:不用|不必|不要|不需|不再|无须|无需|免去|禁止|别|不).{0,4}"+command,part):
            continue
        if re.search(r"(?:电解|原电池|电化学)",part) and not re.search("写实|实物",part):
            continue
        if re.search(command+r".{0,18}"+picture,part):return True
    return False


def specs(task): return task.files("图/*.json")


def outputs(name, data):
    r = os.path.splitext(name)[0]
    import draw
    if kind(data) == "route":
        two = bool(data.get("设空")) or draw.versions(data,False)[1]
        if not two and data.get("题面") is True: return dict(教师=r+"-通用.png",学生=r+"-通用.png")
        return dict(教师=r+"-教师.png",学生=r+"-学生.png" if two else None)
    two = draw.versions(data, False)[1]; return dict(学生=r + ".png", 教师=r + "-答案.png" if two else r + ".png")


def current(task):
    out=[]
    for name in specs(task):
        try:
            d=load_json(task.path(name))
            if isinstance(d,dict) and fresh(task,name,d):
                out.extend(f for f in outputs(name,d).values() if f)
        except (Stop,ValueError,TypeError): continue
    return list(dict.fromkeys(out))


def deliverables(task):
    """配图交付清单。只附当前成图对应的说明书和经过核对的分组矢量文件。"""
    result=[]
    for name in specs(task):
        try:
            data=load_json(task.path(name))
            if not isinstance(data,dict) or not fresh(task,name,data): continue
            for f in dict.fromkeys(outputs(name,data).values()):
                if not f: continue
                result.append(f)
                # fresh 已按 PNG 记录验证装置 SVG。不能带上旧任务的同名 SVG。
                if data.get("type")=="apparatus": result.append(os.path.splitext(f)[0]+".svg")
            result.append(name)
        except (Stop,ValueError,TypeError): continue
    return list(dict.fromkeys(result))


def fresh(task, name, data):
    """两版图都在，而且就是由现在这份说明书画的。"""
    h = stamp.canon(data)
    editions=outputs(name,data)
    for label,f in editions.items():
        if not f: continue
        p=task.path(f)
        tag=stamp.read(p) if os.path.isfile(p) else None
        wanted="通用" if editions["教师"]==editions["学生"] else label+"版"
        if not tag or tag.get("源")!=h or not tag.get("图像") or tag.get("版本")!=wanted or tag.get("画法")!=stamp.painter() or tag.get("工具")!=stamp.TOOL: return False
        if data.get("type")=="apparatus" and (not tag.get("矢量") or tag["矢量"]!=stamp.vector_key(p)): return False
        if kind(data)=="route" and label=="学生" and sorted(tag.get("空框",[]))!=sorted(data.get("设空",[])): return False
    return True


def draw_all(task, force=False, only=None):
    """→ [(说明书, 是否画成, 要说的话)]。没有改动过的图不重画。"""
    out = []
    for n in specs(task):
        if only and os.path.basename(only) != os.path.basename(n): continue
        try: data = load_json(task.path(n))
        except Stop as e:
            r = os.path.splitext(task.path(n))[0]; import draw
            for x in ("-教师.png", "-学生.png", "-通用.png", ".png", "-答案.png"): draw.retire(r + x)
            out.append((n, False, [str(e)])); continue
        if not isinstance(data, dict): out.append((n, False, ["最外层要是一个对象 { }"])); continue
        if kind(data)=="route" and task.get("步数上限") and steps(data)>task["步数上限"]:
            out.append((n,False,[f"有 {steps(data)} 步，超过上限 {task['步数上限']} 步"])); continue
        if not force and fresh(task, n, data): out.append((n, True, [])); continue
        import nbenv
        nbenv.need("numpy", "matplotlib", "PIL", *(["rdkit"] if rdkit_needed(data) else []))
        S = io.StringIO()
        with contextlib.redirect_stdout(S): ok, why = _one(task.path(n), data, task.get("步数上限"))
        L = [l for l in S.getvalue().split("\n") if l.strip() and not l.startswith("还要做")]; out.append((n, ok, L + ([why] if why else [])))
    return out


def _one(path, data, cap):
    import draw, route
    r = os.path.splitext(path)[0]
    if kind(data) == "route":
        try: route.make(path, cap); return True, ""
        except (route.Wrong, ValueError, OSError) as e: return False, str(e)
    spec = {k: v for k, v in data.items() if k != "通式"}; stu, two = draw.versions(spec, False); tea = draw.versions(spec, True)[0] if two else None
    why = draw.hollow(stu, tea, two)
    if why: draw.retire(r + ".png"); draw.retire(r + "-答案.png"); return False, why
    try:
        c = draw.make(stu, r + ".png", data, "学生版" if two else "通用")
        if two: c = max(c, draw.make(tea, r + "-答案.png", data, "教师版"))
        return c == 0, ""
    except SystemExit as e: return False, str(e)


def steps(data): return sum("arrow" in x for r in data.get("rows", []) if isinstance(r, list) for x in r if isinstance(x, dict)) + len(data.get("turns") or [])


def math_label(spec, label=False):
    """多层说明书只检查会印到图上的字，避开结构编码、数据文件及备注。"""
    from . import math_expr
    if isinstance(spec, dict):
        names = {"文字", "下文字", "标注", "图注", "标签", "label", "labels", "text", "caption", "xlabel", "ylabel"}
        return any(math_label(v, label or k in names) for k,v in spec.items())
    if isinstance(spec, list):
        return any(math_label(item, label) for item in spec)
    return label and isinstance(spec, str) and math_expr.has_math(spec)


def gate(task, doc=None, need=None):
    """图本身：画没画成、是不是现行的、该有的有没有。"""
    must, ask = [], []; need = need or {}; known = {}
    for n in specs(task):
        try: data = load_json(task.path(n))
        except Stop as e: must.append(str(e)); continue
        if not isinstance(data,dict): must.append(f"{n} 应为 JSON 对象"); continue
        if doc and math_label(data):
            must.append(f"{n} 的数学标注会被画进图片。保留几何标记，把公式移到试题.md 的 ![图题](图路径) 方括号中，重新出图。")
        if not fresh(task, n, data): must.append(f"{n} 还没有画成，或者说明书改过以后没有重画"); continue
        if kind(data)=="route":
            import route
            try:
                check=route.prepare(data,task.get("步数上限"))
                ask.extend(f"{n} 第 {i} 步为库外反应，核对原文和结构变化。{why}" for i,why in check["另核"])
                ask.extend(f"{n} {x}" for x in check["提示"])
            except (ValueError,TypeError) as e: must.append(f"{n} {e}")
        if data.get("故意") or data.get("通式"): ask.append(f"{n} 为特殊图，请说明是否确需使用通式或有意设错。")
        for ed, f in outputs(n, data).items():
            if f: known[rel(f)] = (ed, n)
    if not must and any(load_json(task.path(n)).get("路线组") for n in specs(task)):
        from . import network
        state,detail=network.assess(task)
        if state=="未通过": must.append(detail)
        elif state=="待人工": ask.append(detail)
    organic = doc.organic if doc else False
    if doc:
        S, A = ([rel(x) for x in doc.images(t)] for t in (False, True))
        if os.path.isfile(task.path("设计.json")):
            card=load_json(task.path("设计.json"))
            for x in card.get("图",[]) if isinstance(card,dict) else []:
                if not isinstance(x,dict) or not x.get("文件"): continue
                paths=[p for p,(_,spec) in known.items() if spec==x["文件"]]
                if x.get("仅教师版") and any(p in S for p in paths): must.append(f"{x['文件']} 标为仅教师版，却出现在学生卷")
                if not x.get("仅教师版") and paths:
                    from . import text as T
                    target=re.sub(r"[（(]\d+[）)]","",str(x.get("用在","")))
                    want=set(re.findall(r"(?:第\s*)?(\d+)\s*题|(?<![.\d])(\d+)(?=、|，|,|$)",target))
                    want={a or b for a,b in want}
                    owned={it.no for it in doc.items if any(rel(m[2]) in paths for m in T.IMG.finditer(T.BLANK.sub("",it.text)))}
                    if want and owned!=want:
                        must.append(f"{x['文件']} 设计用于第{'、'.join(sorted(want))}题，学生题面实际位于{'、'.join(sorted(owned)) or '题外'}，请核对图与题号")
                if not x.get("仅教师版") and paths and not any(p in S for p in paths): must.append(f"{x['文件']} 预定给学生读图，却没有放在题面")
        for f in dict.fromkeys(S + A):
            p = task.path(f)
            if not os.path.exists(p): must.append(f"试题.md 引用了 {f}，文件不存在"); continue
            if f in task.get("原图",{}):
                if digest(p)!=task["原图"][f]: must.append(f"{f} 与从原稿提取的图不同")
                ask.append(f"{f} 是老师原稿里的图，程序没有核对内容"); continue
            s = stamp.read(p)
            if f not in known: must.append(f"{f} 不是由 图/ 里的说明书画出来的" + ("" if s else "，也没有来源标记") + "。图都用 图/*.json 加 nb.py make 画；原稿图须经 --file 提取并保持原样")
            elif f in S and (s or {}).get("版本") == "教师版": must.append(f"题面里放了教师版的图 {f}，会泄露答案。换成学生版的图")
        for f, (ed, n) in known.items():
            pair = [k for k, (e, m) in known.items() if m == n]
            if not any(k in S + A for k in pair) and f == pair[0]: must.append(f"{n} 画出来了，试题.md 里没有用到。放进题面或答案，用不上就删掉说明书")
            if ed=="学生" and len(pair)==2 and f in A: must.append(f"教师版仍在使用学生图 {f}，应换成同源完整图")
            if ed == "教师" and len(pair) == 2 and f not in A and any(k in S for k in pair): must.append(f"{f} 没有放进教师版。教师看不到完整结构")
    text=task.get("原话","")+(doc.q if doc else "")
    if need.get("配图")!="不配图" and ("真实结构" in need.get("配图","") or (organic and re.search("合成路线|有机推断|结构简式|键线式|路线设计",text))):
        # 仅有标签、结构清单或用 flow 绘制的名称框不能充当路线。
        expect = re.search(r"合成路线|路线设计|设计.{0,20}路线|画.{0,12}路线", task.get("原话","")+(doc.q if doc else ""))
        valid=[f for f in known if (not doc or f in A) and (stamp.read(task.path(f)) or {}).get("结构") and (stamp.read(task.path(f)) or {}).get("版本")!="学生版"]
        if expect and valid:
            for name in specs(task):
                data=load_json(task.path(name))
                if data.get("type")=="flow":
                    import draw
                    words=[x.get("text","") for x in data.get("steps",[]) if isinstance(x,dict) and isinstance(x.get("text",""),str)]
                    if sum(bool(draw.ORG.search(w) or re.fullmatch(r"[A-Z]\d?'?",w)) for w in words)>=2:
                        must.append(f"{name} 用名称或字母串联了多个物质，请用 scheme 画出每一步结构")
        if not valid and not task.get("原图"): must.append("请用实际分子结构作图。名称、分子式或字母框无法通过。")
        if expect and not any((stamp.read(task.path(f)) or {}).get("类型")=="scheme" and kind(load_json(task.path(known[f][1])))=="route" and not load_json(task.path(known[f][1])).get("方程式") for f in valid):
            must.append("合成路线须有完整 scheme 教师图，不能用 flow、结构清单或通式代替。")
    requested=task.get("原话","")
    if (need.get("配图")!="不配图" and not task.get("原图") and
        requests_apparatus(requested)):
        def apparatus_spec(value):
            if isinstance(value,list): return any(apparatus_spec(v) for v in value)
            if isinstance(value,dict): return value.get("type")=="apparatus" or any(apparatus_spec(v) for v in value.values())
            return False
        if not any(apparatus_spec(load_json(task.path(name))) for name in {n for ed,n in known.values()}):
            must.append("老师要求实验装置图。请用 apparatus 绘制实物轮廓，文字框或流程图不能代替。")
    if need.get("配图") == "不配图" and known: must.append("老师说过不配图")
    if need.get("配图") == "要配图" and not known and not (doc and doc.images(False)): must.append("老师要求配图，现在一张图也没有")
    return must, ask, organic


def structure(task, doc, need):
    """有机题：结构是不是真的画出来了，教师版全不全，学生版的空留对没有。"""
    from . import text as T
    must, ask = [], []; no = need.get("配图") == "不配图"
    # 每道题的字母只在本题内解析，不把试卷中另一个 B 当成同一结构。
    for l in T.chains("\n".join([T.flat(doc.q), doc.key, doc.ana])):
        if re.search(r"C_?\{?\d|[\u4e00-\u9fff](?:烯|醇|醛|酸|酯|苯|酚|胺|酮|炔|烷|腈)|^[A-Z]\s*→|CH", l) or doc.organic: (ask if no else must).append(f"用文字箭头写了路线：“{l[:46]}”。写成 图/路线.json，由程序画出真实结构，再把图放进来")
    R = []
    for n in specs(task):
        try: d = load_json(task.path(n))
        except Stop: continue
        if isinstance(d, dict) and d.get("type") in ("scheme", "structure", "mechanism"): R.append((n, d))
    drawn = []
    for n, d in R:
        o = outputs(n, d)
        for ed in ("教师", "学生"):
            f = o.get(ed); s = stamp.read(task.path(f)) if f and os.path.exists(task.path(f)) else None
            if not s: continue
            if ed == "教师":
                drawn += s.get("结构", [])
                if s.get("空框"): must.append(f"{f} 是教师版，还留着空框 {'、'.join(s['空框'])}。把结构画全")
            if ed == "学生" and o["学生"] != o["教师"]:
                shown = [str(x.get("标签")) for x in s.get("结构", [])]; bad = [b for b in d.get("设空", []) if b in shown]
                if bad: must.append(f"{f} 里 {'、'.join(bad)} 该留空，却画出了结构")
    # 题干若按序号指向步骤，学生图上必须真有对应序号。
    referred=set(re.findall(r"第\s*([①-⑨])\s*步",doc.stu))
    if referred:
        import draw
        strings=[]
        for name,data in R:
            if outputs(name,data).get("学生") not in doc.images(False): continue
            raw=draw.versions(data,False)[0]
            cond=[x for row in raw.get("rows",[]) for x in row if isinstance(x,dict) and "arrow" in x]+(raw.get("turns") or [])
            strings.extend(str(a.get(k,"")) for a in cond if isinstance(a,dict) for k in ("arrow","below","right","left"))
        missing=sorted(x for x in referred if x not in "".join(strings))
        if missing and strings: must.append("题面引用第"+"、".join(missing)+"步，学生路线箭头没有对应编号，请在 arrow 或 turns 中标出")
    organic = doc.organic
    if organic and not no and not drawn and not any(os.path.basename(f).startswith("原图") for f in doc.images(True)): must.append("这是有机题，教师版里没有一张画出分子结构的图。用 route.py 画路线，或用 draw.py 的 structure 画结构")
    # 设空与回答绑定到题内同一幅图，同一位置的两张图须具有相同连接关系。
    for it in doc.items:
        item_figs={rel(x.group(2)) for x in T.IMG.finditer(T.BLANK.sub("", it.text))}
        for b in it.blanks:
            before=b["line"].split("[["+b["ans"],1)[0]
            q=re.split(r"[。；\]]",before)[-1] or before
            if not re.search(r"结构简式|键线式|结构式", q): continue
            ans=T.IMG.search(b["ans"])
            if not ans:
                a=T.plain(b["ans"]).strip()
                if re.search(r"见(?:答案)?图\s*\d+",a): continue
                if organic or re.fullmatch(r"[A-Za-z]\d?'?",a):
                    (ask if no else must).append(f"第 {it.no} 题{b['label']}要写结构，答案只有文字“{a[:20]}”。把真实结构图放进答案")
                continue
            f=rel(ans.group(2))
            if f in item_figs: must.append(f"第 {it.no} 题的答案图 {f} 同时出现在题面，可能直接泄答")
            mark=stamp.read(task.path(f)) if os.path.isfile(task.path(f)) else None
            vals=[v["SMILES"] for v in (mark or {}).get("结构",[]) if v.get("SMILES")]
            if not vals and f not in task.get("原图",{}):
                must.append(f"第 {it.no} 题的答案图 {f} 没有可核对的结构")
            label=re.search(r"(?<![A-Za-z])([A-Z]\d?'?)\s*的?\s*(?:结构简式|键线式|结构式)",q)
            if not label: continue
            atom=label.group(1)
            for n,d in R:
                if d.get("type")!="scheme": continue
                out=outputs(n,d)
                if out["学生"] not in item_figs: continue
                src=task.path(out["教师"])
                if not os.path.isfile(src): continue
                teacher=stamp.read(src) or {}
                expected=[v["SMILES"] for v in teacher.get("结构",[]) if v.get("标签")==atom and v.get("SMILES")]
                if not expected: continue
                if atom not in d.get("设空",[]): must.append(f"设问要学生写 {atom} 的结构简式，{n} 没有将 {atom} 设空，会泄答")
                if vals:
                    from rdkit import Chem
                    def canon(v):
                        mol=Chem.MolFromSmiles(v)
                        return Chem.MolToSmiles(mol) if mol is not None else ""
                    if len(vals)!=1 or not canon(vals[0]) or canon(vals[0])!=canon(expected[0]):
                        must.append(f"{it.no}{b['label']} 答案图 {f} 与教师路线中 {atom} 的结构不同。核对连接次序和取代位置")
    return must, ask


def _density(path, media, edition, names):
    """用文件真实像素与排进 Word 的宽度算横向 PPI。原图不足时提醒，绝不放大冒充。"""
    import struct
    import zipfile
    from xml.etree import ElementTree as ET
    if not media: return []
    with zipfile.ZipFile(path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    wp = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
    boxes = [el.find(wp+"extent") for el in root.iter() if el.tag in (wp+"inline",wp+"anchor")
             and el.find(".//{http://schemas.openxmlformats.org/drawingml/2006/picture}pic") is not None]
    if len(boxes)!=len(media): return []
    notes = []
    for i,(pic,box) in enumerate(zip(media,boxes)):
        data = pic["字节"]
        if box is None or not data.startswith(stamp.SIG) or len(data)<24: continue
        width = int(box.get("cx",0))/914400
        if width <= 0: continue
        pixels = struct.unpack(">I",data[16:20])[0]
        ppi = round(pixels/width)
        if ppi < 300:
            name = names[i] if i<len(names) else pic["名"]
            notes.append(f"{edition}第 {i+1} 处图 {name} 宽 {pixels} 像素，排入 {width*2.54:.1f} cm 后约 {ppi} PPI。"
                         "请放大看小字和细线，必要时用原配置重绘或缩小印刷宽度。")
    return notes


def embedded(task, doc, files):
    """Word 里的图和源文件要求的是不是同一批字节。files：{"学生版": 路径, "教师版": 路径}"""
    must, ask = [], []
    for ed, p in files.items():
        if not p or not os.path.exists(p): must.append(f"没有{ed} Word"); continue
        from . import editions, text as T
        visible=editions.teacher(doc,task) if ed=="教师版" else doc.stu
        want = [rel(m[2]) for m in T.IMG.finditer(visible)]
        pics = stamp.in_docx(p)
        ask.extend(_density(p,pics,ed,want))
        if ed=="学生版":
            from .rendering import _visible_pixels
            try:
                got=[_visible_pixels(x["字节"]) for x in pics]
                expected=[]
                for f in want:
                    with open(task.path(f),"rb") as src: data=src.read()
                    if (stamp.read(data) or {}).get("版本")=="教师版": must.append(f"{f} 来源为教师图，不可净化后充作学生图")
                    expected.append(_visible_pixels(data))
                if any(x["戳"] for x in pics): must.append("学生版 Word 仍有图片来源戳")
            except (OSError,ValueError) as e:
                must.append(f"{ed} 题图无法核实，{e}")
                continue
        else:
            got=[x["指纹"] for x in pics]
            expected=[digest(task.path(f)) for f in want]
        for index,(file,actual,original) in enumerate(zip(want,got,expected),1):
            if not original or actual!=original: must.append(f"{ed} 第 {index} 处图与 {file} 不一致，核对来源、尺寸和顺序")
        if got!=expected and all(expected) and all(got): must.append(f"{ed} Word 的图片顺序或重复次数与源稿不一致")
        if len(got) < len(want): must.append(f"{ed}应有 {len(want)} 处图，Word 里只有 {len(got)} 处")
        elif len(got) > len(want): must.append(f"{ed} Word 里有 {len(got)} 处图，源文件是 {len(want)} 处")
        if ed == "学生版" and any((x["戳"] or {}).get("版本") == "教师版" for x in pics): must.append("学生版 Word 里有教师版的图")
    return must, ask
