"""固定的审题记录用于验证工作流，不能充当模型命中率。"""
from helpers import Local,store
from nbflow import finds,reasoning,semantic_review as S,trial
from unittest.mock import patch

ITEM="""1．实验步骤如下。
（1）安装冷凝管，以使易挥发的反应物冷凝回流，写出该步骤所用仪器的名称。
（2）冷凝管的作用是什么？"""
CLAIM=dict(来源题位="第1题（1）",来源原句="以使易挥发的反应物冷凝回流",来源性质="已知",设问原句="冷凝管的作用是什么",提示片段="冷凝回流",免去的判断="已说明冷凝并返回烧瓶，可直接照抄。",受影响采分点="冷凝回流")

class Meaning(Local):
    def test_first_pass(self):
        src=self.file("摘录.txt",ITEM)
        self.start("只审不改，复核命题质量。",{"任务":"审题"},"--file",src,"--host","WorkBuddy")
        with patch.object(finds,"machine",side_effect=AssertionError("先读原稿")):
            self.cmd("next",expect=1)
        t=self.task()
        f=self.folder/"问题单.json"
        d=store.load_json(f)
        self.assertNotIn("机检提示",d)
        self.assertEqual(list(d["逐问初审"]),["1（1）","1（2）"])
        self.assertTrue(finds.gate(t)[0])
        self.assertTrue(finds.compare(t))
        self.assertNotIn("机检提示",store.load_json(f))
        d["逐问初审"]={"1（1）":dict(原句="安装冷凝管",作答依据="已点明仪器名称，后问还能反填该空。",结论=[1]),
                          "1（2）":dict(原句="冷凝管的作用是什么",作答依据="由前一问可直接摘取反应物冷凝回流。",结论=[1])}
        d["问题"]=[dict(位置="第一题两问",原文="安装冷凝管，以使易挥发的反应物冷凝回流",问题="名称和作用都直接给出",级别="必改",改为="将仪器按图记作 X",依据="同时隐藏仪器名与回流目的，配一张仅标代号的装置图。",机检="")]
        self.dump("问题单.json",d)
        self.cmd("next",expect=1)
        actual=store.load_json(f)
        self.assertIn("机检提示",actual)
        self.assertEqual(actual["问题"],d["问题"])
        self.assertEqual(src.read_text(),ITEM)
        self.assertFalse(any("跨问提示" in a["内容"] for a in actual["机检提示"]))
        actual.pop("逐问初审")
        self.dump("问题单.json",actual)
        self.assertTrue(any("逐问初审" in e for e in finds.gate(t)[0]))

    def test_teacher_boundaries(self):
        src=self.file("摘录.md",ITEM+"\n%t{\n2．只有教师看到的题\n%t}")
        self.start("只审第1题。",{"任务":"审题"},"--file",src)
        self.assertNotIn("逐问初审",finds.prepare(self.task()))
        self.assertNotIn("教师看到",finds.original(self.task())[1])

    def test_no_blanks_or_unrelated_quotes(self):
        d={**S.initial(ITEM),"问题":[]}
        self.assertTrue(S.validate(ITEM,d)[0])
        r=d["逐问初审"]
        r["1（1）"]=dict(原句="安装冷凝管",作答依据="教师并没有交代冷凝管的具体型号。",结论="待核")
        r["1（2）"]=dict(原句="易挥发的反应物",作答依据="可利用第一问已知信息直接回答。",结论="保留")
        self.assertTrue(S.validate(ITEM,d)[0])
        r["1（2）"]["原句"]="冷凝管的作用"
        errors,pending=S.validate(ITEM,d)
        self.assertFalse(errors)
        self.assertTrue(pending)
        for bad in ([1], True, "已通过", [], [{}], [False]):
            r["1（2）"]["结论"]=bad
            self.assertTrue(S.validate(ITEM,d)[0])

    def test_leak_needs_two_grounded_sides(self):
        _,d=self.make(ITEM)
        p={"题号":"1"}
        S.transfer(p,CLAIM,d,"1（2）")
        for bad in [dict(来源题位="第1题（2）"),dict(来源原句="写出该步骤所用仪器的名称"),
                    dict(来源原句="满足学生卷未出现的温度条件"),dict(提示片段="仪器名"),
                    dict(设问原句="写出该步骤所用仪器的名称"),dict(来源题位="第3题（1）"),
                    dict(来源性质="候选项"),dict(免去的判断="核对正确")]:
            with self.subTest(bad=bad),self.assertRaises(store.Stop): S.transfer(p,{**CLAIM,**bad},d,"1（2）")

    def test_option_has_to_be_checked(self):
        q="""19．据下列事实回答问题。
（2）选择正确说法。
A．应尽量提高温度
B．乙酸酐不溶于水
C．加入冷水可水解过量乙酸酐
D．向溶液中加入热水
（4）说明加入冷水的作用。"""
        _,d=self.make(q)
        r=dict(来源题位="第19题（2）C项",来源原句="加入冷水可水解过量乙酸酐",设问原句="说明加入冷水的作用",提示片段="水解过量乙酸酐",免去的判断="已给出水解作用，未给出冷却结晶目的。",来源性质="已知")
        with self.assertRaises(store.Stop):S.transfer({"题号":"19"},r,d,"19（4）")
        r["来源性质"]="候选项"
        with self.assertRaises(store.Stop):S.transfer({"题号":"19"},r,d,"19（4）")
        r["候选项核实"]="利用酸酐与水反应生成酸的知识核实水解判断。"
        S.transfer({"题号":"19"},r,d,"19（4）")

    def test_different_papers_and_sources(self):
        self.assertEqual(len(S.units(ITEM+"\n"+ITEM)),4)
        self.assertEqual(list(S.units("试分析现象。")),["全文"])
        self.assertEqual(S.units("   "),{})

    def test_trial_gate_without_any_machine_hit(self):
        from pathlib import Path
        body=ITEM.replace("名称。","名称。[[冷凝管]]").replace("作用是什么？","作用是什么？[[使反应物冷凝回流]]")
        t,doc=self.make(body)
        spec=trial.targets(t,doc)
        self.assertFalse(reasoning.risks(doc))
        self.assertEqual(list(spec),["1（1）","1（2）"])
        rec={"源":"reviewtest","记录":{}}
        path=Path(t.path(trial._file(t,rec,"遮材")))
        path.parent.mkdir(exist_ok=True)
        store.write_json(path,{"逐问":{},"提交":True})
        rec["记录"]["遮材"]={"文件":store.digest(path)}
        common=dict(结论="泄答",反例和排除依据="遮去装置图也可以从文字直接作答。",新增判断="不必利用另一条装置结构线索。",跨问核对="前后两问都给出了另一问的关键信息。")
        first=dict(来源题位="第1题（2）",来源性质="设问",来源原句="冷凝管的作用是什么",设问原句="写出该步骤所用仪器的名称",提示片段="冷凝管",免去的判断="无需辨认装置形状即可知道仪器名称。",受影响采分点="通用名称",可接受表述="仪器名称为冷凝管",不给分反例="只写玻璃制品")
        r={"1（1）":{**common,**first},"1（2）":{**common,**CLAIM,"可接受表述":"易挥发的反应物冷凝回流","不给分反例":"只写让烧瓶降温"}}
        sheet={"逐问":r,"复核人":"同一会话"}
        errors,_=trial._check(t,doc,rec,"核问",sheet,spec)
        self.assertEqual(errors,{"1（1）":"泄答","1（2）":"泄答"})
        r["1（2）"]["来源原句"]="写出该步骤所用仪器的名称"
        with self.assertRaisesRegex(store.Stop,"提示片段"): trial._check(t,doc,rec,"核问",sheet,spec)

    def test_review_layout(self):
        import build_paper as P
        item=["<b>1．第3题 B项（必改）</b>","原文：氯化铵","问题：与题干无关","改为：围绕两种异构体设项","依据：不读图也能完成排除"]
        groups,_=P.parse(["# 审题单"]+item+item,42)
        self.assertTrue(all(P._link(groups[i],groups[i+1]) for i in (1,2,3,4,6,7,8,9)))
        self.assertFalse(P._link(groups[5],groups[6]))
        html=P.Html(P.STYLES["zhejiang"],str(self.tmp),"化学").page(groups)
        self.assertEqual(html.count('class="review-entry"'),2)
        other,_=P.parse(["# 普通试卷"]+item,42)
        self.assertFalse(any(b.get("review_keep") or b.get("review_open") for b in other))
        item[3]+="长段落"*300
        long,_=P.parse(["# 审题单"]+item,42)
        self.assertTrue(long[1].get("review_link"))
        self.assertTrue(long[2].get("review_close"))
        self.assertFalse(long[4].get("review_keep"))
