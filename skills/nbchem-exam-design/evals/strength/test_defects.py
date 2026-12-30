"""对应 NB-01 至 NB-21 的正常和异常边界。所有输入均为合成题或临时文档。"""
import io,json,math,re,zipfile,statistics
from pathlib import Path
from unittest.mock import patch
from support import Trial,put,cli
from nbflow import store,host,needs,checks,change,finds,student,gates
from nbflow.store import Stop
import chemcheck as chem, intake, item_stats as stats, stamp, textbook

Q1="1．（3分）下列描述正确的是\nA．铁可溶于稀盐酸\nB．氯化铁溶液遇硫氰酸钾显红色\nC．氧化亚铁中铁为三价\nD．铜置换出钠\n"
Q2="2．（3分）向20.0 mL 0.100 mol/L 氯化钙溶液加入足量硝酸银，沉淀的物质的量为\nA．1.00 mmol\nB．2.00 mmol\nC．4.00 mmol\nD．8.00 mmol\n"
ORIG=Q1+Q2


def audit_form():
    result=finds.skeleton()
    result["问题"][0].update({"位置":"第一题B项","原文":"氯化铁溶液遇硫氰酸钾显红色","问题":"与铁可溶于稀盐酸同时成立，单选有两解。","改为":"氯化铁溶液遇硫氰酸钾显蓝色","依据":"三价铁离子与硫氰酸根作用显红色，蓝色描述错误。"})
    result["逐项核对"]=dict(zip(result["逐项核对"],("第一题的A和B均成立，第二题为四毫摩尔","本题只给反应物名称，没有给配平式","氯化钙二毫摩尔提供氯离子四毫摩尔","稀盐酸能与铁反应且铁盐显色也对","铁盐和氯化银沉淀均在必修范围","两题各三分共六分，未见额外得分","两题纯文字给出条件，无需图表参与计算")))
    return result


def edits(*parts):
    return {"改动":[dict(位置=a,原来=b,现在=c,原因="测试同时登记的修改是否获得授权") for a,b,c in parts]}


