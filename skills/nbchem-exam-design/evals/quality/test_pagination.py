"""段落链接验证和实际 PDF 跨页回查分开测试。"""
import tempfile
from pathlib import Path
import unittest
import helpers
from nbflow import rendering
import build_paper as paper
from docx import Document
from docx.oxml.ns import qn
try: import pymupdf as fitz
except ImportError: import fitz


class Pagination(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir=Path(d.name)

    def render(self,lines):
        target=self.dir/"样卷.docx"
        st=paper.STYLES["zhejiang"]
        blocks,_=paper.parse(lines,(595.3-2*st["lr"])/st["size"])
        paper.to_docx(blocks,str(target),st,str(self.dir),"化学")
        return Document(target)

    def test_options(self):
        lines=["1．根据实验，判断下列陈述的正误"]+[k+"．"+("加热后反应速率和某一组分的浓度发生变化"*3) for k in "ABCD"]
        doc=self.render(lines)
        rows={p.text[:1]:p.paragraph_format for p in doc.paragraphs if p.text}
        for k in "ABCD": self.assertTrue(rows[k].keep_together)
        for k in "1AC": self.assertTrue(rows[k].keep_with_next)
        for k in "BD": self.assertFalse(rows[k].keep_with_next)

    def test_tables(self):
        lines=["1．相关数据如下","|样品|数据|","|---|---|"]
        for size in (4,24):
            doc=self.render(lines+[f"|甲{i}|{2*i}|" for i in range(size)])
            rows=doc.tables[0].rows
            self.assertEqual(len(rows),size+1)
            for i,tr in enumerate(rows):
                props=tr._tr.trPr
                self.assertIsNotNone(props.find(qn("w:cantSplit")))
                self.assertEqual(props.find(qn("w:tblHeader")) is not None,i==0)
                pf=tr.cells[0].paragraphs[0].paragraph_format
                self.assertEqual(bool(pf.keep_with_next),i<size and (size==4 or i in (0,size-1)))

    def test_explicit_page_and_caption(self):
        p={"t":"p","s":"请回答下列问题"}
        self.assertFalse(paper._link(p,{"t":"page"}))
        self.assertFalse(paper._link(p,{"t":"p","q":True}))
        self.assertTrue(paper._link(p,{"t":"figs"}))
        self.assertTrue(paper._link({"t":"figs"},{"t":"opts"}))
        doc=self.render(["第一行","---","下一页"])
        self.assertTrue(doc.paragraphs[-1].paragraph_format.page_break_before)

    def test_footer_orphan_and_teacher_tail(self):
        for first,last,hard in (("C. Aqueous","D. Solid",True),("B. Gas","C. Aqueous\nD. Solid",False)):
            target=self.dir/"试排.pdf"
            with fitz.open() as doc:
                for row in (first,last):
                    page=doc.new_page()
                    page.insert_text((50,50),row)
                doc.save(str(target))
            self.assertEqual(bool(rendering.breaks(target)[0]),hard)
            self.assertTrue(rendering.breaks(target,True)[1])

    def test_student_preamble(self):
        header="按这些设定开工：高二有机周练。没说的按默认：命题人定。"
        item="1．比较下列操作。"
        raw=header+"\n"+item
        self.assertEqual(paper.edition(raw,False),item)
        self.assertEqual(paper.edition(raw,True),raw)
        self.assertIn(header,paper.edition(item+"\n"+header,False))
        self.assertIn(header,paper.edition("%s "+header+"\n"+item,False))
