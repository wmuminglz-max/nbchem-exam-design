"""新旧权限、提示边界、显式选案与反例复测。"""
import copy
from pathlib import Path
from unittest.mock import patch
import replay
from support import Trial,put,cli
from test_requirements import PAPER,REV,NEW,KEY
from nbflow import adapt,calibration,probe,store,gates,workshop,approval,change,micro,reasoning
from nbflow.store import Stop
import nb,intake,check_signals

CARD={
    "目标":"根据稀释与定容提供的条件判断数量关系，解释各项偏差的原因。",
    "教材落点":"人教版必修第一册第二章第三节 物质的量",
    "三案":[{"给什么":"定容条件","建立什么关系":"定容前后氯离子数不变，体积成为五倍","得到什么":"稀释倍数"},
           {"给什么":"两组操作记录","建立什么关系":"利用对照排除温度因素，辨认自变量","得到什么":"可比组"},
           {"给什么":"计算草稿","建立什么关系":"由单位倒推量纲不一致的位置","得到什么":"正确算式"}],
    "选":1,"理由":"第一案直接考查数量关系，后两案偏重实验控制或查错。","选定":"",
    "题":[{"题号":"1","类型":"选择","分值":3,"考点":"稀释倍数","关键一步":"定容前后氯离子的物质的量不变","级别":2,
         "误区":{"A":"离子均分浓度","B":"正确","C":"加入量代入体积","D":"颠倒稀释比"},"用到":[]}],"已知":[],"图":[]}


