"""在临时目录复现跨端安装、逐页确认、未完成与改后失效。模拟页码只用于隔离测试。"""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image

HERE=Path(__file__).resolve().parent
SRC=HERE.parents[1]
sys.path.insert(0,str(SRC/"scripts"))
import install,nb,route,stamp
from nbflow import gates,look,report,store,figures,publish,needs


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)/"三端 验证"
        self.form=self.base/"看图.json"

    def cmd(self,*args,folder=None):
        stream=io.StringIO()
        with contextlib.redirect_stdout(stream),contextlib.redirect_stderr(stream):
            code=nb.main([*args,"--dir",str(folder or self.base)])
        self.msg=stream.getvalue()
        return code

    def read(self):return store.find(str(self.base))


class DirectDrawing(Case):
    def test_start_renders_without_exam_or_questions(self):
        self.assertEqual(self.cmd("start","画一套蒸馏装置"),0,self.msg)
        job=self.read()
        self.assertEqual((job["任务"],job["要问"]),("配图",[]))
        self.assertFalse(any(v in self.msg for v in ("年级","卷型","设计卡","命题档案","台账")))
        self.assertEqual(figures.current(job),["图/蒸馏.png"])
        self.assertTrue((self.base/"图/蒸馏.svg").is_file())
        self.assertEqual(store.load_json(job.path("图/蒸馏.json"))["成套"],"蒸馏")
        self.assertFalse(job.files("设计.json","试题.md","成品/*","验收单.md"))
        with Image.open(job.path("图/蒸馏.png")) as img:
            self.assertGreater(img.width,900)
        self.assertEqual(self.cmd("next"),1)
        self.assertIn("配图通过",self.msg)
        self.assertIn("看图.json",self.msg)
        self.assertNotIn("评分细则",self.msg)
        self.assertFalse((self.base/"验收单.md").exists())

    def test_start_waits_for_actual_object_and_draws_after_answer(self):
        self.assertEqual(self.cmd("start","画一张图"),0)
        self.assertEqual(self.read()["状态"],"待回答")
        self.assertFalse(self.read().files("图/*"))
        self.assertEqual(self.cmd("answer","--set","画什么=洗气瓶"),0,self.msg)
        self.assertEqual(figures.current(self.read()),["图/洗气瓶.png"])

    def test_start_uses_molecular_structure(self):
        self.assertEqual(self.cmd("start","画苯酚的键线式"),0,self.msg)
        t=self.read()
        self.assertEqual(t["要问"],[])
        self.assertEqual(figures.current(t),["图/苯酚.png"])
        self.assertTrue(stamp.read(t.path("图/苯酚.png"))["结构"])

    def test_file_or_custom_drawing_never_replaced_by_stock(self):
        source=Path(self.tmp.name)/"素材.txt"
        source.write_text("按本页标注调整冷凝管位置",encoding="utf-8")
        self.assertEqual(self.cmd("start","画一套蒸馏装置","--file",str(source)),0)
        self.assertEqual(self.read()["要问"],[])
        self.assertFalse(self.read().files("图/*"))
        folder=self.base.parent/"定制"
        self.assertEqual(self.cmd("start","画一套蒸馏装置，另接两只洗气瓶",folder=folder),0)
        t=store.find(str(folder))
        self.assertEqual(t["任务"],"配图")
        self.assertFalse(t.files("图/*"))
        self.assertIn("两只洗气瓶",t["需求"]["画什么"])

    def test_only_current_output_is_delivered(self):
        self.assertEqual(self.cmd("start","画一套蒸馏装置，不要标注"),0,self.msg)
        job=self.read()
        names=["图/蒸馏.png","图/蒸馏.svg","图/蒸馏.json"]
        self.assertEqual(publish.active(job),names)
        self.assertTrue(set(names).issubset(report.files(job)))
        self.assertEqual(look.pages(job),[("png",names[0])])
        cfg=store.load_json(job.path(names[2]))
        self.assertFalse(cfg["标水向"])
        self.assertFalse(cfg.get("瓶内") or cfg.get("接收"))
        self.assertEqual(self.cmd("next"),1,self.msg)
        self.assertIn("看图.json",self.msg)
        (self.base/names[1]).write_text("<svg/>",encoding="utf-8")
        self.assertFalse(publish.active(job))
        self.assertFalse(figures.current(job))
        self.assertEqual(self.cmd("next"),1,self.msg)
        self.assertEqual(publish.active(self.read()),names)

    def test_failed_quick_draw_does_not_claim_success(self):
        with patch.object(figures,"draw_all",return_value=[("图/蒸馏.json",False,["绘制失败"])]):
            self.assertNotEqual(self.cmd("start","画一套蒸馏装置"),0)
        self.assertIn("绘制失败",self.msg)
        self.assertNotIn("已出图",self.msg)
        self.assertFalse(self.read().files("图/*.png","验收单.md"))


