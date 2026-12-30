#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "matplotlib", "pillow"]
# ///
"""配合物的构型与异构体：由化学式列出各种构型下的几何异构体、对映体，生成画图说明书。

  python complex.py "Pt(NH3)2Cl2"                    平面四边形与正四面体各有几种（推断构型的经典设问）
  python complex.py "Co(NH3)3Cl3"                    八面体：面式、经式
  python complex.py "[Co(en)2Cl2]+" --out 图.json    双齿配体、对映体；--out 写出 draw.py 的 complex 说明书
  python complex.py "Pt(gly)2" --geom square

配体：NH3 H2O Cl Br I F CN OH CO SCN NCS NO2 py PPh3（单齿），en ox(C2O4) gly bpy acac phen（双齿；gly 两端为 N、O）。
多原子配体加括号。配位数按配位原子数计。教材只讲配位键（人教版选择性必修2 第三章第四节），构型与顺反异构用到时须在题中给出。
退出码：0 正常；2 参数错误。"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nbenv
nbenv.need("numpy", "matplotlib")
from nbdraw.complex import report, ZH


def main():
    p = argparse.ArgumentParser(description="配合物异构体", formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    p.add_argument("formula"); p.add_argument("--geom", nargs="*", choices=list(ZH)); p.add_argument("--out"); p.add_argument("--arrow", action="store_true", help="配位键画成箭头")
    a = p.parse_args()
    try: txt, res, (metal, L, q) = report(a.formula, a.geom)
    except ValueError as e: print(f"没有完成：{e}"); return 2
    print(txt)
    if a.out:
        for g in res:
            f = a.out if len(res) == 1 else a.out.replace(".json", f"-{g}.json")
            with open(f, "w", encoding="utf-8") as stream:
                json.dump({"type": "complex", "isomers": a.formula, "geometry": g, **({"charge": q} if q else {}), **({"arrow": True} if a.arrow else {})}, stream, ensure_ascii=False)
            print(f"已写出 {f}（{ZH[g]}），用 draw.py 画出全部异构体")
    return 0


if __name__ == "__main__": sys.exit(main())
