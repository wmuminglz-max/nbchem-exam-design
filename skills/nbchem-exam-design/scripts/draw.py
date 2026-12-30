#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "matplotlib", "pillow", "rdkit"]
# ///
"""化学试题配图统一入口。
  python draw.py spec.json -o 图1.png      # 按 JSON 说明作图（.png/.svg/.pdf，结构式类建议 png）
  python draw.py --parts 冷凝              # 按图册编号、中文名或 kind 查仪器，不填关键词可列全册
  python draw.py --new 球形冷凝管 -o 管.json  # 也可以用双温区管式炉等成套名称
  python draw.py --list                    # 列出图类型与示例文件
  python draw.py --new cell -o 我的图.json  # 取一份能直接改的说明书；不带 -o 时打印到屏幕
  python draw.py --selftest                # 把全部样例画一遍，检查工具是否正常
  出现 ⚠ 时只生成“图1.待改.png”，不生成正式图；确属故意画错的，在说明书里写 "故意": "理由" 再画。
  python draw.py spec.json -o 图1.png --export   # 另存可编辑文件：矢量 .svg；结构式、路线、机理另给 ChemDraw 的 .cdxml 和 .mol，晶胞另给 .cif
  python draw.py --doctor                  # 检查库；缺库运行 python setup_env.py
spec 顶层必须有 "type"。各类型字段见 references/drawing.md 与 assets/draw-examples/。"""
import argparse, importlib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nbenv, stamp

TYPES = {"structure": ("structure", "draw_grid", "有机结构式（单个或网格）"),
         "scheme": ("structure", "draw_scheme", "有机合成路线"),
         "mechanism": ("mechanism", "draw_mechanism", "反应机理（弯箭头、电子转移）"),
         "complex": ("complex", "draw_complex", "配合物立体构型与异构体"),
         "atom": ("notation", "draw_atom", "原子/离子结构示意图"),
         "orbital": ("notation", "draw_orbital", "轨道表示式（电子排布图）"),
         "lewis": ("notation", "draw_lewis", "电子式"),
         "ballstick": ("notation", "draw_ballstick", "球棍模型、空间填充模型"),
         "energy": ("plots", "draw_energy", "能量台阶/反应历程图"),
         "curve": ("plots", "draw_curve", "一般曲线图（数据或函数）"),
         "distribution": ("plots", "draw_distribution", "分布系数/pC–pH 图"),
         "titration": ("plots", "draw_titration", "酸碱滴定曲线"),
         "crystal": ("crystal", "draw_crystal", "晶胞（立体图+投影图+密度计算）"),
         "lattice2d": ("crystal", "draw_lattice2d", "二维晶体与晶胞框选"),
         "flow": ("flow", "draw_flow", "工艺/实验流程图"),
         "cycle": ("flow", "draw_cycle", "催化循环图"),
         "apparatus": ("apparatus", "draw_apparatus", "实验装置图"),
         "cell": ("cell", "draw_cell", "原电池/电解池装置图"),
         "panel": ("creative", "draw_panel", "多图组合、局部放大（A/B/C/D 四图、装置图配数据图）"),
         "scene": ("creative", "draw_scene", "自由拼装（机理、界面、微观过程等样例里没有的图）"),
         "fate": ("creative", "draw_fate", "去路图（物质、电子、能量的分配，自动核对守恒）"),
         "relation": ("creative", "draw_relation", "物质转化关系图"),
         "valence": ("creative", "draw_valence", "价类二维图"),
         "bar": ("charts", "draw_bar", "柱状图（可叠折线、双纵轴）"),
         "tg": ("charts", "draw_tg", "热重曲线（残留质量自动计算）")}


def doctor():
    import subprocess
    return subprocess.call([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "setup_env.py"), "--check"])


