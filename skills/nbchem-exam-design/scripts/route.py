#!/usr/bin/env python3
"""有机路线与结构图：先画全答案，再按“设空”遮出学生图；还能核对 Word 里放的是不是这两张图。
  python scripts/route.py 路线.json [--max-steps 4]                     # 出 路线-教师.png；有设空时另出 路线-学生.png
  python scripts/route.py 路线.json --teacher-docx 教师版.docx --student-docx 学生版.docx
  python scripts/route.py --count 支路一.json 支路二.json 汇合.json [--max-steps 5] [--total]
  python scripts/route.py --new 路线.json                               # 取一份能直接改的说明书
说明书写法见 references/organic.md。每个物质都写成分子（“名称”或“smiles”），字母只作 label；箭头写试剂，再写“反应”（反应库名称）
或“核据”（库外反应的题给信息、来源）。程序逐步核对产物、试剂和步数，有一项不对就不出图。"""
import argparse, copy, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nbenv, stamp

SAMPLE = {"type": "scheme", "设空": ["B"], "rows": [[
    {"名称": "苯甲醇", "label": "A"}, {"arrow": ["O2，Cu", "△"], "反应": "醇的催化氧化"},
    {"名称": "苯甲醛", "label": "B"}, {"arrow": ["KMnO4，H^{+}"], "反应": "醛的氧化"}, {"名称": "苯甲酸", "label": "C"}]]}


class Wrong(ValueError): pass


def need(ok, msg):
    if not ok: raise Wrong(msg)


def filled(x):
    if isinstance(x, list): return any(map(filled, x))
    return isinstance(x, str) and x.strip() not in ("", "?", "？", "…", "……", "待填", "略")


def molecule(n, where, equation=False):
    """核一个分子项，返回分子式。"""
    need(isinstance(n, dict) and "box" not in n and "text" not in n, where + "要写成分子。字母放进 label；要学生推的物质也先写出结构，再把它的 label 写进“设空”。")
    need("系数" not in n or (equation and type(n["系数"]) is int and 2 <= n["系数"] <= 9), where + "“系数”只用于结构方程式，写 2～9 的整数；系数为 1 时不写。")
    need(sum(k in n for k in ("名称", "smiles")) == 1, where + "“名称”和“smiles”写一个，也只写一个。")
    raw = n.get("smiles") or n.get("名称")
    need(isinstance(raw, str) and filled(raw) and "*" not in raw, where + "要写具体结构。含 R 基的通式、聚合物改用 draw.py 单独画。")
    need(not n.get("labels") and n.get("abbr") in (None, [], False), where + "不要用自定义原子标签或缩写代替骨架。")
    if "smiles" in n: need(not re.search(r"\s|[\u4e00-\u9fff]", raw), where + "smiles 里混进了汉字或空格。物质名写在“名称”里。")
    from nbdraw.structure import parse, smiles_of
    from rdkit.Chem.rdMolDescriptors import CalcMolFormula
    try: m = parse(smiles_of(n))
    except ValueError as e: raise Wrong(where + str(e)) from e
    need((equation or any(a.GetAtomicNum() == 6 for a in m.GetAtoms())) and all(a.GetAtomicNum() for a in m.GetAtoms()), where + "应是含碳的具体分子。无机试剂写在箭头上。")
    need(not any(a.GetNumRadicalElectrons() for a in m.GetAtoms()), where + "是自由基，改用 mechanism 图。")
    f = CalcMolFormula(m)
    if n.get("分子式"): need(re.sub(r"[_{}]|ce", "", str(n["分子式"])) == f, where + f"写的分子式是 {n['分子式']}，结构算出来是 {f}。两者有一个错了。")
    return f


def plain(a):
    L = [a.get(k) for k in ("arrow", "below", "right", "left")]; T = []
    for x in L: T += x if isinstance(x, list) else [x] if isinstance(x, str) else []
    return re.sub(r"[_^{}<>/\s]|ce(?=\{)", "", " ".join(map(str, T)))