class Installation(Case):
    def setup_cmd(self,*args):
        stream=io.StringIO()
        with contextlib.redirect_stdout(stream),contextlib.redirect_stderr(stream):
            state=install.main(["--base",str(self.base),*args])
        return state

    def test_preview_immutable(self):
        self.assertEqual(self.setup_cmd(),0)
        self.assertFalse(self.base.exists())

    def test_preserve_existing(self):
        current=self.base/".workbuddy"/"skills"/install.NAME
        current.mkdir(parents=True);(current/"SKILL.md").write_text("旧版本",encoding="utf-8")
        self.assertEqual(self.setup_cmd("--apply"),2)
        self.assertEqual((current/"SKILL.md").read_text(encoding="utf-8"),"旧版本")
        self.assertFalse((self.base/".claude").exists())
        self.assertEqual(self.setup_cmd("--apply","--backup-existing"),0)
        self.assertEqual(len(list((self.base/".workbuddy"/"nbchem-backups").glob("*/nbchem-exam-design/SKILL.md"))),1)
        self.assertEqual(self.setup_cmd("--apply"),0)
        self.assertEqual(len(list((self.base/".workbuddy"/"nbchem-backups").iterdir())),1)

    def test_single_host(self):
        self.assertEqual(self.setup_cmd("--apply","--targets","codex"),0)
        self.assertTrue((self.base/".agents"/"skills"/install.NAME/"SKILL.md").exists())
        self.assertFalse((self.base/".workbuddy").exists())

    def test_directories_and_cli(self):
        self.assertEqual(self.setup_cmd("--apply"),0)
        for name,where in install.PLACES.items():
            p=self.base/where/"skills"/install.NAME
            self.assertTrue(install.same(SRC,p))
            script=p/"scripts"/"nb.py"
            env={**os.environ,"NBCHEM_HOST":"","CLAUDECODE":"0","NBCHEM_UPDATE_CHECK":"0"}
            res=subprocess.run([sys.executable,"-B",str(script),"doctor"],capture_output=True,encoding="utf-8",env=env)
            self.assertIn(install.LABELS[name],res.stdout)
            path=self.base/name
            res=subprocess.run([sys.executable,"-B",str(script),"start","只画有机合成路线","--dir",str(path),"--auto"],capture_output=True,encoding="utf-8",env=env)
            self.assertEqual(res.returncode,0,res.stderr)
            self.assertEqual(store.load_json(path/"任务.json")["环境"],install.LABELS[name])

    def test_cross_host_resume(self):
        with patch.object(nb.host,"name",return_value="WorkBuddy"):
            self.assertEqual(self.cmd("start","高三化学，设计一道选择题","--auto"),0)
        data=(self.base/"任务.json").read_bytes()
        t=store.find(self.base)
        with patch.object(nb.host,"name",return_value="Claude Code"):
            self.assertEqual(self.cmd("status"),0)
            self.assertIn("Claude Code（上次为WorkBuddy）",self.msg)
            self.assertEqual((self.base/"任务.json").read_bytes(),data)
            self.assertEqual(self.cmd("next"),1)
            self.assertEqual(store.find(self.base)["环境"],"Claude Code")
        with patch.object(nb.host,"name",return_value="Codex"):
            self.assertEqual(self.cmd("next"),1)
            after=store.find(self.base)
            self.assertEqual(after["环境"],"Codex")
        for k in ("编号","原话","约束","需求"):
            self.assertEqual(t[k],after[k])

    def test_rollback(self):
        current=self.base/".workbuddy"/"skills"/install.NAME
        current.mkdir(parents=True);(current/"SKILL.md").write_text("保留旧内容",encoding="utf-8")
        orig=Path.rename
        def simulated(p,q):
            if p.name==install.NAME and ".claude" in p.parts and p.parent.name.startswith(".nbchem-stage-"): raise OSError("模拟目标目录写入失败")
            return orig(p,q)
        with patch.object(Path,"rename",simulated):
            self.assertEqual(self.setup_cmd("--apply","--backup-existing"),1)
        self.assertEqual((current/"SKILL.md").read_text(encoding="utf-8"),"保留旧内容")
        self.assertFalse((self.base/".agents"/"skills"/install.NAME).exists())

    def test_adapt_level_output(self):
        self.assertIn("【细做】",nb.card("设计","逐步"))
        self.assertNotIn("【细做】",nb.card("设计","标准"))
        self.assertNotIn("【写法】",nb.card("设计","自主"))

    def test_cards_exist(self):
        for name in nb.STEPS:
            for level in ("逐步","标准","自主"):
                msg=nb.card(name,level)
                self.assertIn("【过关】",msg)
                self.assertNotIn("{SKILL}",msg)

    def test_nine_entry_points(self):
        prompts={"命题":"高三，出一道酸碱滴定选择题","改题":"只改第（1）问","审题":"只审不改",
                 "解析":"为这道题写解析","专题":"做一个有机专题","组卷":"请给高三组卷",
                 "文献改题":"根据文章里的研究编一道题","讲评":"写考后讲评","配图":"画一个蒸馏装置"}
        self.assertEqual(set(prompts),set(gates.PLAN))
        source=Path(self.tmp.name)/"原题.md"
        source.write_text("18．（3 分）请回答下列问题。\\n（1）写出氧气的化学式 ▲。".replace("\\n","\n"),encoding="utf-8")
        previous=source.read_bytes()
        for kind,words in prompts.items():
            d=self.base/kind
            self.assertEqual(self.cmd("start",words,"--file",str(source),"--auto",folder=d),0,kind+self.msg)
            self.assertEqual(store.find(str(d))["任务"],kind)
            self.assertEqual(self.cmd("next",folder=d),1,kind+self.msg)
            self.assertNotIn("Traceback",self.msg)
            self.assertFalse((d/"验收单.md").is_file())
        self.assertEqual(source.read_bytes(),previous)

    def test_missing_source(self):
        self.assertEqual(self.cmd("start","只改第六问，合成路线","--auto"),0)
        self.assertEqual(self.cmd("next"),2)
        self.assertIn("原题",self.msg)
        self.assertFalse((self.base/"成品"/"教师版.docx").exists())