def versions(v, teacher):
    """说明书里写 {"学生版": x, "教师版": y} 的地方，按版本取值。返回 (取值后的说明书, 是否有分版)。"""
    if isinstance(v, dict):
        if set(v) == {"学生版", "教师版"}: return versions(v["教师版" if teacher else "学生版"], teacher)[0], True
        r = {k: versions(x, teacher) for k, x in v.items()}; return {k: x[0] for k, x in r.items()}, any(x[1] for x in r.values())
    if isinstance(v, list): r = [versions(x, teacher) for x in v]; return [x[0] for x in r], any(x[1] for x in r)
    return v, False


def copied(spec):
    """与样例内容过于接近时提醒：图里的物质、数据、布局应来自自己的题。"""
    def words(v): return {str(v)} if isinstance(v, (str, float)) and len(str(v)) > 1 else set().union(*map(words, v.values() if isinstance(v, dict) else v)) if isinstance(v, (dict, list)) and v else set()
    A = words({k: x for k, x in spec.items() if k != "type"})
    for e in examples(spec.get("type")):
        with open(e, encoding="utf-8") as stream:
            B = words({k: x for k, x in json.load(stream).items() if k != "type"})
        if len(A) > 4 and len(A & B) / len(A | B) > .6: return os.path.basename(e)


def render(spec, out):
    """画一张图，返回 (尺寸, 核对信息, 必须处理的问题, 提示)。组合图会反复调用它。"""
    from nbdraw import guard
    if spec.get("type") not in TYPES:
        import difflib
        near = difflib.get_close_matches(str(spec.get("type")), TYPES, 1, .4)
        raise ValueError(f"type 写成了“{spec.get('type')}”" + (f"，是不是想写“{near[0]}”？" if near else "") + f"可用：{'、'.join(f'{k}（{v[2]}）' for k, v in TYPES.items())}")
    mod, fn, _ = TYPES[spec["type"]]; spec = guard.wrap(spec); a, b = len(guard.ISSUES), len(guard.NOTES)
    size, info = getattr(importlib.import_module("nbdraw." + mod), fn)(spec, out)
    info = info if isinstance(info, list) else [info] if info else []
    for i in info:
        if isinstance(i, str) and "⚠" in i: guard.issue(i.replace("⚠", "").strip())
    for u in guard.unused(spec): guard.issue(u)
    return size, [i for i in info if not (isinstance(i, str) and i.startswith("⚠"))], guard.ISSUES[a:], guard.NOTES[b:]


ORG = re.compile(r"(?:[\u4e00-\u9fff]{1,}(?:苯|酸|醇|酚|醛|酮|酯|醚|胺|烷|烯|炔|腈|酰氯|酐))$|C_?\{?6\}?H_?\{?\d|(?:邻|间|对|正|异|叔)[\u4e00-\u9fff]{2,}")


def parts(spec):
    """说明书（含组合图）里的有机路线与结构图：→ [(所在说明书, 结构项, 空框项, 文字项)]。"""
    out = []
    if isinstance(spec, dict):
        if spec.get("type") in ("scheme", "structure"):
            N = [x for r in spec.get("rows", []) if isinstance(r, list) for x in r] + list(spec.get("mols", []) or [])
            D = [x for x in N if isinstance(x, dict)]
            out.append((spec, [x for x in N if isinstance(x, str) or isinstance(x,dict) and (x.get("smiles") or x.get("名称"))], [x for x in D if "box" in x], [x for x in D if "text" in x]))
        else:
            for v in spec.values(): out += parts(v)
    elif isinstance(spec, list):
        for v in spec: out += parts(v)
    return out


def hollow(stu, tea, two):
    """有机路线有没有真的画出分子。返回要改的话；没有问题返回 None。字母框、物质名称都不能充当结构。"""
    for s, mols, boxes, texts in parts(stu) + (parts(tea) if two else []):
        if s.get("故意"): continue
        if s["type"]=="structure" and (boxes or (texts and not mols)):
            return "结构图须有真实分子。代号写在 label，不要画空框或名称框。"
        bad = [str(x["text"]) for x in texts if ORG.search(str(x["text"]).strip())]
        if bad: return f"“{bad[0]}”是用文字写的物质，不是结构。改成 {{\"名称\":\"{bad[0]}\"}} 或 {{\"smiles\":\"…\"}}，名称写进 label。"
    for s, mols, boxes, texts in parts(tea if two else stu):
        if s.get("故意") or s["type"] != "scheme": continue
        if not mols: return "整条路线没有一个分子结构，只有方框或文字。改用 scripts/route.py：先把每个物质的结构写全，要学生推的写进“设空”，程序会分别画出教师图和学生图。"
        if boxes: return f"完整结构图还有空框 {'、'.join(str(x['box']) for x in boxes)}。教师图要画出每个物质的结构。"