# 试剂与反应明显冲突的写法：(反应名, 试剂里出现/缺少, 正则, 该怎么改)
CLASH = [("卤代烃消去", "缺", r"醇(?!酸)|C2H5OH|EtOH", "卤代烃消去要用强碱的乙醇溶液，只写 NaOH 或水溶液得到的是醇"),
         ("卤代烃水解", "有", r"乙醇|C2H5OH|EtOH", "强碱的乙醇溶液使卤代烃消去；水解要写 NaOH 水溶液"),
         ("苯的溴代", "有", r"光照|hv|hν", "光照取代的是侧链的氢；苯环上取代要用 Fe 或 FeBr3 催化"),
         ("侧链氯代", "有", r"Fe", "Fe、FeCl3 催化时取代在苯环上；侧链取代要光照"), ("侧链氯代", "缺", r"光|hv|hν", "侧链取代要写光照"),
         ("醇的消去", "缺", r"H2SO4|硫酸|Al2O3|P2O5|H3PO4", "醇的消去要写浓硫酸（或 Al2O3 等）和加热"), ("醇的消去", "有", r"140", "乙醇在 140 ℃ 主要成醚，消去要 170 ℃"),
         ("酯化", "缺", r"H2SO4|硫酸|H\+|DCC|EDC|催化|一定条件", "酯化要写浓硫酸和加热，或写明催化剂"), ("硝基还原", "缺", r"Fe|Zn|Sn|H2|Na2S|还原", "硝基还原要写 Fe/HCl、H2/催化剂一类还原剂"),
         ("醇的催化氧化", "缺", r"O2|空气", "催化氧化要写 O2 和 Cu（或 Ag）、加热"), ("侧链氧化", "缺", r"MnO4|Cr2O7|O2|氧化", "侧链氧化要写酸性 KMnO4 一类氧化剂")]


