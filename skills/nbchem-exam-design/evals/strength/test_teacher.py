"""教师决策与讲评均使用临时的模拟输入，不在实际任务中登记任何签发。"""
import json
from pathlib import Path
from support import Trial,put,cli
from nbflow import approval,adapt,calibration,blind,lecture,store,gates,report,workshop
from nbflow.store import Stop
import item_stats

CSV="""考号,1,2,3
01,A,C,B
02,A,C,B
03,A,C,B
04,A,A,B
05,A,A,B
06,A,A,D
07,B,C,C
08,C,A,D
09,D,A,C
10,A,A,C
"""
TEXT="""第2题有6人选A，4人选C。使用10份模拟作答，答案依次为A、C、B，每题3分。
满分9分，平均4.8分，整卷难度0.53。第1、2、3题的得分率分别为0.70、40%、0.50。
第2题区分度为0.80，高分组3人，低分组5人。"""

class Lecture(Trial):
    def make(self):
        return self.start("高三根据模拟作答数据写讲评稿","--task","讲评","--auto","--file",put(self.root/"学生答卷.csv",CSV))
    def test_wrong_or_missing_statistics(self):
        t=self.make()
        self.assertEqual(lecture.check(t,TEXT)[:2],([],[]))
        for wrong in (TEXT.replace("4.8","4.9"),TEXT.replace("40%","45%"),TEXT.replace("低分组5","低分组3"),TEXT.replace("0.80","1.00"),
                      TEXT.replace("高分组3人，低分组5人","高低分组各3人"),TEXT.replace("6人选A","5人选A"),TEXT.replace("10份","11份"),
                      TEXT.replace("0.53","0.5").replace("9分","10分"),TEXT.replace("0.70、",""),TEXT.replace("0.70","0.80")):
            self.assertTrue(lecture.check(t,wrong)[0],wrong)
        self.assertTrue(lecture.check(t,TEXT.replace("每题3分",""))[1])
        put(self.base/"计分.json",{"答案":"ACB","满分":[3,3,3]})
        self.assertEqual(lecture.check(t,TEXT.replace("每题3分",""))[:2],([],[]))
        self.assertTrue(lecture.check(t,TEXT.replace("A、C、B","A、D、B"))[0])
        put(self.base/"附件/学生答卷.csv",CSV.replace("01,A","01,B"))
        self.assertTrue(lecture.check(t,TEXT)[0])
    def test_aggregate_independence(self):
        f=put(self.root/"作答.csv",CSV)
        header,rows=item_stats.table(f)
        a=item_stats.summarize(header,rows,"ACB")
        self.assertEqual(a,item_stats.summarize(header,list(reversed(rows)),"ACB"))
        self.assertNotIn("考号",json.dumps(a,ensure_ascii=False))
        self.assertEqual((a["高分组"],a["低分组"]),(3,5))
        self.assertAlmostEqual(a["逐题"]["2"]["区分度"],.8)
        b=item_stats.summarize(header,[rows[0]]*4,"ACB")
        self.assertIsNone(b["逐题"]["1"]["区分度"])
        self.assertTrue(lecture.compare(b,"第1题区分度为0.00")[0])
        self.assertEqual(lecture.compare(b,"第1题得分率为100%")[0],[])
    def test_xlsx_and_empty_column(self):
        try: import openpyxl
        except ImportError: self.skipTest("本机没有 Excel 读取库")
        b=openpyxl.Workbook()
        b.active.append(["学号","1","2"])
        for i,first in enumerate(("A",None,"A",None)): b.active.append([i,first,"B"])
        path=self.root/"作答.xlsx"
        b.save(path)
        b.close()
        a=item_stats.summarize(*item_stats.table(path),key="AB")
        self.assertEqual(a["均分"],4.5)
        self.assertEqual(a["逐题"]["1"]["空答"],2)
    def test_no_measured_scores_without_data(self):
        t=self.new("讲评")
        self.assertTrue(lecture.check(t,"全班平均4.8分，整卷难度0.53。")[1])
        self.assertFalse(lecture.check(t,"举例说明区分度的计算，不报告实测结果。")[1])

