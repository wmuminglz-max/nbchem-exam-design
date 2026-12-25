"""2.1.1 修订：教学范围词表、反向行可逆号、开工前反问、先装库、简介、钠盐与化学计量数、画法变更后重画。
2.1.2 修订：路线逐行从左往右排，浙江卷有机与实验大题必有说法题，键盘箭头与设问级别不进试卷。均在临时目录运行。"""
import contextlib
import csv
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import nb, nbenv
from nbflow import design, scope
from nbflow.text import Doc


def item(stem):
    return f"""1．（3 分）{stem}下列说法正确的是
A．甲
B．乙
C．丙
D．丁
%t{{
## 参考答案与评分细则
| 题号 | 1 |
|---|---|
| 答案 | C |
## 解析
1．故选 C
%t}}
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="nbchem-rev-")
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, text):
        p = Path(self.tmp.name) / name
        p.write_text(text if isinstance(text, str) else json.dumps(text, ensure_ascii=False), encoding="utf-8")
        return str(p)


class Scope(Base):
    """词表按人教版必修两册核对：必修正文、实验讲过的不算超纲。"""

    def check(self, stem, grade, progress=""):
        return scope.check(Doc(self.write("试题.md", item(stem))), {"年级": grade, "进度": progress})

    def test_table_columns(self):
        with open(scope.FILE, encoding="utf-8") as f: rows = list(csv.DictReader(f))
        for r in rows:
            re.compile(r["词"])
            self.assertTrue(r["最早"] == "不要求" or re.fullmatch(r"选必[123]-\d", r["最早"]), r)
            self.assertIsNone(r.get(None), r)          # 正则里的逗号没有把一行拆错列

    def test_compulsory_organic(self):
        # 必修第二册第七章：烃的分类、加聚反应、卤代烃的名称、葡萄糖的银镜反应、烷烃同分异构体的数目
        for stem in ("乙烯发生加聚反应生成聚乙烯。", "含碳碳三键的烃称为炔烃，含苯环的烃称为芳香烃。", "一氯甲烷属于卤代烃。",
                     "葡萄糖能发生银镜反应。", "戊烷的同分异构体的数目为 3。", "锦纶是聚酰胺纤维。"):
            for g in ("高一", "学考"):
                must, _ = self.check(stem, g)
                self.assertEqual(must, [], (stem, g))

    def test_hydrogen_bond_is_awareness(self):
        must, ask = self.check("水的沸点较高与分子间氢键有关。", "高一")
        self.assertEqual(must, [])
        self.assertTrue(any("必修第一册第四章第三节资料卡片" in x for x in ask))

    def test_still_flags_selective(self):
        for stem in ("苯酚与溴水反应生成白色沉淀。", "卤代烃在 NaOH 醇溶液中发生消去反应。", "该反应的熵变大于 0。", "晶胞中含有 4 个原子。"):
            must, _ = self.check(stem, "高一")
            self.assertTrue(must, stem)

    def test_progress_row_restored(self):
        stem = "平衡常数增大，熵变大于 0，活化能降低。"
        must, _ = self.check(stem, "高二", "选必1")
        self.assertEqual(must, [])
        must, _ = self.check(stem, "高二", "必修两册")
        self.assertTrue(any("选择性必修1" in x for x in must), must)

    def test_periodic_blocks_not_hybrid(self):
        must, _ = self.check("元素周期表分为 s、d、ds、p、f 区（sddspf）。", "高三")
        self.assertFalse(any("杂化" in x for x in must), must)


class Arrow(unittest.TestCase):
    def test_forward_on_top_both_ways(self):
        from nbdraw.common import Canvas
        for p, q in (((0, 0), (60, 0)), ((60, 0), (0, 0))):
            cv = Canvas(); cv.arrow(p, q, dbl=True)
            top, bottom = sorted(cv.ax.patches, key=lambda a: -a._posA_posB[0][1])
            (x0, _), (x1, _) = top._posA_posB
            self.assertEqual(x1 - x0 > 0, q[0] > p[0], "可逆号上半支应指向正反应方向")
            (u0, _), (u1, _) = bottom._posA_posB
            self.assertEqual(u1 - u0 > 0, q[0] < p[0])


class Choose(Base):
    """大题、专题、组卷的三案要先给老师挑。"""

    def card(self, who=None, kind="大题"):
        d = design.skeleton({}, 1, kind)
        d.update(目标="学生能根据两条曲线的交点，推理出两个反应的热效应，从而说明温度选择的依据", 教材落点="选择性必修1 第二章第二节 化学平衡",
                 三案=[{"给什么": "两条曲线", "建立什么关系": "由交点反推平衡常数大小", "得到什么": "热效应"},
                     {"给什么": "三组对照数据", "建立什么关系": "自己挑出只改一个条件的两组", "得到什么": "催化剂作用"},
                     {"给什么": "产物比例随时间变化", "建立什么关系": "判断哪一步决定选择性", "得到什么": "决速步"}],
                 选=1, 理由="第二案只考控制变量，第三案需要动力学知识，超出课标")
        if who is not None: d["选定"] = who
        return self.write("设计.json", d)

    def asks_teacher(self, must): return any("三案先给老师挑" in x or "有老师可问" in x for x in must)

    def test_big_item_needs_teacher(self):
        self.assertTrue(self.asks_teacher(design.check(self.card(), {}, "命题", False)[0]))
        self.assertTrue(self.asks_teacher(design.check(self.card("无人可问"), {}, "命题", False)[0]))
        self.assertFalse(self.asks_teacher(design.check(self.card("无人可问"), {}, "命题", True)[0]))
        for who in ("老师选定", "老师让我定"):
            self.assertFalse(self.asks_teacher(design.check(self.card(who), {}, "命题", False)[0]))

    def test_topic_even_if_choice(self):
        self.assertFalse(self.asks_teacher(design.check(self.card(kind="选择"), {}, "命题", False)[0]))
        self.assertTrue(self.asks_teacher(design.check(self.card(kind="选择"), {}, "专题", False)[0]))

    def test_vague_request_stops(self):
        d = os.path.join(self.tmp.name, "任务")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(nb.main(["start", "帮我出几道化学题。", "--dir", d]), 0)
        self.assertIn("不要边问边做", out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(nb.main(["ask", "--dir", d]), 0)
        self.assertEqual(len(json.loads(out.getvalue())["questions"]), 4)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(nb.main(["next", "--dir", d]), 3)


class Docs(unittest.TestCase):
    def test_install_first(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        body = skill.split("---", 2)[2]
        first = re.search(r"```bash\n(.*?)```", body, re.S).group(1)
        self.assertIn("setup_env.py", first)
        self.assertNotIn("--check", first)
        r = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import nbenv; nbenv.PKGS['nbchem_none'] = ('x', 'y', True); nbenv.need('nbchem_none')", str(ROOT / "scripts")],
                           capture_output=True, encoding="utf-8")
        self.assertIn("setup_env.py", r.stderr)
        self.assertNotIn("--check", r.stderr)

    def test_description_triggers(self):
        d = re.search(r"description: (.*)", (ROOT / "SKILL.md").read_text(encoding="utf-8")).group(1)
        self.assertLessEqual(len(d), 1024)
        for w in ("帮我出几道化学题", "这题考什么", "讲评一下这次考试", "开工前先问清", "NBchem"):
            self.assertIn(w, d)

    def test_every_reference_reachable(self):
        """references 下每份文件都有入口可达，不留孤立文件。"""
        seen, todo = set(), [ROOT / "SKILL.md"]
        while todo:
            f = todo.pop()
            if f in seen or not f.is_file(): continue
            seen.add(f)
            t = f.read_text(encoding="utf-8")
            for m in re.finditer(r"(?:references/)?([\w\-\u4e00-\u9fff/]+\.md)", t):
                for base in (f.parent, ROOT, ROOT / "references"):
                    g = (base / m.group(0)).resolve()
                    if g.is_file() and ROOT in g.parents: todo.append(g)
        refs = [p for p in (ROOT / "references").rglob("*.md")]
        self.assertEqual([str(p.relative_to(ROOT)) for p in refs if p.resolve() not in seen], [])


class Salt(Base):
    """钠盐按教材写法画，方程式可带化学计量数，画法改了旧图要重画。"""

    def test_salt_labels(self):
        from rdkit import Chem
        from nbdraw.structure import parse, salt
        for smi, want in (("[O-]c1ccc(C(=O)[O-])cc1.[Na+].[Na+]", {"ONa"}), ("[Na]Oc1ccccc1", {"ONa"}), ("[Na+].[OH-]", {"NaOH"}), ("[Na]O", {"NaOH"}), ("CC(=O)[O-].[K+]", {"OK"})):
            m = salt(parse(smi))
            self.assertFalse(any(a.GetAtomicNum() in (11, 19) for a in m.GetAtoms()), smi)
            self.assertEqual({a.GetProp("_displayLabel") for a in m.GetAtoms() if a.HasProp("_displayLabel")}, want, smi)
            self.assertEqual(Chem.GetFormalCharge(m), 0)
        m = parse("[NH4+].[Cl-]"); self.assertIs(salt(m), m)          # 其他盐照原样画

    def equation(self, k):
        return {"type": "scheme", "方程式": True, "rows": [[{"smiles": "CCOC(=O)c1ccc(O)cc1"}, {"plus": 1}, {"smiles": "[Na+].[OH-]", **({"系数": k} if k else {})},
                {"arrow": ["△"], "核据": "酯在碱中水解，酚羟基同时被中和"}, {"smiles": "[O-]c1ccc(C(=O)[O-])cc1.[Na+].[Na+]"}, {"plus": 1}, {"smiles": "CCO"}, {"plus": 1}, {"smiles": "O"}]]}

    def test_coefficient_balance(self):
        import route
        self.assertTrue(route.prepare(self.equation(2)))
        for k in (None, 3):
            with self.assertRaises(route.Wrong): route.prepare(self.equation(k))
        bad = self.equation(2); bad.pop("方程式")
        with self.assertRaisesRegex(route.Wrong, "系数"): route.prepare(bad)

    def test_coefficient_drawn(self):
        import draw, stamp
        out = os.path.join(self.tmp.name, "式.png"); spec = self.equation(2); spec.pop("方程式")
        with contextlib.redirect_stdout(io.StringIO()): draw.make(spec, out)
        self.assertEqual(stamp.read(out).get("画法"), stamp.painter())

    def test_old_painter_redraws(self):
        import stamp
        from nbflow import figures
        from PIL import Image
        t = type("T", (), {"path": lambda _, *p: os.path.join(self.tmp.name, *p)})()
        data = {"type": "structure", "mols": [{"smiles": "CCO"}]}
        ed = figures.outputs("图/乙醇.json", data); f = ed["教师"]; png = t.path(f); os.makedirs(os.path.dirname(png))
        self.assertTrue(ed["学生"] in (None, f))
        Image.new("RGB", (4, 4), "white").save(png)
        tag = {"工具": "NBchem 2.1", "类型": "structure", "版本": "通用" if ed["学生"] == f else "教师版", "源": stamp.canon(data), "空框": [], "故意": "", "结构": []}
        stamp.write(png, {**tag, "画法": stamp.painter()}); self.assertTrue(figures.fresh(t, "图/乙醇.json", data))
        stamp.write(png, {**tag, "画法": "旧画法"}); self.assertFalse(figures.fresh(t, "图/乙醇.json", data))


class Layout(Base):
    """路线像高考卷那样逐行从左往右读，换行处的箭头接在行末；写明“折返”才画竖箭头。"""

    def spec(self, **turn):
        return {"type": "scheme", "rows": [[{"名称": "苯甲醇", "label": "A"}, {"arrow": ["O2，Cu", "△"], "反应": "醇的催化氧化"}, {"名称": "苯甲醛", "label": "B"}],
                [{"名称": "苯甲酸", "label": "C"}]], "turns": [{"arrow": ["KMnO4，H^{+}"], "反应": "醛的氧化", **turn}]}

    def arrows(self, spec):
        import draw
        from nbdraw import common
        got, real = [], common.Canvas.arrow
        def spy(cv, p, q, **k): got.append((tuple(p), tuple(q))); return real(cv, p, q, **k)
        with mock.patch.object(common.Canvas, "arrow", spy), contextlib.redirect_stdout(io.StringIO()):
            draw.make(spec, os.path.join(self.tmp.name, "路线.png"))
        return got

    def test_rows_read_left_to_right(self):
        (a, b), (p, q) = self.arrows(self.spec())
        self.assertTrue(a[1] == b[1] and p[1] == q[1] and q[0] > p[0], "换行这一步应是向右的横箭头")
        self.assertGreater(p[0], b[0], "换行箭头接在第一行末尾")

    def test_arrow_at_line_start(self):
        (a, b), (p, q) = self.arrows(self.spec(位置="行首"))
        self.assertEqual(p[1], q[1]); self.assertLess(p[0], a[0], "写“行首”时箭头画在第二行开头")

    def test_snake_only_when_asked(self):
        spec = self.spec(); spec["排法"] = "折返"; spec["turns"] = [{"right": ["KMnO4，H^{+}"], "反应": "醛的氧化"}]
        self.assertTrue(any(abs(p[0] - q[0]) < 1e-6 and p[1] != q[1] for p, q in self.arrows(spec)))

    def test_prepare(self):
        import route
        self.assertEqual(route.prepare(self.spec())["教师"]["directions"], ["lr", "lr"])
        old = self.spec(); old.update(directions=["lr", "rl"], turn_len=40)          # 2.1.1 以前的说明书照样能画
        self.assertEqual(route.prepare(old)["教师"]["directions"], ["lr", "lr"]); self.assertNotIn("turn_len", route.prepare(old)["教师"])
        s = self.spec(); s["排法"] = "折返"; self.assertEqual(route.prepare(s)["教师"]["directions"], ["lr", "rl"])
        for bad in (self.spec(位置="中间"), {**self.spec(), "排法": "蛇形"}):
            with self.assertRaises(route.Wrong): route.prepare(bad)


ORGANIC = """20．（12 分）化合物 E 是一种香料，某研究小组按以下路线合成该化合物。
![第 20 题图](图/路线.png){{cm=10}}
（1）A 中官能团的名称是 [[羟基]]。
（2）B 的结构简式是 [[CH3CHO]]。
（3）写出 C→D 的化学方程式 [[略写]]。
（4）设计以乙烯为原料合成 E 的路线（用流程图表示，无机试剂任选）。
[[见答案||30]]
{say}"""
SAY = """（5）下列说法<em>不正确</em>的是 [[BD]]。
A．化合物 A 能与金属钠反应
B．化合物 B 不能发生银镜反应
C．C→D 的反应属于取代反应
D．化合物 E 分子中所有碳原子一定共平面
"""
LAB = """19．（10 分）某小组制备乙酸乙酯，实验流程如下，步骤Ⅰ的装置如图所示。
（1）仪器 a 的名称是 [[球形冷凝管]]。
（2）步骤Ⅱ中饱和碳酸钠溶液的作用是 [[除去乙酸、溶解乙醇，降低酯的溶解度||20]]（写两条）。
"""


class Zhejiang(Base):
    """浙江卷第 19、20 题三卷都有一问“下列说法正确（不正确）的是”。"""

    def check(self, text, need=None, kind="命题"):
        from nbflow import checks
        return checks.zhejiang(Doc(self.write("试题.md", text)), {"卷型": "浙江选考卷题型"} if need is None else need, kind)

    def test_organic_needs_statement_item(self):
        m, _ = self.check(ORGANIC.format(say=""))
        self.assertTrue(m and "下列说法" in m[0] and "zhejiang-papers.md" in m[0])
        self.assertEqual(self.check(ORGANIC.format(say=SAY)), ([], []))

    def test_options_should_point_to_route(self):
        loose = SAY.replace("化合物 A 能", "醇都能").replace("化合物 B 不能", "醛都能").replace("C→D 的反应", "这类反应").replace("化合物 E 分子中", "所有酯分子中")
        m, a = self.check(ORGANIC.format(say=loose)); self.assertFalse(m); self.assertTrue(any("路线上的物质" in x for x in a))

    def test_experiment_needs_statement_item(self):
        self.assertTrue(self.check(LAB)[0])

    def test_scope_of_rule(self):
        self.assertEqual(self.check(ORGANIC.format(say=""), {"卷型": "全国卷"}), ([], []))
        m, a = self.check(ORGANIC.format(say=""), kind="改题"); self.assertFalse(m); self.assertTrue(a)

    def test_surface_reports_it(self):
        from nbflow import checks
        m, _ = checks.surface(Doc(self.write("试题.md", ORGANIC.format(say=""))), {"卷型": "浙江选考卷"})
        self.assertTrue(any("下列说法" in x for x in m))


class Plain(unittest.TestCase):
    """WorkBuddy 成品里出现过的两种写法：键盘箭头，设计卡里的设问级别。"""

    def test_flags(self):
        from nbflow.text import sketch
        for bad in ("O2N-C6H4-COOH + Fe -> 产物", "A => B", "（4 级）推理", "设问级别：3"):
            self.assertTrue(sketch(bad), bad)
        for ok in ("<!-- 只依据本页作答 -->", "A →[催化剂|△]→ B", "ce{N2 + 3H2 ⇌ 2NH3}", "H2CO3 的二级电离", "第 3 级台阶"):
            self.assertFalse(sketch(ok), ok)


class Papers(unittest.TestCase):
    def test_rules_written_down(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8"); ref = (ROOT / "references" / "zhejiang-papers.md").read_text(encoding="utf-8")
        self.assertIn("下列说法正确（或不正确）的是", skill); self.assertIn("zhejiang-papers.md", skill)
        for w in ("第 17 题", "第 18 题", "第 19 题", "第 20 题", "逐行从左往右"): self.assertIn(w, ref)
        self.assertIn("逐行从左往右", (ROOT / "references" / "organic.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
