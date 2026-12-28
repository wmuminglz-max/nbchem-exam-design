"""跨端中文渲染和路径。独立验证局部字体配置，避免写入用户目录。"""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
from nbflow import rendering as render


class Rendering(unittest.TestCase):
    def test_pdf_repeated_notdef(self):
        self.assertTrue(render.missing((ord(c),"A",0) for c in "第十八题有机结构转化"))

    def test_pdf_repeated_blank(self):
        self.assertTrue(render.missing((ord("第"),"Unavailable",2) for i in range(100)))

    def test_pdf_readable(self):
        self.assertFalse(render.missing((ord(c),"Songti",ord(c)) for c in "高中化学试卷中有机合成路线的选择"))

    def test_formula(self):
        self.assertFalse(render.missing((ord(c),"A",0) for c in "FeO+H2=Fe+H2O"))

    def test_fontconfig_user_setting(self):
        with patch.object(sys,"platform","darwin"),patch.dict(os.environ,{"FONTCONFIG_FILE":"user-choice"}):
            self.assertEqual(render.font_env("absent"),{})

    def test_fontconfig_paths(self):
        with tempfile.TemporaryDirectory() as t,patch.object(sys,"platform","darwin"),patch.dict(os.environ,{"FONTCONFIG_FILE":""}),patch.object(Path,"is_dir",return_value=True):
            d=Path(t)/"中文 & space"
            d.mkdir()
            opts=render.font_env(d)
            p=Path(opts["FONTCONFIG_FILE"])
            self.assertEqual(p.parent,d)
            self.assertEqual(ET.parse(p).findtext("cachedir"),str(d/"fontcache"))
            self.assertEqual(os.environ.get("FONTCONFIG_FILE"),"")

    def test_windows_office(self):
        with tempfile.TemporaryDirectory() as t,patch.object(sys,"platform","win32"),patch.dict(os.environ,{"PROGRAMFILES":t}),patch.object(render.shutil,"which",return_value=None):
            f=Path(t)/"LibreOffice"/"program"/"soffice.exe"
            f.parent.mkdir(parents=True);f.touch()
            self.assertEqual(render.office(),str(f))

    def test_path_priority(self):
        with patch.object(render.shutil,"which",return_value="/测试目录 有空格/soffice"):
            self.assertEqual(render.office(),"/测试目录 有空格/soffice")


