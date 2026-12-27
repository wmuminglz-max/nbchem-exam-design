"""从随包的绘图程序和模板重建单文件图册。运行 python3 -B tools/build_lab_atlas.py 。"""
import base64
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

TOOLS = Path(__file__).resolve().parent
SKILL = TOOLS.parent / "skills" / "nbchem-exam-design"
sys.path.insert(0, str(SKILL / "scripts"))
import draw
from matplotlib import pyplot as plt
from nbdraw import guard
from nbdraw.labcatalog import ALIASES, CATALOG, CODES, preset
from nbflow import VERSION

FEATURED = ["双温区管式炉", "球形冷凝管", "回流", "恒压滴液漏斗", "洗气瓶",
            "三颈烧瓶", "直形冷凝管", "蒸馏", "倒置漏斗吸收"]


def card(name, group, folder):
    key = CODES[name]
    file = folder / (key + ".svg")
    config = preset(name)
    guard.NOTES.clear()
    guard.ISSUES.clear()
    try:
        _, _, errors, _ = draw.render(config, str(file))
        if errors:
            raise ValueError(f"{name} {errors}")
        svg = file.read_bytes()
        root = ET.fromstring(svg)
        if (root.get("data-nbchem") != "apparatus" or b"file:" in svg
                or root.find(".//{*}image") is not None or root.find(".//{*}g[@data-name]") is None):
            raise ValueError(f"{name} 不是完整的分组矢量图")
        return dict(t=name, g=group, i=key, k=config.get("items", [{}])[0].get("kind", ""),
                    alias=" ".join(k for k, v in ALIASES.items() if v == name),
                    data=config, v="data:image/svg+xml;base64," + base64.b64encode(svg).decode("ascii"))
    finally:
        plt.close("all")


def main():
    plt.rcParams["svg.hashsalt"] = "nbchem-lab"
    with TemporaryDirectory() as folder:
        rows = [card(name, group, Path(folder)) for name, (group, _) in CATALOG.items()]
    priority = {name: n for n, name in enumerate(FEATURED)}
    rows.sort(key=lambda r: priority.get(r["t"], len(FEATURED)))
    total = len(rows)
    sets = sum(r["g"] == "成套装置" for r in rows)
    groups = len({r["g"] for r in rows})
    stats = f"{groups} 类 {total} 项 · {total - sets} 个单件、变体及读数图 · {sets} 套装置"
    content = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    template = (TOOLS / "lab-atlas.html.in").read_text(encoding="utf-8")
    page = template.replace("__VER__", VERSION).replace("__STATS__", stats).replace("__DATA__", content)
    atlas = SKILL / "references" / "实验装置图册.html"
    atlas.write_text(page, encoding="utf-8", newline="\n")
    print(stats, atlas.stat().st_size)


if __name__ == "__main__":
    main()
