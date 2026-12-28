"""教师原话、三端识别、引导档及复用约束，均在临时目录运行。"""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
SCRIPTS=HERE.parents[1]/"scripts"
sys.path.insert(0,str(SCRIPTS))
import intake, nb
from nbflow import adapt, host, needs, store, probe, scope
from nbflow.text import Doc

CASES=json.loads((HERE/"intake.json").read_text(encoding="utf-8"))


class TestSpeech(unittest.TestCase):
    pass


def check_request(row):
    def tested(self):
        task, fields, *_=intake.read(row["原话"],[])
        self.assertEqual(row["任务"],task,row["原话"])
    return tested


for i,row in enumerate(CASES,1):
    setattr(TestSpeech,f"test_{i:02d}_{row['任务']}",check_request(row))


class TestDrawingRequests(unittest.TestCase):
    def test_set_of_apparatus_not_paper(self):
        for words in ("画一套蒸馏装置","请绘制一套回流装置","给我一套蒸馏装置图","生成一套过滤装置示意图",
                      "画一套装置，用来制取、洗涤和收集气体","不要给我出题，只画一套蒸馏装置",
                      "给第8题画一张滴定曲线图","画一套蒸馏装置，作为高二试卷插图","画出试卷第8题中的蒸馏装置",
                      "高一第三章，画一套抽滤装置","帮我画苯","画个烧杯","画出乙醇的键线式","把洗气瓶画出来"):
            with self.subTest(words=words):
                j=intake.analyse(words)
                self.assertEqual(j["任务"],"配图")
                self.assertTrue(j["可以开工"])
                self.assertFalse(j["要问"])
                self.assertEqual(j["已说清"]["画什么"],words)

    def test_papers_and_mixed_requests(self):
        for words,task in [("出一套含蒸馏装置图的试卷","组卷"),("请组一套带图的高三模拟卷","组卷"),
                           ("给我一套试题，带图","组卷"),("不要画图，给高二出一套题","组卷"),
                           ("绘制一套蒸馏装置，并出三道实验题","命题"),("先画一个烧杯，再出一道实验题","命题"),
                           ("出一道要求学生画出蒸馏装置的实验题","命题"),("审查这份试卷里的装置图","审题"),
                           ("只改第8题里的装置图","改题"),("给出这道题的解析，附示意图","解析"),
                           ("给我组一套卷，要画一套蒸馏装置","组卷"),("画一套蒸馏装置，给我出一套卷","组卷")]:
            with self.subTest(words=words):
                j=intake.analyse(words)
                self.assertEqual(j["任务"],task)
                self.assertNotIn("画什么",j["已说清"])
        self.assertTrue(intake.analyse("出一套含蒸馏装置图的试卷")["要问"])
        self.assertEqual(intake.analyse("画一套蒸馏装置",task="组卷")["任务"],"组卷")

    def test_drawing_context_is_not_a_second_deliverable(self):
        from nbflow import figures
        for text in ("蒸馏装置图","配图：蒸馏装置","请直接出图：一套蒸馏装置","给一道题配图，画一套蒸馏装置",
                     "画一套蒸馏装置，用于命题","画一套蒸馏装置，不要出题","给我画一套蒸馏装置，别出试卷",
                     "画一套蒸馏装置，不要图例","画一套蒸馏装置，不用问年级和卷型"):
            with self.subTest(text=text):
                job=intake.analyse(text)
                self.assertEqual((job["任务"],job["要问"]),("配图",[]))
                self.assertNotIn("排除",job["已说清"])
                self.assertEqual(figures.starter(intake.drawing_target(text))[0],"蒸馏")

    def test_front_loaded_conditions_are_not_lost(self):
        from nbflow import figures
        self.assertEqual(figures.starter(intake.drawing_target("用电热套，帮我画一套蒸馏装置"))[1]["加热"],"电热套")
        for text in ("参考附件画一套蒸馏装置","用油浴画一套蒸馏装置","画一套蒸馏装置，别画水流箭头",
                     "用球形冷凝管画一套回流装置","标明各仪器名称，画一套抽滤装置"):
            with self.subTest(text=text):
                self.assertEqual(intake.analyse(text)["要问"],[])
                self.assertIsNone(figures.starter(intake.drawing_target(text)))

    def test_vague_draw_only_asks_object(self):
        for words in ("帮我画一张图","帮我绘制一幅图","画一套装置","画图","画个实验装置图"):
            with self.subTest(words=words):
                j=intake.analyse(words)
                self.assertEqual(j["任务"],"配图")
                self.assertEqual([q["字段"] for q in j["要问"]],["画什么"])
        self.assertEqual(intake.analyse("照着附件重画",["旧图.png"])["要问"],[])

    def test_catalog_drawing_intents(self):
        from nbdraw import labcatalog as lab
        from nbflow import figures
        for name,(group,data) in lab.CATALOG.items():
            with self.subTest(item=name):
                request="帮我画一套"+name+"装置图" if "成套" in data else "画一张"+name+"图"
                j=intake.analyse(request)
                self.assertEqual((j["任务"],j["要问"]),("配图",[]))
                chosen=figures.starter(intake.drawing_target(request))
                self.assertEqual(chosen,(name,lab.preset(name)))

    def test_custom_drawing_keeps_all_details(self):
        from nbflow import figures
        for words in ("画一套蒸馏装置，另接两只洗气瓶","画一套回流装置，改成油浴","画一个液面标在35 mL的量筒",
                      "画一套装置，按所附实验题原图重画","画一支球形冷凝管，学生版遮住水口编号"):
            with self.subTest(words=words):
                j=intake.analyse(words)
                self.assertEqual((j["任务"],j["要问"]),("配图",[]))
                self.assertIsNone(figures.starter(intake.drawing_target(words)))
        cfg=figures.starter("电热套蒸馏装置，不标冷却水流向")[1]
        self.assertEqual(cfg["加热"],"电热套")
        self.assertFalse(cfg["标水向"])
        self.assertEqual(figures.starter("球形冷凝管，两个水口朝左")[1]["items"][0]["water_side"],-1)


