"""精确算术、单位换算、适用条件及数据所属对象。"""
from fractions import Fraction as F
from pathlib import Path
from helpers import Local
from nbflow import science,separation,givens,text as T,diagnose,store
import intake


def choice(stem,answers):
    return T.Item("1","1．（3分）"+stem+"\n"+"\n".join(k+"．"+a for k,a in zip("ABCD",answers)))


class Science(Local):
    def test_dilution(self):
        q=choice("取 20 mL 0.20 mol/L 的盐溶液，加水定容至 100 mL，所得溶液浓度为",
                  ["0.02 mol/L","40 mmol/L","0.10 mol/L","0.20 mol/L"])
        match=science.dilution(q,"B")
        self.assertTrue(match)
        self.assertTrue(all(a=="复算" for a,b in match))
        self.assertEqual(science.dilution(q,"A")[0][0],"退回")
        self.assertEqual(science.dilution(T.Item("1",q.text.replace("100 mL","10 mL")),"B")[0][0],"退回")
        self.assertFalse(science.dilution(T.Item("1",q.text.replace("加水定容至","加入水")),"B"))

    def test_dilution_non_unique(self):
        q=choice("20 mL 0.2 mol/L NaOH加水稀释至100 mL，所得浓度为",["0.04 mol/L","40 mmol/L","0.1 mol/L","0.2 mol/L"])
        self.assertIn("AB",science.dilution(q,"B")[0][1])
        self.assertTrue(list(science.duplicates(q)))
        q=choice("20 mL 0.2 mol/L NaOH加水稀释至100 mL，所得浓度为",["0.03 mol/L","45 mmol/L","0.1 mol/L","0.2 mol/L"])
        self.assertIn("空集",science.dilution(q,"B")[0][1])

    def test_equivalence_and_scope(self):
        for a,b in (("20 mmol·L⁻¹","0.02 mol/L"),("2×10^{-2} mol/L","20 mmol/L"),("500 mg","0.5 g"),("50%","1/2"),("81∶1","162:2"),("0.01 L","10 mL")):
            with self.subTest(a=a):
                self.assertIsNotNone(science.number(a))
                self.assertEqual(science.number(a),science.number(b))
        self.assertNotEqual(science.number("2 mol"),science.number("2 mol/L"))
        self.assertFalse(list(science.duplicates(choice("选出有效数字正确的一项",["0.50","0.500","0.40","0.60"]))))
        self.assertFalse(list(science.duplicates(choice("最简比为",["2:4","1:2","3:2","1:4"]))))

    def test_equations(self):
        a="HCl+NaOH→NaCl+H2O"
        b="2NaOH+2HCl=2H2O+2NaCl"
        self.assertTrue(science.equation(a))
        self.assertEqual(science.equation(a),science.equation(b))
        self.assertNotEqual(science.equation(a),science.equation(a.replace("→","⇌")))
        self.assertNotEqual(science.equation(a),science.equation("NaCl+H2O→HCl+NaOH"))
        self.assertTrue(list(science.duplicates(choice("选出反应式",[a,b,"Fe+S=FeS","2H₂+O₂=2H₂O"]))))

    def test_balance(self):
        q=T.Item("1","甲、乙初始质量相等。蒸馏后馏出液中 m(甲)∶m(乙)为46∶1，残液中乙的质量为初始的93%。")
        status,message=science.distillation(q)[0]
        self.assertEqual(status,"退回")
        self.assertIn("322",message)
        self.assertEqual(science.distillation(T.Item("1",q.text.replace("46∶1","10∶1")))[0][0],"复算")
        self.assertFalse(science.distillation(T.Item("1",q.text+"中途补加甲。")))

    def test_teacher_originals_bind_entity(self):
        for prompt,good,bad in (
            ("请采用原始数据，甲为10 mL，乙为20 mL。","甲为 0.010 L，乙为 0.020 L。","甲为 20 mL，乙为 10 mL。"),
            ("固定数据 NaCl 溶液为 0.20 mol/L，HCl 溶液为 0.40 mol/L。","氯化钠溶液为 200 mmol/L，盐酸为 0.40 mol/L。","氯化钠为0.4 mol/L，盐酸为0.2 mol/L。"),
            ("给定数据，甲、乙分别为1.2 g和3.5 g。","甲为1200 mg，乙为3.5 g。","甲3.5 g，乙1.2 g。")):
            with self.subTest(prompt=prompt):
                self.assertEqual(science.originals(*self.make("1．"+good,prompt)),[])
                self.assertEqual(science.originals(*self.make("1．"+bad,prompt))[0][0],"退回")

    def test_score_and_formula_subscripts_not_quantities(self):
        rec=list(givens.records("第2题（3分） 取 10 mL 0.1 mol/L CaCl₂溶液。"))
        self.assertEqual([r[3] for r in rec],[("体积",F(1,100)),("物质的量浓度",F(1,10))])
        self.assertTrue(all(e[0]=="2" and e[1]=="CaCl2" for e in rec))
        self.assertEqual(list(givens.records("Na₂SO₄ 10 g。"))[0][-1],("质量",F(10)))

    def test_relocated_numbers_not_visible_facts(self):
        words="第2题采用原始数据，甲的体积10 mL。"
        for end in ("A．取甲10 mL\nB．取甲50 mL\nC．取甲60 mL\nD．取甲70 mL","%t{\n## 解析\n甲的体积10 mL。\n%t}","（1）甲的体积为[[10 mL]]。"):
            t,d=self.make("1．甲的体积10 mL。\n2．根据下列情况回答。\n"+end,words)
            self.assertEqual(science.originals(t,d)[0][0],"退回")
        t,d=self.make("1．其他问题。\n2．甲的体积为0.01 L。",words)
        self.assertFalse(science.originals(t,d))

    def test_locked_subset_is_not_a_bypass(self):
        msg="固定数据：甲10 mL，乙20 mL。"
        need={"固定数据":["甲10 mL"]}
        t,d=self.make("1．甲10 mL，乙30 mL。",msg,need)
        self.assertTrue(science.originals(t,d))
        with self.assertRaises(store.Stop):
            intake.analyse(msg,intent=dict(任务="命题",固定数据=["甲30 mL"]))
        t,d=self.make("1．已知温度和密度如下。","按附件原始数据出题。")
        self.assertEqual(science.originals(t,d)[0][0],"待核")

    def test_repeated_extraction(self):
        self.assertEqual(separation.extraction(F(2),F(100),F(100),2),F(8,9))
        self.assertEqual(separation.extraction(F(2),F(100),F(100),3),F(26,27))
        self.assertEqual(separation.extraction(F(1,4),F(100),F(100),3),F(61,125))
        self.assertEqual(separation.extraction(F(3),F(50),F(100),2),F(48,49))
        with self.assertRaises(ValueError):separation.extraction(F(-2),F(100),F(100),1)

    def test_swap_identity_still_unique(self):
        q=choice("水溶液100 mL，每次用100 mL新鲜溶剂萃取剩余水相，乙回收率至少90%，带出的甲不超过其初始量的100%，耗用最少。",["用U萃取2次","用U萃取3次","用V萃取2次","用V萃取3次"])
        headers=["样品","用U时的分配比","用V时的分配比"]
        flags=separation.multiple(q,"A",None,headers,[["X","3","0.25"],["Y","4","0.2"]],["有机结构","分子间作用力"])
        self.assertTrue(any(kind=="退回" and "交换样品" in s for kind,s in flags))

    def test_bulk_request_applies_exactly_to_target(self):
        first="1．计算。\nA．0.25\nB．25%\nC．50%\nD．0.8"
        path=self.tmp/"卷.txt"
        path.write_text(first+"\n第2题 溶液体积为20 mL。",encoding="utf-8")
        result,rc=diagnose.analyse(path,request="第2题融合热化学和电化学。固定数据为第2题溶液体积10 mL。")
        self.assertEqual(rc,1)
        self.assertEqual(result["识别题数"],2)
        self.assertEqual(set(result["指定融合题位"]),{"2"})
        self.assertEqual({x["题位"] for x in result["科学性"]},{"原始数据","1"})

    def test_no_unrequested_lock(self):
        t,doc=self.make("1．取 10 mL 水。","不要使用原始数据 20 mL。")
        self.assertEqual(givens.inspect(t,doc),[])

    def test_dilution_ion_stoichiometry(self):
        for substance in ("Cl⁻","氯离子","Ca²⁺"):
            q=choice(f"20 mL 0.20 mol/L CaCl₂稀释至100 mL，所得溶液中{substance}浓度为",["0.04 mol/L","0.08 mol/L","0.1 mol/L","0.2 mol/L"])
            key="B" if substance!="Ca²⁺" else "A"
            self.assertEqual(science.dilution(q,key)[0][0],"复算")
            self.assertEqual(science.dilution(q,"C")[0][0],"退回")
            other=T.Item("1",q.text.replace("CaCl₂","AlCl₃"))
            self.assertEqual(science.dilution(other,key)[0][0],"待核")

    def test_using_promise_of_uniqueness_to_guess_identity(self):
        q=choice("水溶液100 mL，每次用100 mL新鲜溶剂萃取剩余水相。乙的回收率至少为90%，带出的甲不超过其初始量的50%，用量最少。",["用U萃取2次","用U萃取3次","用V萃取2次","用V萃取3次"])
        headers=["样品","用U时的分配比","用V时的分配比"]
        def probe(v):
            return separation.multiple(q,"A",None,headers,[["X","2.5","0.25"],["Y","0.25",v]],["有机结构","分子间作用力"])
        self.assertTrue(any(k=="退回" and "反推目标" in v for k,v in probe("0.3")))
        self.assertFalse(any(k=="退回" for k,v in probe("2")))
        q.multi=True
        self.assertFalse(probe("0.3"))

    def test_staged_extraction_applicability(self):
        spec={'X':{'U':F('2.5'),'V':F('0.25')}}
        for s in ('首次萃取后分配比随浓度变化','D未必为常数','D并非定值','表中仅列出首次接触的信息','第二次萃取时改变温度'):
            t,note=separation.distribution_model(s,spec)
            self.assertIsNone(t,s)
            self.assertEqual(note[0],'待核')
        self.assertEqual(separation.distribution_model('仅列出首次数据,D在实验范围内保持不变。',spec),(spec,None))

    def test_reversed_phase_definition(self):
        spec={'X':{'U':F('2.5'),'V':F('0.25')}}
        original='D=c(有机相)/c(水相)'
        inverse='D=c(水相)/c(有机相)'
        self.assertEqual(separation.distribution_model(original,spec),(spec,None))
        t,note=separation.distribution_model(inverse,spec)
        self.assertEqual(t,{'X':{'U':F('0.4'),'V':F(4)}})
        self.assertIn('倒数',note[1])
        self.assertEqual(separation.distribution_model(original+'。'+inverse,spec)[1][0],'待核')
        self.assertEqual(separation.distribution_model(inverse,{'X':{'U':F(0)}})[1][0],'待核')
        self.assertEqual(separation.distribution_model('D=c(水相)/c(水相)',spec)[1][0],'退回')
