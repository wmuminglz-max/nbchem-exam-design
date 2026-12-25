#!/usr/bin/env python3
"""生成或核对本会话的结构读图试题。原图无答案文件，不上传、不记录模型身份。"""
import argparse
import random
import sys
import tempfile
from pathlib import Path

import nbenv

QUIZ = {
    "1": ("苯胺", "Nc1ccccc1"),
    "2": ("苄胺", "NCc1ccccc1"),
    "3": ("邻溴苯胺", "Nc1ccccc1Br"),
    "4": ("间溴苯胺", "Nc1cccc(Br)c1"),
    "5": ("对溴苯胺", "Nc1ccc(Br)cc1"),
    "6": ("对溴苄胺", "NCc1ccc(Br)cc1"),
}


def make(path, answers):
    nbenv.need("numpy", "matplotlib", "PIL", "rdkit")
    import draw
    from nbdraw import guard
    guard.ISSUES.clear()
    guard.NOTES.clear()
    rows = [{"smiles": QUIZ[n][1], "label": letter} for letter, n in zip("ABCD", answers)]
    _, _, issues, _ = draw.render({"type":"structure", "cols":2, "mols":rows}, str(path))
    if issues:
        raise ValueError(" / ".join(issues))


def check(path, answer):
    if len(answer) != 4 or len(set(answer)) != 4 or not set(answer) <= set(QUIZ):
        raise ValueError("按 A、B、C、D 顺序提交四个不重复数字。")
    with tempfile.TemporaryDirectory() as d:
        other = Path(d) / "compare.png"
        make(other, answer)
        return path.read_bytes() == other.read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--answer", help="看原图后，按 ABCD 顺序提交四个数字")
    args = parser.parse_args()
    if args.image.suffix.lower() != ".png":
        parser.error("请指定 .png 文件。")
    if args.answer is not None:
        if check(args.image, args.answer):
            print("本次四图读对。可进行图面复核，实际题图仍需逐图检查。")
            return 0
        print("未匹配。保留结构机检，图面交由有视觉能力的复核者确认。不要枚举重试。")
        return 2
    if args.image.exists():
        parser.error("文件已存在。请换新文件名，或用 --answer 核对原图。")
    rng = random.SystemRandom()
    order = [rng.choice("12"), *rng.sample("3456", 3)]
    rng.shuffle(order)
    make(args.image, order)
    print("请打开", args.image, "按图下 A、B、C、D 编号辨认，选项为")
    print("  ".join(k + " " + v[0] for k, v in QUIZ.items()))
    print("沿用同一个 Python 和原 PNG，命令后加 --answer 四位数字，仅提交一次。")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, ImportError) as exc:
        sys.exit("未能校准读图能力，请保留图面待核。" + str(exc))
