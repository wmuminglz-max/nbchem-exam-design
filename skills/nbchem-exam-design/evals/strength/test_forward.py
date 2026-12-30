"""离线试用后补入的课堂口语、课程进度、分项答案及摘要回归。"""
from unittest.mock import patch
from support import Trial, put
from nbflow import approval, change, checks, needs, scope, typeset
from test_requirements import PAPER, REV
import intake
import nb

REQUEST=("高三校本周练，必修两册已学完。考查物质性质和溶液混合中的离子浓度。"
         "按浙江选考的中档出两道单选，每题 3 分。附件是第 1 题，只改第 1 题的 B 项，其他原样保留。"
         "第 2 题新编，要学生自己判断混合后的氯离子浓度。方案你定，两题均不配图。师生版都要 Word 和 PDF，附答案和逐项解析。")

WHY="""1．铁和酸的反应
A．正确。铁在金属活动性顺序中排在氢之前。
B．错误。铁在纯氧气中可燃烧。
C．错误。铁不溶于蒸馏水。
D．错误。室温下铁丝在空气中不会发生迅速燃烧的现象。
故选 A。
"""
BACK="""%t{
## 参考答案与评分细则
| 题号 | 1 |
|---|---|
| 答案 | A |
| 分值 | 3 |
## 逐项解析
"""+WHY+"%t}\n"


class Feedback(Trial):
    def test_request_from_cold_start(self):
        t=self.start(REQUEST,"--file",put(self.root/"原题.txt",PAPER))
        self.assertEqual(t["状态"],"进行中")
        self.assertEqual(t["任务"],"命题")
        self.assertEqual(change.permissions(t),["1B项"])
        self.assertEqual(t["要问"],[])
        self.assertEqual(t["需求"]["进度"],"必修两册学完")
        self.assertEqual(t["需求"]["范围"],"物质性质和溶液混合中的离子浓度")
        self.assertEqual(t["需求"]["用途"],"校本周练")
        self.assertEqual(t["需求"]["选案"],"老师让我定")
        self.assertFalse(approval.formal(t))
        self.assertEqual({x["值"] for x in t["约束"] if x["类"]=="交付"},{"学生版教师版分开","Word","PDF"})
        self.assertTrue(any(x["类"]=="逐项解析" for x in t["约束"]))
        self.assertNotIn("答案和逐项解析",[c["原话"] for c in t["约束"] if c["核法"]=="引文"])
    def test_book_and_chapter_boundaries(self):
        for words in ("必修两册已学完","已学完必修一、二","只学完第一册","必修一刚学完","仅用必修两册","必修第二册已学完","还没有学完第二册","只学到必修第一册第二章"):
            with self.subTest(words=words):
                fields=intake.read("高三，"+words+"，考查物质的量。",[])[1]
                self.assertEqual(scope.learned(fields),set())
                self.assertTrue(scope.check(self.doc(REV.replace("铁粉","晶胞")),fields)[0])
        self.assertEqual(intake.progress("已学完必修第一册"),"必修第一册学完")
        self.assertIn("没学完",intake.progress("还没学完必修两册"))
        self.assertNotIn("学完",intake.progress("只考必修两册"))
        self.assertEqual(intake.progress("选择性必修第二册已学完"),"选择性必修2 学完")
        self.assertEqual(scope.learned({"年级":"高二","进度":"选必1、2 学完"}),{"1","2"})
        f=intake.read("高三，选必1第二章学完，考查平衡常数。",[])[1]
        self.assertEqual(scope.learned(f),{"1"})
        self.assertFalse(scope.check(self.doc(REV.replace("铁粉","平衡常数")),f)[0])
        self.assertTrue(any("第3章" in x for x in scope.check(self.doc(REV.replace("铁粉","电离平衡")),f)[0]))
    def test_negative_study_and_conflict(self):
        _,f,_,issues=intake.read("高三，选必三还没学，只考物质的量",[])
        self.assertEqual(f["范围"],"物质的量")
        self.assertNotIn("3",scope.learned(f))
        self.assertFalse(issues)
        self.assertTrue(intake.read("高三，必修两册已学完，考查晶胞，出三题",[])[3])
        self.assertTrue(intake.read("高三，选必二还没学，考查晶胞，出三题",[])[3])
        self.assertFalse(intake.read("高一，必修第二册第七章有机化合物，一道单选。",[])[3])
        f={"年级":"高一","范围":"晶胞","确认:超进度":"学生已经学过，照常出"}
        self.assertEqual(scope.learned(f),{"2"})
        self.assertFalse(scope.check(self.doc(REV.replace("铁粉","晶胞")),f)[0])
        self.assertTrue(scope.check(self.doc(REV.replace("铁粉","溶度积")),f)[0])
    def test_answer_and_each_option(self):
        t=self.new()
        c=next(x for x in needs.extract(REQUEST,{},"命题") if x["类"]=="逐项解析")
        doc=self.doc(REV+BACK)
        self.assertFalse(checks.consistent(doc)[0])
        self.assertFalse(doc.leak)
        self.assertEqual(needs._one(t,c,doc,{},{})[0],"通过")
        for body in (BACK.replace("B．错误。铁在纯氧气中可燃烧。",""),BACK.replace("B．错误。铁在纯氧气中可燃烧。\n","B项错误。"),BACK.replace(WHY,"1．A、B、C、D 都已核对。故选 A。\n"),BACK.replace("| 答案 | A |","| 答案 |   |")):
            self.assertEqual(needs._one(t,c,self.doc(REV+body),{},{})[0],"未通过")
        d=self.doc(REV+BACK.replace("B．错误","B．正确"))
        self.assertTrue(any("B 正确" in v for v in checks.consistent(d)[0]))
        for phrase in ("不要逐项解析","不必附答案和逐项解析","不用逐项说明"):
            self.assertFalse(any(x["类"]=="逐项解析" for x in needs.extract(phrase,{},"改题")))
    def test_section_safety(self):
        raw=REV+"## 逐项解析\n"+WHY
        self.assertTrue(self.doc(raw).leak)
        folder=self.root/"独立试用"
        from support import cli,store
        code,msg=cli(folder,"start","仅排版，原文不动。","--file",put(self.root/"原件.md",raw))
        self.assertEqual(code,0,msg)
        t=store.read(folder)
        self.assertTrue(nb.draft(t))
        d=nb.gates.Ctx(t).doc
        self.assertFalse(d.leak)
        self.assertNotIn("金属活动性",d.stu)
        self.assertIn("金属活动性",d.tea)
        self.assertEqual(typeset.editions(t,d),("学生版","教师版"))
        self.assertEqual(change.gate(t,d,{}),([],[]))
    def test_printable_summary(self):
        t=self.new()
        t["逐题审查"]={"记录":{"目标":True}}
        self.doc(REV+BACK)
        rows={"1":{"用途":"辨认","最短解法":"稀盐酸与铁粉反应产生氢气。","采分点":"仅选A得三分。"}}
        with patch.object(approval,"confirmed_goals",return_value=rows):
            summary=dict(approval._summary(t,"a"*16,True,[],[],[]))
        self.assertIn("第 1 题 · 3 分",summary)
        self.assertNotIn("。。",str(summary))
