"""检查答案、改题范围、目视证据与复核记录。测试数据均来自临时目录。"""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from docx import Document
from PIL import Image

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"scripts"))
import nb,route
from nbflow import blind, change, checks, design, evidence, figures, finds, gates, look, needs, report, review, store
from nbflow.text import Doc

MC="""1．（3 分）其他条件相同时，下列说法正确的是
A．分子大小改变
B．变化量相同
C．粒子数增加
D．平均速率降低
%t{
## 参考答案与评分细则
| 题号 | 1 |
|---|---|
| 答案 | B |
## 解析
1．逐项看条件，A 项把体积与分子大小混淆，B 项根据变化量相同作判断，C 项混淆了粒子个数，D 项忽略平均速率的条件。故选 B。
%t}
"""
FR="""18．（4 分）以甲苯为有机原料，目标为苯甲酸。已知①侧链氧化生成羧基。
（1）写出起始物的名称 [[甲苯]]。
（2）比较可行路线 [[先判断侧链]]。
%t{
## 参考答案与评分细则
| 空 | 答案 | 分 | 细则 |
|---|---|---|---|
| （1） | 甲苯 | 1 | 写出名称得分 |
| （2） | 先判断侧链 | 3 | 判断部位 1 分，说明依据 1 分，说明其他条件 1 分 |
## 解析
18．（1）用题干给出的原料名称判断甲苯，其甲基连接在芳环上。结合碳原子数可以对反应前后结构作一对照。
（2）先判断侧链，再根据题目给出的转化规律，对照连接位置，决定转化的先后顺序，检验结果与目标是否一致。
%t}
"""


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t=store.create(self.tmp.name,dict(编号="01",任务="命题",原话="高三化学练习",需求={},约束=[],环境="通用",状态="进行中"))

    def doc(self,s=FR):
        return Doc(self.write("试题.md",s))

    def write(self,p,s):
        p=self.t.path(p)
        if isinstance(s,str):Path(p).write_text(s,encoding="utf-8")
        else:store.write_json(p,s)
        return p

    def blind(self,doc,ans,code="1",how="从题面比较粒子数与速率关系"):
        blind.prepare(self.t,doc)
        f=self.t.path("盲做.json")
        value=store.load_json(f)
        value["答卷"][code].update(答案=ans,怎么得到的=how)
        store.write_json(f,value)
        return blind.submit(self.t,doc)


