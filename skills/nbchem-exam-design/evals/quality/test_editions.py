"""页数按原话分别记账。用真正的 Word、PDF 检查题号、作答区、图与实际分页。"""
import contextlib
import io
import re
from unittest.mock import patch
from zipfile import ZipFile
import pymupdf as fitz
from helpers import Local, T, store
from nbflow import editions as e, needs, gates, impose, review
import build_paper as bp
import intake
import nb
import readdoc

WORDS="做一份高二晶胞作业，学生卷用一张 A3 纸双面拼印，占三个 A4 版面，第四面留白。教师版未指定页数，也未要求只给简答。"
PROMPT="""%s 班级 ____ 姓名 ____
1．（2 分）体心立方晶胞的棱长为 300 pm。
（1）晶胞内有 [[2||3]] 个原子。请说明理由。
%space 3
%s ---
2．（2 分）简单立方晶胞有几个顶点？
（1）共有 [[8||3]] 个顶点。
%space 2
"""
SOL="""%t{
---
## 参考答案与评分细则
| 空 | 答案 | 分 | 细则 |
|---|---|---|---|
| 1（1） | 2 | 2 | 顶点和体心各一分 |
| 2（1） | 8 | 2 | 数对顶点 |
## 解析
1．每个顶点只属于本晶胞的八分之一，八个顶点合计一个，体心另有一个，总共两个。
> 易错点与讲评建议　用颜色标记完整属于本胞的原子。
2．上、下底面各有四个顶点，逐层数出并相加为八。此问只数顶点，不计算分摊份额。
%t}
"""


def plan(words):
    return intake.analyse(words,auto=True)["已说清"]["分版要求"]


