#!/usr/bin/env python3
"""化学试题配图统一入口。
  python draw.py spec.json -o 图1.png      # 按 JSON 说明作图（.png/.svg/.pdf，结构式类建议 png）
  python draw.py --list                    # 列出图类型与示例文件
  python draw.py --new cell -o 我的图.json  # 取一份能直接改的说明书；不带 -o 时打印到屏幕
  python draw.py --selftest                # 把全部样例画一遍，检查工具是否正常
  出现 ⚠ 时只生成“图1.待改.png”，不生成正式图；确属故意画错的，在说明书里写 "故意": "理由" 再画。
  python draw.py --doctor                  # 检查依赖与中文字体
spec 顶层必须有 "type"。各类型字段见 references/drawing.md 与 assets/draw-examples/。"""
import argparse, importlib, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

TYPES = {"structure": ("structure", "draw_grid", "有机结构式（单个或网格）"),
         "scheme": ("structure", "draw_scheme", "有机合成路线"),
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
    ok = True
    for m, why in (("matplotlib", "所有图"), ("numpy", "所有图"), ("PIL", "所有图"), ("rdkit", "结构式、合成路线"), ("docx", "成卷 build_paper.py")):
        try:
            v = getattr(importlib.import_module(m), "__version__", "")
            print(f"✓ {m} {v}")
        except ImportError:
            ok = False
            print(f"✗ 缺少 {m}（用于{why}）：pip install {dict(PIL='pillow', docx='python-docx').get(m, m)}")
    try:
        from nbdraw import common
        print("中文字体：", common.CN or "未找到！", "｜西文字体：", common.EN)
        ok = ok and bool(common.CN)
    except Exception as e:
        print("字体检查失败：", e); ok = False
    return 0 if ok else 1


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
        B = words({k: x for k, x in json.load(open(e, encoding="utf-8")).items() if k != "type"})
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
            raw = json.load(open(f, encoding="utf-8")); n = os.path.basename(f); two = versions(raw, False)[1]; iss = []
            for t in ((False, True) if two else (False,)):
                guard.ISSUES.clear(); guard.NOTES.clear(); spec = versions(raw, t)[0]
                try: iss += [] if spec.get("故意") else render(spec, os.path.join(d, "a.png"))[2]
                except Exception as e: iss.append(explain(e, spec))
            bad += bool(iss); print("✗" if iss else "✓", n, "；".join(iss))
    print(f"共 {len(examples())} 个样例，{bad} 个有问题"); return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", nargs="?"); ap.add_argument("-o", "--out")
    ap.add_argument("--list", action="store_true"); ap.add_argument("--doctor", action="store_true"); ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--new", metavar="类型", help="打印该类型的样例说明书")
    a = ap.parse_args()
    if a.doctor: sys.exit(doctor())
    if a.selftest: sys.exit(selftest())
    if a.new:
        ex = examples(a.new)
        if not ex: sys.exit(f"没有这一类。可用：{'、'.join(TYPES)}")
        t = open(ex[0], encoding="utf-8").read()
        if a.out: open(a.out, "w", encoding="utf-8").write(t); print(f"已写入 {a.out}。同类样例还有：{'、'.join(os.path.basename(e) for e in ex[1:]) or '无'}。物质、数据、布局都要换成自己题里的。")
        else: print(t)
        return
    if a.list or not a.spec:
        for k, v in TYPES.items(): print(f"{k:<13}{v[2]}    示例：{', '.join(os.path.basename(e) for e in examples(k)) or '—'}")
        return
    a.out = a.out or "figure.png"
    try: spec = json.load(sys.stdin if a.spec == "-" else open(a.spec, encoding="utf-8"))
    except json.JSONDecodeError as e: sys.exit(f"说明书不是合法的 JSON：第 {e.lineno} 行第 {e.colno} 列附近，{e.msg}。常见原因：少逗号、多逗号、用了中文引号。")
    stu, two = versions(spec, False); root, ext = os.path.splitext(a.out)
    code = make(stu, a.out)
    if two: print("\n教师版："); code = max(code, make(versions(spec, True)[0], f"{root}-答案{ext}"))
    ex = copied(stu)
    if ex: print(f"提示：这张图的内容与样例 {ex} 几乎相同。样例只示范写法，物质、数据和布局要换成自己题里的。")
    print("还要做：打开图片看一遍，再回答三个问题：每个标注指对了吗？化学上说得通吗？盖住这张图，题还能做吗？能做，说明图没有用上。")
    sys.exit(code)


def make(spec, path):
    """画一张并报告结果；有问题时只留草图。返回 0 或 2。"""
    from nbdraw import guard
    guard.ISSUES.clear(); guard.NOTES.clear(); root, ext = os.path.splitext(path); draft = f"{root}.待改{ext}"; tmp = f"{root}.tmp{ext}"
    try: size, info, iss, notes = render(spec, tmp)
    except Exception as e:
        if os.path.exists(tmp): os.remove(tmp)
        if os.environ.get("NBDRAW_DEBUG"): raise
        sys.exit("没有画成。" + explain(e, spec))
    why = spec.get("故意"); ok = not iss or bool(why); final = path if ok else draft
    os.replace(tmp, final)
    if ok and os.path.exists(draft): os.remove(draft)               # 改好了，上一次的草图不再留着
    elif not ok and os.path.exists(path): print(f"注意：{path} 是上一次画的，与现在的说明书不一致，先不要用")
    print(f"{'已生成' if ok else '没有生成正式图，草图在'} {final}（{size[0]:.1f} × {size[1]:.1f} cm）")
    if size[0] > 14.7: print(f"提示：图宽 {size[0]:.1f} cm，超过版心 14.6 cm，插入后字会变小。减少每行的项，或换行。")
    for i in iss: print(("⚠ 必须处理：" if not why else "（已声明故意）") + i)
    if why: print(f"故意画错的理由：{why}。答案和解析里要写明错在哪里。")
    if info or notes: print("核对信息：")
    for i in info + notes: print("  ", json.dumps(i, ensure_ascii=False) if isinstance(i, dict) else i)
    return 0 if ok else 2


if __name__ == "__main__":
    main()