class TestPaper(Case):
    def test_dual_format(self):
        items=needs.extract("学生版教师版分开，Word和PDF都要",{},"命题")
        self.t["约束"]=items
        self.assertEqual({"学生版教师版分开","Word","PDF"},{x["值"] for x in items if x["类"]=="交付"})
        result=needs.evaluate(self.t,None,{},{"成品":["学生版.docx","教师版.pdf"]})
        for x,state,_ in result:
            if x["值"] in ("Word","PDF"):self.assertNotEqual(state,"通过")
        result=needs.evaluate(self.t,None,{},{"成品":["学生版.docx","教师版.docx","学生版.pdf","教师版.pdf"]})
        for x,state,_ in result:
            if x["类"]=="交付":self.assertEqual(state,"通过")

    def test_accurate_values(self):
        self.assertTrue(checks.equal("2.0 mol","2mol"))
        self.assertFalse(checks.equal("2.01mol","2mol"))
        self.assertFalse(checks.equal("2mol","2mmol"))
        self.assertFalse(checks.equal("0.000001","0.000002"))
        self.assertFalse(checks.equal("![a](1.png)","![a](2.png)"))

    def test_nonchoice(self):
        d=self.doc()
        self.assertEqual(d.total,4)
        self.assertEqual(checks.consistent(d)[0],[])
        t=self.t
        t["约束"]=needs.extract("出一道非选择大题",{"题型":"非选择大题"},"命题")
        self.assertIn("通过",[k for _,k,_ in needs.evaluate(t,d,{}, {})])

    def test_three_scoring_points(self):
        d=self.doc(FR.replace("，说明其他条件 1 分",""))
        self.assertIn("加起来"," ".join(checks.consistent(d)[0]))

    def test_one_point_instead_of_two(self):
        d=self.doc(FR.replace("3 | 判断部位 1 分，说明依据 1 分，说明其他条件 1 分","3 | 写得合理即可"))
        self.assertTrue(checks.consistent(d)[0])

    def test_mismatch_subscore(self):
        d=self.doc(FR.replace("（4 分）","（6 分）"))
        self.assertTrue(any("标 6 分" in v for v in checks.consistent(d)[0]))

    def test_orphan_row(self):
        d=self.doc(FR.replace("| （2）","| 19（2）"))
        self.assertTrue(any("不存在的题号" in v for v in checks.consistent(d)[0]))

    def test_missing_answer_image(self):
        d=self.doc(FR.replace("先判断侧链","见答案图 7"))
        self.assertTrue(any("图 7" in v for v in checks.consistent(d)[0]))

    def test_duplicate_items(self):
        d=self.doc(FR.replace("（2）比较","18．再做一道\n（2）比较"))
        self.assertTrue(any("重复" in v for v in checks.surface(d,{})[0]))

    def test_empty_reason(self):
        s=MC.split("## 解析")[0]+"## 解析\n1．已核对，没有问题。\n%t}\n"
        self.assertTrue(checks.consistent(self.doc(s))[0])

    def test_choice_mismatch(self):
        self.assertFalse(checks.consistent(self.doc(MC))[0])
        self.assertTrue(checks.consistent(self.doc(MC.replace("故选 B","故选 C")))[0])

    def test_ordinal_and_step(self):
        d=self.doc(FR.replace("比较可行路线","第②步的反应类型是"))
        self.assertEqual(d.items[0].blanks[1]["label"],"（2）")
        d=self.doc(FR.replace("比较可行路线","① 比较可行路线"))
        self.assertEqual(d.items[0].blanks[1]["label"],"（2）①")

    def test_hidden_text(self):
        from docx.oxml import OxmlElement
        d=Document()
        r=d.add_paragraph().add_run("答案藏在这里")
        r._r.get_or_add_rPr().append(OxmlElement("w:vanish"))
        p=self.t.path("卷.docx")
        d.save(p)
        self.assertTrue(any("隐藏" in msg for msg in checks.leaks(self.doc(),p)[0]))

    def test_leaky_metadata(self):
        d=Document();d.core_properties.title="教师版参考答案"
        p=self.t.path("卷.docx");d.save(p)
        self.assertTrue(checks.leaks(self.doc(),p)[0])

    def test_guard_retains_source(self):
        self.write("试题.md","原始内容")
        self.assertRaises(store.Stop,store.create,self.tmp.name,{})
        self.assertEqual(Path(self.t.path("试题.md")).read_text(encoding="utf-8"),"原始内容")

    def test_bounds(self):
        self.assertRaises(store.Stop,self.t.path,"..","x")
        with self.assertRaises(store.Stop):
            blind.shown(self.doc(),"![图](../x.png)")

    def test_malformed_json(self):
        with self.assertRaisesRegex(store.Stop,"第 2 行"): store.load_json(self.write("乱.json",'{\n"名": }'))

    def test_blank_design(self):
        raw=design.skeleton({})
        must,_=design.check(self.write("设计.json",raw),{})
        self.assertTrue(any("目标" in x for x in must))
        self.assertTrue(any("三案" in x for x in must))

    def test_docx_unready(self):
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(nb.main(["deliver","--dir",self.tmp.name]),1)
            self.assertFalse(Path(self.t.path("验收单.md")).exists())
            self.assertEqual(nb.main(["deliver","--draft","--dir",self.tmp.name]),0)
            self.assertEqual(nb.main(["audit","--dir",self.tmp.name]),1)


