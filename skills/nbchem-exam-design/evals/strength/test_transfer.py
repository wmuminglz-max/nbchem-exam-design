"""语序、对象和表示方式改变后的回归与难负例。仅考查审题线索。"""
from support import Trial
from nbflow import reasoning as r
from transfer_samples import pairs,q


class Transfer(Trial):
    def test_all_alternatives(self):
        self.assertEqual(len(pairs),32)
        for row in pairs:
            with self.subTest(family=row["类别"],pair=row["组号"],expect=row["应提示"]):
                alerts={a["类型"] for a in r.signals(row["题段"])}
                self.assertEqual(row["类别"] in alerts,row["应提示"])
    def test_process_roles(self):
        s="4．实验室中用加热高锰酸钾的方法制取氧气。下列说法正确的是"
        self.assertTrue(r._repeated(s,"氧气在实验室中可通过加热高锰酸钾制得"))
        for v in ["氧气在工业上可通过加热高锰酸钾制得","实验室中用加热氧气的方法制取高锰酸钾",
                  "实验室中用加热氯酸钾的方法制取氧气","氧气在实验室中不能通过加热高锰酸钾制得"]:
            self.assertFalse(r._repeated(s,v),v)
    def test_solubility_properties(self):
        s="1．(3 分)物质 Q 在 25 ℃ 时微溶于乙醇。已知其他物质的结构如图 4。"
        self.assertTrue(r._repeated(s,"25 ℃ 时，物质 Q 在乙醇中微溶"))
        for alt in ["物质Q在35℃时微溶于乙醇","25℃时，物质Q易溶于乙醇","25℃时，物质Q在水中微溶",
                    "乙醇在25℃时微溶于物质Q","物质Q在25℃时不溶于乙醇"]:
            self.assertFalse(r._repeated(s,alt),alt)
    def test_negations_and_doses(self):
        original="7．（3分）移取 10.0 mL 试液，加入过量氨水，沉淀完全溶解，操作见图 2。"
        self.assertTrue(r._repeated(original,"移取10.0 mL试液，加入过量氨水，沉淀完全溶解"))
        for edit in ["移取10.0 mL试液，加入过量氨水，沉淀未完全溶解",
                     "移取100 mL试液，加入过量氨水，沉淀完全溶解",
                     "移取10.0 mL试液，加入过量氨水，沉淀部分溶解"]:
            self.assertFalse(r._repeated(original,edit),edit)
    def test_mixed_type_and_table(self):
        for stem in ["判断下列有关反应方程式的说法是否正确","从产物角度解释该反应式的含义",
                     "已知反应方程式，下列分析正确的是","下列物质能发生水解的是"]:
            self.assertFalse(r._requests_expression(stem),stem)
        self.assertTrue(r._requests_expression("能正确表示该反应的离子方程式是"))
        self.assertFalse(r._statements(["溶解度不同","10.0","20.0","40.0"]))
        self.assertFalse(r._labeled_object("图中有机物 C 的结构","CH3COOH 易溶于水"))
        self.assertFalse(r._labeled_object("烃 X 的结构如图","XRD 用于晶体表征"))
        self.assertFalse(r._labeled_object("图中溶液 NaOH 的浓度","N 为负三价"))
    def test_stem_with_refs(self):
        s="9. (3 分 ) 甲酯水解可得甲醇，甲醇可氧化得甲醛，结构如图 4。下列说法正确的是"
        self.assertTrue(r._repeated(s,"甲酯水解可得甲醇，甲醇可氧化得甲醛"))
        self.assertFalse(r._repeated(s,"甲醛可氧化得甲醇，甲醇水解可得甲酯"))
        self.assertFalse(r._repeated(s,"甲醇可氧化得甲醛，甲酯水解可得甲醇"))
    def test_short_control(self):
        text=q(11,"根据下图中烃 Z 的键线式判断正确的是",
            ["Z 是烷烃","Z 是烯烃","Z 中有两个甲基","Z 分子含有一个三键"])
        self.assertFalse(any(row["类型"]=="情境脱节" for row in r.signals(text)))
        plain=q(5,"一份反应记录中有电离式，下列说法正确的是",
            ["NaCl=Na⁺+Cl⁻ 表示氯化钠电离","食盐水不导电","不存在离子","阳离子均不带电"])
        self.assertFalse(any(row["类型"]=="选项形式" for row in r.signals(plain)))

    def test_positions_and_labels(self):
        # 只比较文本关联。代号、物质类别和正确选项位置均不固定。
        unrelated=["氧气属于稀有气体","所有非金属都是气体","所有单质都有颜色"]
        for label in "MPQXYZ":
            for kind in ("烃","有机物","化合物","物质"):
                stem=f"下图为{kind} {label} 的结构，判断正确的是"
                options=[label+x for x in ("中有一个环","含有两个甲基","含有碳碳双键","分子中所有原子一定共面")]
                for idx in range(4):
                    with self.subTest(label=label,kind=kind,idx=idx):
                        wrong=unrelated.copy()
                        wrong.insert(idx,options[0])
                        good=options[-idx:]+options[:-idx]
                        for target,items in [(True,wrong),(False,good)]:
                            notes=[z for z in r.signals(q(14,stem,items)) if z["类型"]=="情境脱节"]
                            self.assertEqual(len(notes),int(target))
                            if target:self.assertIn("仅 "+"ABCD"[idx]+" 项",notes[0]["证据"])

    def test_statement_families(self):
        # 人工设定的文字事实，不断言任何真实物质的溶解度。
        for temp in ("常温下","低温下","20℃时","45.0℃时"):
            for solvent,other in (("水","甲醇"),("甲醇","乙醇"),("乙醇","水")):
                for how,changed in (("难溶","易溶"),("易溶","难溶"),("微溶","不溶")):
                    stem=f"2．（3 分）物质 Q 在{temp}{how}于{solvent}。图 2 为其结构。"
                    claim=lambda c,s,d:f"{c}，物质 Q 在{s}中{d}"
                    with self.subTest(temp=temp,solvent=solvent,how=how):
                        self.assertTrue(r._repeated(stem,claim(temp,solvent,how)))
                        for alt in [claim("50℃时",solvent,how),claim(temp,other,how),claim(temp,solvent,changed)]:
                            self.assertFalse(r._repeated(stem,alt),alt)