class Defects(Trial):
    def test_NB01_sheet_preflight(self):
        t=self.new("审题")
        p=put(t.path("原稿.txt"),ORIG)
        t["原件"]=store.digest(p)
        d=audit_form()
        d["机检不采纳"]={n:"此处仅核对离子浓度与单选结论，未给评分表" for n,lv,q in finds.machine(t)}
        f=put(t.path("问题单.json"),d)
        finds.sheet(t)
        report=self.base/"审题单.md"
        self.assertIn("显蓝色",report.read_text(encoding="utf-8"))
        before=store.digest(report)
        for fail in ([],{},{"问题":["文字"]},{"问题":None},dict(d,逐项核对=[])):
            put(f,fail)
            with self.assertRaises(Stop): finds.sheet(t)
            self.assertEqual(store.digest(report),before)
        put(f,d)
        put(p,ORIG.replace("20.0","40.0"))
        with self.assertRaisesRegex(Stop,"原稿有改动"): finds.sheet(t)
        self.assertEqual(store.digest(report),before)

    def test_NB02_edit_restricted_even_with_explanation(self):
        t=self.new("改题")
        t["约束"]=[{"类":"只改","值":"1B项"}]
        put(t.path("原稿.md"),ORIG)
        n=ORIG.replace("显红色","显蓝色")
        first=("1B项","显红色","显蓝色")
        put(t.path("改动.json"),edits(first))
        self.assertEqual(change.gate(t,self.doc(n),{}),([],[]))
        for other in [("1A项","溶于","不溶于"),("2B项","2.00","2.01")]:
            put(t.path("改动.json"),edits(first,other))
            m,a=change.gate(t,self.doc(n.replace(*other[1:])),{})
            self.assertTrue(any(other[0] in x and "动过" in x for x in m),m)

    def test_NB02_multiple_nested(self):
        self.assertEqual(needs.spots("只改第1题 B、C 两项"),["1B项","1C项"])
        self.assertEqual(needs.spots("第2题的第（3）问只修改Ａ项和D项"),["2（3）A项","2（3）D项"])
        B=change.blocks("2．实验问题\n（2）说明原因\nA．硫\nB．氧\n（3）判断\nA．氮\nB．铁")
        self.assertEqual(change.target("2（3）A项",B),["2（3）A项"])
        self.assertNotIn("2（2）A项",change.target("2（3）A项",B))

    def test_NB03_visible_pixel_and_dpi(self):
        from PIL import Image, PngImagePlugin
        path=self.root/"结构.png"
        picture=Image.new("RGB",(83,64),"white")
        picture.putpixel((19,11),(7,14,34))
        meta=PngImagePlugin.PngInfo()
        meta.add_text("Comment","结构式 CC(=O)O")
        picture.save(path,pnginfo=meta,dpi=(300,300))
        self.assertTrue(stamp.write(path,{"版本":"通用","结构":[{"SMILES":"CC(=O)O"}]}))
        old=path.read_bytes()
        cleaned=stamp.student_bytes(old)
        self.assertIsNone(stamp.read(cleaned))
        self.assertNotIn(b"CC(=O)O",cleaned)
        self.assertEqual(stamp.read(path)["结构"][0]["SMILES"],"CC(=O)O")
        self.assertEqual(old,path.read_bytes())
        with Image.open(io.BytesIO(cleaned)) as result:
            self.assertEqual(result.convert("RGB").tobytes(),picture.tobytes())
            self.assertAlmostEqual(result.info["dpi"][0],300,places=1)
        with self.assertRaises((OSError,ValueError)):stamp.student_bytes(b"invalid")

    def test_NB04_empty_choices_bound_to_columns(self):
        for source,mean in (("AAAA",6),("----",3),("AA--",4.5)):
            cols,s,f,c=stats.score(["姓名","填1","填2"],[[str(i),x.strip("-"),"B"] for i,x in enumerate(source)],"AB")
            self.assertEqual(sum(map(sum,s.values()))/4,mean)
            self.assertEqual((c[1][0],c[2][0]),("A","B"))
        H,R=["一","二","三"],[["","2","B"],["","3","B"]]
        with self.assertRaises(ValueError):stats.score(H,R,"AB")
        self.assertEqual(stats.score(H,R,"A,-,B","3,4,3")[1][1],[2,3])
        for sample in ("-1","5","NaN","Inf","X"):
            with self.assertRaises(ValueError):stats.score(["一"],[[sample]],"-","4")

    def test_NB04_ties_invariant(self):
        totals=[9,9,9,6,6,3,3,3,3,3]
        responses=[3,3,3,0,0,3,0,0,0,0]
        for t,r in [(totals,responses),(totals[::-1],responses[::-1])]:
            hi,lo=stats.groups(t)
            self.assertEqual((len(hi),len(lo)),(3,5))
            self.assertAlmostEqual((statistics.mean(r[i] for i in hi)-statistics.mean(r[i] for i in lo))/3,.80)
        self.assertEqual(stats.groups([4]*10),([],[]))

    def test_NB05_composition_same_total(self):
        msg="高三校本小卷，2道单选和2道计算大题，满分13分，10分钟，不配图"
        t=self.start(msg,"--task","组卷","--auto")
        spec=[c for c in t["约束"] if c["类"] in ("题量","题型数量","总分")]
        self.assertIn("4 题",[s["值"] for s in spec])
        self.assertEqual(len([s for s in spec if s["类"]=="题型数量"]),2)
        def evaluate(raw):
            doc=self.doc(raw)
            self.assertEqual(doc.total,13)
            return [needs._one(t,x,doc,t["需求"],{})[0] for x in spec]
        good=Q1+Q2+"3．（3分）计算\n（1）配制 [[1]] L。\n4．（4分）定量\n（1）写出 [[2]] mol。"
        fail=Q1+Q2+Q1.replace("1．","3．")+"4．（4分）定量\n（1）写出 [[2]] mol。"
        self.assertTrue(all(x=="通过" for x in evaluate(good)))
        self.assertEqual(evaluate(fail).count("未通过"),2)

    def test_NB06_preserve_total_add_and_merge(self):
        self.start("高三，铁和钙两道单选题，满分6分，第1题（3分），不配图","--task","命题","--auto")
        for addition in ("两题各3分","每题 3 分","第 2 题（3 分）"):
            self.cmd("add",addition)
        rows=self.get()["约束"]
        self.assertEqual([x["值"] for x in rows if x["类"]=="总分"],[6])
        each=[x for x in rows if x["类"]=="每题分值"]
        self.assertEqual(len(each),1)
        self.assertGreaterEqual(len(each[0]["来源"]),2)
        self.assertEqual(sorted(x["位置"] for x in rows if x["类"]=="单题分值"),["题1","题2"])
        self.assertEqual(list(needs.scores("第18题第（2）问 3 分",[]))[0][:3],("小问分值",3,"18（2）"))
        self.assertFalse(list(needs.scores("3分钟，分子中有3个氢，选对得2分",[])))

    def test_NB07_only_explanation(self):
        t=self.new("解析")
        put(t.path("原稿.md"),Q2)
        self.assertEqual(change.gate(t,self.doc(Q2),{}),([],[]))
        for replacement in ("40.0","20","-20.0"):
            m,_=change.gate(t,self.doc(Q2.replace("20.0",replacement)),{})
            self.assertTrue(m,"未拦截 "+replacement)
        t["任务"]="命题"
        t["仅排版"]=True
        self.assertTrue(change.gate(t,self.doc(Q2.replace("A．","B．").replace("B．2","A．2")),{})[0])

    def test_NB08_partial_answers(self):
        self.start("出一份高中化学试卷")
        self.cmd("answer","1B")
        before=self.get()
        self.cmd("answer","1A 2D")
        t=self.get()
        self.assertEqual(t["需求"].get("年级"),"高二")
        self.assertEqual(t["需求"].get("进度"),"必修两册学完")
        self.assertGreater(len(t["补答"]),len(before["补答"]))

    def test_NB09_late_grade_conflict(self):
        self.start("出一道晶胞选择题")
        self.cmd("answer","1C")
        late=self.get()
        other=self.root/"明确年级"
        cli(other,"start","高一，出一道晶胞选择题")
        early=store.read(other)
        for t in (early,late):
            self.assertEqual(t["状态"],"待回答")
            self.assertEqual(t["要问"][0]["字段"],"确认")
            self.assertIn("高一",t["要问"][0]["question"])
        self.assertEqual(late["要问"][0]["question"],early["要问"][0]["question"])
        self.assertEqual(late["需求"].get("年级"),"高一")

    def test_NB10_header_footer_body(self):
        from docx import Document
        for part in ("正文","页眉","页脚","无泄漏"):
            d=Document()
            p={"正文":d.add_paragraph(),"页眉":d.sections[0].header.paragraphs[0],"页脚":d.sections[0].footer.paragraphs[0]}
            if part in p:
                p[part].add_run("参 考")
                p[part].add_run("答 案 第1题选A")
            else:p["正文"].add_run("化学练习，下列说法错误的是")
            path=self.root/(part+".docx")
            d.save(path)
            hit,manual=student.inspect(path)
            self.assertEqual(bool(hit),part!="无泄漏",(part,hit,manual))

    def test_NB11_balance_bonds_unknowns(self):
        for eq in ("H2+O2=H2O","H2+O2＝H2O","CO2+C=CO","CO2 + C ＝ CO"):
            row,manual=chem.scan(eq)
            self.assertEqual(len(row),1,(eq,manual))
            self.assertFalse(row[0][2])
        for eq in ("2H2+O2=2H2O","CO2+C=2CO"):
            self.assertTrue(chem.scan(eq)[0][0][2])
        for eq in ("C=O","O=C=O","CH2=CH2","B．B→C 的反应中，B被氧化"):
            self.assertEqual(chem.scan(eq),([],[]))
        self.assertTrue(chem.scan("Xx2+O2=2XxO")[1])

    def test_NB12_matching_and_legacy_scope(self):
        t=self.start("高三，只改第1题的B项，其他保留","--task","改题","--auto","--file",put(self.root/"原卷.md",ORIG))
        self.cmd("next")
        self.assertEqual(change.permissions(t),["1B项"])
        self.assertIn("1B项",str(store.load_json(t.path("改动.json"))))
        t["约束"]=[{"类":"只改","值":"题1、B项"}]
        self.assertEqual(change.permissions(t),["1B项"])
        t["原话"]="请改进本题"
        with self.assertRaises(Stop):change.permissions(t)

    def test_NB13_correction_explained(self):
        self.assertTrue(checks._explained("原稿中 A、B 均正确。A 项铁与稀盐酸反应，B 项三价铁遇硫氰酸根显红色。"))
        for s in ("全部正确","逐项核对，均正确","已经认真复核，全部正确"):
            self.assertFalse(checks._explained(s))

    def test_NB14_negative_picture(self):
        for msg in ("不要配图","无需配图","不配图"):
            self.assertEqual(intake.read("高三出一道物质结构选择题，"+msg,[])[1].get("配图"),"不配图")
        self.assertNotEqual(intake.read("画图但不要图例",[])[1].get("配图"),"不配图")
        self.assertEqual(intake.read("单独画一张乙醇的键线式",[])[0],"配图")

    def test_NB15_free_material(self):
        self.start("只审题不改，检查原题")
        _,out=self.cmd("ask")
        self.assertRegex(out,"粘贴|材料")
        self.cmd("answer","--file",put(self.root/"试卷.txt",ORIG))
        self.assertTrue(self.get().files("原稿.txt"))
        self.assertFalse("材料" in str(self.get()["要问"]))

    def test_NB16_hosts(self):
        exe=r"C:\user\.workbuddy\python.exe"
        for env,loc,result in (({},"/.agents/skills/n","Codex"),({"CODEX_THREAD_ID":"abc"},"/nb","Codex"),({},"/.claude/skills/n","Claude Code"),({"CLAUDECODE":"1"},"/.agents/skills/n","Claude Code"),({"NBCHEM_HOST":"workbuddy"},"/.codex/n","WorkBuddy"),({},"/temp/n","WorkBuddy")):
            self.assertEqual(host.name(env,loc,exe),result)
        self.assertEqual(host.name({},"/local/nb","/python"),"通用")

    def test_NB17_bracket_stack(self):
        self.assertEqual(chem.parse("Ca(OH)2")[0],{"Ca":1,"O":2,"H":2})
        self.assertEqual(chem.parse("Ca[Al(OH)4]2")[0]["O"],8)
        for v in ("Ca(OH]2","Ca[OH)2","Ca[(OH])2","Ca(OH2"):
            with self.assertRaisesRegex(ValueError,"括号"):chem.parse(v)

    def test_NB18_deuterium(self):
        self.assertEqual(chem.mass("D2O"),20.)
        self.assertAlmostEqual(chem.mass("D2O",True),20.0276,places=2)
        with self.assertRaises(ValueError):chem.mass("Xx2O")

    def test_NB19_internal_extremum(self):
        c,lo,hi,_=chem.rounding("(x−1)²",["x=1.0"])
        self.assertEqual((c,lo),(0,0))
        self.assertAlmostEqual(hi,.0025)
        for i in range(1001): self.assertTrue(lo<=((.95+.0001*i)-1)**2<=hi+1e-16)
        with self.assertRaises(ValueError):chem.rounding("1/(x-1.02)",["x=1.0"])
        with self.assertRaises(ValueError):chem.rounding("x",["x=1","x=2"])

    def test_NB20_thermal_limits(self):
        g,s,detail=chem.thermo(0,100,298.15)
        self.assertEqual(g,-29.815)
        self.assertIn("正向自发",s)
        for h,s in ((0,0),(2,0),(-2,0),(0,-2),(12,40)):
            g,state,a=chem.thermo(h,s,300)
            self.assertIn("自发" if g<0 else "不自发" if g>0 else "平衡",state)
        with self.assertRaises(ValueError):chem.thermo(1,1,0)

    def test_NB21_page_offsets(self):
        for pages,expected in ((["讲评", "化学反应"],None),(["封面","序","1\n第一章","2\n讲评","3\n课后"],1),(["1\n讲评"],None)):
            with patch.object(textbook,"load",return_value=(pages,[])):
                _,p,o,_=textbook.book("课本.pdf")
            self.assertEqual(o,expected)
            self.assertIn("讲评","".join(p))
        self.assertEqual(textbook.page_label(0,None),"PDF 第 1 页，印刷页未校准")
        self.assertEqual(textbook.page_label(2,1),"印刷页 1（PDF 第 3 页）")
