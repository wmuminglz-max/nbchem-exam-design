"""在临时目录验证结构、反应、分版和 Word 嵌图。无网络请求。"""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import route, stamp
import orgchem
from docx import Document
from rdkit import Chem


def sample(name="protect"):
    return json.loads((HERE / (name + ".json")).read_text(encoding="utf-8"))


def write_doc(dest, *paths):
    doc = Document()
    doc.add_paragraph("结构核查")
    for path in paths:
        doc.add_picture(str(path))
    doc.save(dest)


class TestRoute(unittest.TestCase):
    def test_01_box(self):
        with self.assertRaisesRegex(ValueError, "字母"):
            route.prepare({"type":"scheme","rows":[[{"box":"A"},{"arrow":["氧化"]},{"box":"B"}]]})

    def test_02_text(self):
        x = sample()
        x["rows"][1][0] = {"text":"对溴乙酰苯胺"}
        with self.assertRaisesRegex(ValueError, "字母"):
            route.prepare(x)

    def test_03_flow(self):
        with self.assertRaisesRegex(ValueError, "scheme"):
            route.prepare({"type":"flow","nodes":["甲苯","苯甲酸"]})

    def test_04_bad_molecule(self):
        x = sample()
        x["rows"][1][0] = {"smiles":"C1C","label":"C"}
        with self.assertRaisesRegex(ValueError, "SMILES"):
            route.prepare(x)

    def test_05_scaffold_only(self):
        x = sample()
        x["rows"][1][0] = {"smiles":"*c1ccccc1","label":"C"}
        with self.assertRaisesRegex(ValueError, "具体结构"):
            route.prepare(x)

    def test_06_missing_condition(self):
        x = sample()
        x["turns"][0]["right"] = []
        with self.assertRaisesRegex(ValueError, "试剂"):
            route.prepare(x)

    def test_07_unchecked(self):
        x = sample()
        del x["rows"][0][1]["核据"]
        with self.assertRaisesRegex(ValueError, "核据"):
            route.prepare(x)

    def test_08_bad_blank(self):
        x = sample()
        x["设空"] = ["F"]
        with self.assertRaisesRegex(ValueError, "设空"):
            route.prepare(x)

    def test_09_structure_changed(self):
        x = sample()
        x["rows"][1][2]["smiles"] = "Nc1cccc(Br)c1"
        with self.assertRaisesRegex(ValueError, "第 3 步"):
            route.prepare(x)

    def test_10_overlength(self):
        with self.assertRaisesRegex(ValueError, "超过"):
            route.prepare(sample("order"), 3)

    def test_11_two_editions(self):
        d=route.prepare(sample(), 3)
        t,s,forms,edges,manual,blanks=(d[k] for k in ("教师","学生","分子式","步数","另核","设空"))
        self.assertEqual((len(forms),edges,len(manual),blanks),(4,3,1,["B","C"]))
        self.assertEqual(s["rows"][0][2],{"box":"B"})
        self.assertEqual(s["rows"][1][0],{"box":"C"})
        self.assertEqual(t["rows"][0][2]["名称"],"乙酰苯胺")
        self.assertEqual(s["rows"][1][2],t["rows"][1][2])

    def test_12_order(self):
        d=route.prepare(sample("order"),4)
        t,s,forms,edges,manual=(d[k] for k in ("教师","学生","分子式","步数","另核"))
        self.assertEqual((s,len(forms),edges,manual,forms[-1]),(None,6,4,[],"C14H14N2O"))

    def test_13_ions(self):
        smi = "O=[N+]([O-])c1ccccc1"
        self.assertEqual(orgchem.neutral(smi), {Chem.MolToSmiles(Chem.MolFromSmiles(smi))})
        self.assertEqual(orgchem.neutral("CC(=O)[O-].[Na+]"), {"CC(=O)O"})

    def test_14_role(self):
        with self.assertRaisesRegex(ValueError, "第二种有机原料"):
            x = sample("order")
            x["turns"][1]["与"]="NCc1ccccc1"
            route.prepare(x)

    def test_15_one_step_per_arrow(self):
        x = sample()
        x["turns"][0]["反应"] = ["芳环溴代","酰胺水解"]
        with self.assertRaisesRegex(ValueError, "分开"):
            route.prepare(x)

    def test_16_regioselectivity(self):
        products, bad = orgchem.chain(["芳环溴代"], [orgchem.mol("乙酰苯胺")])
        self.assertIsNone(bad)
        self.assertEqual(len(products),3)

    def execute(self,path,teacher=None,student=None):
        if teacher or student:
            _,bad=route.verify(str(path),teacher,student)
            if bad: raise ValueError(" ".join(bad))
        else: route.make(str(path),say=lambda *_:None)


    def test_17_docx(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            src=p/"题.json"
            src.write_bytes((HERE/"protect.json").read_bytes())
            self.execute(src)
            teacher, student = p/"教师.docx", p/"学生.docx"
            write_doc(teacher, p/"题-教师.png")
            write_doc(student, p/"题-学生.png")
            self.execute(src, teacher, student)
            with self.assertRaisesRegex(ValueError,"没有现在"):
                self.execute(src, student)
            write_doc(student, p/"题-学生.png", p/"题-教师.png")
            with self.assertRaisesRegex(ValueError,"教师版的图"):
                self.execute(src,None,student)
            write_doc(teacher)
            with self.assertRaisesRegex(ValueError,"没有现在"):
                self.execute(src,teacher)

    def test_18_grid_and_formula(self):
        x={"type":"structure","cols":2,"mols":[{"名称":"苯胺","label":"A"},{"smiles":"NCc1ccccc1","label":"B"}]}
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"grid.json"
            src.write_text(json.dumps(x),encoding="utf-8")
            self.execute(src)
            self.assertGreater((Path(d)/"grid-通用.png").stat().st_size,1000)
            x["mols"][1]["分子式"]="C6H7N"
            src.write_text(json.dumps(x),encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"分子式"):
                self.execute(src)

    def test_19_short_example(self):
        text=(ROOT/"references/organic.md").read_text(encoding="utf-8")
        src_json=text.split("```json")[1].split("```")[0]
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"x.json"
            src.write_text(src_json,encoding="utf-8")
            self.execute(src)
            self.assertTrue((Path(d)/"x-学生.png").is_file())

    def test_20_generic_renderer(self):
        with tempfile.TemporaryDirectory() as d:
            for key in ("box","text"):
                src=Path(d)/"bad.json"
                dst=Path(d)/"bad.png"
                src.write_text(json.dumps({"type":"scheme","rows":[[{key:"A"},{"arrow":"光"},{key:"B"}]]}),encoding="utf-8")
                result=subprocess.run([sys.executable,str(ROOT/"scripts/draw.py"),str(src),"-o",str(dst)],capture_output=True)
                self.assertNotEqual(result.returncode,0)
                self.assertFalse(dst.exists())


    def test_21_readback(self):
        import vision
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"quiz.png"
            vision.make(path, "1254")
            self.assertTrue(vision.check(path, "1254"))
            self.assertFalse(vision.check(path, "1245"))

    def test_22_two_carbons(self):
        from nbdraw.structure import load, picture
        self.assertGreater(picture(load("C=C"))["w"], 28)


    def test_23_word_answer_space(self):
        import readdoc
        with tempfile.TemporaryDirectory() as d:
            doc = Document()
            p = doc.add_paragraph()
            p.add_run("　"*5)
            p.add_run("　"*12).underline = True
            p.add_run("普通文字").underline = True
            path = Path(d)/"blank.docx"
            doc.save(path)
            self.assertEqual(readdoc.read(str(path)).count("▲"), 1)

    def test_24_route_revision(self):
        import intake
        for req in ("只改第（6）问合成路线，保留原料","请对这份试卷提出修改意见，最后一问合成路线不满意，最好涉及官能团保护"):
            task, f, _, _ = intake.read(req, ["有机.docx"])
            self.assertEqual(task, "改题")
            self.assertIn("真实结构", f["配图"])
            self.assertFalse(intake.plan(task, f, False))
            self.assertNotIn("题型", intake.defaults(task, f))

    def test_25_intake(self):
        import intake
        task, f, _, _ = intake.read("帮我出几道化学题。", [])
        questions = intake.plan(task, f, False)
        self.assertIn("年级", questions)
        self.assertIn("范围", questions)
        self.assertLessEqual(len(questions), 4)
        task, f, _, _ = intake.read("高二选必二第二章说理题，不要晶体和配位，简单点。", [])
        self.assertFalse(intake.plan(task, f, False))



    def test_26_charge_and_atoms(self):
        spec={"type":"scheme","方程式":True,"rows":[[
            {"smiles":"CC(=O)O"},{"plus":1},{"smiles":"CCO"},
            {"arrow":["浓硫酸","△"],"反应":"酯化","rev":True},
            {"smiles":"CCOC(C)=O"},{"plus":1},{"smiles":"O"}]]}
        self.assertTrue(route.prepare(spec)["方程式"])
        spec["rows"][0]=spec["rows"][0][:-2]
        with self.assertRaisesRegex(ValueError,"守恒"): route.prepare(spec)

    def test_27_duplicate_labels(self):
        x=sample("order")
        x["rows"][-1][-1]["label"]="A"
        with self.assertRaisesRegex(ValueError,"不重复"): route.prepare(x)

    def test_28_clash(self):
        x=sample("order"); x["rows"][0][1]["arrow"]=["NaOH"]
        with self.assertRaisesRegex(ValueError,"对不上"): route.prepare(x)

    def test_29_bad_reason(self):
        x=sample(); x["rows"][0][1]["核据"]="已核对，没有问题"
        with self.assertRaisesRegex(ValueError,"核据"): route.prepare(x)

    def test_30_blank_all(self):
        x=sample(); x["设空"]=list("ABCD")
        with self.assertRaisesRegex(ValueError,"全部留空"): route.prepare(x)

    def test_31_conflicting_visibility(self):
        x=sample(); x["题面"]=True
        with self.assertRaisesRegex(ValueError,"设空"): route.prepare(x)

    def test_32_steps_on_turns(self):
        from nbflow import figures
        self.assertEqual(figures.steps(sample("order")),4)
        self.assertEqual(figures.steps(sample()),3)

    def test_33_extra_reactant_not_previous_product(self):
        x=sample("order")
        x["turns"][0].pop("反应")
        out=orgchem.route(x["rows"],x["turns"])
        self.assertFalse(any("B→C+苄胺" in msg for msg in out))
        self.assertTrue(any("B→C：" in msg for msg in out))

    def test_34_invalid_formula(self):
        x=sample(); x["rows"][0][0]["分子式"]="C6H6"
        with self.assertRaisesRegex(ValueError,"分子式"): route.prepare(x)

    def test_35_structure_label_and_smiles(self):
        x=sample();x["rows"][0][0]["smiles"]="Nc1ccccc1"
        with self.assertRaisesRegex(ValueError,"只写一个"): route.prepare(x)

    def test_36_random_structure(self):
        x=sample(); x["rows"][0][0]={"smiles":"N","label":"A"}
        with self.assertRaisesRegex(ValueError,"含碳"):route.prepare(x)

    def test_37_unchecked_route_not_promoted(self):
        from nbflow import figures,gates,store
        with tempfile.TemporaryDirectory() as d:
            t=store.create(d,{"编号":"X","任务":"配图","原话":"有机合成路线","需求":{"配图":"真实结构"},"约束":[]})
            store.write_json(t.path("图/r.json"),sample())
            self.assertTrue(figures.draw_all(t)[0][1])
            self.assertEqual(gates.run(t,["配图"])["配图"]["状态"],gates.MAN)

    def test_38_student_independence(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"路径.json"; path.write_text(json.dumps(sample()),encoding="utf-8")
            self.execute(path)
            teacher,student=[stamp.read(x) for x in route.names(str(path))]
            self.assertTrue(all(x.get("SMILES") for x in teacher["结构"]))
            self.assertFalse(any(x.get("SMILES") for x in student["结构"]))
            self.assertEqual(student["空框"],["B","C"])
            self.assertEqual(len(student["结构"]),2)
            self.assertEqual(teacher["空框"],[])

    def test_39_teacher_only_and_common(self):
        from nbflow import figures
        x=sample("order")
        self.assertIsNone(figures.outputs("r.json",x)["学生"])
        x["题面"]=True
        self.assertEqual(set(figures.outputs("r.json",x).values()),{"r-通用.png"})

    def test_40_stale_content(self):
        from nbflow import figures,store
        with tempfile.TemporaryDirectory() as d:
            t=store.create(d,{"任务":"配图"})
            x=sample()
            store.write_json(t.path("图/r.json"),x)
            self.assertTrue(figures.draw_all(t)[0][1])
            self.assertTrue(figures.fresh(t,"图/r.json",x))
            p=Path(t.path("图/r-教师.png")); data=bytearray(p.read_bytes())
            # 模拟图片内容改变却沿用原来源戳。
            i=data.index(b"IDAT")+8
            data[i]^=1
            p.write_bytes(data)
            self.assertFalse(figures.fresh(t,"图/r.json",x))
            self.assertFalse(figures.current(t))

    def test_41_manual_replaces_other_image(self):
        from nbflow import figures,store
        with tempfile.TemporaryDirectory() as d:
            t=store.create(d,{"任务":"配图"})
            x=sample()
            store.write_json(t.path("图/r.json"),x)
            self.assertTrue(figures.draw_all(t)[0][1])
            x["设空"]=["B"]
            store.write_json(t.path("图/r.json"),x)
            self.assertTrue(figures.gate(t,None,{})[0])
            self.assertTrue(figures.draw_all(t)[0][1])
            self.assertFalse(figures.gate(t,None,{})[0])

    def test_42_no_placeholder(self):
        from nbflow import figures,store
        with tempfile.TemporaryDirectory() as d:
            t=store.create(d,{"任务":"配图","原话":"画有机合成路线"})
            bad,_,_=figures.gate(t,None,{"配图":"有机物画出真实结构"})
            self.assertTrue(any("scheme" in x for x in bad))

    def test_43_answer_link_and_real_molecule(self):
        from nbflow import figures,store,blind
        from nbflow.text import Doc
        with tempfile.TemporaryDirectory() as d:
            t=store.create(d,{"任务":"命题"})
            store.write_json(t.path("图/r.json"),sample())
            store.write_json(t.path("图/b.json"),{"type":"structure","mols":[{"名称":"苯胺"}]})
            p=Path(t.path("试题.md"))
            p.write_text("18．有机合成路线\n%s ![图1](图/r-学生.png)\n%t ![图1](图/r-教师.png)\n（1）写出 B 的结构简式 [[![图](图/b.png)]]。",encoding="utf-8")
            self.assertTrue(all(x[1] for x in figures.draw_all(t)))
            doc=Doc(str(p))
            self.assertTrue(any("结构不同" in z for z in figures.structure(t,doc,{})[0]))
            store.write_json(t.path("图/b.json"),{"type":"structure","mols":[{"smiles":"O=C(C)Nc1ccccc1"}]})
            self.assertTrue(all(x[1] for x in figures.draw_all(t)))
            self.assertEqual(figures.structure(t,doc,{})[0],[])
            self.assertIn("图中结构",blind.shown(doc,"![B](图/b.png)"))
            store.write_json(t.path("设计.json"),{"图":[{"文件":"图/r.json","仅教师版":True}]})
            self.assertTrue(any("仅教师版" in z for z in figures.gate(t,doc,{})[0]))

    def test_44_molecule_sanity(self):
        self.assertEqual(route.prepare(route.SAMPLE)["分子式"],["C7H8O","C7H6O","C7H6O2"])


if __name__=="__main__": unittest.main(verbosity=2)