class PairedScripts(unittest.TestCase):
    """排版与读回用同一组离子，分别检查内容、位置与错例。"""
    def setUp(self):
        import build_paper
        self.bp = build_paper
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)

    def word(self, src, teacher=False):
        import readdoc
        from zipfile import ZipFile
        style = self.bp.STYLES["zhejiang"]
        dest = self.base / "试卷.docx"
        blocks, _ = self.bp.parse(self.bp.edition(src, teacher).splitlines(), 41.5)
        self.bp.to_docx(blocks, str(dest), style, str(self.base), "化学")
        with ZipFile(dest) as archive:
            self.assertFalse(any(f.startswith("word/media/") for f in archive.namelist()))
            xml = ET.fromstring(archive.read("word/document.xml"))
        return xml, readdoc.read(str(dest))

    def office_xml(self):
        from nbflow.option_equations import office_source
        from readdoc import read
        from zipfile import ZipFile
        doc = self.base/"试卷.docx"
        before = doc.read_bytes()
        temp = office_source(doc, self.base/"打印")
        self.assertNotEqual(doc, temp)
        self.assertEqual(before, doc.read_bytes())
        self.assertEqual(read(str(doc)),read(str(temp)))
        with ZipFile(temp) as z:
            return ET.fromstring(z.read("word/document.xml"))

    def test_word_without_math_needs_no_copy(self):
        from nbflow.option_equations import office_source
        self.word("1. 将 ce{Fe^3+} 加入水中，下列说法不正确的是")
        doc = self.base/"试卷.docx"
        self.assertEqual(office_source(doc,self.base),doc)

    def test_pdf_input_cannot_replace_word(self):
        from nbflow.option_equations import office_source
        self.word("溶液中含 ce{SO4^2-}")
        dest = self.base/"pdf-input"/"试卷.docx"
        dest.parent.mkdir()
        before = (self.base/"试卷.docx").read_bytes()
        dest.write_bytes(before)
        with self.assertRaises(ValueError):
            office_source(dest, self.base)
        self.assertEqual(before,dest.read_bytes())

    def test_catch_leaked_pdf_layout(self):
        from nbflow.option_equations import office_source
        from lint_paper import position_errors
        self.word("1. 当溶液中有 ce{SO4^2-}，下列说法不正确的是\n2. 氮气和氢气 ce{N2} + ce{3H2} ⇌[催化剂|高温、高压]⇌ ce{2NH3}")
        doc = self.base/"试卷.docx"
        self.assertFalse(position_errors(doc))
        issues = " ".join(position_errors(office_source(doc,self.base)))
        self.assertIn("额外升降",issues)
        self.assertIn("可逆号",issues)

    def test_wps_split_conditions(self):
        from readdoc import W, _para
        for label, core, sym in (("电解","══","="),("△","══","="),("催化剂","⟶","→")):
            p = ET.Element(W+"p")
            def run(tag):
                return ET.SubElement(ET.SubElement(p,W+"r"),W+tag)
            run("t").text = "反应"
            run("fldChar").set(W+"fldCharType","begin")
            for part in (r"EQ \* jc0 \* hps15 \o(\s\up 6(",label,"),",core,")"):
                run("instrText").text = part
            run("fldChar").set(W+"fldCharType","end")
            run("t").text = "产物"
            self.assertEqual(_para(p),"反应"+sym+"["+label+"]"+sym+"产物")

    def test_wps_cached_field(self):
        from readdoc import W, _para
        p = ET.Element(W+"p")
        a = ET.SubElement(p,W+"fldSimple",{W+"instr":r"EQ \o(\s\up 6(光照),══)"})
        ET.SubElement(ET.SubElement(a,W+"r"),W+"t").text = "══"
        b = ET.SubElement(p,W+"fldSimple",{W+"instr":"PAGE"})
        ET.SubElement(ET.SubElement(b,W+"r"),W+"t").text = "12"
        self.assertEqual(_para(p),"=[光照]=12")

    def test_other_fields_untouched(self):
        from readdoc import _wps_condition
        for raw in (r"EQ \o(\s\up 6(shàng),上)", r"EQ \o(\s\up 6(水),══) more",
                    r"PAGE", r"EQ \o(\s\up 6(△),══", r"EQ \o(\s\up 6(\f(a,b)),══)"):
            self.assertIsNone(_wps_condition(raw))

    def test_detect_lost_pdf_condition(self):
        xml,_ = self.word("在催化剂作用下 ce{N2} + ce{3H2} ⇌[催化剂|高温、高压]⇌ ce{2NH3}")
        text = "在催化剂作用下 N2 + 3H2 高温、高压 2NH3"
        self.assertIn("反应条件", render._critical_content(xml,text))
        self.assertFalse(render._critical_content(xml,text+"\n催 化 剂"))

    def test_detect_missing_pdf_ion(self):
        xml,_ = self.word("已知 ce{SO4^2-}、ce{CO3^2-} 和 ce{NH4^+} 的结构")
        self.assertIn("离子", render._critical_content(xml,"已知 、 和 的结构"))
        self.assertFalse(render._critical_content(xml,"已知 SO₄²⁻、CO₃²⁻ 和 NH₄⁺ 的结构"))

    def test_detect_repeated_picture_loss(self):
        xml=ET.fromstring('<doc xmlns:p="http://schemas.openxmlformats.org/drawingml/2006/picture"><p:pic/><p:pic/></doc>')
        self.assertIn("嵌图数量不足",render._critical_content(xml,"",1))
        self.assertFalse(render._critical_content(xml,"",2))

    def test_ruby_only_lost_from_pdf(self):
        xml,_ = self.word("电解水　ce{2H2O} =[电解]= ce{2H2}↑ + ce{O2}↑")
        self.assertIn("反应条件",render._critical_content(xml,"电解水 2H2O ══ 2H2 ↑ + O2 ↑"))
        self.assertFalse(render._critical_content(xml,"电解水 2H2O 电解 ══ 2H2 ↑ + O2 ↑"))

    def test_reaction_table_reserves_math_width(self):
        from readdoc import W
        reaction = "ce{NH4^+} + ce{OH^-} =[△]= ce{NH3}↑ + ce{H2O}"
        xml, text = self.word("| 实验 | 反应式 |\n|---|---|\n|连续标注|"+reaction+"|")
        grid = [int(cell.get(W+"w"))/20 for cell in xml.iter(W+"gridCol")]
        self.assertGreater(grid[1],self.bp.option_width(reaction,10)+13)
        self.assertLessEqual(sum(grid),415.3)
        row = list(xml.iter(W+"tr"))[-1]
        self.assertIsNotNone(row.find(f"{W}trPr/{W}cantSplit"))
        self.assertIn("=[△]=",text)
        self.assertIn("H_{2}O",text)

    def test_reaction_table_in_narrow_frame(self):
        rows = [["项目","反应式","说明"],["反应","ce{N2} + ce{3H2} ⇌[催化剂|高温、高压]⇌ ce{2NH3}","保持温度不变" * 6]]
        widths = self.bp.column_widths(rows,10,298)
        self.assertAlmostEqual(sum(widths),298)
        self.assertTrue(all(x>0 for x in widths))
        self.assertLess(widths[0],widths[1])

    def test_browser_table_has_space_for_both_conditions(self):
        source = "| 名称 | 反应式 |\n|--|--|\n|合成氨|ce{N2} + ce{3H2} ⇌[催化剂|高温、高压]⇌ ce{2NH3}|"
        parts, _ = self.bp.parse(source.splitlines(),41.5)
        html = self.bp.Html(self.bp.STYLES["zhejiang"],str(self.base),"化学").page(parts)
        self.assertIn('td:has(.up:not(:empty)){padding-top:',html)
        self.assertIn('td:has(.dn:not(:empty)){padding-bottom:',html)
        self.assertIn('<span class="up">催化剂',html)
        self.assertIn('<span class="dn">高温',html)

    def test_table_scripts_clear_bottom_rule(self):
        from readdoc import W
        xml,_=self.word("|名称|离子|\n|---|---|\n|硫酸根|ce{SO4^2-}|")
        pad = list(xml.iter(W+"tcMar"))
        self.assertEqual(len(pad),1)
        self.assertGreaterEqual(int(pad[0].find(W+"bottom").get(W+"w")),40)

    def test_short_question_together(self):
        from nbflow import option_equations as oe
        from readdoc import W
        ending = "下列结论不正确的是"
        text = "已知" + "甲"*30 + "，" + ending
        with patch.object(oe,"needs_breaks",side_effect=lambda ss,st:{k:True for k in ss}):
            xml, result = self.word(text)
        self.assertTrue(result.endswith("\n"+ending))
        self.assertEqual(next(xml.iter(W+"em")).get(W+"val"),"underDot")
        with patch.object(oe,"needs_breaks",side_effect=lambda ss,st:{k:False for k in ss}):
            self.assertEqual(self.word(text)[1],text)
        self.assertIsNone(oe.final_prompt("A. 已知条件，"+ending))
        self.assertIsNone(oe.final_prompt("溶液中，以下现象可以观察到"))
        self.assertEqual(oe.final_prompt("已知条件，以下说法<em>错误</em>的是")[0],"已知条件，")

    def test_no_extra_break_for_short_question(self):
        from nbflow import option_equations as oe
        text = "已知反应，下列说法正确的是"
        with patch.object(oe,"needs_breaks", side_effect=AssertionError("无需试排")):
            self.assertEqual(self.word(text)[1],text)
        html = self.bp.Html(self.bp.STYLES["zhejiang"],str(self.base),"化学")
        self.assertTrue(html.inline_reaction(text,stem=True).endswith('<span class="nw">下列说法正确的是</span>'))

    def test_continue_item_across_page(self):
        from nbflow.text import Doc
        f=self.base/"分页.md"
        for token in ("---","%s ---","%s{\n---\n%s}"):
            with self.subTest(marker=token):
                f.write_text("18．（4 分）已知条件。\n（1）写出 [[盐]]。\n"+token+
                    "\n（2）如图 2 所示。\n![图 2](图/原料.png)\n① 写出 [[X]]。\n② 说明理由。\n"
                    "---\n19．（2 分）另题。\n（1）写出 [[Y]]。\n%t{\n## 参考答案\n（3）解析\n%t}",encoding="utf-8")
                doc=Doc(str(f))
                self.assertEqual([x.no for x in doc.items],["18","19"])
                self.assertEqual(list(doc.item(18).parts),[1,2])
                self.assertIn("图/原料.png",doc.item(18).parts[2])
                self.assertEqual(doc.item(18).blanks[1]["label"],"（2）①")
                self.assertNotIn("另题",doc.item(18).text)
                self.assertEqual(list(doc.item(19).parts),[1])
                self.assertNotIn("解析",doc.item(19).text)
                self.assertEqual(doc.total,6)

    def test_page_and_heading_still_end_item(self):
        from nbflow.text import Doc
        f=self.base/"章节.md"
        f.write_text("7．选择题\nA. 甲\nB. 乙\n---\nC. 丙\nD. 丁\n---\n## 选做部分\n（1）卷头说明\n8．另题",encoding="utf-8")
        doc=Doc(str(f))
        self.assertEqual(doc.item(7).options["D"],"丁")
        self.assertFalse(doc.item(7).parts)
        self.assertNotIn("卷头说明",doc.item(7).text)

    def test_mixed_chinese_and_ions(self):
        from readdoc import W, M
        for word in ("不正确", "合理"):
            with self.subTest(word=word):
                xml, text = self.word("2. 已知 ce{SO4^2-}、ce{CO3^2-} 和 ce{NH4^+} 的结构，下列说法<em>"+word+"</em>的是")
                p = next(xml.iter(W+"p"))
                self.assertEqual(p.find(f"{W}pPr/{W}textAlignment").get(W+"val"),"center")
                self.assertFalse(p.findall(f"{W}r/{W}rPr/{W}position"))
                self.assertEqual(len(list(p.iter(W+"em"))),1)
                self.assertEqual(next(p.iter(W+"em")).get(W+"val"),"underDot")
                # 逐个核对打印副本上的补偿，不能溢出到交付稿。
                p = next(self.office_xml().iter(W+"p"))
                self.assertEqual(p.find(f"{W}pPr/{W}spacing").get(W+"lineRule"), "atLeast")
                runs = {r.findtext(W+"t"):r for r in p.findall(W+"r")}
                def pos(key):
                    tag = runs[key].find(f"{W}rPr/{W}position")
                    return None if tag is None else tag.get(W+"val")
                self.assertEqual(pos("的是"), "3")
                self.assertEqual(pos(word), "-2")
                self.assertIsNone(pos(next(k for k in runs if k.startswith("2."))))
                self.assertEqual(runs[word].find(f"{W}rPr/{W}em").get(W+"val"), "underDot")
                self.assertTrue(text.endswith(word+"的是"))
                self.assertEqual(len(list(p.iter(M+"sSubSup"))), 3)
                for pair in p.iter(M+"sSubSup"):
                    self.assertEqual(pair.find(f"{M}sSubSupPr/{M}alnScr").get(M+"val"),"1")
                    families = [f.get(W+"ascii") for f in pair.iter(W+"rFonts")]
                    self.assertGreaterEqual(len(families),3)
                    self.assertEqual(set(families), {"Times New Roman"})

    def test_plain_emphasis_no_paired_offset(self):
        from readdoc import W
        xml, text = self.word("3. 将 ce{Fe^3+} 加入水中，下列说法<em>不正确</em>的是")
        marked = [r for r in xml.iter(W+"r") if r.find(f"{W}rPr/{W}em") is not None]
        self.assertEqual(len(marked), 1)
        self.assertIsNone(marked[0].find(f"{W}rPr/{W}position"))
        self.assertIn("Fe^{3+}", text)

    def test_math_uses_ephemeral_font_profile(self):
        cfg = render.paper_profile(self.base)/"user"/"registrymodifications.xcu"
        doc = ET.parse(cfg)
        props = {p.get("{http://openoffice.org/2001/registry}name"):p.findtext("value") for p in doc.iter("prop")}
        self.assertEqual(props["Name"], "Times New Roman")
        self.assertEqual(props["NumberFont"],props["TextFont"])
        self.assertEqual(props["IndexSize"],"65")
        cfg.write_text("keep",encoding="utf-8")
        render.paper_profile(self.base)
        self.assertEqual(cfg.read_text(encoding="utf-8"),"keep")

    def test_reversible_width_and_direction(self):
        from nbflow.option_equations import reversible_span
        a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
        wp = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
        self.assertEqual(reversible_span("催化剂","高温、高压",10),37.5)
        self.assertEqual(reversible_span("高温、高压","催化剂",10),37.5)
        self.assertEqual(reversible_span("催化剂","",10),22.5)
        self.assertGreaterEqual(reversible_span("△","",10),15)
        eq = "ce{N2} + ce{3H2} ⇌[催化剂|高温、高压]⇌ ce{2NH3}"
        xml, text = self.word(eq+"\n"+eq)
        self.assertEqual(text.count("⇌[催化剂|高温、高压]⇌"),2)
        from readdoc import W, M
        self.assertFalse(list(xml.iter(wp+"docPr")))
        self.assertFalse(any(n.tag.endswith("AlternateContent") for n in xml.iter()))
        self.assertEqual(len(list(xml.iter(M+"limUpp"))),2)
        low = list(xml.iter(M+"limLow"))
        self.assertEqual(len(low),2)
        for obj in low:
            arrow = obj.find(f"{M}e/{M}r")
            self.assertEqual(arrow.findtext(M+"t"),"⇌")
            self.assertEqual(arrow.find(f"{W}rPr/{W}w").get(W+"val"),"440")
        xml = self.office_xml()
        self.assertEqual(len(set(p.get("id") for p in xml.iter(wp+"docPr"))),2)
        path = next(xml.iter(a+"path"))
        pts = [(int(p.get("x")),int(p.get("y"))) for p in path.iter(a+"pt")]
        self.assertEqual(len(pts),6)
        self.assertEqual(pts[1][0]-pts[0][0],37.5*12700)
        self.assertEqual(pts[3][0]-pts[4][0],37.5*12700)
        self.assertLess(pts[0][1],pts[3][1])
        self.assertLess(pts[2][1],pts[1][1])
        self.assertGreater(pts[5][1],pts[4][1])

    def test_editable_reversible_conditions_in_table(self):
        from readdoc import W, _body
        xml, text = self.word("ce{N2} + ce{3H2} ⇌[催化剂|高温、高压]⇌ ce{2NH3}")
        p = next(xml.iter(W+"p"))
        from readdoc import M
        top = next(p.iter(M+"limUpp")).find(M+"lim")
        next(top.iter(M+"t")).text = "铁催化剂"
        body = ET.Element(W+"body")
        cell = ET.SubElement(ET.SubElement(ET.SubElement(body,W+"tbl"),W+"tr"),W+"tc")
        cell.append(p)
        copied = _body(body)[0]
        self.assertEqual(copied, text.replace("催化剂","铁催化剂"))
        self.assertEqual(copied.count("高温、高压"),1)

    def test_reversible_plain_and_lower_only(self):
        xml, text = self.word("ce{N2} + ce{3H2} ⇌ ce{2NH3}")
        self.assertNotIn("NBchem-Reversible-",ET.tostring(xml,encoding="unicode"))
        self.assertIn("⇌",text)
        xml, text = self.word("ce{H2} + ce{I2} ⇌[|加热]⇌ ce{2HI}")
        self.assertIn("⇌[|加热]⇌",text)

    def test_ion_equation_roundtrip(self):
        from readdoc import M
        from chemcheck import parse
        raw = "ce{HCO3^-} + ce{OH^-} = ce{CO3^2-} + ce{H2O}"
        xml, text = self.word(raw)
        self.assertEqual(text, "HCO_{3}^{−} + OH^{−} ══ CO_{3}^{2−} + H_{2}O")
        self.assertEqual(parse(text.split("══ ")[1].split(" + ")[0]), ({"C": 1, "O": 3}, -2))
        pairs = list(xml.iter(M + "sSubSup"))
        self.assertEqual(len(pairs), 2)
        for pair in pairs:
            self.assertEqual(pair.find(f"{M}sSubSupPr/{M}alnScr").get(M + "val"), "1")
            self.assertEqual(len(list(pair.iter(M + "nor"))), 3)
        self.assertEqual([x.text for x in pairs[-1].iter(M + "t")], ["CO","3","2−"])

    def test_four_input_forms(self):
        import readdoc
        forms = ["ce{CO3^2-}", "CO_{3}^{2-}", "CO₃²⁻", "CO^{2−}_{3}"]
        xml, text = self.word("\n".join(c + ". " + a for c, a in zip("ABCD", forms)))
        self.assertEqual(len(list(xml.iter(readdoc.M + "sSubSup"))), 4)
        self.assertEqual(text.count("CO_{3}^{2−}"), 4)

    def test_no_cross_group_or_single(self):
        from readdoc import M
        xml, text = self.word("ce{[Fe(CN)6]^3-} ce{Fe^3+} ce{H2O} ce{CuSO4·5H2O} CO_{3} ^{2−}")
        self.assertEqual(list(xml.iter(M + "sSubSup")), [])
        self.assertEqual(text, "[Fe(CN)_{6}]^{3−} Fe^{3+} H_{2}O CuSO_{4}·5H_{2}O CO_{3} ^{2−}")

    def test_coefficient_and_multiple_sites(self):
        from readdoc import M
        xml, text = self.word("ce{2NH4^+}、ce{Cr2O7^2-}、ce{Al(OH)4^-}")
        self.assertEqual(text, "2NH_{4}^{+}、Cr_{2}O_{7}^{2−}、Al(OH)_{4}^{−}")
        self.assertEqual([p.find(f"{M}e/{M}r/{M}t").text for p in xml.iter(M+"sSubSup")], ["NH","O",")"])

    def test_stacked_width(self):
        w = self.bp.width
        self.assertAlmostEqual(w("ce{CO3^2-}"), w("CO^{2−}"))
        self.assertAlmostEqual(w("X_{12}^{+}"), w("X_{12}"))
        self.assertGreater(w("CO_{3} ^{2−}"), w("ce{CO3^2-}"))

    def test_mixed_styles(self):
        from readdoc import M, W
        xml, text = self.word("<b>M_{2}^{<i>n</i>+}</b>")
        self.assertEqual(text, "M_{2}^{n+}")
        self.assertEqual(len(list(xml.iter(W+"i"))), 1)
        self.assertEqual(len(list(xml.iter(M+"sSubSup"))), 1)
        self.assertGreaterEqual(len(list(xml.iter(W+"b"))), 3)

    def test_tables_and_answer_mask(self):
        from readdoc import M
        s = "| 名称 | 符号 |\n| --- | --- |\n| 硫酸根 | ce{SO4^2-} |\n填入 [[ce{NH4^+}]]。"
        student, body = self.word(s)
        key, solution = self.word(s, True)
        self.assertEqual(len(list(student.iter(M+"sSubSup"))), 1)
        self.assertEqual(len(list(key.iter(M+"sSubSup"))), 2)
        self.assertIn("▲", body)
        self.assertNotIn("NH", body)
        self.assertIn("NH_{4}^{+}", solution)

    def test_html_grid_same_cell(self):
        h = self.bp.Html(self.bp.STYLES["zhejiang"], self.tmp.name, "")
        html = h.rich("ce{HCO3^-} + ce{OH^-} = ce{CO3^2-} + ce{H2O}")
        self.assertEqual(html.count('class="scripts"'), 2)
        self.assertIn('<sub>3</sub><sup>2−</sup>', html)
        self.assertIn("grid-area:1/1;justify-self:start", h.page([]))
        self.assertIn("OH<sup>−</sup>", html)

    def test_read_pdf_charges(self):
        import readdoc
        def span(text, size, x, y):
            return dict(text=text, size=size, origin=(x,y))
        lines = [[span("加入足量",10,0,12),span("CO",10,41,10),span("3",6,55,12)],
                 [span("2−",6,55,6)], [span("2",10,0,28)]]
        class Page:
            def get_text(self, _):
                return {"blocks":[{"lines":[{"spans":s} for s in lines]}]}
        self.assertEqual(readdoc._page(Page()),"加入足量CO_{3}^{2−}\n2\n")
        lines[1][0]["origin"] = (10,6)
        self.assertIn("_{3}\n2−", readdoc._page(Page()))

    def test_lint_old_word_and_new(self):
        import lint_paper
        from docx import Document
        doc = Document()
        p = doc.add_paragraph("CO")
        p.add_run("3").font.subscript = True
        p.add_run("2−").font.superscript = True
        f = str(self.base/"试卷.docx")
        doc.save(f)
        self.assertTrue(any("同列" in msg for msg in lint_paper.typography(f)))
        self.word("ce{CO3^2-} ce{[Fe(CN)6]^3-} ce{Fe^2+} ce{H2O}")
        self.assertEqual(lint_paper.typography(f), [])

    def test_temporary_math_settings(self):
        f = render.paper_profile(self.base) / "user" / "registrymodifications.xcu"
        self.assertEqual(ET.parse(f).findtext(".//value"), "10")
        f.write_text("保留已有配置", encoding="utf-8")
        render.paper_profile(self.base)
        self.assertEqual(f.read_text(encoding="utf-8"), "保留已有配置")

    def picture(self, kind="orbital", name="图.png"):
        from PIL import Image
        import stamp
        path = self.base / name
        Image.new("RGB", (280, 156), "white").save(path, dpi=(288,288))
        stamp.write(str(path), {"类型":kind, "版本":"通用"})
        return path

    def word_picture(self, src):
        from zipfile import ZipFile
        blocks, _ = self.bp.parse(src.splitlines(), 41.5)
        dest = self.base/"配图.docx"
        self.bp.to_docx(blocks, str(dest), self.bp.STYLES["zhejiang"], self.tmp.name, "化学")
        with ZipFile(dest) as z:
            return ET.fromstring(z.read("word/document.xml")), str(dest)

    def test_pdf_filter_preserves_source_resolution(self):
        import json
        fmt, name, opts = render.pdf_filter().split(":",2)
        self.assertEqual((fmt,name),("pdf","writer_pdf_Export"))
        opts = json.loads(opts)
        self.assertEqual(opts["UseLosslessCompression"], {"type":"boolean","value":"true"})
        self.assertEqual(opts["ReduceImageResolution"], {"type":"boolean","value":"false"})
        cfg = render.paper_profile(self.base)/"user"/"registrymodifications.xcu"
        props = {p.get("{http://openoffice.org/2001/registry}name"):p.findtext("value") for p in ET.parse(cfg).iter("prop")}
        self.assertEqual(props["UseLosslessCompression"],"true")
        self.assertEqual(props["ReduceImageResolution"],"false")

    def test_word_graphic_native_pixels(self):
        import stamp
        from zipfile import ZipFile
        self.picture()
        _,path = self.word_picture("装置如下\n![](图.png){cm=3}")
        self.assertEqual(stamp.in_docx(path)[0]["字节"],(self.base/"图.png").read_bytes())
        with ZipFile(path) as archive:
            self.assertIn(b"doNotAutoCompressPictures", archive.read("word/settings.xml"))

    def test_physical_density_warn_only_at_larger_width(self):
        import stamp
        from nbflow.figures import _density
        self.picture()
        _,p = self.word_picture("![](图.png){cm=2}\n![](图.png){cm=5}")
        ask = _density(p,stamp.in_docx(p),"学生版",["原图","放大图"])
        self.assertEqual(len(ask),1)
        self.assertIn("放大图",ask[0])
        self.assertIn("142 PPI",ask[0])

    @staticmethod
    def _test_image(size=(240,160),ink=0,ext="PNG",alpha=False):
        from io import BytesIO
        from PIL import Image
        img = Image.new("RGBA" if alpha else "RGB",size,(255,255,255,0) if alpha else "white")
        img.putpixel((22,17),(ink,ink,ink,255) if alpha else (ink,ink,ink))
        b=BytesIO()
        img.save(b,format=ext)
        return b.getvalue()

    def _png_check(self,source,output):
        import pymupdf
        pics=[{"字节":x,"名":f"{n+1}.png"} for n,x in enumerate(source)]
        with pymupdf.open() as pdf:
            for data in output:
                page=pdf.new_page()
                page.insert_image(pymupdf.Rect(50,50,260,190),stream=data)
            infos=[x for pg in pdf for x in pg.get_image_info(xrefs=True)]
            return render._check_png(pdf,pics,infos)

    def test_pdf_graphic_shrunk_is_rejected(self):
        issue=self._png_check([self._test_image()],[self._test_image((120,80))])
        self.assertIn("240×160",issue)
        self.assertIn("缩放",issue)

    def test_pdf_graphic_reencoded_jpeg_is_rejected(self):
        issue=self._png_check([self._test_image()],[self._test_image(ext="JPEG")])
        self.assertIn("有损",issue)

    def test_pdf_graphic_same_size_different_line(self):
        self.assertIn("像素",self._png_check([self._test_image()],[self._test_image(ink=222)]))

    def test_pdf_graphic_transparent_to_white_paper(self):
        original=self._test_image(alpha=True)
        self.assertFalse(self._png_check([original],[self._test_image()]))
        self.assertFalse(self._png_check([original],[original]))

    def test_pdf_graphic_repeated_xref(self):
        one,two=self._test_image(),self._test_image(ink=128)
        self.assertFalse(self._png_check([one,two,one],[two,one,one]))
        self.assertTrue(self._png_check([one,two,one],[one,two,two]))

    def test_pdf_graphic_original_jpeg_allowed(self):
        jpg=self._test_image(ext="JPEG")
        self.assertFalse(self._png_check([jpg],[jpg]))

    def test_real_pdf_review_rejects_reduced_figure(self):
        import pymupdf
        self.picture()
        _,path = self.word_picture("![](图.png){cm=2}")
        out = self.base/"压缩图.pdf"
        with pymupdf.open() as pdf:
            pg=pdf.new_page()
            pg.insert_image(pymupdf.Rect(60,60,210,190),stream=self._test_image((140,78)))
            pdf.save(out)
        self.assertIn("280×156",render.pdf_problem(out,path))

    def test_clear_preview_is_streamed_one_page_at_a_time(self):
        from nbflow import look
        import pymupdf
        from types import SimpleNamespace
        with pymupdf.open() as pdf:
            for _ in range(2):pdf.new_page(width=144,height=216)
            pdf.save(self.base/"两页.pdf")
        task=SimpleNamespace(path=lambda f:self.base/f)
        with patch.object(look,"pages",return_value=[("pdf","两页.pdf")]):
            pages=look._render(task)
            self.assertIs(iter(pages),pages)
            self.assertEqual([(k,im.size) for k,im in pages],[("两页-第1页",(360,540)),("两页-第2页",(360,540))])

    def test_inline_lewis_and_orbital(self):
        import stamp, lint_paper
        from readdoc import W
        self.picture("lewis", "电子式.png")
        self.picture()
        doc, path = self.word_picture("A. 水\nB. 电子式为 ![](电子式.png){cm=2.4}\nC. 轨道表示式为 ![](图.png){cm=2.1}\nD. 二氧化碳")
        self.assertEqual([c.get(W+"val") for c in doc.iter(W+"textAlignment")], ["center","center"])
        self.assertEqual([c.get(W+"lineRule") for c in doc.iter(W+"spacing") if c.get(W+"line")],["atLeast","atLeast"])
        pads = [int(c.get("t")) for c in doc.iter() if c.tag.endswith("}srcRect")]
        self.assertLess(pads[1], pads[0])
        self.assertEqual([c["戳"]["类型"] for c in stamp.in_docx(path)], ["lewis","orbital"])
        self.assertEqual(lint_paper.position_errors(path), [])

    def test_inline_unequal_heights(self):
        self.picture()
        self.picture("lewis", "电子.png")
        doc, _ = self.word_picture("比较 ![](图.png){cm=1.8} 和 ![](电子.png){cm=2.25}。")
        heights = [int(c.get("cy")) for c in doc.iter() if c.tag.endswith("}extent")]
        self.assertEqual(len(heights), 2)
        self.assertLessEqual(abs(heights[0]-heights[1]),1)

    def test_standalone_graph_unchanged(self):
        from readdoc import W
        self.picture()
        xml,_ = self.word_picture("![第3题图](图.png){cm=4.2}")
        self.assertIsNone(xml.find(".//"+W+"textAlignment"))
        self.assertFalse(any(c.tag.endswith("}srcRect") for c in xml.iter()))
        self.assertEqual(xml.find(".//"+W+"jc").get(W+"val"),"center")

    def test_orbital_axis_only_with_valid_origin(self):
        f = self.picture()
        self.assertTrue(.31 < self.bp.picture_axis(f) < .34)
        self.assertEqual(self.bp.picture_axis(self.picture("lewis", "分子.png")), .5)
        from PIL import Image
        Image.new("RGB", (280, 156)).save(f, dpi=(288,288))
        self.assertEqual(self.bp.picture_axis(f), .5)

    def test_html_image_axis(self):
        self.picture()
        h = self.bp.Html(self.bp.STYLES["zhejiang"], self.tmp.name, "")
        self.assertIn('padding-top:', h.rich("轨道图 ![](图.png){cm=2.2}"))
        self.assertNotIn('padding-top:', h.img(("", "图.png", "2.2")))
        self.assertIn('img.in{vertical-align:middle}', h.page([]))

    def test_lint_baseline_picture(self):
        from docx import Document
        import lint_paper
        d = Document()
        p = d.add_paragraph("轨道表示式为")
        p.add_run().add_picture(str(self.picture()))
        f = self.base/"旧版.docx"
        d.save(f)
        msgs = lint_paper.position_errors(f)
        self.assertTrue(any("行内图" in msg for msg in msgs))
        self.assertTrue(any("轨道框" in msg for msg in msgs))

    def test_word_emphasis_under(self):
        import lint_paper
        from readdoc import W
        root, txt = self.word("14. 下列说法<em>不正确</em>的是\n15. 下列说法<em>错误</em>的是")
        self.assertEqual([e.get(W+"val") for e in root.iter(W+"em")],["underDot","underDot"])
        self.assertIn("不正确",txt)
        self.assertEqual(len(lint_paper.emphasized(str(self.base/"试卷.docx"))),2)

    def test_missing_emphasis_fallback(self):
        from readdoc import W
        root,_ = self.word("1. 下列关于水的叙述不正确的是\n2. 以下分析错误的是\n3. 下列说法正确的是\n解析中提及“不正确的是”")
        marked = [c.findtext(W+"t") for c in root.iter(W+"r") if c.find(W+"rPr/"+W+"em") is not None]
        self.assertEqual(marked, ["不正确","错误"])

    def test_html_emphasis_under(self):
        h = self.bp.Html(self.bp.STYLES["zhejiang"], self.tmp.name, "")
        self.assertIn('text-emphasis-position:under right', h.page([]))
        self.assertEqual(h.rich("下列说法不正确的是"), "下列说法<em>不正确</em>的是")

    def test_reject_emphasis_over_previous_line(self):
        import lint_paper
        from docx import Document
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        d=Document()
        run=d.add_paragraph("下列说法").add_run("不正确")
        em=OxmlElement("w:em");em.set(qn("w:val"),"dot")
        run._r.get_or_add_rPr().append(em)
        f=str(self.base/"错例.docx");d.save(f)
        self.assertEqual(lint_paper.emphasized(f),set())
        self.assertTrue(any("着重号" in s for s in lint_paper.typography(f)))

    def test_condition_geometry(self):
        from readdoc import W
        root,txt=self.word("@ ce{2H2O} =[电解]= ce{2H2}↑ + ce{O2}↑")
        self.assertIn("=[电解]=",txt)
        pr=root.find(".//"+W+"rubyPr")
        self.assertEqual(pr.find(W+"rubyAlign").get(W+"val"),"center")
        self.assertLess(int(pr.find(W+"hpsBaseText").get(W+"val")),16)
        self.assertLess(int(pr.find(W+"hpsRaise").get(W+"val")),15)
        self.assertEqual(root.find(".//"+W+"spacing").get(W+"line"),"450")

    def test_mixed_conditions_not_concatenated(self):
        from readdoc import M
        root,txt = self.word("@ ce{C2H4} + ce{H2} →[催化剂|△]→ ce{C2H6}\n@ ce{2SO2} + ce{O2} ⇌[催化剂|△]⇌ ce{2SO3}")
        self.assertEqual(len(list(root.iter(M+"limUpp"))), 2)
        self.assertEqual(len(list(root.iter(M+"limLow"))), 2)
        self.assertIn("→[催化剂|△]→",txt)
        self.assertIn("⇌[催化剂|△]⇌",txt)
        self.assertNotIn("，△",txt)

    def test_ion_and_condition_same_line(self):
        from readdoc import M, W
        xml,txt = self.word("@ ce{2HCO3^-} =[加热]= ce{CO3^2-} + ce{CO2}↑ + ce{H2O}")
        self.assertEqual(xml.find(".//"+W+"textAlignment").get(W+"val"),"center")
        self.assertEqual(len(list(xml.iter(M+"sSubSup"))), 2)
        self.assertIn("=[加热]=",txt)
        self.assertIn("CO_{3}^{2−}",txt)
        self.assertNotIn("\u00a0",txt)

    def test_lower_only_label(self):
        _,txt = self.word("@ ce{CaCO3} =[|△]= ce{CaO} + ce{CO2}↑")
        self.assertIn("=[|△]=",txt)

    def test_ordinary_ruby_readback(self):
        import readdoc
        r=ET.fromstring('<r xmlns="'+readdoc.W[1:-1]+'"><ruby><rt><r><t>huà</t></r></rt><rubyBase><r><t>化</t></r></rubyBase></ruby></r>')
        self.assertEqual(readdoc._run(r),"化")

    def test_break_before_following_paragraph(self):
        from readdoc import W
        xml,txt = self.word("上一页末段\n---\n下一页首段")
        paragraphs=list(xml.iter(W+"p"))
        self.assertEqual(len(paragraphs),2)
        self.assertIsNotNone(paragraphs[-1].find(W+"pPr/"+W+"pageBreakBefore"))
        self.assertIsNone(xml.find(".//"+W+"br"))

    def test_keep_side_figure_caption(self):
        from readdoc import W
        self.picture("energy")
        doc,_ = self.word_picture("下列说法不正确的是\n::: ![第14题图](图.png){cm=4}\nA. 甲\nB. 乙\nC. 丙\nD. 丁\n:::")
        self.assertIsNotNone(doc.find(".//"+W+"cantSplit"))
        self.assertIsNotNone(doc.find(".//"+W+"keepNext"))

    def test_local_baseline_for_multiple_ions(self):
        import readdoc
        class Page:
            def get_text(self,_):
                seg = [dict(text=t, size=sz, origin=(x,y)) for x,(t,sz,y) in
                       enumerate([("HCO",10,11.1),("Cr",10,10),("2",6,11.3),("O",10,11.1)])]
                return {"blocks":[{"lines":[{"spans":seg}]}]}
        self.assertIn("Cr_{2}O",readdoc._page(Page()))

    def test_partial_mark_in_high_numbered_question(self):
        import lint_paper
        self.word("15. 下列说法<em>不</em>正确的是")
        self.assertTrue(any("不完整" in x for x in lint_paper.position_errors(self.base / "试卷.docx")))

    def test_lint_high_ruby(self):
        from docx import Document
        from docx.oxml.ns import qn
        import lint_paper
        self.word("@ ce{2H2O} =[电解]= ce{2H2}↑ + ce{O2}↑")
        path = self.base / "试卷.docx"
        d = Document(path)
        d.element.find(".//"+qn("w:hpsBaseText")).set(qn("w:val"), "20")
        d.save(path)
        self.assertTrue(any("反应条件" in msg for msg in lint_paper.position_errors(path)))

    def test_gate_catches_teacher_picture_even_when_student_ok(self):
        from docx import Document
        from nbflow import gates
        from types import SimpleNamespace
        from unittest.mock import Mock
        self.word("14. 下列说法不正确的是")
        d=Document()
        d.add_paragraph("电子式为").add_run().add_picture(str(self.picture("lewis")))
        d.save(self.base/"教师版.docx")
        class Work(dict):
            def path(t, name): return str(self.base/name)
        task=Work(排版={"成品":{"试卷.docx":"ok","教师版.docx":"ok"}})
        ctx = SimpleNamespace(task=task, kind="命题", doc=True, need={}, old=Mock(return_value=False),
                              product=Mock(return_value={"学生版":task.path("试卷.docx")}))
        with patch.object(gates.checks,"layout",return_value=([],[])):
            state,_,problems,_=gates._run("版面",ctx)
        self.assertEqual(state,gates.BAD)
        self.assertTrue(any("教师版.docx" in s and "行内图" in s for s in problems))

    def test_glyph_worker_splits_long_paper(self):
        from types import SimpleNamespace
        with patch.object(sys, "version_info", (3,10)), patch.object(render.subprocess, "run", return_value=SimpleNamespace(returncode=0,stdout="OK")) as run:
            self.assertEqual(render._glyphs(range(10),self.base/"长卷.pdf"), "")
            self.assertEqual([c.args[0][-2:] for c in run.call_args_list],[["0","4"],["4","8"],["8","10"]])

    def test_glyph_worker_failure_is_not_pass(self):
        from types import SimpleNamespace
        with patch.object(sys,"version_info",(3,11)), patch.object(render.subprocess,"run",return_value=SimpleNamespace(returncode=1,stdout="OK")):
            self.assertIn("未正常完成",render._glyphs([1],self.base/"卷.pdf"))

    def test_side_by_side_illustrations_use_matching_centres(self):
        from readdoc import W
        self.picture("lewis","分子.png")
        self.picture()
        xml,_ = self.word_picture("A. ![](图.png){cm=1.6}\nB. ![](分子.png){cm=1.5}\nC. ![](图.png){cm=1.6}\nD. ![](分子.png){cm=1.5}")
        lines=[p for p in xml.iter(W+"p") if p.find(".//"+W+"drawing") is not None]
        self.assertEqual(len(lines),1)
        self.assertEqual(lines[0].find(W+"pPr/"+W+"textAlignment").get(W+"val"),"center")
        self.assertEqual(len(list(lines[0].iter(W+"drawing"))),4)


