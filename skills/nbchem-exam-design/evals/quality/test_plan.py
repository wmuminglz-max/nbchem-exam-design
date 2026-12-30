"""模型先读，程序只核客观约束。测试材料不包含模型的运行结果。"""
from contextlib import ExitStack
from unittest.mock import patch
import json
from helpers import Local
import nb,intake
from nbflow import allocation, intent, needs, fusion, store

WORDS="高二周练。第1—5题单选，每题3分，第6—8题填空，每题5分。先只看计划。"
DATA=dict(任务="组卷",年级="高二",范围="物质的量",用途="周练",组=[["单选","1—5",3],["填空","6—8",5]],暂停=True)


class Plan(Local):
    def test_no_legacy_first_read(self):
        with ExitStack() as stack:
            for obj,names in [(intake,("read","_context","_quantities","_classify","_set_counts","_section_parts","allocated_scores")),
                              (allocation,("legacy_spans","legacy_list"))]:
                for name in names: stack.enter_context(patch.object(obj,name,side_effect=AssertionError(name)))
            self.start(WORDS,DATA)
            t=self.task()
            self.assertEqual(t["需求"]["分值安排"],[3]*5+[5]*3)
            self.assertEqual(t["需求"]["总分"],30)
            self.assertEqual(t["需求"]["题量"],"8 题")
            self.assertIn("30",self.cmd("plan"))
            self.cmd("next",expect=3)
            self.assertFalse((self.folder/"设计.json").exists())

    def test_legacy_range(self):
        for text in ("第1—5题单选，第6—8题填空","第1题至第5题为单选，第6题至第8题为填空","第一到第五题单选，第六到第八题填空",
                     "单选第1—5题，填空第6—8题","第1—5题单选，第6—7题填空，第8题填空"):
            with self.subTest(text=text):
                F=intake.analyse("请组卷。"+text)["已说清"]
                self.assertEqual(F["题量"],"8 题")
                self.assertEqual([g["类型"] for g in intent.positions(F["题型分组"])],["单选"]*5+["大题"]*3)

    def test_gaps_and_overlap(self):
        for raw in ("第1—3题单选，第3—4题填空","第1—3题单选，第5题实验题","第六到第三题单选"):
            with self.subTest(raw=raw),self.assertRaises(store.Stop):
                intake.analyse("请组卷。"+raw)
        for ranges in (("1—3","3—6"),("1—3","5—8"),("2—3","4—7")):
            with self.subTest(ranges=ranges),self.assertRaises(store.Stop):
                allocation.compact(dict(组=[["填空",ranges[0]],["单选",ranges[1]]]))

    def test_ordered_positions(self):
        data=dict(任务="组卷",组=[["单选",3,2],["实验",1,8],["单选",2,3]])
        self.start("高二周练，先3道单选每题2分，1道实验题8分，再2道单选每题3分。",data)
        t=self.task()
        nb.scaffold(t,"设计")
        doc=store.load_json(t.path("设计.json"))
        self.assertEqual([x["分值"] for x in doc["题"]],[2,2,2,8,3,3])
        self.assertEqual([x["类型"] for x in doc["题"]],["选择"]*3+["大题","选择","选择"])
        self.assertEqual(intent.design_issues(t),[])
        doc["题"][3],doc["题"][5]=doc["题"][5],doc["题"][3]
        store.write_json(t.path("设计.json"),doc)
        self.assertTrue(intent.design_issues(t))

    def test_structure_conflicts(self):
        for txt,info in (
            (WORDS,dict(组=[["单选",5,3],["填空",8,5]])),
            (WORDS,dict(题量=8)),
            (WORDS,dict(年级="高二")),
            (WORDS,dict(组=[["单选",5,5],["填空",3,3]])),
            ("共10题，其中6道单选，4道填空。",dict(组=[["单选",7],["填空",3]])),
            ("共10题，其中6道单选，4道填空。",dict(组=[["单选",6],["计算",4]])),
            ("出4道单选，每题3分。",dict(组=[["单选",4]])),
            ("请组卷共三题，一律按要求，总分12分。",dict(题量=4,每题=3)),
            ("2道单选，每题3分，2道填空，每题4分，总分13分。",dict(组=[["单选",2,3],["填空",2,4]])),
            ("不要分配分值，出两道单选。",dict(组=[["单选",2,4]])),
            ("高二，出两道题。",dict(组=[["单选",True]])),
            ("第1—2题单选，第3题实验题。",dict(组=[["单选",3]]))):
            with self.subTest(txt=txt,info=info),self.assertRaises(store.Stop):
                intake.analyse(txt,intent=dict(任务="组卷",**info))

    def test_no_guessing_score(self):
        self.start("高二。给我出10道题，6道单选，4道填空。",dict(任务="组卷",组=[["单选",6,3],["填空",4,4]]))
        t=self.task()
        self.assertEqual(t["需求"]["配分来源"],"模型建议")
        self.assertFalse(any(c["类"] in ("总分","单题分值","每题分值") for c in t["约束"]))

    def test_named_correction(self):
        raw="高二，共8题，总分24分，不配图。"
        self.start(raw,dict(任务="组卷",题量=8,每题=3,总分=24))
        reply="题量改成6题，满分改为18分。"
        self.cmd("answer",reply,"--intent",'{"题量":6,"总分":18}')
        t=self.task()
        self.assertEqual(t["原话"],raw)
        self.assertEqual(t["教师补述"],[reply])
        self.assertEqual(t["需求"]["配图"],"不配图")
        self.assertEqual(t["需求"]["分值安排"],[3]*6)
        self.assertEqual([c["值"] for c in t["约束"] if c["类"]=="总分"],[18])

    def test_replaced_groups(self):
        self.start("高二，原电池。共6题，4道单选，2道填空。",dict(任务="组卷",组=[["单选",4],["填空",2]]))
        self.cmd("answer","题量改为8题，6道单选，2道填空。","--intent",'{"组":[["单选",6],["填空",2]]}')
        self.assertEqual(self.task()["需求"]["题量"],"8 题")

    def test_without_supplied_authority(self):
        for words in ("不要改成6题","如果改成6题","是否改成6题","改成6题吗？"):
            data=dict(任务="组卷",题量=6,依据={"题量":"改成6题"})
            with self.subTest(words=words),self.assertRaises(store.Stop):
                intake.analyse("共八题。"+words,intent=data)
        for txt,info in (("只审不改",dict(任务="命题")),("只排版，保留内容",dict(任务="命题")),
                         ("请给三案，等我选",dict(任务="命题",选案="系统比选")),
                         ("不用联网。",dict(任务="命题",文献方式="代检索"))):
            with self.subTest(txt=txt),self.assertRaises(store.Stop):
                intake.analyse(txt,intent=info)

    def test_add_and_retract_one_location(self):
        self.start("高二组卷，共2题。第1题融合有机结构和氢键。",dict(任务="组卷",组=[["单选",2]]))
        self.cmd("add","第2题融合化学平衡和实验数据。","--intent",'{"融合题位":{"2":["化学平衡","实验数据"]}}')
        t=self.task();need=t['需求']
        self.assertEqual(set(fusion.required(t,'1')),{"有机结构","分子间作用力"})
        self.assertEqual(set(fusion.required(t,'2')),{"化学平衡","实验数据"})
        rows=[c for c in t['约束'] if c['类']=='融合']
        self.assertEqual(len(rows),2)
        for c in rows:self.assertEqual(needs._one(t,c,None,need,None)[0],"通过")
        self.cmd("drop",rows[-1]['编号'],"--why","老师撤回第二题的融合要求")
        self.assertEqual(self.task()["需求"]["融合题位"],{"1":["有机结构","分子间作用力"]})

    def test_complete_reply_updates_count_and_quote(self):
        self.start("高二，共6题。4道单选，2道填空。总分18分。",dict(任务="组卷",题量=6,组=[["单选",4,3],["填空",2,3]],总分=18,依据={"题量":"共6题","总分":"总分18分"}))
        self.cmd("answer","题量改为8题，6道单选每题3分，2道填空每题4分。满分改为26分。","--intent",'{"组":[["单选",6,3],["填空",2,4]]}')
        t=self.task()
        self.assertEqual(t["需求"]["题量"],"8 题")
        self.assertEqual(t["需求"]["总分"],26)
        self.assertEqual(t["理解记录"][0]["记录"]["依据"]["总分"],"总分18分")
        self.assertEqual(t["需求理解"]["依据"],{})

    def test_only_count_does_not_imply_marks(self):
        self.start("高二，共6题。",dict(任务="组卷",题量=6,每题=3))
        t=self.task()
        self.assertEqual(t['需求']['配分来源'],'模型建议')
        self.assertFalse(any(c["类"] in ("总分","单题分值","每题分值") for c in t["约束"]))
        with self.assertRaises(store.Stop):
            intake.analyse("共6题，暂时不要配分值，不给分。",intent=dict(任务="组卷",题量=6,每题=3))

    def test_added_unlisted_item(self):
        for raw,info in (("请出6道单选，4道填空。",dict(组=[["单选",7],["填空",4]])),
                         ("请出4道单选。",dict(题量=5)),
                         ("请出4道单选。",dict(题量=4,题型="多选"))):
            with self.subTest(raw=raw),self.assertRaises(store.Stop):
                intake.analyse(raw,intent=dict(任务="组卷",**info))
        res=intake.analyse("共12题，其中6道单选，4道填空，其余不限。",intent=dict(任务="组卷",组=[["单选",6],["填空",4],["计算",2]]))
        self.assertEqual(res["已说清"]["题量"],"12 题")

    def test_delivery_and_reviewer_are_not_chemistry_quotes(self):
        quote="交学生和教师两版 Word、PDF。"
        who="用同一会话如实复核。"
        self.start("高二，共2题。"+quote+who,dict(任务="组卷",组=[["单选",2]],补充要求=[quote,who]))
        t=self.task()
        c=t["约束"]
        self.assertEqual({x["值"] for x in c if x["类"]=="交付"},{"Word","PDF","学生版教师版分开"})
        self.assertEqual([x["值"] for x in c if x["类"]=="复核方式"],["同一会话"])
        self.assertFalse(any(x["类"]=="其他" for x in c))
        self.assertFalse(needs.delivery_formats(quote+"解析中请逐项画出分子结构。"))
        files=["成品/"+a+b for a in ("学生版","教师版") for b in (".docx",".pdf")]
        for x in [u for u in c if u["类"]=="交付"]+[dict(类="其他",值=quote,核法="引文")]:
            self.assertEqual(needs._one(t,x,None,t["需求"],{"成品":files})[0],"通过")
            if x["值"] in ("PDF",quote):
                self.assertNotEqual(needs._one(t,x,None,t["需求"],{"成品":files[:-1]})[0],"通过")

    def test_other_class_example(self):
        s='“做5道单选题”是隔壁班的安排。我这里要6道单选和4道填空。'
        for document in (dict(任务='组卷',组=[['单选',6],['填空',4]]),None):
            ans=intake.analyse(s,intent=document)['已说清']
            self.assertEqual(ans['题量'],'10 题')
        with self.assertRaises(store.Stop):
            intake.analyse(s,intent=dict(任务='组卷',组=[['单选',5],['填空',4]]))

    def test_quoted_binding_request(self):
        for text in ('请按“6道单选、4道填空”执行。','沿用上次的安排“6道单选、4道填空”。','“6道单选、4道填空”是隔壁班的安排，本班也照做。'):
            with self.subTest(text=text),self.assertRaises(store.Stop):
                intake.analyse(text,intent=dict(任务='组卷',组=[['单选',5],['填空',5]]))
        self.assertEqual(len(allocation.without_examples('“3题”只是示例。')),len('“3题”只是示例。'))