def prepare(data, cap=None):
    """→ dict(教师, 学生, 分子式, 步数, 另核, 提示, 设空)。有问题抛 Wrong。"""
    import draw
    spec = copy.deepcopy(data)
    need(isinstance(spec, dict) and spec.get("type") in ("scheme", "structure"), "type 写 scheme（路线）或 structure（单个分子、选项）。工艺流程图 flow 不能代替有机路线。")
    need("故意" not in spec, "这里不能用“故意”跳过核对。确要画错误结构让学生辨认，用 draw.py 单独画。")
    group=spec.pop("路线组",None)
    if group is not None:
        need(isinstance(group,str) and 0<len(group.strip())<=60 and spec.get("type")=="scheme" and not spec.get("方程式"),"路线组用于拼接同一条合成路线，请写 1～60 字的组名。")
    equation=spec.pop("方程式",False)
    need(type(equation) is bool, "方程式字段填写 true 或 false")
    title = spec.pop("题面", False); blanks = spec.pop("设空", [])
    need(isinstance(title,bool), "题面写 true 或 false。")
    need(not (title and blanks), "有设空时不要写题面=true。完整图只能进教师版。")
    need(isinstance(blanks, list) and all(isinstance(b, str) and re.fullmatch(r"[A-Z]\d?'?", b) for b in blanks) and len(set(blanks)) == len(blanks), "“设空”写成不重复的字母列表，例如 [\"B\"]。")
    spec, _ = draw.versions(spec, True); stu_src, split = draw.versions({k: v for k, v in data.items() if k not in ("设空", "题面", "方程式", "路线组")}, False)
    nodes, edges, manual, tips = [], [], [], []
    if spec["type"] == "structure":
        need(not blanks, "structure 不设空。学生该看到的分子画一张，答案另画一张。"); rows = [spec.get("mols")]
    else:
        rows = spec.get("rows"); need(isinstance(rows, list) and rows and all(isinstance(r, list) and r for r in rows), "rows 是二维数组：每行按反应先后写，至少一行。")
        turns = spec.get("turns", []); need(isinstance(turns, list) and len(turns) == len(rows) - 1, f"有 {len(rows)} 行，要写 {len(rows) - 1} 个 turns（行与行之间的那一步）。互不相连的支路分开画。")
        mode = spec.get("排法", "逐行"); need(mode in ("逐行", "折返"), "排法写“逐行”或“折返”。默认逐行：每行从左往右读，换行处的箭头接在行末，下一行从产物写起，和高考卷一样。")
        for old in ("directions", "turn_len") if mode == "逐行" else ("directions",):     # 2.1.1 以前的说明书带这两项，按新排法忽略
            spec.pop(old, None); stu_src.pop(old, None)
        dirs = ["rl" if i % 2 and mode == "折返" else "lr" for i in range(len(rows))]
        spec["directions"] = dirs; stu_src["directions"] = dirs
    need(isinstance(rows[0], list) and rows[0], "没有写分子。")
    forms = []
    for i, row in enumerate(rows):
        if i:
            t = turns[i - 1]; need(isinstance(t, dict) and any(filled(t.get(k)) for k in ("arrow", "below", "right", "left")), f"第 {i} 个 turns 没有写试剂。arrow 写箭头上方，below 写下方。"); edges.append((t, len(nodes)))
            need(t.get("位置", "行尾") in ("行尾", "行首"), f"第 {i} 个 turns 的位置写“行尾”（默认）或“行首”。")
        for j, x in enumerate(row):
            w = f"第 {i + 1} 行第 {j + 1} 项："
            if spec["type"] == "structure" or j % 2 == 0: forms.append(molecule(x, w, equation)); nodes.append(x); continue
            need(isinstance(x, dict) and j < len(row) - 1 and not set(x) & {"text", "box", "smiles", "名称"} and ("arrow" in x) != ("plus" in x), w + "两个分子之间写 arrow 或 plus；每行以分子结尾。")
            if "arrow" in x: need(filled(x["arrow"]) or filled(x.get("below")), w + "箭头上没有试剂或条件。"); edges.append((x, len(nodes)))
    if spec["type"] == "scheme":
        need(edges, "路线里没有箭头。只画分子用 structure。"); need(cap is None or len(edges) <= cap, f"共 {len(edges)} 步，超过要求的 {cap} 步。换一条路线，不要把两步并到一个箭头上。")
    need(not blanks or len(blanks) < len(nodes), "不能全部留空，学生图至少要看得到起点或目标。整条路线让学生设计时，题面另画原料和目标，这张图只放教师版。")
    for b in blanks: need(sum(n.get("label") == b for n in nodes) == 1, f"“设空”里的 {b} 要正好对应一个 label。")
    if equation:
        need(spec["type"]=="scheme" and len(edges)==1 and len(rows)==1 and not blanks,"一条方程式用一行、一个箭头，不用设空。")
        from rdkit import Chem
        from nbdraw.structure import parse,smiles_of
        from collections import Counter
        def counts(ns):
            total=Counter()
            for node in ns:
                m=Chem.AddHs(parse(smiles_of(node))); k=node.get("系数",1)
                for _ in range(k): total.update(a.GetSymbol() for a in m.GetAtoms())
                total["电荷"]+=k*Chem.GetFormalCharge(m)
            return dict(total)
        end=edges[0][1]; lhs,rhs=counts(nodes[:end]),counts(nodes[end:])
        need(lhs.get("C",0)>0 and lhs==rhs,"结构方程式的原子数或电荷不守恒。请补全小分子并检查系数。")
    labels=[n["label"] for n in nodes if n.get("label")]
    need(all(isinstance(x,str) for x in labels) and len(set(labels))==len(labels),"label 要用不重复的字符串，避免同一字母指向两个结构。")
    if split:
        need("rows" in spec and len(stu_src.get("rows",[]))==len(rows),"分版只能改变条件文字。结构用统一的设空字段。")
        for sr,tr in zip(stu_src["rows"],rows):
            need(len(sr)==len(tr) and sr[::2]==tr[::2],"两版的分子必须一致。仅用设空隐藏学生待推的分子。")
    import orgchem
    start = 0
    for k, (a, end) in enumerate(edges, 1):
        why = a.pop("核据", ""); need("与" not in a, f"第 {k} 步：第二种有机原料要画出来。在箭头前写 {{\"plus\":1}} 和它的结构，不要写“与”。")
        if a.get("反应"):
            need(isinstance(a["反应"], str), f"第 {k} 步：一个箭头只写一种反应，连续两步分开画。")
            r = orgchem.find_rxn(a["反应"]); t = plain(a)
            for name, how, pat, fix in CLASH:
                if r["名"].startswith(name): need(bool(re.search(pat, t)) == (how == "缺"), f"第 {k} 步：箭头写的是“{t}”，反应写的是“{a['反应']}”，两者对不上。{fix}。")
            ok, bad = orgchem.check_arrow(a, nodes[start:end], [nodes[end]], f"第 {k} 步"); need(ok and not bad, bad or f"第 {k} 步推不出产物，检查左边的物质。")
            P = orgchem.chain([a["反应"]], [orgchem.mol(x.get("smiles") or x.get("名称")) for x in nodes[start:end]])[0]; F = {}
            for s in P: F.setdefault(orgchem.CalcMolFormula(orgchem.mol(s)), []).append(orgchem.name_of(s) or s)
            for f, L in F.items():
                if len(L) > 1: tips.append(f"第 {k} 步可能生成 {len(L)} 种互为同分异构体的产物（{'、'.join(sorted(L))}）。题面要给出选择性的依据，例如主产物是哪一种")
        else:
            need(isinstance(why, str) and len(why.strip()) >= 6 and not re.search(r"已核对|没问题|没有问题|同上|待补|略略|待填",why), f"第 {k} 步：写“反应”（python scripts/orgchem.py react --list 查名称）；反应库里没有的，写“核据”说明题给信息或来源。"); manual.append((k, why.strip()))
        start = end
    student = None
    if blanks or split:
        student = copy.deepcopy(stu_src)
        for row in student.get("rows", []):
            for j in range(0, len(row), 2):
                if row[j].get("label") in blanks:
                    show = row[j].get("学生可见") == "分子式"; from_ = next(n for n in nodes if n.get("label") == row[j]["label"]); row[j] = {"box": row[j]["label"], **({"sub": forms[nodes.index(from_)]} if show else {})}
        for a in [x for r in student.get("rows", []) for x in r[1::2]] + [t for t in student.get("turns", []) if t]:
            for q in ("反应", "加", "减", "核据"): a.pop(q, None)
    for s in (spec, student or {}):
        for row in s.get("rows", []) + [s.get("mols") or []]:
            for x in row: x.pop("学生可见", None); x.pop("分子式", None) if "box" not in x else None
    return dict(教师=spec, 学生=student, 分子式=forms, 步数=len(edges), 方程式=equation, 另核=manual, 提示=tips, 设空=blanks, 版本="通用" if (title or spec["type"] == "structure") and not student else "教师版")


