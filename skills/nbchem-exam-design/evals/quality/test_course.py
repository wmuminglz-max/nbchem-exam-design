"""离线测验。PDF 为单元测试临时生成的虚构文字，不是教材内容。"""
import json
import os
from pathlib import Path
from unittest.mock import patch

from helpers import Local,store,T
from nbflow import course,gates,review,report
import intake
import textbook

TOP=["均摊法计算微粒数目","通过原子半径和晶胞参数换算计算密度","常见晶胞配位数计算"]
WORDS="高二的晶胞计算作业，包括以下三个方面，一是"+TOP[0]+"，二是"+TOP[1]+"，三是"+TOP[2]+"。以前给高三用过。"
INFO={"任务":"命题","年级":"高二","范围":"选择性必修2 第三章","用途":"课后作业","教材考点":TOP}
EXCERPT="A corner belongs to several adjacent cubes"
PAPER="1．（3 分）计算晶胞内的微粒数目。\\n（1）要辨认顶角。[[回答内容]]\\n%t{\\n只写在教师卷的字\\n%t}\\n".replace("\\n","\n")


class Course(Local):
    def setUp(self):
        super().setUp()
        env=patch.dict(os.environ,NBCHEM_TEXTBOOKS=str(self.tmp/"空库"))
        env.start()
        self.addCleanup(env.stop)

    def pdf(self,name="人教版选必2.pdf",title="化学普通高中教科书选择性必修2人民教育出版社",excerpt=EXCERPT):
        try: import pymupdf as fitz
        except ImportError: import fitz
        file=self.tmp/name
        file.parent.mkdir(exist_ok=True)
        with fitz.open() as doc:
            page=doc.new_page()
            page.insert_text((20,50),title,fontname="china-s")
            page.insert_text((20,95),excerpt)
            doc.new_page().insert_text((20,80),"Other contents on a completely different PDF page.")
            doc.save(file)
        return file

    def entry(self,words="高二选必二，出一份晶胞小测",**k):
        self.start(words,dict(任务="命题",年级="高二",范围="选择性必修2",**k),"--auto","--host","WorkBuddy")
        return self.task()

    def register(self,file=None,quote=EXCERPT,expect=0,page=1,*extra):
        return self.cmd("textbook","--file",file or self.pdf(),"--pdf-page",page,"--location","第三章第一节",
                        "--quote",quote,*extra,expect=expect)

    def specimen(self,question="计算晶胞内的微粒数目",base="本处说明顶角由多个相邻单元共同占有",use="先识别占位再计算归属份额"):
        return dict(考点="晶胞的分摊",原页=["T1"],教材讲到=base,题中落实=use,题位={"1":question})

    def ready(self,question="计算晶胞内的微粒数目",paper=PAPER):
        self.entry()
        self.register()
        self.dump(course.SHEET,dict(逐点核对=[self.specimen(question)]))
        (self.folder/"试题.md").write_text(paper,encoding="utf-8")
        return self.task(),T.Doc(self.folder/"试题.md")

    def test_missing_books_ask_full_set_first_only(self):
        self.entry()
        asked=json.loads(self.cmd("ask"))["questions"]
        self.assertTrue(any("全套" in q["question"] and "两册" in q["question"] and "三册" in q["question"] for q in asked))
        self.assertIn("选择性必修2",asked[-1]["question"])
        self.assertIn("全套",self.cmd("next",expect=3))
        self.assertFalse(self.task().files("设计.json","试题.md","成品/*","短测/*"))
        self.assertNotIn("已核对原书",self.cmd("textbook"))

    def test_no_book_no_draft_or_build(self):
        self.entry()
        (self.folder/"试题.md").write_text(PAPER,encoding="utf-8")
        for args in (("make",),("check",),("deliver",),("deliver","--draft")):
            self.assertIn("教材",self.cmd(*args,expect=3))
        self.assertFalse(self.task().files("成品/*","验收单.md"))

    def test_screenshot_intent(self):
        self.start(WORDS,INFO,"--auto","--host","WorkBuddy")
        self.cmd("next",expect=3)
        t=self.task()
        self.assertEqual(course.targets(t),TOP)
        self.assertEqual(t["需求"]["年级"],"高二")
        self.assertNotIn("配合物",t["需求"]["范围"])
        self.assertEqual([x["考点"] for x in store.load_json(t.path(course.SHEET))["逐点核对"]],TOP)

    def test_screenshot_legacy(self):
        self.start(WORDS,None,"--auto")
        t=self.task()
        self.assertEqual(course.targets(t),TOP)
        self.assertNotIn("配合物",t["需求"]["范围"])
        self.assertIn("配合物",intake.read("高二出晶胞近邻和配合物的配位数练习",[])[1]["范围"])
        self.assertNotIn("材料",t["需求"])

    def test_one_point_omitted(self):
        self.start(WORDS,{**INFO,"教材考点":TOP[:2]},"--auto")
        self.register()
        t=self.task()
        self.assertEqual(set(course.targets(t)),set(TOP))
        self.dump(course.SHEET,dict(逐点核对=[{**self.specimen(),"考点":k} for k in TOP[:2]]))
        self.assertIn(TOP[-1],course.pending(t))

    def test_no_added_topic(self):
        self.start(WORDS,{**INFO,"教材考点":TOP+["降低高三难度"]},"--auto",expect=2)
        self.assertFalse(self.folder.exists())

    def test_context_politeness_does_not_add_requirements(self):
        words="用3.0.1Skills，"+WORDS+"我以前也有过整理，但是给你们高三的时候用的，马上要元旦放假了，我手上还有好几样活要干。"
        self.start(words,None,"--auto")
        t=self.task()
        self.assertEqual(t["原话"],words)
        self.assertFalse(any(any(w in c["原话"] for w in ("元旦","Skills","有过整理","手上","你们高三")) for c in t["约束"]))

    def test_does_not_change_requested_difficulty(self):
        t=self.entry("高二选必二晶胞课后作业，难度要求拔高",用途="课后作业",难度="拔高")
        before=dict(t["需求"])
        self.cmd("next",expect=3)
        self.register()
        self.assertEqual(self.task()["需求"],before)
        self.assertIn("拔高",before["难度"])

    def test_routes(self):
        for kind in ("组卷","专题","命题","文献改题","改题"):
            for word in ("作业","周练","小测","练习","单元测验","堂测","课时练","随堂检测","限时练","课前自测","课后巩固题"):
                t={"任务":kind,"原话":"重构一套"+word,"需求":{}}
                self.assertTrue(course.required(t),(kind,word))
        for kind in ("审题","解析","配图","讲评"):
            self.assertFalse(course.required({"任务":kind,"原话":"小测","需求":{"用途":"练习"}}))
        for t in (dict(仅排版=True),dict(需求={"阶段":"仅计划"})):
            self.assertFalse(course.required({"任务":"命题","原话":"小测",**t}))
        self.assertFalse(course.required(dict(任务="改题",原话="上次作业只改一个字")))
        self.assertFalse(course.required(dict(任务="组卷",原话="期中考试",需求={"用途":"期中考试"})))

    def test_planning_does_not_collect_books_until_resume(self):
        self.start("高二选必2晶胞作业，先只看计划。",dict(任务="命题",年级="高二",范围="选必2",用途="课后作业",阶段="仅计划"),"--auto")
        self.assertNotIn("全套",self.cmd("ask"))
        self.cmd("next",expect=3)
        self.assertFalse((self.folder/course.SHEET).exists())
        self.cmd("resume","--quote","继续出题")
        self.assertIn("全套",self.cmd("next",expect=3))

    def test_original_page_supplied_later(self):
        self.entry()
        self.cmd("next",expect=3)
        real=self.pdf()
        self.cmd("answer","--file",real)
        self.assertNotIn("全套",self.cmd("ask"))
        self.register(self.folder/"原稿.pdf")
        self.dump(course.SHEET,{"逐点核对":[self.specimen()]})
        self.cmd("next",expect=1)
        self.assertTrue(self.task().files("短测/*"))
        self.assertEqual(self.task()["教材原页"]["T1"]["册次"],"人教版选择性必修2")

    def test_all_five_do_not_request_again(self):
        self.entry()
        books=self.tmp/"全套"
        books.mkdir()
        for v in course.TEXTS: (books/("人教版"+v+".pdf")).write_bytes(b"catalog names only")
        with patch.dict(os.environ,NBCHEM_TEXTBOOKS=str(books)):
            self.assertNotIn("建议您发送",self.cmd("textbook"))
            self.assertNotIn("教材原页",self.cmd("ask"))
            self.assertEqual(len(course.catalog(self.task())),5)
            self.assertIn("原页",self.cmd("next",expect=1))

    def test_task_sibling_catalog(self):
        self.entry()
        folder=self.tmp/"教材"
        folder.mkdir()
        self.pdf("教材/选择性必修2.pdf")
        with patch.dict(os.environ,NBCHEM_TEXTBOOKS=""):
            self.assertEqual(len(course.catalog(self.task())),1)

    def test_only_other_book_or_old_paper(self):
        self.entry()
        self.cmd("answer","--file",self.pdf("高三资料.pdf"),self.pdf("人教版选必1.pdf"))
        self.assertIn("全套",self.cmd("ask"))
        self.assertIn("不用重复",self.cmd("next",expect=3))

    def test_no_invented_page_and_no_wrong_volume(self):
        self.entry()
        file=self.pdf()
        self.register(file,EXCERPT,2,2)
        self.register(file,EXCERPT,2,55)
        self.register(file,"unrelated quote here",2)
        self.assertFalse(self.task().get(course.PAGES))
        other=self.pdf("另册.pdf",title="化学普通高中教科书选择性必修1人民教育出版社")
        self.register(other)
        self.dump(course.SHEET,{"逐点核对":[self.specimen()]})
        self.assertIn("选择性必修2",course.pending(self.task()))

    def test_wrong_edition(self):
        self.entry("高二苏教版选必二小测",教材="苏教版")
        self.assertIn("版本不符",self.register(expect=2))
        self.assertFalse(self.task().get(course.PAGES))

    def test_conflicting_cover(self):
        self.entry()
        self.register(self.pdf(),EXCERPT,2,1,"--book","人教版选择性必修3")

    def test_repeat_is_idempotent(self):
        self.entry()
        file=self.pdf()
        self.register(file)
        self.register(file)
        self.assertEqual(list(self.task()[course.PAGES]),["T1"])
        self.assertNotIn(str(self.tmp),str(self.task()[course.PAGES]))

    def test_scan_requires_visible_detail_then_manual(self):
        from PIL import Image,ImageDraw
        self.entry()
        pic=self.tmp/"原页.png"
        im=Image.new("RGB",(400,120),"white")
        ImageDraw.Draw(im).text((15,25),EXCERPT,fill="black")
        im.save(pic)
        opts=("--book","人教版选必2")
        self.register(pic,EXCERPT,2,1,*opts)
        self.register(pic,EXCERPT,0,1,*opts,"--figure","页面上缘是一行英文测试短句")
        self.dump(course.SHEET,{"逐点核对":[self.specimen()]})
        path=self.folder/"试题.md"
        path.write_text(PAPER,encoding="utf-8")
        self.assertEqual(course.gate(self.task(),T.Doc(path))[0],gates.MAN)

    def test_book_quote_location_and_source_integrity(self):
        t,d=self.ready()
        self.assertEqual(course.gate(t,d)[0],gates.OK)
        self.assertIn(course.SHEET,report.files(t))
        t[course.PAGES]["T1"]["文件页"]=77
        with self.assertRaises(store.Stop): course.validate(t,d)

    def test_answer_or_teacher_text_cannot_support_topic(self):
        t,d=self.ready()
        for q in ("只写在教师卷的字","回答内容","别处的文字"):
            self.dump(course.SHEET,{"逐点核对":[self.specimen(q)]})
            with self.assertRaises(store.Stop): course.validate(t,d)

    def test_item_position_coverage(self):
        t,d=self.ready(paper=PAPER+"\n2．求相应的微粒数。")
        with self.assertRaisesRegex(store.Stop,"未落实教材依据"): course.validate(t,d)
        self.dump(course.SHEET,dict(逐点核对=[{**self.specimen(),"题位":{"1":"计算晶胞内的微粒数目","2":"求相应的微粒数"}}]))
        self.assertEqual(course.gate(t,d)[0],gates.OK)

    def test_placeholders_and_duplicate_reason(self):
        t,d=self.ready()
        for x in ([self.specimen(use="参照教材")],[self.specimen(base="待填教材中的基础内容")],
                  [self.specimen(),self.specimen()],[{**self.specimen(),"原页":["T22"]}]):
            self.dump(course.SHEET,{"逐点核对":x})
            with self.assertRaises(store.Stop): course.validate(t,d)

    def test_using_another_tasks_record_fails(self):
        t,d=self.ready()
        t["编号"]="新任务"
        with self.assertRaises(store.Stop): course.validate(t,d)

    def test_review_requires_relevant_quotation_and_judgment(self):
        t,d=self.ready()
        q="计算晶胞内的微粒数目"
        a="T1。教材支持=顶角处的微粒由多个晶胞共享。学生判断=根据所处位置确定本晶胞所占份额。"
        self.assertTrue(any(x[0]=="B1" for x in review.entries(t,d)))
        self.assertEqual([],course.check_review(t,"B1",a,[q]))
        for ans,word in [(a.replace("T1","T11"),q),(a,"另一道题的原句"),(a.split("学生判断")[0],q)]:
            self.assertTrue(course.check_review(t,"B1",ans,[word]))

    def test_changed_map_reopens_review(self):
        t,d=self.ready()
        pre=review.source(t,d)
        g=gates.finger(t,"教材")
        self.dump(course.SHEET,{"逐点核对":[self.specimen(use="运用均摊关系求所属晶胞内的原子数")]})
        self.assertNotEqual(review.source(t,d),pre)
        self.assertNotEqual(gates.finger(t,"教材"),g)

    def test_no_sidecar_as_source(self):
        self.entry()
        p=self.pdf()
        p.with_suffix(".ocr.json").write_text(json.dumps(["an invented quotation", "not the book"]),encoding="utf-8")
        self.register(p,"an invented quotation",2)

    def test_prior_exercise_not_new_assignment(self):
        for raw in ("采用上次作业的版式，出期中卷","上次布置了作业，这次出高三联考","不用作课堂练习，改为期末卷"):
            use=intake.read(raw,[])[1].get("用途","")
            t=dict(任务="组卷",原话=raw,需求={"用途":use})
            self.assertFalse(course.required(t),(raw,use))
        t=dict(任务="组卷",原话="用去年的期中卷出一份随堂练习",需求={"用途":"期中考试、课堂练习"})
        self.assertTrue(course.required(t))

    def test_real_chemistry_not_a_placeholder(self):
        self.assertTrue(course._note("计算原子占位和每个晶胞平均分得的份额"))
        self.assertTrue(course._note("用待定系数法重新核对化学计量数"))
        self.assertFalse(course._note("待填写教材中对应的原句"))

    def test_wrong_design_title(self):
        t,d=self.ready()
        self.dump("设计.json",dict(教材落点="人教版选必3 第三章第五节"))
        with self.assertRaisesRegex(store.Stop,"尚未核过"): course.validate(t,d)
        self.dump("设计.json",dict(教材落点="苏教版选必2 第二章"))
        with self.assertRaisesRegex(store.Stop,"版本"): course.validate(t,d)

    def test_partial_book_before_entire_set(self):
        self.entry()
        self.cmd("answer","--file",self.pdf("人教版选必3.pdf"))
        self.assertIn("不用重发",self.cmd("ask"))
        self.assertIn("选择性必修2",self.cmd("next",expect=3))
        self.cmd("answer","--file",self.pdf())
        self.assertNotIn("全套",self.cmd("ask"))

    def test_trigger_semantic_fields_with_no_purpose_quote(self):
        self.start("高二，化学小练习，做成两页。",dict(任务="命题",年级="高二",范围="选必二",用途="课后练习"),"--auto")
        self.assertIn("全套",self.cmd("ask"))
        self.assertIn("全套",self.cmd("next",expect=3))

    def test_no_guess_before_teacher_sets_purpose(self):
        self.start("帮我出几道化学题。")
        self.assertFalse(course.required(self.task()))
        self.assertNotIn("教材原页",self.cmd("ask"))
        self.assertTrue(course.required({"任务":"命题","原话":"帮我出一份小测。","状态":"待回答","需求":{}}))