class Separation(Local):
    def test_actual_request_is_not_standalone_drawing(self):
        j=intake.analyse(WORDS,auto=True)
        self.assertEqual("命题",j["任务"])
        items=needs.extract(WORDS,j["已说清"],j["任务"])
        self.assertFalse(any(v["类"] in ("其他","题型") for v in items))
        self.assertEqual("配图",intake.read("给我画一张晶胞图用于作业。",[])[0])
        self.assertEqual("命题",intake.read("出一份高二晶胞作业，教师版含详细解析和讲评建议。",[])[0])

    def test_a3_only_for_students(self):
        p=plan(WORDS)
        self.assertEqual("课后作业",p[e.STUDENT]["用途"])
        self.assertEqual("A3双面",p[e.STUDENT]["拼版"])
        self.assertEqual(3,p[e.STUDENT]["页数"])
        self.assertIsNone(p[e.TEACHER]["页数"])
        self.assertNotIn("拼版",p[e.TEACHER])
        self.assertEqual("详解",p[e.TEACHER]["内容"])

    def test_default_or_independent_limits(self):
        examples=[
            ("学生 3 页，教师 2 页",3,2),
            ("学生版和教师版各4页",4,4),
            ("作业三面，教师版不限页",3,None),
            ("教师卷四页，学生卷不超过两页",2,4),
            ("教师版只给答案，学生版 A4 三页",3,None),
            ("学生卷 1 页，教师卷原来 2 页",1,None),
            ("学生版按需要排，教师版最多8页",None,8),
            ("教师版不要限制在两页",None,None),
            ("学生版不超过3页，教师版不限制页数",3,None),
            ("这份作业三面。教师版至少四页。",3,4),
            ("高二选必二，课后作业，三面。",3,None)]
        for s,stu,tea in examples:
            with self.subTest(s=s):
                p=plan(s)
                self.assertEqual([stu,tea],[p[x]["页数"] for x in e.BOTH])

    def test_do_not_invent_limits(self):
        for s in ("正四面体和正八面体","课本第3页","六个面心各有一个原子","老师问是否三页","假如教师版2页","上次教师版两页","教师版不限题量","第2面留白"):
            self.assertFalse([x for x in e.constraints(s,"课后作业") if x["类"]=="页数"],s)

    def test_rejection_of_teacher_limit_is_not_an_order(self):
        for clause in ("教师版两页限制属于制作流程自行添加的约束","教师版不要像之前那样只有两页",
                       "教师版不用按三面","教师版可超过三页","教师版可以超过3页","教师版不能限制在两页",
                       "教师版不要求两页","教师版不必压到两页","教师版不要限制在两页"):
            p=plan("学生作业三面，"+clause)
            self.assertIsNone(p[e.TEACHER]["页数"],clause)
            self.assertEqual(3,p[e.STUDENT]["页数"])
        p=plan("教师版仅供教师，三页是学生版的要求。教师版不可超过五页。")
        self.assertEqual([3,5],[p[v]["页数"] for v in e.BOTH])
        self.assertEqual("至多",p[e.TEACHER]["口径"])
        self.assertEqual("仅答案",plan("作业三页，教师只需要答案。")[e.TEACHER]["内容"])

    def test_teacher_summary_cannot_add_constraints(self):
        for phrase in ("学生版3页，教师版2页","学生版3页，教师版只给答案","教师版最多两页"):
            with self.assertRaises(store.Stop):
                intake.analyse("高二作业，学生版3页。",auto=True,intent={"任务":"命题","版式要求":phrase})
        e.record("学生版3页，教师版2页",{},{"版式要求":"教师版两页"})

    def test_keep_existing_derivation_in_typeset_only(self):
        task,doc=self.make(PROMPT+SOL)
        task.update(仅排版=True,排版={"分版":{"教师内容":"source"}})
        (self.folder/"原稿.md").write_text(PROMPT+SOL,encoding="utf-8")
        rule=e.constraints("教师版保留原题和已有详解。")[0]
        files=["成品/旧题-教师版.docx"]
        self.assertEqual("通过",e.verify(task,rule,files)[0])
        (self.folder/"试题.md").write_text(PROMPT+SOL.replace("体心另有一个","体心没有原子"),encoding="utf-8")
        self.assertEqual("未通过",e.verify(task,rule,files)[0])

    def test_compact_teacher_only_by_request(self):
        for s in ("教师版不要只给答案","不要求教师版仅答案","教师版不能只给答案","教师版需保留原题","教师版只给答案和解析","仅限制学生版三面"):
            self.assertEqual("详解",plan(s)[e.TEACHER]["内容"],s)
        self.assertEqual("仅答案",plan("作业三页，教师版只附答案。")[e.TEACHER]["内容"])

    def test_ledger_edition_boundaries_survive_recalculation(self):
        task,_=self.make(PROMPT+SOL)
        task.update(状态="进行中",约束=needs.extract("学生版3页，教师版2页",{},"命题"))
        nb.recalc(task)
        for rule in task["约束"]:
            if rule["类"]=="页数" and rule["位置"]==e.TEACHER: rule["撤销"]="改为不限制教师页数"
        nb.recalc(task)
        policy=task["需求"]["分版要求"]
        self.assertEqual(3,policy[e.STUDENT]["页数"])
        self.assertIsNone(policy[e.TEACHER]["页数"])

    def test_homework_and_class_handout_have_different_roles(self):
        s="> 例题讲解　先分清题中给出的各个条件。\n"+PROMPT+SOL
        task,doc=self.make(s,need={"分版要求":plan("课后作业，不要做成学案")})
        self.assertIn("例题讲解","".join(e.check(task,doc)))
        self.assertIn("师生分版",[row[1] for row in review.entries(task,doc)])
        task["需求"]["分版要求"]=plan("课堂学案，不是课后作业")
        self.assertFalse(e.check(task,doc))
        self.assertEqual("课堂学案",task["需求"]["分版要求"][e.STUDENT]["用途"])

    def test_cannot_hide_questions_in_student_block(self):
        broken="%s{\n"+PROMPT+"%s}\n"+SOL
        task,doc=self.make(broken)
        self.assertIn("原题","".join(e.check(task,doc)))
        task["需求"]["分版要求"]=plan("教师版只给答案")
        self.assertFalse(e.check(task,doc))
        self.assertEqual("answers",e.mode(task))

    def test_student_block_must_match(self):
        for text in ("%s{\n1．题干\n%t}","%t{\n%s{\n%s}\n%t}","%s{\n%t 一行解析\n%s}","%s}"):
            with self.assertRaises(SystemExit): bp.edition(text,False)

    def test_teachers_need_matching_stem_score_and_data(self):
        a,b=[bp.edition(PROMPT+SOL,x) for x in (False,True)]
        self.assertFalse(e.missing(a,b))
        for old,new in (("300","301"),("体心","面心"),("2 分","3 分"),("请说明理由。",""),("2．","3．")):
            self.assertTrue(e.missing(a,b.replace(old,new,1)))

    def test_figure_in_solution_cannot_substitute_original(self):
        src=PROMPT.replace("请说明理由。","请说明理由。\n![图一](图/晶胞-学生.png)")
        a,b=[bp.edition(src+SOL,x) for x in (False,True)]
        self.assertFalse(e.missing(a,b.replace("-学生","-教师")))
        defect=b.replace("![图一](图/晶胞-学生.png)","")+"\n![图一](图/晶胞-教师.png)"
        self.assertIn("题图","".join(e.missing(a,defect)))

    def test_teacher_may_omit_same_question_page_repeat_only(self):
        q="1．题图如下\n![](甲.png)\n"
        self.assertFalse(e.missing(q+"---\n![](甲.png)",q))
        self.assertTrue(e.missing(q+"![](甲.png)",q))
        self.assertTrue(e.missing(q+"2．据图\n![](甲.png)",q+"2．据图"))
        self.assertTrue(e.missing("| 条件 | 100 pm |\n"+q,"| 条件 | 101 pm |\n"+q))

    def test_answers_only_cuts_at_analysis_and_drops_scoring(self):
        text=e.answers(bp.edition(PROMPT+SOL,True))
        for private in ("体心立方","顶点和体心","细则","解析","分摊份额","讲评建议"): self.assertNotIn(private,text)
        self.assertIn("1（1） | 2",text)
        self.assertIn("2（1） | 8",text)
        with self.assertRaises(store.Stop): e.answers(PROMPT)

    def output(self,src,mode="full"):
        stem=self.tmp/"源.md"
        stem.write_text(src,encoding="utf-8")
        a,b=[self.tmp/("含答案的作业-"+label+".docx") for label in e.BOTH]
        with patch("sys.argv",["build_paper.py",str(stem),"-o",str(a),str(b),"--teacher-mode",mode]),contextlib.redirect_stdout(io.StringIO()):
            bp.main()
        return a,b

    def test_real_word_output_and_isolation(self):
        a,b=self.output(PROMPT+SOL)
        self.assertFalse(e.word_pair(a,b))
        self.assertNotIn("讲评建议",readdoc.read(a))
        self.assertIn("讲评建议",readdoc.read(b))
        def xml(path):
            with ZipFile(path) as z: return z.read("word/document.xml")
        before=xml(a),xml(b)
        self.output(PROMPT+SOL.replace("%t}","补充讲解。"*200+"\n%t}"))
        self.assertEqual(before[0],xml(a))
        self.assertNotEqual(before[1],xml(b))
        self.output(PROMPT+SOL,"answers")
        self.assertEqual(before[0],xml(a))
        self.assertNotIn("体心立方",readdoc.read(b))
        self.assertTrue(e.word_pair(a,b))

    def test_cli_fails_before_writing_incomplete_teacher_copy(self):
        with self.assertRaises(SystemExit): self.output("%s{\n"+PROMPT+"%s}\n"+SOL)
        self.assertFalse(list(self.tmp.glob("*.docx")))

    def pdfs(self,n=3):
        task,doc=self.make(PROMPT+SOL)
        files=["测试-学生版.pdf","测试-教师版.pdf","测试-学生版-A3双面.pdf"]
        for path,k in zip(files,[n,6]):
            with fitz.open() as pdf:
                for i in range(k):
                    page=pdf.new_page(width=595.3,height=841.9)
                    page.insert_text((40,80),"Page "+str(i+1))
                pdf.save(task.path(path))
        impose.create(task.path(files[0]),task.path(files[2]))
        return task,files

    def test_count_real_pages_not_print_panels(self):
        task,files=self.pdfs()
        for s,expected in (("学生版3页","通过"),("学生版最多2页","未通过"),("教师版最多5页","未通过"),("教师版至少4页","通过"),("教师版两页","未通过"),("学生版至少4页","未通过")):
            rule=e.constraints(s)[0]
            self.assertEqual(expected,needs._one(task,rule,None,{},{"成品":list(reversed(files))})[0])
        self.assertEqual("未执行",e.pagination(task,e.constraints("学生版3页")[0],files[1:])[0])

    def test_a3_visible_panels_and_blank_fourth(self):
        task,files=self.pdfs()
        rule=next(v for v in e.constraints(WORDS) if v["类"]=="拼版")
        self.assertEqual("通过",e.verify(task,rule,files)[0])
        with fitz.open(task.path(files[-1])) as pages:
            self.assertEqual(2,len(pages))
            self.assertIn("Page 2",pages[0].get_text())
            self.assertIn("Page 3",pages[1].get_text())
            pages[1].draw_rect(fitz.Rect(610,20,680,220),fill=(0,0,0))
            pages.saveIncr()
        self.assertEqual("未通过",e.verify(task,rule,files)[0])

    def test_requested_blank_and_sheet_count_enforced(self):
        rule=next(v for v in e.constraints(WORDS) if v["类"]=="拼版")
        for n in (4,5):
            task,files=self.pdfs(n)
            self.assertEqual("未通过",e.verify(task,rule,files)[0])

    def test_render_cache_invalidated_for_teacher_content_or_imposition(self):
        task,doc=self.make(PROMPT+SOL)
        task["需求"]["分版要求"]=plan("学生版三页")
        c=gates.Ctx(task)
        task["排版"]={"成品":task.prints(["试题.md"]),"源":store.digest(doc.path),"图":c.pictures(),
                      "程序":gates.code(),"页脚":"化学","分版":e.settings(task)}
        self.assertFalse(c.old())
        for s in ("教师版只给答案",WORDS):
            task["需求"]["分版要求"]=plan(s)
            self.assertTrue(c.old())