class OptionEquations(unittest.TestCase):
    """选项说明后的单个反应式优先同行。独立数据、反应组和图片仍按原样排。"""
    reaction = "ce{H^+} + ce{OH^-} = ce{H2O}"
    heat = "ce{2H2O} =[电解]= ce{2H2}↑ + ce{O2}↑"
    ester = "ce{C2H4} + ce{H2O} →[催化剂|△]→ ce{C2H5OH}"
    charged = "ce{Ba^2+} + ce{SO4^2-} = ce{BaSO4}↓"

    def setUp(self):
        import build_paper as bp
        from nbflow import option_equations
        self.bp, self.oe = bp, option_equations
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/"选项.docx"
        self.lines = ["A．酸碱中和", "@ "+self.reaction, "B. 电解水　"+self.heat,
                      "C．乙烯与水反应："+self.ester, "D．生成白色沉淀", "@ "+self.charged]

    def blocks(self, lines):
        return self.bp.parse(lines, 41.53)[0]

    def doc(self, lines, style="zhejiang", cache=None):
        from zipfile import ZipFile
        from readdoc import read
        self.bp.to_docx(self.blocks(lines), str(self.path), self.bp.STYLES[style], self.tmp.name, "化学", cache)
        with ZipFile(self.path) as z: xml = ET.fromstring(z.read("word/document.xml"))
        return xml, read(str(self.path))

    def test_group_mixed_writing(self):
        b = self.blocks(self.lines)
        self.assertEqual([(v["t"],v["cols"]) for v in b], [("opts",1)])
        self.assertEqual([self.oe.split(x)[2] for x in b[0]["items"]], [self.reaction,self.heat,self.ester,self.charged])

    def test_same_as_inline(self):
        inline = "\n".join(self.lines).replace("\n@ ","　").splitlines()
        self.assertEqual(self.blocks(inline), self.blocks(self.lines))

    def test_plain_fullwidth_and_colon(self):
        for sep in ["", " ", "：", "　", ": ", "  "]:
            line = "A. 气体反应"+sep+"2ce{H2} + ce{O2} =[点燃]= 2ce{H2O}"
            parts = self.oe.split(line)
            self.assertEqual("".join(parts), line)
            self.assertTrue(parts[-1].startswith("2ce"))

    def test_lead_ends_with_reagent(self):
        lead = "B．滴加 NaOH"
        self.assertEqual(self.oe.split(lead+"　"+self.reaction), (lead,"　",self.reaction))

    def test_prompt_is_not_an_option(self):
        b = self.blocks(["5．已知反应如下","@ "+self.reaction])
        self.assertEqual([x["t"] for x in b], ["p"])
        self.assertTrue(b[0]["q"])
        self.assertEqual(self.oe.split(b[0]["s"],stem=True)[-1], self.reaction)

    def test_thermal_data(self):
        lines = ["A．以此为例","@ "+self.reaction+"｜ΔH＝−57.3 kJ/mol"]
        self.assertEqual(self.oe.join_lines(lines), lines)
        self.assertTrue(self.blocks(lines)[1]["b"])

    def test_multiple_reactions(self):
        lines = ["B．连续两步","@ "+self.heat,"@ "+self.ester]
        self.assertEqual(self.oe.join_lines(lines), lines)

    def test_do_not_cross_boundary(self):
        for middle in ["", "---", ":::","%space 1","%t{","|名称|式子|"]:
            lines=["A．加碱",middle,"@ "+self.reaction]
            self.assertEqual(self.oe.join_lines(lines),lines)

    def test_no_math_or_images(self):
        for eq in ["K = 2", "c(A) = 1 mol/L", "pH = 7","2 × 3 = 6","![](a.png)", "见答案图 1", "[[反应物]] = ce{H2O}"]:
            raw=["A. 计算","@ "+eq]
            self.assertEqual(self.oe.join_lines(raw),raw)

    def test_secondary_numbered_group(self):
        b = self.blocks(["（3）根据图判断"]+self.lines[:4])
        self.assertEqual(len(b[1]["items"]),3)
        self.assertEqual(b[1]["ind"],3)

    def test_single_option(self):
        b = self.blocks(self.lines[-2:])
        self.assertEqual(len(b),1)
        self.assertIn(self.charged,b[0]["items"][0])

    def test_columns_preserved_for_short_options(self):
        b = self.blocks([x+"．"+v for x,v in zip("ABCD",["甲","乙","丙","丁"])])
        self.assertEqual(b[0]["cols"],4)

    def test_single_choice_content(self):
        from nbflow.text import Item
        i=Item("5","\n".join(self.lines))
        self.assertEqual(i.options["A"], "酸碱中和　"+self.reaction)
        self.assertIn(self.charged,i.options["D"])

    def test_trap_not_misclassified_as_answer(self):
        from nbflow import checks
        from types import SimpleNamespace
        raw = "A．气体燃烧\n@ ce{H2} + ce{O2} = ce{H2O}"
        doc = SimpleNamespace(q=raw,key="",ana="")
        must,ask,_=checks.equations(doc)
        self.assertFalse(must)
        self.assertTrue(any("故意设错" in x for x in ask))
        doc.q,doc.ana="",raw.split("@ ")[1]
        self.assertTrue(checks.equations(doc)[0])

    def test_html_reaction_box(self):
        page = self.bp.Html(self.bp.STYLES["zhejiang"], ".", "化学").page(self.blocks(self.lines))
        self.assertEqual(page.count('<wbr><span class="reaction">'),4)
        self.assertNotIn('class="eqn ',page)
        self.assertIn("width:max-content;max-width:100%",page)

    def test_estimate_when_no_office(self):
        import lint_paper
        from readdoc import W,M
        with patch.object(render,"office",return_value=None):
            xml,body=self.doc(self.lines)
        self.assertNotIn("NBmeasure",body)
        self.assertEqual(len(body.splitlines()),4)
        self.assertFalse(list(xml.iter(W+"br")))
        self.assertEqual(len(list(xml.iter(M+"sSubSup"))),1)
        self.assertIn("=[电解]=",body)
        self.assertIn("→[催化剂|△]→",body)
        self.assertFalse(lint_paper.position_errors(self.path))

    def test_long_placement_and_alignment(self):
        from readdoc import W
        import lint_paper
        lines=["B．"+"乙"*29+"　"+self.ester]
        with patch.object(render,"office",return_value=None):
            xml,body=self.doc(lines)
        self.assertEqual(len(list(xml.iter(W+"br"))),1)
        self.assertEqual(len(list(xml.iter(W+"keepLines"))),1)
        self.assertIn("\nC_{2}H_{4}",body)
        self.assertFalse(lint_paper.position_errors(self.path))

    def test_wide_and_narrow(self):
        from readdoc import W
        lines=["B．"+"乙"*30+"　"+self.charged]
        self.assertGreater(self.bp.option_width(lines[0],10),405.3)
        self.assertLess(self.bp.option_width(lines[0][3:],10),405.3)
        self.assertLess(self.bp.option_width(lines[0],10.5),488.8)
        with patch.object(render,"office",return_value=None):
            narrow,_=self.doc(lines)
            wide,_=self.doc(lines, "nbchem")
        self.assertEqual(len(list(narrow.iter(W+"br"))),1)
        self.assertFalse(list(wide.iter(W+"br")))

    def test_manual_break_warns(self):
        import lint_paper
        with patch.object(self.oe,"needs_breaks",side_effect=lambda ss,st:{k:True for k in ss}):
            self.doc(self.lines)
        warnings=lint_paper.position_errors(self.path)
        self.assertEqual(len([x for x in warnings if "方程式被手动换行" in x]),4)

    def test_measure_cache_is_shared_by_two_editions(self):
        cache={}
        with patch.object(self.oe,"needs_breaks",side_effect=lambda ss,st:{k:False for k in ss}) as probe:
            for _ in range(2):self.doc(self.lines,cache=cache)
        self.assertEqual(probe.call_count,1)
        self.assertEqual(len(cache),4)

    def test_narrow_side_table(self):
        from PIL import Image
        from readdoc import W
        Image.new("RGB",(210,80),"white").save(Path(self.tmp.name)/"图.png")
        lines=["::: ![](图.png){cm=5.1}","D．"+"乙"*17,"@ "+self.charged,":::"]
        with patch.object(render,"office",return_value=None):
            xml,_=self.doc(lines)
        self.assertEqual(len(list(xml.iter(W+"br"))),1)

    def test_office_error_falls_back(self):
        from readdoc import W
        with patch.object(render,"office",return_value="/nonexistent/nbchem-test-office"):
            xml,_=self.doc(self.lines[:2])
        self.assertFalse(list(xml.iter(W+"br")))

    def test_reversible_pair(self):
        eq="ce{N2} + 3ce{H2} ⇌[催化剂|加热]⇌ 2ce{NH3}"
        self.assertEqual(self.oe.split("B．可逆反应："+eq),("B．可逆反应：","",eq))

    def test_no_technical_marker_in_print(self):
        self.assertIsNone(self.oe.split("A．反应式如图 ![](图/图.png)　"+self.reaction))
        self.assertIsNone(self.oe.split("B．B→C 为氧化反应"))
        raw = ["B．生成盐和水", "@ "+self.reaction, "", "@ "+self.heat]
        self.assertEqual([b["t"] for b in self.blocks(raw)], ["opts","eqn"])

    def test_stem_and_following_question(self):
        data = ["4．除去废水中的铜离子，反应如下","@ Fe + ce{Cu^2+} = ce{Fe^2+} + Cu","下列说法不正确的是"]
        short = self.blocks(data)
        self.assertEqual(len(short),2)
        self.assertTrue(short[0]["q"])
        self.assertEqual(short[0]["first"],-1)
        self.assertEqual(short[1]["s"],data[2])
        self.assertEqual(self.oe.split(short[0]["s"],stem=True)[2],data[1][2:])

    def test_stem_colon_and_space(self):
        for sep in (""," ", "：", "　",": "):
            s = "11．发生反应如下"+sep+self.heat
            parts = self.oe.split(s,stem=True)
            self.assertEqual("".join(parts),s)
            self.assertEqual(parts[2],self.heat)

    def test_stem_unmarked_equation(self):
        lead = "7．已知反应如下"
        self.assertEqual(self.blocks([lead,self.reaction]),self.blocks([lead,"@ "+self.reaction]))
        self.assertEqual(len(self.blocks(["8．观察实验现象",self.reaction])),2)

    def test_stem_not_next_item(self):
        for prefix in ["A．","7．","（3）","①"]:
            self.assertEqual(len(self.blocks(["6．已知反应如下",prefix+self.reaction])),2)

    def test_stem_option_still_single_row(self):
        data = ["4．已知如下反应","@ "+self.heat,"A．"+self.reaction,"B．"+self.charged,"C．甲","D．乙"]
        self.assertEqual([b["t"] for b in self.blocks(data)],["p","opts"])

    def test_stem_subquestion_hang(self):
        for start, indent, first in [("1．",1,-1),("12．",1.5,-1.5),("（2）",3,-1.5),("①",4,-1)]:
            b=self.blocks([start+"反应的化学方程式为","@ "+self.heat])
            self.assertEqual(len(b),1)
            self.assertEqual((b[0]["ind"],b[0]["first"]),(indent,first))

    def test_stem_long_in_word(self):
        from readdoc import W
        with patch.object(render,"office",return_value=None):
            xml,txt=self.doc(["15．"+"甲"*27+"反应如下","@ "+self.heat])
        self.assertEqual(len(list(xml.iter(W+"br"))),1)
        self.assertIn("\n2H",txt)
        self.assertIn("=[电解]=",txt)
        self.assertEqual(next(xml.iter(W+"jc")).get(W+"val"),"left")
        self.assertEqual(next(xml.iter(W+"ind")).get(W+"hanging"),"300")

    def test_stem_short_in_word(self):
        from readdoc import W,M
        with patch.object(render,"office",return_value=None):
            xml,body=self.doc(["2．生成白色沉淀，反应如下","@ "+self.charged,"下列说法不正确的是"])
        self.assertEqual(len(body.splitlines()),2)
        self.assertEqual(len(list(xml.iter(W+"br"))),0)
        self.assertEqual(len(list(xml.iter(M+"sSubSup"))),1)
        self.assertEqual(next(xml.iter(W+"em")).get(W+"val"),"underDot")

    def test_stem_compact_gap_does_not_change_equation(self):
        from readdoc import W
        with patch.object(self.oe,"needs_breaks",side_effect=lambda ss,st:{k:"compact" for k in ss}):
            xml,body=self.doc(["3．发生反应如下","@ "+self.heat])
        self.assertFalse(list(xml.iter(W+"br")))
        self.assertIn("如下 2H",body)
        self.assertIn("=[电解]=",body)

    def test_stem_html(self):
        data=["4．已知以下反应","@ "+self.ester]
        page=self.bp.Html(self.bp.STYLES["zhejiang"],".","化学").page(self.blocks(data))
        self.assertEqual(page.count('<wbr><span class="reaction">'),1)
        self.assertNotIn('class="eqn ',page)
        self.assertIn("催化剂",page)

    def test_stem_blank_and_table(self):
        for middle in ["","---","%space 3","|试剂|现象|","> 注意事项","## 实验部分","![](图.png)"]:
            raw=["4．已知以下反应",middle,"@ "+self.reaction]
            self.assertEqual(self.oe.join_lines(raw,stems=True),raw)

    def test_stem_thermochemistry_and_groups(self):
        lead=["4．已知反应如下"]
        for group in [["@ "+self.heat+" ｜ΔH = +4 kJ"], ["@ "+self.reaction,"@ "+self.heat],
                      [self.heat,self.reaction],["@ "+self.heat, self.reaction]]:
            self.assertEqual(self.oe.join_lines(lead+group,stems=True),lead+group)

    def test_stem_calculation_and_ending(self):
        for item in ("pH = 4", "c(A) + c(B) = c(C)", "K_{a} = K_{w}/K_{b}", "▲ + Cu = Fe", "A = B"):
            self.assertEqual(len(self.blocks(["17．已知如下反应","@ "+item])),2)
        for end in ("。","？","！","；","的是"):
            self.assertEqual(len(self.blocks(["12．下列反应"+end,"@ "+self.charged])),2)

    def test_stem_keep_checks_separate(self):
        from types import SimpleNamespace
        from nbflow import checks
        lines=["9．发生的反应如下","@ ce{H2} + ce{O2} = ce{H2O}"]
        self.assertEqual(self.oe.join_lines(lines),lines)
        self.assertTrue(checks.equations(SimpleNamespace(q="\n".join(lines),key="",ana=""))[0])

    def test_stem_detect_waste(self):
        import lint_paper
        with patch.object(self.oe,"needs_breaks",side_effect=lambda ss,st:{k:True for k in ss}):
            self.doc(["4．发生反应如下","@ "+self.reaction])
        self.assertTrue(any("正文" in s and "方程式被手动换行" in s for s in lint_paper.position_errors(self.path)))

    def test_stem_inside_side(self):
        from PIL import Image
        from readdoc import W
        Image.new("RGB",(210,80),"white").save(Path(self.tmp.name)/"图.png")
        raw=["11．"+"甲"*14+"反应如下","@ "+self.charged]
        with patch.object(render,"office",return_value=None):
            wide,_=self.doc(raw)
            narrow,_=self.doc(["::: ![](图.png){cm=5.5}",*raw,":::"])
        self.assertFalse(list(wide.iter(W+"br")))
        self.assertEqual(len(list(narrow.iter(W+"br"))),1)

    def test_stem_potassium_subscript(self):
        eq="K_{2}O + H_{2}O = 2KOH"
        self.assertTrue(self.oe.reaction(eq))
        self.assertTrue(self.oe.reaction("2K(s) + 2ce{H2O}(l) = 2KOH(aq) + ce{H2}(g)"))