class TestModify(Case):
    def setUp(self):
        super().setUp()
        self.t["任务"]="改题"
        self.t["原话"]="只改末问，合成路线用已知①，3分"
        self.t["约束"]=needs.extract(self.t["原话"],{"配图":"真实结构"},"改题")
        self.original=self.write("原稿.md",FR)
        self.t["原件"]=store.digest(self.original)
        self.new=FR.replace("比较可行路线","说明侧链转化依据")
        self.edits={"改动":[{"位置":"末问","原来":"比较可行路线","现在":"说明侧链转化依据","原因":"让学生说明选择反应位置的推理"}],
            "路线核对":{"原料":"甲苯","目标":"苯甲酸","原分值":3,"已知":[{"编号":"①","原文":"侧链氧化生成羧基","用在":"说明侧链转化依据","理由":"已知条件限定为与芳环相连的侧链碳被氧化"}]}}
        self.write("改动.json",self.edits)

    def test_unchanged(self):
        self.assertTrue(change.gate(self.t,self.doc(),{})[0])

    def test_only_last(self):
        d=self.doc(self.new)
        self.assertEqual(change.gate(self.t,d,{})[0],[])
        self.assertEqual(change.route_contract(self.t,d)[0],"通过")

    def test_locked_question(self):
        self.assertTrue(any("也被动过" in x for x in change.gate(self.t,self.doc(self.new.replace("起始物","原料")),{})[0]))

    def test_original_fingerprint(self):
        self.write("原稿.md",FR+"\n")
        self.assertTrue(any("变动" in x for x in change.gate(self.t,self.doc(self.new),{})[0]))

    def test_changed_target(self):
        self.assertEqual(change.route_contract(self.t,self.doc(self.new.replace("苯甲酸","乙酸")))[0],"未通过")

    def test_partial_materials(self):
        self.write("原稿.md",FR.replace("以甲苯为","以甲苯和乙醇为"))
        self.assertIn("共同反应物",change.route_contract(self.t,self.doc(self.new))[1])
        self.edits["路线核对"]["原料"]="甲苯和乙醇"
        self.write("改动.json",self.edits)
        self.assertEqual(change.route_contract(self.t,self.doc(self.new))[0],"未通过")
        self.assertEqual(change.route_contract(self.t,self.doc(self.new.replace("以甲苯为","以甲苯和乙醇为")))[0],"通过")

    def test_unsupported_original(self):
        self.edits["路线核对"]["原料"]="对硝基甲苯"
        self.write("改动.json",self.edits)
        self.assertEqual(change.route_contract(self.t,self.doc(self.new))[0],"未通过")

    def test_fake_known(self):
        self.edits["路线核对"]["已知"][0]["原文"]="原文根本没有写过这个规律"
        self.write("改动.json",self.edits)
        self.assertEqual(change.route_contract(self.t,self.doc(self.new))[0],"未通过")

    def test_missing_known(self):
        self.edits["路线核对"]["已知"]=[]
        self.write("改动.json",self.edits)
        self.assertEqual(change.route_contract(self.t,self.doc(self.new))[0],"未通过")

    def test_local_points(self):
        self.assertIn("原分值",change.route_contract(self.t,self.doc(self.new.replace("| 3 |","| 2 |")))[1])

    def test_addendum(self):
        self.t["约束"].append({"类":"只改","值":"（1）"})
        updated=self.new.replace("写出起始物的名称","指出原料名称")
        self.assertTrue(any("没有说明" in x for x in change.gate(self.t,self.doc(updated),{})[0]))