def paint(spec, dest, count, src, edition):
    import draw
    from nbdraw import guard
    guard.ISSUES.clear(); guard.NOTES.clear(); size, info, bad, notes = draw.render(spec, dest)
    try:
        need(not bad, "；".join(bad)); need(size[0] <= 14.7, f"图宽 {size[0]:.1f} cm，超过版心 14.6 cm。每行放 2–3 个分子，其余用 turns 换到下一行。")
        need(sum(isinstance(x, dict) and bool(x.get("SMILES")) for x in info) == count, "画出的分子数与说明书不符。")
    except Wrong: os.remove(dest); raise
    draw.seal(dest, spec, src, edition, info)
    return size, [x for x in info + notes if isinstance(x, str)]


def names(path):
    r = os.path.splitext(path)[0]; return r + "-教师.png", r + "-学生.png"


def make(path, cap=None, say=print):
    """画两版。返回 prepare 的结果；失败时抛 Wrong，并把旧图改名。"""
    import draw
    T, S = names(path)
    try:
        try:
            with open(path, encoding="utf-8-sig") as f: data = json.load(f)
        except json.JSONDecodeError as e: raise Wrong(f"{os.path.basename(path)} 不是合法的 JSON：第 {e.lineno} 行第 {e.colno} 列附近，{e.msg}。常见原因：少逗号、多逗号、用了中文引号。") from e
        P = prepare(data, cap)
        if P["版本"]=="通用": T=os.path.splitext(path)[0]+"-通用.png"
        n = len(P["分子式"]); a, notes = paint(P["教师"], T + ".tmp.png", n, data, P["版本"])
        b = paint(P["学生"], S + ".tmp.png", n - len(P["设空"]), data, "学生版")[0] if P["学生"] else None
    except (Wrong, ValueError, OSError, TypeError, IndexError, AttributeError, KeyError) as exc:
        for f in (T, S, os.path.splitext(path)[0]+"-通用.png"): os.path.exists(f + ".tmp.png") and os.remove(f + ".tmp.png"); draw.retire(f)
        if isinstance(exc, (Wrong,ValueError)): raise
        raise Wrong("路线数据格式有误，检查节点和箭头字段。" + str(exc)) from exc
    os.replace(T + ".tmp.png", T); say(f"已生成 {T}（画出 {n} 个结构，{a[0]:.1f} × {a[1]:.1f} cm）")
    draw.retire(os.path.splitext(path)[0]+("-教师.png" if P["版本"]=="通用" else "-通用.png"))
    if b: os.replace(S + ".tmp.png", S); say(f"已生成 {S}（画出 {n - len(P['设空'])} 个结构，留空 {'、'.join(P['设空'])}，{b[0]:.1f} × {b[1]:.1f} cm）")
    else: draw.retire(S)
    for x in notes: say("   " + x)
    say(f"共 {P['步数']} 步：反应库核对 {P['步数'] - len(P['另核'])} 步" + (f"，另需人工核对 {len(P['另核'])} 步：" + "；".join(f"第 {k} 步（{w}）" for k, w in P["另核"]) if P["另核"] else ""))
    for x in P["提示"]: say("请核：" + x)
    return P


