"""变换题号、受事、条件、措辞和题型。同时检查有缺陷版本及尚需推理的对照。"""
from pathlib import Path
from helpers import Local
from nbflow import reasoning,reading,store,trial,finds,diagnose,student,clues
from docx import Document
import build_paper

HEAD="下列反应的方程式书写正确的是"
OPTS="A．HCl + NaOH = NaCl + H2O\nB．水中含氢元素\nC．乙醇属于醇\nD．盐酸是溶液"
FORM="8．（3 分）"+HEAD+"\n"+OPTS
ANSWER="\n%t{\n## 参考答案与解析\n8．A。盐酸与氢氧化钠中和，生成氯化钠和水。\n%t}"
PAIRS=[
 ("情境脱节","第3题 乳酸的结构如图所示，关于该分子下列说法正确的是\nA．乳酸可以酯化\nB．氯化钾是单质\nC．氦气能导电\nD．铜易溶于水",
    "A．该分子能与乙醇反应\nB．乳酸含醛基\nC．其分子中存在碳碳双键\nD．它没有羟基"),
 ("选项形式","第八题 "+HEAD+"\n"+OPTS,"A．HCl+NaOH=NaCl+H2O\nB．H2+O2=H2O\nC．Cu+HCl=CuCl2+H2\nD．Na+H2O=NaOH+H2"),
 ("题干复述","第9题 淀粉水解生成葡萄糖，乳酸缩聚生成聚乳酸。说法正确的是\nA．葡萄糖由淀粉水解制得，聚乳酸由乳酸缩聚制得\nB．葡萄糖属于酯\nC．乳酸只有一个碳原子\nD．乙醇的分子式为CH4",
    "A．聚乳酸水解生成乳酸\nB．葡萄糖属于酯\nC．乳酸只有一个碳原子\nD．乙醇的分子式为CH4"),
 ("题干复述","第12题 已知 CO₂ 为直线形。下列说法正确的是\nA．CO₂ 的空间构型呈 V 形\nB．晶体中有离子\nC．碳原子为 sp² 杂化\nD．具有极性键","A．SO₂ 的空间构型呈 V 形\nB．晶体中有离子\nC．碳原子为 sp² 杂化\nD．具有极性键"),
 ("题干复述","第17题 硼酸在水中生成[B(OH)4]-和H+。\n（1）写出其电离方程式。","（1）解释其溶液显酸性的原因。"),
 ("跨问提示","第19题 制备晶体。\n（1）用冷水洗涤晶体以减少溶解损失。\n（2）用冰水洗涤的目的是什么？","（1）用冷水洗涤后抽干。\n（2）用冰水洗涤的目的是什么？"),
 ("题干复述","第20题 已知硝基可被还原成氨基。\n（1）判断下列说法。\nA．硝基被还原为氨基\nB．苯环平面\nC．铁被氧化\nD．产生沉淀","（1）解释该转化中铁的化合价变化及转移电子数。")
]