def explain(e, spec):
    """把异常翻成能照着改的话。"""
    t = spec.get("type", "?") if isinstance(spec, dict) else "?"
    if isinstance(e, KeyError): return f"缺少必填字段“{e.args[0]}”。运行 python draw.py --new {t} 可得到一份能直接改的说明书。"
    if isinstance(e, ValueError): return str(e)
    return f"{type(e).__name__}：{e}。多半是某个字段的类型写错了（该写列表的写成了文字，或该写数字的写成了文字）。对照 python draw.py --new {t} 检查。"


def examples(kind=None):
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "draw-examples")
    return [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith(".json") and (kind is None or f.rsplit("-", 1)[0] == kind)] if os.path.isdir(d) else []


def selftest():
    import tempfile
    from nbdraw import guard
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        for f in examples():
            with open(f, encoding="utf-8") as stream:
                raw = json.load(stream)
            n = os.path.basename(f)
            two = versions(raw, False)[1]
            iss = []
            for t in ((False, True) if two else (False,)):
                guard.ISSUES.clear(); guard.NOTES.clear(); spec = versions(raw, t)[0]
                try:
                    # 故意设错的选项也实际绘图，只豁免预期的学科提示。渲染失败仍报错。
                    rendered=render(spec,os.path.join(d,"a.png"))
                    if not spec.get("故意"):iss+=rendered[2]
                except Exception as e: iss.append(explain(e, spec))
            bad += bool(iss); print("✗" if iss else "✓", n, "；".join(iss))
    print(f"共 {len(examples())} 个样例，{bad} 个有问题"); return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", nargs="?"); ap.add_argument("-o", "--out")
    ap.add_argument("--list", action="store_true"); ap.add_argument("--doctor", action="store_true"); ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--parts",nargs="?",const="",metavar="名称",help="按编号、名称、类别或 kind 查实验装置")
    ap.add_argument("--new", metavar="类型", help="打印该类型的样例说明书")
    ap.add_argument("--export", action="store_true", help="另存可编辑文件（svg、cdxml、mol、cif）")
    a = ap.parse_args(); global EXPORT; EXPORT = a.export
    if a.doctor: sys.exit(doctor())
    if a.selftest: nbenv.need("numpy", "matplotlib", "PIL", "rdkit"); sys.exit(selftest())
    if a.parts is not None:
        from nbdraw.labcatalog import lookup
        found=lookup(a.parts)
        if not found: sys.exit("没有匹配的仪器。用 --parts 查看全册，或输入名称中的几个字。")
        print("\n".join(found))
        print(f"共 {len(found)} 项。可用 --new 中文名称 或 --new 编号 取配置，另加 -o 图.json 保存。")
        return
    if a.new and a.new not in TYPES:
        from nbdraw.labcatalog import preset
        try: data=preset(a.new)
        except ValueError as exc: sys.exit(str(exc)+" 其他图种见 --list。")
        body=json.dumps(data,ensure_ascii=False,indent=2)+"\n"
        if not a.out: print(body,end="")
        else:
            try:
                with open(a.out,"x",encoding="utf-8") as f: f.write(body)
            except FileExistsError: sys.exit("模板文件已存在。请另取文件名。")
            print(f"已写入 {a.out}。换成本题数据后用 draw.py 作图。")
        return
    if a.new:
        ex = sorted(examples(a.new),key=lambda p:int(os.path.basename(p).rsplit("-",1)[-1].split(".")[0]) if re.search(r"-[0-9]+\.json$",p) else 9999)
        if not ex: sys.exit(f"没有这一类。可用：{'、'.join(TYPES)}")
        with open(ex[0], encoding="utf-8") as stream:
            t = stream.read()
        if a.out and os.path.exists(a.out): sys.exit("模板文件已存在。请另取文件名，避免覆盖已写的图说明。")
        if a.out:
            with open(a.out, "x", encoding="utf-8") as stream:
                stream.write(t)
            print(f"已写入 {a.out}。同类样例还有：{'、'.join(os.path.basename(e) for e in ex[1:]) or '无'}。物质、数据、布局都要换成自己题里的。")
        else: print(t)
        return
    if a.list or not a.spec:
        for k, v in TYPES.items(): print(f"{k:<13}{v[2]}    示例：{', '.join(os.path.basename(e) for e in examples(k)) or '—'}")
        return
    a.out = a.out or "figure.png"; nbenv.need("numpy", "matplotlib", "PIL")
    try:
        if a.spec == "-": spec=json.load(sys.stdin)
        else:
            with open(a.spec, encoding="utf-8") as source: spec=json.load(source)
    except json.JSONDecodeError as e: retire(a.out); sys.exit(f"说明书不是合法的 JSON：第 {e.lineno} 行第 {e.colno} 列附近，{e.msg}。常见原因：少逗号、多逗号、用了中文引号。")
    stu, two = versions(spec, False); root, ext = os.path.splitext(a.out); tea = versions(spec, True)[0] if two else None
    why = hollow(stu, tea, two)
    if why: retire(a.out); retire(f"{root}-答案{ext}"); sys.exit("没有画成。" + why)
    code = make(stu, a.out, spec, "学生版" if two else "通用")
    if two: print("\n教师版："); code = max(code, make(tea, f"{root}-答案{ext}", spec, "教师版"))
    if not two:
        B = [str(x["box"]) for _, _, b, _ in parts(stu) for x in b]
        if B: print(f"提示：图中有空框 {'、'.join(B)}。这只能作学生版；教师版要把它们的结构画全，用 scripts/route.py 一次出两版。")
    ex = copied(stu)
    if ex: print(f"提示：这张图的内容与样例 {ex} 几乎相同。样例只示范写法，物质、数据和布局要换成自己题里的。")
    print("还要做：打开图片看一遍，再回答三个问题：每个标注指对了吗？化学上说得通吗？盖住这张图，题还能做吗？能做，说明图没有用上。")
    sys.exit(code)