def verify(path, teacher=None, student=None):
    """按来源戳核对 Word 正文用的图。返回 (说明, 问题)。"""
    with open(path, encoding="utf-8-sig") as f: data = json.load(f)
    h = stamp.canon(data); ok, bad = [], []; P = prepare(data)
    for doc, want in ((teacher, P["版本"]), (student, "学生版" if P["学生"] else "通用" if P["版本"]=="通用" else None)):
        if not doc: continue
        S = [x["戳"] or {} for x in stamp.in_docx(doc)]; mine = [s for s in S if s.get("源") == h]; n = os.path.basename(doc)
        if doc == student and any(s.get("版本") == "教师版" for s in S): bad.append(f"{n} 正文里有教师版的图，会泄露答案")
        if want is None: ok.append(f"{n} 没有这份说明书的答案图") if not mine else None
        elif any(s.get("版本") == want and s.get("图像") and len(s.get("结构",[]))==len(P["分子式"])-(len(P["设空"]) if want=="学生版" else 0) for s in mine): ok.append(f"{n} 用的是现在这份说明书画的{want}图")
        else: bad.append(f"{n} 里没有现在这份说明书画的{want}图：漏插、还是旧图，或者图片被压缩过")
    return ok, bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", nargs="?"); ap.add_argument("--max-steps", type=int); ap.add_argument("--teacher-docx"); ap.add_argument("--student-docx"); ap.add_argument("--new", metavar="文件")
    ap.add_argument("--count",nargs="+",metavar="图.json",help="只核对路线连接与步数，不生成图片")
    ap.add_argument("--total",action="store_true",help="与 --count 和 --max-steps 同用，按总转化数核对")
    a = ap.parse_args()
    if a.count:
        if a.spec or a.new or a.teacher_docx or a.student_docx:
            ap.error("--count 只接图说明书和可选的步数上限")
        from nbflow import network, store
        nbenv.need("rdkit")
        try:
            specs=[(os.path.basename(p),store.load_json(p)) for p in a.count]
            for _,d in specs:
                if not isinstance(d,dict) or d.get("type")!="scheme" or d.get("方程式"):
                    raise ValueError("仅对合成路线计步，完整方程式和结构清单请移出。")
                prepare(d)
            rows=network.analyse(specs)
        except network.Ambiguous as e: print("待人工核对。"+str(e)); sys.exit(4)
        except (ValueError,TypeError,store.Stop,OSError,KeyError,AttributeError,IndexError) as e:
            print("无法计步。"+str(e)); sys.exit(2)
        for name,n,k in rows:
            print(f"{name} 最长 {n} 步，合计 {k} 次转化。")
        if a.max_steps is not None and any((k if a.total else n)>a.max_steps for _,n,k in rows):
            print(("总转化数" if a.total else "最长路径")+f"超过限定的 {a.max_steps} 步。"); sys.exit(1)
        print("只计已画的主转化。题给信息、后处理和反应条件另核。")
        return
    if a.total: ap.error("--total 需搭配 --count")
    if a.new:
        if os.path.exists(a.new): sys.exit(f"{a.new} 已经存在，换一个文件名。")
        with open(a.new, "w", encoding="utf-8") as f: json.dump(SAMPLE, f, ensure_ascii=False, indent=1)
        print(f"已写入 {a.new}。这是写法示例，物质、反应和设空都要换成本题的。"); return
    if not a.spec: ap.error("写上说明书 .json，或用 --new 取一份")
    nbenv.need("numpy", "matplotlib", "PIL", "rdkit")
    try:
        if a.teacher_docx or a.student_docx:
            ok, bad = verify(a.spec, a.teacher_docx, a.student_docx); [print("✓ " + x) for x in ok]; [print("✗ " + x) for x in bad]; sys.exit(2 if bad else 0)
        make(a.spec, a.max_steps)
    except (Wrong, ValueError, OSError) as e: print("没有出图。" + str(e)); sys.exit(2)
    print("还要做：打开生成的图，看环、键、取代位次和箭头。有学生图时另核设空能否推出。反应库只核对结构变化，选择性和条件是否合适要自己判断。")


if __name__ == "__main__": main()
