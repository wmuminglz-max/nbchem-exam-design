"""只排版不允许添加答案，保留原有的教师材料和版本边界。"""
from pathlib import Path
from support import Trial,put,cli
from nbflow import typeset,calibration,gates,change,store
from test_requirements import PAPER
import nb
import docx

TEACHER="参考答案\n1．A 和 B 同时成立，原题需要核查。\n"

class Typeset(Trial):
    def example(self,text=PAPER,request="只排版这份试题，原文不动，交学生版Word和PDF。"):
        t=self.start(request,"--file",put(self.root/"题.txt",text))
        self.assertEqual(t["状态"],"进行中")
        self.assertTrue(t["仅排版"])
        self.assertFalse(calibration.needed(t))
        self.assertNotIn("设计",gates.plan(t))
        self.assertNotIn("短测",gates.plan(t))
        self.assertTrue(nb.draft(t))
        return t,gates.Ctx(t).doc
    def test_student_only(self):
        t,d=self.example()
        self.assertEqual(d.src,PAPER)
        self.assertEqual(typeset.editions(t,d),("学生版",))
        self.assertEqual(change.gate(t,d,{}),([],[]))
        self.assertNotIn("<填",d.src)
        self.assertTrue(change.gate(t,self.doc(d.src+"%t{\n"+TEACHER+"%t}\n"),{})[0])
    def test_keep_both_versions(self):
        t,d=self.example(PAPER+TEACHER,"只排版，原文不动，师生版都要。")
        self.assertNotIn("同时成立",d.stu)
        self.assertIn("同时成立",d.tea)
        self.assertEqual(typeset.editions(t,d),("学生版","教师版"))
        self.assertEqual(change.gate(t,d,{}),([],[]))
        self.assertTrue(change.gate(t,self.doc(d.src.replace("A 和 B","B 和 C")),{})[0])
        self.assertTrue(change.gate(t,self.doc(d.src.replace("铁粉可","铁丝可")),{})[0])
    def test_no_phantom_teacher(self):
        t,d=self.example(PAPER,"仅排版，原文不动。")
        self.assertEqual(typeset.editions(t,d),("学生版",))
        self.assertFalse(any(c["值"]=="学生版教师版分开" for c in t["约束"]))
        self.assertEqual(change.gate(t,self.doc(PAPER+"%space 4\n"),{}),([],[]))
    def test_nbchem_marked_answer(self):
        raw=PAPER.replace("正确的是","正确的是 [[AB]]")+"%t{\n## 参考答案\n1．AB\n%t}\n"
        t,d=self.example(raw,"只排版，已有答案保留。")
        self.assertEqual(d.src,raw)
        self.assertEqual(typeset.editions(t,d),("学生版","教师版"))
        self.assertNotIn("AB",d.stu)
        self.assertIn("AB",d.tea)
        self.assertFalse(change.gate(t,d,{})[0])
    def test_teacher_only(self):
        t,d=self.example(PAPER+TEACHER,"只排版，只给教师版，不出学生版。")
        self.assertEqual(typeset.editions(t,d),("教师版",))
        self.assertIn("同时成立",d.tea)
        self.assertEqual(change.gate(t,d,{}),([],[]))
    def test_preserve_plain_docx(self):
        src=self.root/"排版原题.docx"
        doc=docx.Document()
        for line in (PAPER+TEACHER).splitlines(): doc.add_paragraph(line)
        doc.save(src)
        t=self.start("仅排版，原文不变，交学生版。","--file",src)
        self.assertTrue(nb.draft(t))
        d=gates.Ctx(t).doc
        self.assertEqual(typeset.editions(t,d),("学生版",))
        self.assertNotIn("同时成立",d.stu)
        self.assertNotIn("参考答案",d.stu)
        self.assertFalse(change.gate(t,d,{})[0])