class Preview(Case):
    def setUp(self):
        super().setUp()
        self.t=store.create(str(self.base),{"任务":"命题"})
        Image.new("RGB",(120,90),"white").save(self.t.path("图/1.png"))
        Image.new("RGB",(120,90),"gray").save(self.t.path("图/2.png"))
        self.refresh()
    def refresh(self):
        with patch("nbflow.look.random.SystemRandom.choice",return_value="V"):
            return look.prepare(self.t)
    def fill(self,**opts):
        rows={"1":{"码":"VVVV","看到":"测试一的芳环与两条反应箭头均在页面上部。","问题":"无"},
              "2":{"码":"VVVV","看到":"测试二的电子转移方向从负极指向正极。","问题":"无"}}
        for key,value in opts.items():rows["1"][key]=value
        store.write_json(self.form,rows)

    def test_wrong_code(self):
        self.fill(码="VVVX")
        self.assertTrue(look.submit(self.t)[0])
        self.assertFalse(self.t["看图"]["1"]["看过"])
        self.assertTrue(self.t["看图"]["2"]["看过"])
        self.fill()
        self.assertFalse(look.submit(self.t)[0])
        self.assertEqual(look.gate(self.t)[0],gates.MAN)

    def test_generic_text(self):
        self.fill(看到="已经认真逐项核实，均符合要求")
        self.assertTrue(look.submit(self.t)[0])

    def test_same_text(self):
        self.fill(看到="测试二的电子转移方向从负极指向正极。")
        self.assertTrue(look.submit(self.t)[0])

    def test_unfixed_warning(self):
        self.fill(问题="第一张图的箭头与文字挤在一起")
        self.assertTrue(look.submit(self.t)[1])
        self.assertEqual(look.gate(self.t)[0],gates.BAD)
        self.assertRaises(store.Stop,look.cannot,self.t,"看不了")

    def test_view_changed(self):
        self.fill();look.submit(self.t)
        (self.base/"看图"/"2.png").write_bytes(b"corrupt")
        self.assertEqual(look.gate(self.t)[0],gates.OLD)
        self.assertEqual([x[0] for x in self.refresh()],["2"])
        self.assertTrue(store.load_json(self.form)["1"]["看到"])

    def test_form_changed(self):
        self.fill();look.submit(self.t)
        self.fill(看到="改动了已经提交的记录")
        self.assertEqual(look.gate(self.t)[0],gates.OLD)

    def test_only_changed_page(self):
        self.fill();look.submit(self.t)
        Image.new("RGB",(120,90),"black").save(self.t.path("图/2.png"))
        self.assertEqual(look.gate(self.t)[0],gates.OLD)
        self.assertEqual([x[0] for x in self.refresh()],["2"])
        self.assertTrue(self.t["看图"]["1"]["看过"])

    def test_cannot_read(self):
        look.cannot(self.t,"测试无法看图")
        self.assertEqual(look.gate(self.t)[0],gates.MAN)
        Image.new("RGB",(220,90),"gray").save(self.t.path("图/2.png"))
        self.assertEqual(look.gate(self.t)[0],gates.OLD)


