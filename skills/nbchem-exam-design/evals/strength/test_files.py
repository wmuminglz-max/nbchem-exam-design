"""跨 Word、PDF 和备用浏览器的文件级测试。只用临时目录，不启动外部浏览器。"""
import io
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
from unittest.mock import patch
from support import Trial,put
from nbflow import approval,student,store
import build_paper
import docx
from PIL import Image,PngImagePlugin
try: import pymupdf as fitz
except ImportError: import fitz


class StudentFiles(Trial):
    def word(self):
        path=self.root/"周练-学生版.docx"
        doc=docx.Document()
        p=doc.add_paragraph("1．以下符合题意的是哪一项？")
        doc.add_paragraph("A．向试管中滴加溶液")
        doc.add_paragraph("B．观察现象")
        doc.save(path)
        return path

    def altered(self,filename,addition,edit=False):
        source=self.word()
        target=self.root/"待查.docx"
        with zipfile.ZipFile(source) as old,zipfile.ZipFile(target,"w") as new:
            for n in old.namelist():
                data=old.read(n)
                if edit and n==filename: data=addition(data)
                new.writestr(n,data)
            if not edit: new.writestr(filename,addition)
        return target

    def test_word_properties_and_footnotes(self):
        self.assertEqual(student.inspect(self.word()),([],[]))
        for file in ("word/footnotes.xml","word/endnotes.xml","word/header2.xml","word/footer3.xml",
                     "docProps/custom.xml","word/glossary/document.xml","customXml/item2.xml"):
            xml="<body><p>参</p><b> 考</b><s>答</s>案 第1题选A</body>"
            bad,ask=student.inspect(self.altered(file,xml))
            self.assertTrue(any(file in x and "参考答案" in x for x in bad),file)
        for text in ("参考\u200b答案","命题短测","按这些设定开工","教师用","第１题选Ａ","/Users/sample/secret"):
            bad,ask=student.inspect(self.altered("docProps/custom.xml","<a>"+text+"</a>"))
            self.assertTrue(bad,text)

    def test_word_hidden_and_alternatives(self):
        for payload in ('<w:r><w:rPr><w:vanish/></w:rPr><w:t>甲</w:t></w:r>',
                        '<w:del><w:delText>参考</w:delText></w:del>',
                        '<w:ins><w:r><w:t>白色</w:t></w:r></w:ins>',
                        '<w:docPr name="答案图" descr="教师版本"/>',
                        '<w:txbxContent><w:t>参考答案</w:t></w:txbxContent>',
                        '<!--参考答案 第1题选A-->'):
            def insert(data): return data.replace(b"</w:body>",payload.encode()+b"</w:body>")
            self.assertTrue(student.inspect(self.altered("word/document.xml",insert,True))[0],payload)
        for file in ("word/embeddings/item.bin","word/comments.xml","word/vbaProject.bin"):
            self.assertTrue(student.inspect(self.altered(file,b"<a>ok</a>"))[0])
        self.assertTrue(student.inspect(self.altered("word/header1.xml",b"<invalid>"))[1])

    def test_word_media_metadata_and_trailing_bytes(self):
        def png(comment=False):
            data=io.BytesIO()
            info=PngImagePlugin.PngInfo()
            if comment: info.add_itxt("name","参考答案 SMILES=CC(=O)OCC")
            Image.new("RGB",(10,10),"white").save(data,format="PNG",pnginfo=info)
            return data.getvalue()
        for stream in (png(True),png()+b"smiles",png()+png()):
            self.assertTrue(student.inspect(self.altered("word/media/extra.png",stream))[0])
        self.assertEqual(student.inspect(self.altered("word/media/extra.png",png())),([],[]))
        self.assertTrue(student.inspect(self.altered("word/media/extra.png",b"broken"))[1])
        path=self.altered("docProps/custom.xml","<x property='C5H10O3'/>")
        self.assertTrue(student.inspect(path,banned=["C5H10O3"])[0])

    def pdf(self,where):
        file=self.root/"学生版.pdf"
        with fitz.open() as d:
            p=d.new_page()
            if where!="scan": p.insert_text((36,72),"Question 1")
            s="参考答案 第1题选A"
            if where=="body":p.insert_text((36,90),s,fontname="china-s")
            if where=="meta":d.set_metadata({"author":s})
            if where=="outline":d.set_toc([[1,s,1]])
            if where=="attached":d.embfile_add("解答.txt",s.encode())
            if where=="comment":p.add_text_annot((36,125),s)
            if where=="hidden":p.insert_text((40,265),"CCOC(=O)C(O)C",render_mode=3)
            if where=="uri":p.insert_link({"kind":fitz.LINK_URI,"from":fitz.Rect(36,90,90,100),"uri":"file:///Users/secret/answer"})
            if where=="object":
                xref=d.get_new_xref()
                d.update_object(xref,"<< /Label "+fitz.get_pdf_str(s)+" >>")
            d.save(file)
        return file

    def test_pdf_non_page_objects_and_annotations(self):
        self.assertEqual(student.inspect(self.pdf("ok")),([],[]))
        for where in ("body","meta","outline","attached","comment","object","uri"):
            bad,ask=student.inspect(self.pdf(where))
            self.assertTrue(bad,(where,bad,ask))
        bad,ask=student.inspect(self.pdf("hidden"),banned=["CCOC(=O)C(O)C"])
        self.assertTrue(bad)
        self.assertTrue(ask)
        self.assertTrue(student.inspect(self.pdf("scan"))[1])
        self.assertTrue(student.inspect(put(self.root/"文件损坏.pdf","not pdf"))[1])

    def test_summary_mixed_scripts_and_page_count(self):
        t=self.new()
        rows=[("程序核验","验收通过。版本码 879d2fe52125532a"),("教师决定","待教师审定。只对应本版，不触发发送")]
        rows.extend((f"{i}（3）",("浓度为 0.100 mol/L，注意反应条件。"*4)) for i in range(1,13))
        self.assertTrue(approval._pdf(t,rows))
        with fitz.open(t.path(approval.PDF)) as d:
            self.assertEqual(len(d),1)
            self.assertIn("879d2fe52125532a",d[0].get_text())
            self.assertIn("0.100 mol/L",d[0].get_text())
            self.assertTrue(all(34<=x0<x1<=564 and 15<=y0<y1<=825 for x0,y0,x1,y1,*_ in d[0].get_text("words")))


class BrowserFallback(Trial):
    def test_failure_cannot_reuse_old_file(self):
        target=put(self.root/"成品.pdf","旧文件")
        for mode in ("crash","timeout","missing","empty","truncated","oserror"):
            def run(cmd,**kwargs):
                if mode=="timeout": raise subprocess.TimeoutExpired(cmd,120)
                if mode=="oserror": raise OSError("测试无执行权限")
                dest=Path(next(x for x in cmd if x.startswith("--print-to-pdf=")).split("=",1)[1])
                if mode!="missing": dest.write_bytes(b"%PDF-1.5" if mode=="truncated" else b"")
                return subprocess.CompletedProcess(cmd,1 if mode=="crash" else 0,"","")
            with patch.object(build_paper,"browser",return_value="/mock/browser"),patch.object(build_paper.subprocess,"run",side_effect=run):
                with self.assertRaisesRegex(SystemExit,"原文件未替换"):build_paper.to_pdf("<p>data</p>",target)
            self.assertEqual(target.read_text(encoding="utf-8"),"旧文件")
            self.assertEqual(list(self.root.iterdir()),[target])
