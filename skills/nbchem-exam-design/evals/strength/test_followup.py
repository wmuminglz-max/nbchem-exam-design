"""补测中的漏检、保留合格对照和相对原子质量提醒。"""
from support import Trial
from nbflow import reasoning, facts
import followup_samples


class Followup(Trial):
    def test_cases_and_controls(self):
        self.assertEqual(len(followup_samples.results),24)
        for r in followup_samples.results:
            with self.subTest(f=r["类别"],i=r["编号"],target=r["目标缺陷"]):
                clues=reasoning.signals(r["题段"])
                self.assertEqual(any(s["类型"]==r["类别"] for s in clues),r["目标缺陷"])
    def test_similar_operations(self):
        yes="溶解固体时不断搅拌，目的是防止局部过热"
        self.assertEqual(reasoning._procedure(yes,"这一步搅拌的目的是什么",yes),"搅拌")
        self.assertFalse(reasoning._procedure(yes,"蒸发时搅拌的目的是什么",yes))
        self.assertFalse(reasoning._procedure(yes,"搅拌的作用是什么",yes+"。第二次搅拌后测温。"))
        self.assertFalse(reasoning._labeled_object("如图所示为有机物 C 的结构","CaCO3 可与酸反应"))
        self.assertFalse(reasoning._labeled_object("如图所示为有机物 X 的结构","XPS 可用于研究电子状态"))
        self.assertFalse(reasoning._labeled_object("图中给出物质 NaCl 的结构","氮原子用 N 表示"))
    def test_mass_requested_without_conversion_data(self):
        p="1．取 5.85 g ce{NaCl}，其中氯离子的物质的量为多少？\n"
        note=lambda raw:facts.mass_prompts(self.doc(raw))
        self.assertIn("第 1 题",note(p)[0])
        self.assertTrue(any("Cl" in x for x in note("%mass Na 23\n"+p)))
        self.assertEqual(note("%mass Na 23  Cl 35.5\n"+p),[])
        self.assertEqual(note("1．氯化钠的摩尔质量为58.5 g/mol。取5.85 g氯化钠，求物质的量。"),[])
        self.assertEqual(note("1．某瓶溶液中有 1 mol ce{NaCl}，求钠离子的物质的量。"),[])
        self.assertTrue(any("精简" in x for x in note("%mass Na 23  Cl 35.5\n1．氯化钠由哪两种元素构成？\n")))
