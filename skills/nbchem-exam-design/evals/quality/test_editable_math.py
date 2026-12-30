"""直接看 Word 内部的公式、作用域和字形，保留旧稿的可读性。"""
import contextlib
import io
import re
from unittest.mock import patch
from zipfile import ZipFile
from xml.etree import ElementTree as ET

from helpers import Local, T
import build_paper as bp
import lint_paper
import readdoc
from readdoc import W, M
from nbflow import math_expr as mx, math_check as check

OLD="""# 晶胞计算
1．（2 分）半径 <i>r</i>＝75√3 pm，摩尔质量 <i>M</i>＝64.8 g/mol。
体对角线为 √3<i>a</i>，棱长为 <i>a</i>。
（1）AB＝√3<i>a</i>＝[[4<i>r</i>||4]]，<i>a</i>＝[[300||3]] pm。
"""
TABLE="""| 对象 | 甲 | 乙 | 丙 | 丁 | 戊 |
|---|---|---|---|---|---|
| 距离 | √3<i>a</i>/2 | √2<i>a</i>/2 | <i>a</i>/2 | √3<i>a</i>/2 | √3<i>a</i>/4 |
"""
COMPOUND=r"$a=\sqrt[3]{\frac{4M}{\rho N_{A}}}$，$\rho=\frac{4M}{N_{A}(a\times10^{-10})^3}\,\mathrm{g/cm}^{3}$。"


