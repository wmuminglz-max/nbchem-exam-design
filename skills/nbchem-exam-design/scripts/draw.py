#!/usr/bin/env python3
"""化学试题配图统一入口。
  python draw.py spec.json -o 图1.png      # 按 JSON 说明作图（.png/.svg/.pdf，结构式类建议 png）
  python draw.py --list                    # 列出图类型与示例文件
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
         "cell": ("cell", "draw_cell", "原电池/电解池装置图")}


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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", nargs="?"); ap.add_argument("-o", "--out", default="figure.png")
    ap.add_argument("--list", action="store_true"); ap.add_argument("--doctor", action="store_true")
    a = ap.parse_args()
    if a.doctor:
        sys.exit(doctor())
    if a.list or not a.spec:
        d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "draw-examples")
        ex = os.listdir(d) if os.path.isdir(d) else []
        for k, v in TYPES.items():
            print(f"{k:<13}{v[2]}    示例：{', '.join(sorted(e for e in ex if e.startswith(k))) or '—'}")
        return
    spec = json.load(sys.stdin if a.spec == "-" else open(a.spec, encoding="utf-8"))
    if spec.get("type") not in TYPES:
        sys.exit(f"spec 的 type 应为：{', '.join(TYPES)}")
    mod, fn, _ = TYPES[spec["type"]]
    try:
        size, info = getattr(importlib.import_module("nbdraw." + mod), fn)(spec, a.out)
    except (ValueError, KeyError) as e:
        sys.exit(f"spec 有误：{type(e).__name__} {e}")
    print(f"已生成 {a.out}（{size[0]:.1f} × {size[1]:.1f} cm）")
    if info:
        print("核对信息：")
        for i in info if isinstance(info, list) else [info]:
            print("  ", json.dumps(i, ensure_ascii=False) if isinstance(i, dict) else i)


if __name__ == "__main__":
    main()