def retire(path):
    """说明书已经改了、新图又没画成时，把上一次的图改名，免得误放进试卷。"""
    if path and os.path.exists(path):
        root, ext = os.path.splitext(path); old = f"{root}.旧图{ext}"; os.replace(path, old)
        print(f"注意：{path} 是按以前的说明书画的，已改名为 {os.path.basename(old)}，不能放进试卷。")


def seal(path, spec, src, edition, info):
    """给 PNG 盖来源戳（见 stamp.py）。"""
    B = [str(x["box"]) for _, _, b, _ in parts(spec) for x in b]
    stamp.write(path, {**({"矢量":stamp.vector_key(path)} if spec.get("type")=="apparatus" else {}),
                       "工具": stamp.TOOL, "画法": stamp.painter(), "类型": spec.get("type"), "版本": edition, "源": stamp.canon(src), "空框": B, "故意": spec.get("故意") or "",
                       "结构": [{"标签": i.get("label"), **({"SMILES": i["SMILES"]} if edition!="学生版" else {})} for i in info if isinstance(i, dict) and i.get("SMILES")]})


def make(spec, path, src=None, edition="通用"):
    """画一张并报告结果；有问题时只留草图。返回 0 或 2。"""
    from nbdraw import guard
    guard.ISSUES.clear(); guard.NOTES.clear(); root, ext = os.path.splitext(path); draft = f"{root}.待改{ext}"; tmp = f"{root}.tmp{ext}"
    companion=spec.get("type")=="apparatus" and ext.lower()==".png"
    if companion and os.path.exists(root+".svg"):
        oldtag=stamp.read(path) if os.path.isfile(path) else {}
        if (oldtag or {}).get("矢量")!=stamp.vector_key(path):
            backup=root+".另存.svg"
            i=1
            while os.path.exists(backup):
                i+=1
                backup=f"{root}.另存{i}.svg"
            os.replace(root+".svg",backup)
            print("原有 SVG 与记录不一致，已保留到 "+backup)
    try: size, info, iss, notes = render(spec, tmp)
    except Exception as e:
        if os.path.exists(tmp): os.remove(tmp)
        if os.environ.get("NBDRAW_DEBUG"): raise
        retire(path)
        if companion: retire(root+".svg")
        sys.exit("没有画成。" + explain(e, spec))
    why = spec.get("故意"); ok = not iss or bool(why); final = path if ok else draft
    os.replace(tmp, final)
    if not ok:
        retire(path)
        if companion: retire(root+".svg")
    if ok and os.path.exists(draft): os.remove(draft)               # 改好了，上一次的草图不再留着
    print(f"{'已生成' if ok else '没有生成正式图，草图在'} {final}（{size[0]:.1f} × {size[1]:.1f} cm）")
    if size[0] > 14.7: print(f"提示：图宽 {size[0]:.1f} cm，超过版心 14.6 cm，插入后字会变小。减少每行的项，或换行。")
    for i in iss: print(("⚠ 必须处理：" if not why else "（已声明故意）") + i)
    if why: print(f"故意画错的理由：{why}。答案和解析里要写明错在哪里。")
    if info or notes: print("核对信息：")
    for i in info + notes: print("  ", json.dumps(i, ensure_ascii=False) if isinstance(i, dict) else i)
    if ok and (EXPORT or (spec.get("type")=="apparatus" and ext.lower()==".png")):
        if spec.get("type")=="apparatus" and ext.lower()==".svg": pass
        elif not export(spec,root) and spec.get("type")=="apparatus":
            retire(path)
            if companion: retire(root+".svg")
            return 2
    if ok: seal(final, spec, spec if src is None else src, edition, info)
    return 0 if ok else 2