class Teacher(Trial):
    def test_formal_boundary(self):
        t=self.new()
        for raw in ("全校期末卷","高二月考","正式用卷","模拟考","联考","期中考试","浙江选考模拟卷","校际统考"):
            t["原话"]=raw
            self.assertTrue(approval.formal(t),raw)
        for raw in ("单纯周练","期末复习作业","只是练习，不用于正式考试","非正式月考，仅作练习","仿月考题型出一道周练题","首轮用模拟数据","方案你定"):
            t["原话"]=raw
            self.assertFalse(approval.formal(t),raw)
        for task in ("审题","讲评","配图"):
            t.update(原话="复核联考题",任务=task)
            self.assertFalse(approval.formal(t))
    def test_explicit_selection(self):
        self.assertEqual(approval.chosen("第1题选方案2"),2)
        for good in ("采用方案二","选B","方案2","我确定第二案","我选第二案"):
            self.assertEqual(approval.chosen(good),2,good)
        for bad in ("不选方案二","方案你定","选项B","哪一案？","我选第一案还是第二案？","选1或2","选2吗","第1题选B","暂时选2","不确定用二还是三"):
            self.assertIsNone(approval.chosen(bad),bad)
        t=self.new()
        t["需求"]={"选案":"老师选定"}
        cases=[{"给什么":"材料"+v,"建立什么关系":"反应计量","得到什么":"有效比值"} for v in "甲乙丙"]
        f=put(self.base/"设计.json",{"目标":"给定变化量反推组成","三案":cases,"选":1,"题":[{"题号":1}]})
        self.assertFalse(approval.selected(t))
        self.assertRaises(Stop,approval.selection,t,1,"第1题选方案2")
        approval.selection(t,2,"采用第二案")
        self.assertTrue(approval.selected(t))
        design=store.load_json(f)
        design["题"].append({"题号":2})
        put(f,design)
        self.assertFalse(approval.selected(t))
    def test_consent_never_assumed(self):
        code="fe08adc98316af01"
        name="模拟审校员"
        approval.check_decision("采用",name,code,"同意采用这版。")
        approval.check_decision("保留草稿",name,code,"保留草稿")
        approval.check_decision("退回",name,code,"退回第3题，重做后再看")
        for quote in ("","你定","不采用","先不要采用","不同意采用","可以采用吗","如果修改了再采用","采用方案二","采用第1题","建议采用","昨晚拟采用","退回或采用","可以采用但是还要改B","采用本版 3333333333333333"):
            self.assertRaises(Stop,approval.check_decision,"采用",name,code,quote)
        self.assertRaises(Stop,approval.check_decision,"退回",name,code,"退回，今天5点再说")
        for by in ("","系统","模型A","待定","助手","codex","同一会话"):
            self.assertRaises(Stop,approval.check_decision,"采用",by,code,"同意采用")
    def test_label_and_damaged_history(self):
        t=self.new()
        t["原话"]="正式统考"
        self.assertIn("待教师",approval.label(t,"123",True))
        t["审定历史"]=[{"版本码":"123","决定":"采用","审校人":"模拟姓名"}]
        self.assertIn("已审定",approval.label(t,"123",True))
        self.assertIn("已失效",approval.label(t,"321",True))
        self.assertIn("不可签发",approval.label(t,"123",False))
        t["验收"]={"码":"123"}
        self.assertTrue(report.audit(t))
        t["审定历史"]=[None]
        self.assertTrue(report.audit(t))

class Dynamic(Trial):
    def test_downshift_changes_the_next_batch(self):
        t=self.new()
        t["命题短测"]={"批次":"教学测试","建议":{"起始":"A","各类":{"③":"A"}}}
        put(t.path("设计.json"),{"题":[{"题号":str(n),"类型":"选择","考点":"人物情境"} for n in range(1,5)]})
        self.assertIn("A 档",workshop.advance(t))
        old=t["试作"]["源"]
        for n in "12": self.assertTrue(adapt.record_item(t,"③",n,"第一次","可绕过","不用图即可定位正确项","教师"))
        self.assertFalse(adapt.validate_history(t))
        self.assertEqual(workshop.gate(t)[0],"未执行")
        self.assertIn("C 档",workshop.advance(t))
        self.assertNotEqual(old,t["试作"]["源"])
        self.assertEqual(len(t["试作"]["计划"]),12)
        t["逐题表现"][-1]["现档"]="S"
        self.assertTrue(adapt.validate_history(t))
    def test_recovery_not_retroactive(self):
        t=self.new()
        t["命题短测"]={"建议":{"起始":"A","各类":{"③":"C"}}}
        put(t.path("设计.json"),{"题":[{"题号":"1","类型":"选择","考点":"观察图示现象"}]})
        self.assertIn("C 档",workshop.advance(t))
        rec=t["试作"]
        for n in "123":
            adapt.record_item(t,"③",n,"试做首稿","","可由图中出现的沉淀识别物质","教师",True)
        self.assertEqual(adapt.effective(t,["③"]),"B")
        self.assertIn("C 档",workshop.advance(t))
        self.assertEqual(rec,t["试作"])
        put(t.path("设计.json"),{"题":[{"题号":"4","类型":"选择","考点":"观察新样品现象"}]})
        self.assertIn("B 档",workshop.advance(t))