class Defects(Local):
    def test_seven_and_controls(self):
        for required,bad,fix in PAIRS:
            good=bad.split("\n")[0]+"\n"+fix
            with self.subTest(bad=bad):
                self.assertIn(required,{x["类型"] for x in reasoning.signals(bad)})
                self.assertFalse([x for x in reasoning.signals(good) if x["类型"] in reasoning.HIGH])

    def test_mixed_formats_diagnosed(self):
        body="\n".join([FORM,PAIRS[3][1],PAIRS[5][1]])+"\n%t{\n## 参考答案\n25．答案区不计入题数。\n%t}"
        src=self.tmp/"混合.md"
        src.write_text(body,encoding="utf-8")
        before=store.digest(src)
        report,rc=diagnose.analyse(file=src)
        self.assertEqual(rc,1)
        self.assertEqual(report["识别题数"],3)
        self.assertEqual({x["题位"] for x in report["高风险"]},{"8","12","19"})
        self.assertEqual(before,store.digest(src))

    def test_word_reflow(self):
        path=self.tmp/"排入表格.docx"
        d=Document()
        d.add_paragraph("第 8 题　"+HEAD)
        table=d.add_table(rows=4,cols=2)
        for i,v in enumerate(OPTS.splitlines()):
            table.cell(i,0).text=v[:2]
            table.cell(i,1).text=v[2:]
        d.save(path)
        result,rc=diagnose.analyse(file=path)
        self.assertEqual(rc,1)
        self.assertEqual(result["高风险"][0]["类型"],"选项形式")

    def test_no_questions_cannot_pass(self):
        p=self.tmp/"空白.md"
        p.write_text("教学材料说明\n",encoding="utf-8")
        with self.assertRaises(store.Stop):diagnose.analyse(file=p)

    def test_partial_equations_and_context(self):
        self.assertTrue(reasoning._expression("2H₂ + O₂ = 2H₂O"))
        for s in ("pH=7","pH=14","K=1","c(NaCl)=0.1mol/L"):
            self.assertFalse(reasoning._expression(s),s)
        self.assertFalse(reasoning._requests_expression("关于上述化学方程式，下列说法合理的是"))
        self.assertFalse(clues.cause("CO₂ 的键角为180°，另有SO₂。","SO₂ 的空间构型是 V 形"))
        self.assertTrue(clues.cause("CO₂ 中心原子为碳，其键角为180°。","CO₂ 的空间构型是 V 形"))
        self.assertFalse(clues.cause("A 水解得到 B，B 氧化得到 C。","B 氧化得到 C，A 水解得到 B"))
        self.assertFalse(clues.cause("A 不能水解生成 B。","A 水解生成 B。"))

    def test_hard_signals_are_not_a_checkbox(self):
        t,d=self.make(FORM+ANSWER)
        spec=trial.targets(t,d)
        plan=trial._plan(t,spec)["逐问"]
        row=plan["8"]
        field=row["风险处理"]
        ident=next(iter(field))
        for status in ("待核","需改题","已改","已阅","误报"):
            field[ident]["处理"]=status
            with self.subTest(status=status),self.assertRaises(store.Stop):
                trial._checkplan(t,d,spec,plan)
        risk=spec["8"]["风险"]
        with self.assertRaises(store.Stop):reasoning.decisions(d,{},risk)
        field[ident].update(处理="误报",引文="另一道题的材料",依据="图中的实验仍要根据气体的体积判断反应程度")
        with self.assertRaises(store.Stop):reasoning.decisions(d,field,risk)
        field[ident].update(引文="HCl + NaOH = NaCl + H2O",依据="已经检查了，结果正确，复核无误")
        with self.assertRaises(store.Stop):reasoning.decisions(d,field,risk)
        field[ident].update(依据="此处要求评价候选的表示形式，判断反应物及产物还须核对守恒关系")
        field[ident].update(对照原句="乙醇属于醇")
        with self.assertRaises(store.Stop):reasoning.decisions(d,field,risk)
        example="1．下面判断仍需数据检验。图中各组分物质的量相同。\n（1）说明两组温度是否足以证明速率变化。"
        t2,d2=self.make(example)
        self.assertTrue(reasoning.compare_quotes("题干复述","物质的量相同","说明两组温度",d2.item("1")))
        self.assertFalse(reasoning.compare_quotes("题干复述","物质的量相同","物质的量",d2.item("1")))
        self.assertNotEqual(trial.source(t,d),trial.source(t,self.make(FORM.replace("NaOH","KOH")+ANSWER)[1]))

    def test_review_must_resolve(self):
        self.folder.mkdir()
        t=store.Task(self.folder,{"任务":"审题"})
        src=self.folder/"原稿.md"
        src.write_text(FORM+ANSWER,encoding="utf-8")
        self.assertNotIn("盐酸与氢氧化钠中和",finds.original(t)[1])
        rows=finds.machine(t)
        ident=next(m for m,level,content in rows if "选项形式" in content and level=="应改")
        obj=finds.skeleton()
        obj["问题"]=[]
        dest=t.path("问题单.json")
        for mode in ("空","套话","不对应","错题号","改错项"):
            obj["机检不采纳"]={}
            if mode=="套话": obj["机检不采纳"][ident]="经过逐项复核全部正确，完全没有问题。"
            if mode=="不对应": obj["机检不采纳"][ident]="“另一道题的图示条件”需要根据电流变化再推断电极反应。"
            if mode in ("错题号","改错项"):
                obj["问题"]=[dict(机检=ident,原文="乙醇属于醇",改为="CH₃COOH + NaOH = CH₃COONa + H₂O",依据="设问要求选出反应式，文字物质分类不提供可判式子",级别="必改",位置="第9题" if mode=="错题号" else "第8题 C",问题="选项不提供方程式")]
            store.write_json(dest,obj)
            hard=any(ident in m for m in finds.gate(t)[0])
            self.assertEqual(hard,mode!="改错项",mode)

    def test_purpose_vs_dispute(self):
        self.assertTrue(student.directly_given("为减少损失，先冷却。","减少损失"))
        self.assertFalse(student.directly_given("同学认为可减少损失，另一同学反对。","减少损失"))
        self.assertFalse(student.directly_given("不能认为可减少损失。","减少损失"))

    def test_intake_card_hidden_only_at_top(self):
        intro="按这些设定开工：高三，两道选择。没说的按默认：中等。"
        body=intro+"\n1．辨认引语。\n"+intro
        self.assertEqual(build_paper.edition(body,False).count(intro),1)
        self.assertEqual(build_paper.edition(body,True).count(intro),2)

    def test_element_list_and_compact_coefficients(self):
        words="第17题　立方氮化硼中  B、N 交替连接，讨论下列关系。\n（1）选择属于本图的表述。\nA．2对成键原子\nB．3种物质\nC．4个配体\nD．5个中心"
        row=reasoning._chunks(words)[0]
        self.assertIn("B、N 交替",row.stem)
        self.assertEqual(row.options["B"],"3种物质")
        self.assertEqual(row.options["D"],"5个中心")
        self.assertEqual(len(reasoning._chunks("1．2 mol 气体。\n2．3 mol 混合物。")),2)
        self.assertFalse(reasoning._chunks("3.14159"))
