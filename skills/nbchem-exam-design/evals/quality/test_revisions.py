"""口头改分组的真、假更正，以及只交计划的多轮路径。"""
import json
from helpers import Local,store
import intake
from nbflow import allocation,intent

W="高二有机化学周练。"
OLD="5道单选和5道填空"
NEW="7道单选和3道填空"
RATE="单选每题3分，填空每题5分。"
HOLD="这轮仅交计划。"
WORDS=W+"原计划出"+OLD+"，改成"+NEW+"。"+RATE+HOLD

def group(m=7,n=3):
    return [["单选",m,3],["填空",n,5]]

def data(m=7,n=3):
    return dict(任务="组卷",组=group(m,n),暂停=True)

class Revision(Local):
    def check_plan(self,f,m=7,n=3):
        self.assertEqual(f["题量"],str(m+n)+" 题")
        self.assertEqual(f["总分"],m*3+n*5)
        self.assertEqual(f["分值安排"],[3]*m+[5]*n)
        self.assertEqual([(g["类型"],g["数量"]) for g in f["题型分组"]],[("单选",m),("大题",n)])
        self.assertEqual(f["阶段"],"仅计划")

    def test_original(self):
        self.start(WORDS,data(),"--host","WorkBuddy")
        t=self.task()
        self.check_plan(t["需求"])
        self.assertEqual(t["原话"],WORDS)
        self.assertEqual([c["值"] for c in t["约束"] if c["类"]=="总分"],[36])
        self.assertEqual([c["值"] for c in t["约束"] if c["类"]=="单题分值"],[3]*7+[5]*3)
        self.assertIn("36",self.cmd("plan"))
        self.cmd("next",expect=3)
        self.assertFalse((self.folder/"设计.json").exists())

    def test_one_message(self):
        for raw in [WORDS, W+"先说5道单选、5道填空，随后改成7道单选、3道填空。"+RATE+HOLD,
             W+"原定五道单选，五道填空。现在改为七道单选和三道填空。"+RATE+HOLD,
             W+"单选5道，填空5道，最后调整为单选7道、填空3道。"+RATE+HOLD,
             W+OLD+"。"+RATE+"\n改为"+NEW+"。"+HOLD,
             W+OLD+"，改成6道单选、4道填空，再改成"+NEW+"。"+RATE+HOLD,
             W+"一共10题。"+OLD+"，单选改成7道，填空改成3道。"+RATE+HOLD,
             W+"5道单选每题3分和5道填空每题5分。改成"+NEW+"。"+HOLD,
             W+OLD+"。单选改成7道，填空也改为3道。"+RATE+HOLD]:
            for mode in (data(),None):
                with self.subTest(raw=raw,structured=bool(mode)):
                    x=intake.analyse(raw,intent=mode)
                    self.check_plan(x["已说清"])
                    self.assertNotEqual(x["任务"],"改题")

    def test_partial(self):
        for edit,m,n in [("填空改为3道",5,3),("单选调整为7道",7,5),("只把单选改为七道，填空不变",7,5),("改成3道填空，单选不动",5,3)]:
            s=W+OLD+"。"+edit+"。"+RATE+HOLD
            with self.subTest(s=s):
                self.check_plan(intake.analyse(s,intent=data(m,n))["已说清"],m,n)
                with self.assertRaises(store.Stop): intake.analyse(s,intent=data(5,5))

    def test_ignore_proposals(self):
        for change in ["不要改成"+NEW,"如果改成"+NEW+"呢？","改成"+NEW+"吗？","能否改为"+NEW+"？","别调整为"+NEW,"例如改成"+NEW,"不想改成"+NEW]:
            s=W+OLD+"。"+change+"。"+RATE+HOLD
            with self.subTest(s=s):
                self.check_plan(intake.analyse(s,intent=data(5,5))["已说清"],5,5)
                with self.assertRaises(store.Stop): intake.analyse(s,intent=data())

    def test_keep_constraints(self):
        for d in (data(5,5),data(7,2),data(8,3),data(12,8),dict(任务="组卷",组=group()[::-1]),
                  dict(任务="组卷",组=[["单选",7,4],["填空",3,5]]),dict(任务="组卷",题量=10),
                  dict(任务="组卷",组=[["单选",7,3],["实验",3,5]])):
            with self.subTest(d=d),self.assertRaises(store.Stop):
                intake.analyse(WORDS,intent=d)
        for constraint in ("满分40分。","共11题。","只审不改。"):
            with self.subTest(s=constraint),self.assertRaises(store.Stop):
                intake.analyse(constraint+WORDS,intent=data())
        self.assertEqual(intake.analyse("不配图。"+WORDS,intent=data())["已说清"]["配图"],"不配图")

    def test_repeat_is_not_correction(self):
        s=W+"3道单选每题2分，1道实验题每题8分，再加2道单选每题3分。"
        d=dict(任务="组卷",组=[["单选",3,2],["实验",1,8],["单选",2,3]])
        f=intake.analyse(s,intent=d)["已说清"]
        self.assertEqual(f["分值安排"],[2,2,2,8,3,3])
        with self.assertRaises(store.Stop): intake.analyse(s,intent=dict(任务="组卷",组=d["组"][1:]))

    def test_answer(self):
        old=W+OLD+"。"+RATE+"不配图。"+HOLD
        self.start(old,{**data(5,5),"题量":10,"总分":40})
        new="改成"+NEW+"。"
        self.cmd("answer",new,"--intent",json.dumps({"组":group()},ensure_ascii=False))
        t=self.task()
        self.check_plan(t["需求"])
        self.assertEqual((t["原话"],t["教师补述"]),(old,[new]))
        self.assertEqual(t["需求"]["配图"],"不配图")
        self.assertEqual([c["值"] for c in t["约束"] if c["类"]=="总分"],[36])
        before=self.snap()
        self.cmd("answer","别改成"+OLD,"--intent",json.dumps({"组":group(5,5)},ensure_ascii=False),expect=2)
        self.assertEqual(self.snap(),before)

    def test_explicit_total_is_binding(self):
        self.start(W+OLD+"。"+RATE+"总分40分。"+HOLD,{**data(5,5),"题量":10,"总分":40})
        before=self.snap()
        self.cmd("answer","改成"+NEW,"--intent",json.dumps({"组":group()},ensure_ascii=False),expect=2)
        self.assertEqual(before,self.snap())
        self.cmd("answer","改成"+NEW+"，总分改为36分。","--intent",json.dumps({"组":group()},ensure_ascii=False))
        self.check_plan(self.task()["需求"])

    def test_group_reference(self):
        new="现在不照前面的数字了。就用"+NEW
        raw=W+OLD+"。"+new+"。"+RATE+HOLD
        d=data()
        d["依据"]={"题型分组":new}
        self.check_plan(intake.analyse(raw,intent=d)["已说清"])
        for phrase in ("不要采用"+NEW,"再出"+NEW,"就用"+NEW+"可以吗？","如果采用"+NEW,"仅供参考，采用"+NEW):
            bad=W+OLD+"。"+phrase+"。"+RATE+HOLD
            with self.subTest(phrase=phrase),self.assertRaises(store.Stop):
                intake.analyse(bad,intent={**data(),"依据":{"题型分组":phrase}})
        with self.assertRaises(store.Stop):
            intake.analyse(WORDS,intent={**data(),"依据":{"题型分组":OLD}})

    def test_partial_delta_only_with_retention(self):
        self.start(W+OLD+"。"+RATE+HOLD,{**data(5,5),"题量":10,"总分":40,"依据":{"题型分组":OLD}})
        before=self.snap()
        self.cmd("answer","改成"+NEW,"--intent",'{"组":[["单选",7]]}',expect=2)
        self.assertEqual(before,self.snap())
        self.cmd("answer","单选改成7道，填空保留，分值不变。","--intent",'{"组":[["单选",7]]}')
        self.check_plan(self.task()["需求"],7,5)
        self.assertNotIn("题型分组",self.task()["需求理解"]["依据"])

    def test_structured_changes(self):
        for phrase in ("改成7+3","改为七加三","单选从五道改到七道，填空由五道减到三道",
                       "单选加2题，填空减2题","单选改为原来的1.4倍，填空减少两道",
                       "最终以"+NEW+"为准","改成"+NEW+"。不要改回"+OLD):
            s=W+OLD+"。"+phrase+"。"+RATE+HOLD
            with self.subTest(s=s):
                self.check_plan(intake.analyse(s,intent=data())["已说清"])
                with self.assertRaises(store.Stop): intake.analyse(s,intent=data(5,5))
        for change in ("单选从四道改到七道，填空由五道减到三道","单选改为原来的1.5倍，填空减少两道"):
            with self.assertRaises(store.Stop): intake.analyse(W+OLD+"。"+change+"。"+RATE+HOLD,intent=data())

    def test_replaced_ranges(self):
        s=W+"第1—5题单选，第6—10题填空，改成第1—7题单选，第8—10题填空。"+RATE+HOLD
        self.check_plan(intake.analyse(s,intent=data())["已说清"])
        with self.assertRaises(store.Stop): intake.analyse(s,intent=data(5,5))

    def test_two_part_arithmetic(self):
        for raw,m,n in (("单选6×3分，填空3×5分",6,3),
                        ("做12题。单选和填空各一半，按此顺序。前者每题3分，后者每题5分",6,6),
                        ("头六道题各3分，均为单选。余下四题是填空，各占5分",6,4),
                        ("一共十二题，前八道是单选，每题3分，后面全部是填空，每题5分",8,4),
                        ("十二道题，填空在后，共三道，其余都是单选。每道单选3分，填空各5分",9,3)):
            s=W+raw+"。"+HOLD
            for mode in (data(m,n),None):
                with self.subTest(s=s,mode=mode):
                    self.check_plan(intake.analyse(s,intent=mode)["已说清"],m,n)
            for g in (group(m,n)[::-1],[["单选",m,4],["填空",n,5]],group(m-1,n)):
                with self.subTest(raw=raw,g=g),self.assertRaises(store.Stop):
                    intake.analyse(s,intent=dict(任务="组卷",组=g))

    def test_plain_answer_in_compatibility_mode(self):
        self.start(W+OLD+"。"+RATE+"不配图。"+HOLD)
        self.cmd("answer","随后改成7道单选、3道填空。")
        self.check_plan(self.task()["需求"])
        self.assertEqual(self.task()["需求"]["配图"],"不配图")
        self.assertEqual(self.task()["教师补述"],["随后改成7道单选、3道填空。"])
        self.cmd("next",expect=3)
        self.assertFalse((self.folder/"设计.json").exists())

    def test_plain_correction_after_intent(self):
        self.start(W+OLD+"。"+RATE+HOLD,{**data(5,5),"题量":10,"总分":40})
        self.cmd("answer","改成"+NEW)
        self.check_plan(self.task()["需求"])
        before=self.snap()
        for aside in ("是否改成"+OLD+"？","不改成"+OLD,"改成"+OLD+"可以吗？","改成"+OLD+"，比如这样。"):
            with self.subTest(aside=aside):
                self.cmd("answer",aside,expect=2)
                self.assertEqual(before,self.snap())
        self.cmd("answer","现在改回"+OLD)
        self.check_plan(self.task()["需求"],5,5)

    def test_no_implicit_points_or_double_count(self):
        for phrase in ("老师先说5道单选、5道填空，随后改成7道单选、3道填空。",
                       "单选和填空原本各5题，现在改为7道单选题加3道填空题。",
                       OLD+"，现在不要按之前的数量了，我要"+NEW+"。",
                       OLD+"。别再按这个数量了。用"+NEW+"。"):
            for info in (None,{"任务":"组卷","组":[["单选",7],["填空",3]]}):
                with self.subTest(raw=phrase,intent=info is not None):
                    f=intake.analyse(phrase,intent=info)["已说清"]
                    self.assertEqual(f["题量"],"10 题")
                    self.assertEqual([x["数量"] for x in f["题型分组"]],[7,3])
                    self.assertNotIn("总分",f)
                    self.assertNotIn("排除",f)

    def test_same_totals_across_entries(self):
        for info in (data(),None):
            for required in ("满分40分","总分必须40分","总分固定为40分","总分必须为40分","题量定为11题","共11题"):
                with self.subTest(required=required,structured=info is not None),self.assertRaises(store.Stop):
                    intake.analyse(required+"。"+WORDS,intent=info)
            self.check_plan(intake.analyse("总分必须为36分。"+WORDS,intent=info)["已说清"])

    def test_plain_change_conflict_preserves_task(self):
        self.start(W+OLD+"。"+RATE+"总分必须为40分。"+HOLD)
        before=self.snap()
        self.cmd("answer","改成"+NEW,expect=2)
        self.assertEqual(before,self.snap())