class Controls(Trial):
    def test_named_addition_requires_positive_authorization(self):
        t=self.new("改题")
        t["约束"]=[{"类":"只改","值":"1B项"}]
        put(self.base/"原稿.txt",PAPER)
        put(self.base/"改动.json",[{"位置":"1B项","原来":"氧气能","现在":"氧气不能","原因":"修正原题两项都正确的问题"}])
        d=self.doc(REV+NEW+KEY)
        for phrase in ("另写第2题","另编第2题","加编第二题","再编一道题","新编第2题","第2题请原创"):
            t["原话"]="高三，只改第一题的B项。"+phrase
            self.assertTrue(calibration.needed(t),phrase)
            self.assertFalse(change.gate(t,d,{})[0],phrase)
        for phrase in ("不要新增第2题","不用新编第二题","禁止再出1题","不允许新增第2题","不能另写第2题","不必新增第2题","无须另出一道题","请别擅自新增第2题","禁止自行另写第2题","无需再编一道题"):
            t["原话"]="高三，只改第一题的B项。"+phrase
            self.assertTrue(change.gate(t,d,{})[0],phrase)
            self.assertFalse(calibration.needed(t),phrase)
            self.assertEqual(intake.analyse(t["原话"],["原稿.txt"])["任务"],"改题",phrase)
        t["原话"]="只改第1题的B项，另写第3题"
        self.assertTrue(change.gate(t,d,{})[0])

    def test_form_and_plan_by_scope(self):
        t=self.new("改题")
        for raw in ("原题只改B","按原要求修正错别字","不提高难度","不要重构"):
            t["原话"]=raw
            self.assertNotIn("短测",gates.plan(t))
            self.assertNotIn("设计",nb.flow(t))
        t["原话"]="按实际学习范围重构为更难的变式"
        self.assertEqual(gates.plan(t)[:4],["短测","设计","试作","改动"])
        self.assertEqual(nb.flow(t)[:2],["设计","改稿"])
        put(self.base/"设计.json",CARD)
        self.assertEqual(workshop.rounds(t)[0][0],"B")

    def solved(self,t):
        a=self.base/calibration.paths(t[calibration.NAME],"首答")
        b=self.base/calibration.paths(t[calibration.NAME],"变式")
        put(t.path(probe.FORMFILE),replay.tool(Path(t.path(probe.QUESTION)).read_text(encoding="utf-8"),"看不了"))
        replay.fill(a)
        calibration.advance(t)
        replay.fill(b,a)
        self.assertFalse(calibration.advance(t))
        t.save()

    def test_teacher_requests_selection(self):
        t=self.start("高三校本周练，出一道物质的量浓度单选，3分，先给我看方案，等我选好再继续，不配图。")
        self.assertFalse(t["要问"])
        self.assertEqual(t["需求"]["范围"],"物质的量浓度")
        self.assertTrue(approval.scheme(t))
        # 本例验证校本周练的选案权限。临时教材页只模拟接口，不装入教材原文。
        try: import pymupdf as fitz
        except ImportError: import fitz
        path=self.root/"测试教材.pdf"
        with fitz.open() as stub:
            pg=stub.new_page()
            pg.insert_text((55,65),"Test fixture only. Dilution conserves the amount of solute.")
            stub.save(path)
        code,msg=self.cmd("textbook","--file",path,"--pdf-page","1","--book","人教版必修1",
                          "--location","第二章第三节","--quote","Dilution conserves the amount of solute")
        self.assertEqual(code,0,msg)
        put(self.base/"教材依据.json",{"逐点核对":[{"考点":"稀释","原页":["T1"],"教材讲到":"加水稀释时溶质的物质的量不变",
            "题中落实":"由定容前后体积变化判断浓度比","题位":{}}]})
        t=self.get()
        calibration.advance(t)
        self.solved(t)
        self.assertEqual(self.cmd("next")[0],1)
        put(self.base/"设计.json",CARD)
        code,out=self.cmd("next")
        self.assertEqual(code,3,out)
        self.assertFalse((self.base/"试题.md").exists())
        self.assertFalse(list((self.base/"逐题").glob("*-试作-*")))
        self.assertNotEqual(self.cmd("select",1,"--quote","建议先看看")[0],0)
        self.assertEqual(self.cmd("select",1,"--quote","选第一案")[0],1)
        self.assertTrue(approval.selected(self.get()))
        self.assertEqual(self.cmd("next")[0],1)
        self.assertTrue(list((self.base/"逐题").glob("*-试作-*")))
        self.assertFalse(self.get().get("审定历史"))

    def test_missed_counterexample_never_replaces_original(self):
        seed=next(str(i) for i in range(400) if micro.generate(str(i))[2]["⑥"][0]["采信"]=="否")
        t=self.new()
        with patch.object(calibration.secrets,"token_hex",side_effect=["f15ea19b1a",seed]):
            calibration.start(t)
        calibration.advance(t)
        a=self.base/calibration.paths(t[calibration.NAME],"首答")
        b=self.base/calibration.paths(t[calibration.NAME],"变式")
        put(t.path(probe.FORMFILE),replay.tool(Path(t.path(probe.QUESTION)).read_text(encoding="utf-8"),"看不了"))
        replay.fill(a)
        answer=store.load_json(a)
        answer["题目"]["⑥"]["回答"]["采信"]="是"
        put(a,answer)
        calibration.advance(t)
        replay.fill(b,a)
        calibration.advance(t)
        old=copy.deepcopy(t[calibration.NAME])
        self.assertTrue(old["分项"]["⑥"]["漏检"])
        self.assertTrue(old["分项"]["⑥"]["反例"])
        self.assertTrue(calibration.requires_independent(t))
        calibration.change(t,"反例复测","模拟反例漏检后的专项考查")
        new=t["反例复测"]
        a2=self.base/calibration.paths(new,"首答")
        b2=self.base/calibration.paths(new,"变式")
        self.assertNotEqual(store.load_json(a)["题目"]["⑥"]["材料"],store.load_json(a2)["题目"]["⑥"]["材料"])
        self.assertNotEqual(calibration.gate(t)[0],"通过")
        replay.fill(a2)
        calibration.retest(t)
        replay.fill(b2,a2)
        calibration.retest(t)
        self.assertEqual(calibration.gate(t)[0],"通过")
        self.assertEqual(new["建议"]["已得"],4)
        self.assertEqual(old,t[calibration.NAME])
        self.assertTrue(calibration.requires_independent(t))
        self.assertRaises(Stop,calibration.change,t,"反例复测","模拟重复复测不能提档")
        put(a2,store.load_json(a))
        self.assertEqual(calibration.gate(t)[0],"已失效")

    def test_control_pairs(self):
        data=check_signals.measure()
        self.assertEqual(len(data["逐题"]),40)
        for name,summary in data["合成对照"].items():
            self.assertEqual((summary["检出"],summary["对照提示"]),(5,0),name)
        self.assertTrue(all(hit["证据"] and hit["建议"] for row in data["逐题"] for hit in row["线索"]))
    def test_simple_response_or_wrong_object(self):
        for accept in ("B","２","第二案","采用方案2"):
            self.assertEqual(approval.chosen(accept),2,accept)
        for reject in ("选2套题","只选2个","第1题选2","第3题选A，别改B"):
            self.assertIsNone(approval.chosen(reject),reject)

class LocalBuild(Trial):
    def test_default_no_release_requests_or_cache(self):
        import os
        from nbflow import updates
        directory=self.root/"偏好"
        with patch.dict(os.environ,{"NBCHEM_UPDATE_CHECK":"","NBCHEM_OFFLINE":""}),patch.object(updates,"folder",return_value=directory),patch.object(updates,"latest",return_value=(None,None)) as query:
            updates.automatic()
            self.assertEqual(updates.check()["status"],"off")
            query.assert_not_called()
            self.assertFalse(directory.exists())
            self.assertEqual(nb.main(["update","--on"]),0)
            updates.automatic()
            query.assert_called_once()
            self.assertEqual(nb.main(["update","--off"]),0)
            self.assertFalse(updates.opted_in(directory))
            with patch.dict(os.environ,{"NBCHEM_OFFLINE":"1"}):
                self.assertEqual(updates.check(manual=True)["status"],"off")
                query.assert_called_once()

    def test_offline_setup_does_not_install(self):
        import sys,os,setup_env
        with patch.dict(os.environ,{"NBCHEM_OFFLINE":"1"}),patch.object(sys,"argv",["setup_env.py"]),patch.object(setup_env,"check",return_value={"numpy":None}),patch.object(setup_env,"install") as pip:
            with patch("builtins.print"),self.assertRaisesRegex(SystemExit,"离线模式"):setup_env.main()
            pip.assert_not_called()