class TestProof(Case):
    def test_random_choice(self):
        self.assertRaises(store.Stop,self.blind,self.doc(MC),"AB")

    def test_wrong_choice(self):
        d=self.doc(MC)
        self.assertTrue(self.blind(d,"A")[0])
        with self.assertRaises(store.Stop): blind.judge(self.t,d,"1=一致|原来写错了现在改为一致")

    def test_fake_solution(self):
        self.assertRaises(store.Stop,self.blind,self.doc(MC),"B",how="已逐一仔细检查，完全没有问题")

    def test_blank_text_does_not_leak(self):
        d=self.doc()
        blind.prepare(self.t,d)
        pure=Path(self.t.path("盲做","题面.md")).read_text(encoding="utf-8")
        self.assertNotIn("先判断侧链",pure)
        self.assertNotIn("参考答案与评分",pure)
        self.assertNotIn("%space",pure)
        self.assertNotIn("[[",pure)

    def test_neutral_images(self):
        import stamp
        f=self.t.path("图/答案是甲苯.png")
        Image.new("RGB",(110,55),"gray").save(f)
        stamp.write(f,{"版本":"学生版","结构":["secret-answer"]})
        d=self.doc(FR.replace("（1）写出","![完整结构](图/答案是甲苯.png)\n<!-- 旧稿答案 -->\n（1）写出"))
        blind.prepare(self.t,d)
        pure=Path(self.t.path("盲做","题面.md")).read_text(encoding="utf-8")
        for word in ("完整结构","答案是","旧稿答案","../","教师版"):
            self.assertNotIn(word,pure)
        self.assertIn("题图-01.png",pure)
        student=self.t.path("盲做","题图-01.png")
        self.assertIsNone(stamp.read(student))
        self.assertTrue(blind.intact(self.t))
        with Image.open(student) as a, Image.open(f) as b:
            self.assertEqual(a.tobytes(),b.tobytes())
        Path(student).write_bytes(b"x")
        self.assertFalse(blind.intact(self.t))
        with self.assertRaisesRegex(store.Stop,"试做题面或图片有改动"):
            blind.submit(self.t,d)

    def test_teacher_image_in_trial(self):
        import stamp
        f=self.t.path("图/甲.png")
        Image.new("RGB",(50,25),"gray").save(f)
        stamp.write(f,{"版本":"教师版"})
        d=self.doc(FR.replace("（1）写出","![A](图/甲.png)\n（1）写出"))
        with self.assertRaisesRegex(store.Stop,"混入教师图"):
            blind.prepare(self.t,d)

    def test_edited_trial(self):
        d=self.doc(MC)
        blind.prepare(self.t,d)
        self.write("盲做/题面.md","另一个题面")
        with self.assertRaisesRegex(store.Stop,"试做题面或图片有改动"):
            blind.submit(self.t,d)

    def test_blind_stale(self):
        d=self.doc(MC);self.blind(d,"B")
        self.assertFalse(blind.todo(self.t,d))
        self.assertEqual(blind.todo(self.t,self.doc(MC.replace("平均速率降低","体积减小"))),["1"])

    def test_changed_blank_answer(self):
        d=self.doc()
        blind.prepare(self.t,d)
        with self.assertRaisesRegex(store.Stop,"变动"): blind.submit(self.t,self.doc(FR.replace("甲苯","甲酸")))

    def test_tampered_blind_sheet(self):
        d=self.doc(MC);self.blind(d,"B")
        src=self.t.path("盲做.json");dst=self.t.path("盲做","已交答卷.json")
        os.replace(src,dst);self.t["答卷记录"]=store.digest(dst)
        self.assertEqual(blind.gate(self.t,d)[0],"通过")
        self.write("盲做/已交答卷.json",{})
        self.assertEqual(blind.gate(self.t,d)[0],"已失效")

    def test_case_too_generic(self):
        for s in ["没有问题","已逐条核对，没有问题","已核对，检查无误，全部符合要求","同上","“侧链氧化生成羧基”，已核对"]:
            self.assertFalse(evidence.valid(s,8,True))

    def test_no_quote_and_same(self):
        d=self.doc()
        rows=review.prepare(self.t,d)
        for x in rows: x.update(结论="通过",依据="已核对，没有问题。")
        self.write("审题.json",{"条目":rows})
        self.assertEqual(len(review.submit(self.t,d)[0]),len(rows))

    def test_fake_quote(self):
        d=self.doc()
        rows=review.prepare(self.t,d)
        rows[0].update(结论="通过",依据="“不存在的引文”与“侧链氧化生成羧基”，均说明芳环甲基可以被氧化。")
        self.write("审题.json",{"条目":rows})
        self.assertIn("不存在的引文",review.submit(self.t,d)[0][0])

    def test_review_scope_changed(self):
        d=self.doc();rows=review.prepare(self.t,d)
        self.write("审题.json",{"条目":rows[:-1]})
        self.assertIn("增删",review.submit(self.t,d)[0][0])

    def test_preference_or_requirement(self):
        self.t.update(任务="改题",原话="只改末问，最好涉及官能团保护")
        d=self.doc()
        self.assertIn("保护取舍",[x[1] for x in review.entries(self.t,d)])
        self.t["原话"]+="，修改后必须考查官能团保护"
        self.assertIn("保护",[x[1] for x in review.entries(self.t,d)])
        self.assertNotIn("保护取舍",[x[1] for x in review.entries(self.t,d)])

    def test_preference_explained(self):
        self.t.update(任务="改题",原话="只改末问，最好涉及官能团保护")
        d=self.doc();rows=review.prepare(self.t,d)
        x=next(x for x in rows if x["类"]=="保护取舍")
        x.update(结论="通过",依据="“侧链氧化生成羧基”。不计保护分=甲苯没有需要预先保护的其他基团，替代考点=判断侧链上发生氧化的具体位置。")
        self.write("审题.json",{"条目":rows})
        self.assertFalse(any(x["编号"] in z for z in review.submit(self.t,d)[0]))
        x.update(依据="“侧链氧化生成羧基”。不计保护分=已经逐条核对没有问题。")
        self.write("审题.json",{"条目":rows})
        self.assertTrue(any(x["编号"] in z for z in review.submit(self.t,d)[0]))

    def test_delayed_generation(self):
        self.t["原话"]="有机合成路线，要求体现官能团保护"
        d=self.doc();rows=review.prepare(self.t,d)
        r=next(x for x in rows if x["类"]=="保护")
        r.update(结论="通过",依据="“侧链氧化生成羧基”。原基团=氨基，干扰=氧化剂会发生副反应，临时形式=硝基，恢复=还原生成氨基。")
        self.write("审题.json",{"条目":rows})
        self.assertTrue(any("生成时机" in x for x in review.submit(self.t,d)[0]))

    def test_review_findings(self):
        self.t["任务"]="审题"
        self.write("原稿.md",MC)
        raw=finds.skeleton()
        raw["问题"]=[]
        raw["逐项核对"]={k:"已核对，没有问题" for k in raw["逐项核对"]}
        self.write("问题单.json",raw)
        with patch.object(finds,"machine",return_value=[]): self.assertGreaterEqual(len(finds.gate(self.t)[0]),7)


if __name__=="__main__": unittest.main(verbosity=2)