class Receipt(Case):
    @classmethod
    def setUpClass(cls):
        cls.holder=tempfile.TemporaryDirectory()
        cls.fixture=Path(cls.holder.name)/"任务"
        job=cls()
        job.base=cls.fixture
        state=job.cmd("start","画一张有机合成路线，最多3步，学生版只留B","--auto")
        assert state==0,job.msg
        store.write_json(cls.fixture/"图"/"路线.json",route.SAMPLE)
        state=job.cmd("next")
        assert state==1,job.msg
        state=job.cmd("look","--cannot","本自动化用例不执行人工阅图")
        assert state==4,job.msg

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def setUp(self):
        super().setUp()
        shutil.copytree(self.fixture,self.base)

    def test_manual_cannot_pass(self):
        self.assertEqual(self.cmd("audit"),4,self.msg)
        self.assertIn("待人工确认",self.msg)
        self.assertEqual(self.cmd("check"),4,self.msg)

    def test_preserves_manual(self):
        self.assertEqual(self.cmd("deliver"),4)
        self.assertEqual(self.read()["状态"],"待人工")

    def test_audit_readonly(self):
        def manifest():
            return {f:store.digest(f) for f in self.base.rglob("*") if f.is_file()}
        before=manifest()
        self.assertEqual(self.cmd("audit"),4,self.msg)
        self.assertEqual(before,manifest())

    def test_bad_mask(self):
        x=dict(route.SAMPLE,设空=["A"])
        store.write_json(self.base/"图"/"路线.json",x)
        self.assertEqual(self.cmd("next"),1)
        self.assertIn("实际设空",self.msg)

    def test_new_file(self):
        (self.base/"成品"/"旧稿.docx").write_bytes(b"changed")
        self.assertEqual(self.cmd("audit"),1)
        self.assertIn("旧稿",self.msg)

    def test_missing_image(self):
        path=self.base/"图"/"路线-学生.png"
        path.unlink()
        self.assertEqual(self.cmd("audit"),1)
        self.assertFalse(path.exists())

    def test_mutated_report(self):
        with (self.base/"验收单.md").open("a",encoding="utf-8") as f: f.write("已通过")
        self.assertEqual(self.cmd("audit"),1)

    def test_mutated_status(self):
        t=self.read()
        t["检查"]["看图"]["状态"]="通过";t.save()
        self.assertEqual(self.cmd("audit"),1)

    def test_mutated_requirements(self):
        t=self.read()
        t["约束"]=[]
        t.save()
        self.assertEqual(self.cmd("audit"),1)

    def test_mutated_machine(self):
        t=self.read()
        t["验收"]["程序"]="other"
        t.save()
        self.assertEqual(self.cmd("audit"),1)

    def test_mutated_manual(self):
        t=self.read()
        t["验收"]["待人工"]=[]
        t.save()
        self.assertEqual(self.cmd("audit"),1)

    def test_invalid_draft(self):
        self.assertEqual(self.cmd("deliver","--draft"),0)
        self.assertEqual(self.cmd("audit"),1)


if __name__=="__main__": unittest.main(verbosity=2)