class TestDemand(unittest.TestCase):
    def test_last_question_does_not_allow_stem(self):
        self.assertEqual(needs.spots("只改最后一小题，利用题干信息"),["末问"])
        self.assertEqual(needs.spots("只改第18题第（6）问，保留题干和其他小问"),["18（6）"])

    def test_local_and_full(self):
        entries=needs.extract("仅改第6问，全卷100分，第6问3分，限3步以内",{},"改题")
        self.assertEqual({c["类"]:c["值"] for c in entries if c["类"] in ("总分","小问分值","步数上限")},{"总分":100,"小问分值":3,"步数上限":3})

    def test_step_not_time(self):
        c=needs.extract("高三考试90分钟，题中出现3分子氧气，最多四步",{},"命题")
        self.assertFalse(any(x["类"]=="总分" for x in c))
        self.assertIn(4,[x["值"] for x in c])

    def test_blank_labels(self):
        c=needs.extract("给出有机合成路线，学生版只留B、C，教师图完整",{},"配图")
        item=next(i for i in c if i["类"]=="路线设空")
        self.assertTrue(item["精确"])
        self.assertEqual(item["值"],["B","C"])

    def test_no_organic_chart_if_explicit(self):
        for text in ("出一道有机合成路线题，纯文字","高一实验出题，不画图","给我来三道单选，别画图"):
            self.assertEqual(intake.read(text,[])[1]["配图"],"不配图")

    def test_no_unrequested_pdf(self):
        c=needs.extract("需要 Word，不用PDF",{},"命题")
        self.assertEqual([i["值"] for i in c if i["类"]=="交付"],["Word"])

    def test_do_not_reask(self):
        a=intake.analyse("高三选必3有机合成出一道非选择题用于课后作业，教师版、学生版，12分",[],None,[],None,False)
        self.assertTrue(a["可以开工"])
        self.assertEqual(a["要问"],[])

    def test_vague_request(self):
        a=intake.analyse("帮我出几道化学题",[],None,[],None,False)
        self.assertFalse(a["可以开工"])
        self.assertLessEqual(len(a["要问"]),4)

    def test_invocation_not_a_constraint(self):
        for prefix in ("请调用 nbchem-exam-design。","用 nbchem-exam-design ","$nbchem-exam-design ","/nbchem-exam-design "):
            c=needs.extract(prefix+"只改第（6）问，保留原目标。交学生卷、教师卷和PDF",{"配图":"真实结构"},"改题")
            self.assertFalse(any("nbchem" in x["原话"] for x in c))
            self.assertTrue(any(x["类"]=="只改" for x in c))
            self.assertTrue(any(x["值"]=="学生版教师版分开" for x in c))

    def test_screen_words(self):
        p=CASES[9]["原话"]
        k,f,*_=intake.read(p,["有机.docx"])
        self.assertIn("真实结构",f["配图"])
        parts=needs.extract(p,f,k)
        self.assertIn("原题边界",[x["类"] for x in parts])
        self.assertEqual([x["值"] for x in parts if x["类"]=="只改"],["末问"])
        self.assertTrue(any("官能团保护" in x["原话"] for x in parts))

    def test_level_and_exclusions(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"试题.md"
            p.write_text("1．计算能斯特方程中的电极电势。\n（1）写出[[化学平衡常数]]。",encoding="utf-8")
            must,_=scope.check(Doc(str(p)),{"年级":"高一","排除":"化学平衡常数"})
            self.assertTrue(any("能斯特" in x for x in must))
            self.assertTrue(any("说过不考" in x for x in must))


class TestHost(unittest.TestCase):
    def test_windows(self):
        self.assertEqual(host.name({},r"C:\Users\Teacher\.workbuddy\skills\nbchem-exam-design\scripts"),"WorkBuddy")
        self.assertEqual(host.name({},r"D:\教学\.agents\skills\nbchem-exam-design\scripts"),"Codex")

    def test_folders(self):
        for path,label in [(".claude","Claude Code"),(".agents","Codex"),(".codex","Codex"),(".workbuddy","WorkBuddy"),(".codebuddy","WorkBuddy")]:
            self.assertEqual(host.name({},f"/test/{path}/skills/nbchem-exam-design/scripts","/python"),label)

    def test_only_known_flags(self):
        class NoEnumerate(dict):
            def __iter__(self): raise AssertionError("不可枚举环境")
            def items(self): raise AssertionError("不可枚举环境")
        self.assertEqual(host.name(NoEnumerate(CLAUDECODE="1"),"/test/scripts","/python"),"Claude Code")
        self.assertEqual(host.name(NoEnumerate(CODEX_THREAD_ID="present"),"/test/scripts","/python"),"Codex")
        self.assertEqual(host.name(NoEnumerate(CLAUDECODE="0"),"/test/scripts","/python"),"通用")

    def test_manual(self):
        self.assertEqual(host.name({"NBCHEM_HOST":"codex"},"/tmp/.claude/skills/test"),"Codex")
        self.assertEqual(host.name({"NBCHEM_HOST":"claudecode"},"/x"),"Claude Code")

    def test_distinct_advice(self):
        self.assertEqual(len({host.way(h)["look"] for h in ("WorkBuddy","Claude Code","Codex")}),3)

    def test_fixed_and_recover(self):
        t={"引导":{"起点":"标准","固定":"逐步","变动":[]}}
        for i in ["设计","配图","题面","一致"]: adapt.record(t,i,True,i)
        self.assertEqual(adapt.level(t)[0],"逐步")
        t["引导"].pop("固定")
        self.assertEqual(adapt.level(t)[0],"自主")

    def test_name_never_changes_tier(self):
        for name in ["Hy4","Hy4.1 flash","DeepSeek-V4.1-Flash","Kimi-K3.2-Flash","MiniMax-M4","MiniMax-M4-Highspeed","Qwen4-Max","GLM-5.4","GPT","Claude","Gemini","未知"]:
            task={"模型":name}
            self.assertEqual(adapt.level(task)[0],"标准")
            for i in ["设计","配图","题面","一致"]: adapt.record(task,i,True,i)
            self.assertEqual(adapt.level(task)[0],"自主")

    def test_dedup_errors(self):
        t={}
        for i in range(3): adapt.record(t,"结构",False,"同一稿")
        self.assertEqual(len(t["记录"]),1)
        self.assertEqual(adapt.level(t)[0],"标准")
        adapt.record(t,"结构",False,"另一稿")
        self.assertEqual(adapt.level(t)[0],"逐步")
        for i in range(6): adapt.record(t,"结构",True,"a"+str(i))
        self.assertEqual(adapt.level(t)[0],"逐步")
        for v in ("方程式","新意","一致"): adapt.record(t,v,True,v)
        self.assertEqual(adapt.level(t)[0],"标准")

    def test_vision_unknown_limits_autonomy(self):
        t={"识图存疑":True}
        for i in ["设计","配图","题面","一致"]: adapt.record(t,i,True,i)
        self.assertEqual(adapt.level(t)[0],"标准")

    def test_probe_bad_and_repeated(self):
        with tempfile.TemporaryDirectory() as d:
            t=store.Task(d,{"编号":"T1"})
            with patch("nbenv._found",return_value=False): probe.start(t)
            with self.assertRaises(store.Stop): probe.submit(t)
            store.write_json(t.path("校准.json"),{"一":{},"二":"看不了","三":{}})
            result=probe.submit(t)
            self.assertEqual(adapt.level(t)[0],"逐步")
            self.assertFalse(any(result.values()))
            with self.assertRaises(store.Stop): probe.submit(t)

    def test_resume_missing_inputs(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            p=str(Path(d)/"新 任务")
            self.assertEqual(nb.main(["start","帮我出几道化学题","--dir",p]),0)
            self.assertEqual(nb.main(["next","--dir",p]),3)
            self.assertEqual(nb.main(["start","另开一个任务","--dir",p]),2)
            self.assertEqual(nb.main(["answer","--dir",p,"--set","年级=高三","范围=有机化学"]),0)
            self.assertEqual(store.find(p)["状态"],"进行中")

    def test_add_and_drop(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(nb.main(["start","高三有机合成路线最多4步","--auto","--dir",d]),0)
            nb.main(["add","最多3步","--dir",d])
            t=store.find(d)
            self.assertEqual(t["步数上限"],3)
            index=next(x["编号"] for x in t["约束"] if x.get("后加") and x["类"]=="步数上限")
            self.assertNotEqual(nb.main(["drop",index,"--why","撤","--dir",d]),0)
            self.assertEqual(nb.main(["drop",index,"--why","教师撤回第三步限制","--dir",d]),0)
            self.assertEqual(store.find(d)["步数上限"],4)