EXPORT = False
EDIT = {"structure": "structure", "scheme": "structure", "mechanism": "structure", "ballstick": "structure", "crystal": "crystal"}


def export(spec, root):
    """另存可编辑文件。"""
    from nbdraw import guard
    F = []; keep = len(guard.ISSUES), len(guard.NOTES)
    try:
        if spec.get("type")=="apparatus":
            temporary=root+".tmp.svg"
            try:
                render(spec,temporary)
                os.replace(temporary,root+".svg")
            finally:
                if os.path.isfile(temporary): os.remove(temporary)
        else:
            render(spec,root+".svg")
        F.append(root+".svg")
        if spec["type"] in EDIT: F += importlib.import_module("nbdraw." + EDIT[spec["type"]]).export(guard.wrap(spec), root)
    except Exception as e: print("可编辑文件没有全部导出：" + explain(e, spec))
    finally: del guard.ISSUES[keep[0]:], guard.NOTES[keep[1]:]
    if F: print("可编辑文件：" + "、".join(os.path.basename(f) for f in F))
    tip = {".cdxml": "用 ChemDraw 打开 .cdxml 可整体修改；KingDraw、MarvinSketch 打开 .mol", ".cif": "用 VESTA、Mercury 打开 .cif 可旋转、换角度另出图", ".svg": "矢量图，用 WPS、Word、Inkscape、Illustrator 可改文字和线条；结构式部分仍是图片"}
    for k, v in tip.items():
        if any(f.endswith(k) for f in F):
            print("  按部件分组的矢量线稿。文字已转曲，修改标签请改 JSON 重画。" if spec.get("type")=="apparatus" else "  "+v)
    return bool(F)


if __name__ == "__main__":
    main()