class Editable(Local):
    def build(self, raw, teacher=False, ext="docx"):
        path=self.tmp/(("teacher." if teacher else "student.")+ext)
        src=self.tmp/"题.md"
        src.write_text(raw,encoding="utf-8")
        with patch("sys.argv",["build_paper.py",str(src),"-o",str(path)]),contextlib.redirect_stdout(io.StringIO()):
            bp.main()
        return path

    def tamper(self,path,change):
        dest=self.tmp/"破损.docx"
        with ZipFile(path) as source, ZipFile(dest,"w") as out:
            for name in source.namelist():
                data=source.read(name)
                if name=="word/document.xml":
                    elem=ET.fromstring(data)
                    change(elem)
                    data=ET.tostring(elem)
                out.writestr(name,data)
        return dest

    def test_three_native_radicals_only_digit_under_bar(self):
        path=self.build(OLD)
        root=check.read(path)
        self.assertEqual(["3"]*3,[check.content(r.find(M+"e")) for r in root.iter(M+"rad")])
        self.assertEqual(["r=753pm","3a","AB=3a"],[re.sub(r"\s","",check.content(o)) for o in root.iter(M+"oMath")])
        text="".join(t.text or "" for t in root.iter(W+"t"))
        self.assertNotIn("√",text)
        self.assertIn("g/mol",text)
        self.assertNotIn("300",text)
        self.assertFalse(check.compare(bp.edition(OLD,False),path))
        self.assertFalse(lint_paper.examine(path,say=lambda *_:None)[0])

    def test_root_properties_and_math_italic(self):
        root=check.read(self.build(OLD))
        for obj in root.iter(M+"rad"):
            self.assertEqual("1",check.value(obj,M+"radPr/"+M+"degHide"))
            self.assertIsNotNone(obj.find(M+"deg"))
            self.assertFalse(check.content(obj.find(M+"deg")))
        for run in root.iter(M+"r"):
            self.assertEqual("Cambria Math",run.find(W+"rPr/"+W+"rFonts").get(W+"ascii"))
            if check.content(run) in ("r","a","A","B"):
                self.assertEqual("i",check.value(run,M+"rPr/"+M+"sty"))
            if check.content(run)=="pm": self.assertIsNotNone(run.find(M+"rPr/"+M+"nor"))

    def test_five_table_fractions(self):
        path=self.build(TABLE)
        table=check.read(path).find(".//"+W+"tbl")
        args=[tuple(check.content(f.find(M+k)) for k in ("num","den")) for f in table.iter(M+"f")]
        self.assertEqual([("3a","2"),("2a","2"),("a","2"),("3a","2"),("3a","4")],args)
        for f in table.iter(M+"f"): self.assertEqual("bar",check.value(f,M+"fPr/"+M+"type"))
        self.assertFalse(check.errors(path)+check.compare(TABLE,path))

    def test_figures_have_separately_editable_labels(self):
        from PIL import Image
        Image.new("RGB",(32,32),"white").save(self.tmp/"面.png")
        raw=r"![题图 $r=101\sqrt{2}\,\mathrm{pm}$](面.png){cm=1}"
        for line in (raw,"::: "+raw+"\n说明\n:::","细节 "+raw+" 如图。","| 图 |\n|---|\n| "+raw+" |"):
            with self.subTest(line=line):
                path=self.build(line)
                root=check.read(path)
                self.assertEqual(1,len(list(root.iter(W+"drawing"))))
                self.assertEqual(1,len(list(root.iter(M+"rad"))))
                self.assertFalse(check.compare(line,path))

    def test_derivations_only_in_teacher(self):
        src=OLD+"%t{\n## 解析\n"+COMPOUND+"\n%t}"
        student,teacher=[self.build(src,x) for x in (False,True)]
        a,b=map(check.read,(student,teacher))
        self.assertEqual(0,len(list(a.iter(M+"f"))))
        self.assertEqual(2,len(list(b.iter(M+"f"))))
        self.assertEqual(3,len(list(b.iter(M+"sSup"))))
        self.assertEqual(2,len(list(b.iter(M+"sSub"))))
        self.assertEqual("3",check.content(list(b.iter(M+"rad"))[-1].find(M+"deg")))
        self.assertFalse(check.errors(teacher)+check.compare(bp.edition(src,True),teacher))

    def test_mathml_uses_same_groups(self):
        html=self.build(TABLE+COMPOUND,ext="html").read_text(encoding="utf-8")
        for tag,count in (("mfrac",7),("mroot",1),("msqrt",4),("msup",3),("msub",2)):
            self.assertEqual(count,html.count("<"+tag+">"))
        self.assertNotIn(r"\sqrt",html)

    def test_only_last_formula_stays_with_its_stop(self):
        html=self.build(r"$a^2$，接着写 $b^2$。",ext="html").read_text(encoding="utf-8")
        self.assertIn('</math><span class="hp">，</span>接着写 <span class="nw"><math',html)
        self.assertIn('</math>。</span>',html)

    def test_math_label_in_nested_diagrams(self):
        from nbflow import figures
        for spec in ({"元素":[{"画":"圆","文字":"75√3 pm"}]},
                     {"标注":[{"text":r"$a^2$"}]}, {"items":[{"label":r"\frac{1}{2}"}]},
                     {"labels":{"A":"a/2"}}):
            self.assertTrue(figures.math_label(spec))
        self.assertFalse(figures.math_label({"备注":"75√3 pm","文字":"打√ A","label":"g/mol","SMILES":"C/C=C/C"}))

    def test_solubility_variable_and_seconds(self):
        root=check.read(self.build(r"$K_{sp}=4s^3$，$t=4\,\mathrm{s}$，$5 s$"))
        runs=[x for x in root.iter(M+"r") if check.content(x)=="s"]
        self.assertEqual(["","i","",""],[check.value(r,M+"rPr/"+M+"sty") for r in runs])

    def test_no_unverified_print_pass_with_math(self):
        from nbflow import gates, editions, store
        task,doc=self.make(OLD)
        task.update(仅排版=True,需求={"排版版别":"学生版"})
        name="测试-学生版.docx"
        path=self.build(OLD)
        self.assertIn("PDF",check.pending(path,False))
        with patch.dict("sys.modules",pymupdf=None):
            self.assertIn("PyMuPDF",check.pending(path,True))
        self.assertFalse(check.pending(path,True))
        path.rename(task.path(name))
        ctx=gates.Ctx(task)
        task["排版"]={"成品":task.prints([name]),"源":store.digest(doc.path),"图":ctx.pictures(),
                      "程序":gates.code(),"页脚":"化学","分版":editions.settings(task)}
        state,msg,bad,ask=gates._run("版面",ctx)
        self.assertEqual(gates.MAN,state,(msg,bad,ask))
        self.assertIn("缺少同版 PDF"," ".join(ask))

    def test_roundtrip_preserves_indices_units_and_scopes(self):
        raw=COMPOUND+r" $x_i^{2}=\frac{\sqrt{3a}}{2}$"
        original=self.build(raw)
        text=readdoc.read(original)
        self.assertIn(r"\sqrt[3]{\frac",text)
        self.assertIn(r"\mathrm{g/cm}",text)
        reflow=self.build(text,True)
        self.assertFalse(check.errors(reflow)+check.compare(raw,reflow))

    def test_column_ions_chemical_conditions_unchanged(self):
        raw="ce{SO4^2-}、ce{NH4^+}，ce{H2} + ce{Cl2} =[光照]= 2ce{HCl}。"
        path=self.build(raw)
        self.assertIn("SO_{4}^{2−}",readdoc.read(path))
        self.assertFalse(check.errors(path)+check.compare(raw,path))

    def test_mark_and_units_are_not_formulas(self):
        raw="判断题。正确的打“√”，错误的打×。请打√ A。g/mol，m/s，V/L，mol/L，t/min，日期 3/4，第1/2页。"
        path=self.build(raw)
        self.assertEqual(2,readdoc.read(path).count("√"))
        self.assertFalse(list(check.read(path).iter(M+"oMath")))
        self.assertFalse(check.errors(path)+list(mx.warnings(raw)))

    def test_ambiguous_old_radical_requires_review(self):
        for old in ("√3a","√ab","√3/2","√a+b"):
            self.assertTrue(list(mx.warnings(old)))
        for explicit in (OLD,r"$\sqrt{3a}$",r"$\sqrt{3}a$","√（3a）","√(3a)"):
            self.assertFalse(list(mx.warnings(explicit)))

    def test_ordinary_glyph_even_when_split_and_in_table(self):
        from docx import Document
        d=Document()
        p=d.add_table(1,1).cell(0,0).paragraphs[0]
        p.add_run("75√")
        p.add_run("3 pm")
        d.add_paragraph("半径为 a/2")
        path=self.tmp/"旧稿.docx"
        d.save(path)
        faults=" ".join(lint_paper.examine(path,say=lambda *_:None)[0])
        self.assertIn("m:rad",faults)
        self.assertIn("m:f",faults)
        self.assertIn("教师版"," ".join(lint_paper.examine(self.build(OLD),path,say=lambda *_:None)[0]))

    def test_invalid_arguments_are_not_printed_as_text(self):
        for raw in (r"$\sqrt{}$",r"$\frac{2}{}$",r"$\frac{a}$",r"$a^{}$",r"$\bad{3}$",r"$\sqrt{3}",r"$a/b/c$",r"\sqrt{3}",r"$\mathrm{√3}$"):
            with self.subTest(raw=raw),self.assertRaises(mx.FormulaError):
                bp.tokens(raw)
        self.assertTrue(T.sketch(r"$\frac{3}$"))
        self.assertFalse(T.sketch(COMPOUND))

    def test_detect_flattened_fraction_or_empty_root(self):
        path=self.build(TABLE)
        def damage(root):
            next(root.iter(M+"type")).set(M+"val","lin")
            next(root.iter(M+"rad")).find(M+"e").clear()
            next(root.iter(M+"den")).clear()
        issues="".join(check.errors(self.tamper(path,damage)))
        for tip in ("根式","分母","m:type=bar"): self.assertIn(tip,issues)

    def test_detect_wrong_variable_and_unit_style(self):
        path=self.build(OLD)
        def damage(root):
            for run in root.iter(M+"r"):
                if check.content(run)=="r": run.find(M+"rPr/"+M+"sty").set(M+"val","p")
                if check.content(run)=="pm":
                    pr=run.find(M+"rPr")
                    pr.clear()
                    ET.SubElement(pr,M+"sty",{M+"val":"i"})
        issues="".join(check.errors(self.tamper(path,damage)))
        self.assertIn("斜体",issues)
        self.assertIn("正体",issues)

    def test_scope_count_and_coefficient_checked_against_source(self):
        raw=r"$r=75\sqrt{3}a$"
        for changed in (r"$r=75\sqrt{3a}$",r"$r=7\sqrt{3}a$","半径",raw+raw):
            self.assertTrue(check.compare(raw,self.build(changed)))

    def test_legacy_fraction_inside_blank_stays_private(self):
        raw="1．分得 [[1/8||3]]，推导 [[$"+r"\sqrt[3]{\frac{8}{27}}"+"$||7]]。"
        self.assertEqual(0,len(list(check.read(self.build(raw)).iter(M+"oMath"))))
        self.assertEqual(2,len(list(check.read(self.build(raw,True)).iter(M+"f"))))
