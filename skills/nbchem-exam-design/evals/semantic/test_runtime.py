"""两段式本地版本号和文件生命周期的离线核验。"""
import builtins
import contextlib
import io
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch
from casebase import Case
import nb
from nbflow import VERSION,updates
import draw
import textbook
import readdoc


class Runtime(Case):
    def test_cli_compatibility(self):
        for label,expected in (("3.0","3.0.0"),("3.0.1","3.0.1"),("3.10","3.10.0")):
            with self.subTest(label=label),patch.object(nb,"VERSION",label):
                out=io.StringIO()
                with contextlib.redirect_stdout(out),self.assertRaises(SystemExit) as done:
                    nb.main(["--version"])
                self.assertEqual(done.exception.code,0)
                self.assertEqual(out.getvalue().strip(),"NBchem "+expected)
        self.no_network.assert_not_called()

    def test_local_version_is_preserved(self):
        self.start("给高三出一题，考氯水，作业用。",{"任务":"命题","题量":1,"范围":"氯水"})
        self.assertEqual(self.task()["版本"],VERSION)
        self.assertEqual(updates.check()["current"],VERSION)
        self.assertEqual(updates.number("3.0"),updates.number("3.0.0"))
        self.assertGreater(updates.number("3.0"),updates.number("2.99.99"))
        self.assertLess(updates.number("3.0"),updates.number("3.0.1"))

    def test_two_part_version_no_false_update(self):
        with patch.object(updates,"VERSION","3.0"),patch.object(updates,"folder",return_value=self.tmp),patch.dict(os.environ,NBCHEM_OFFLINE="0",NBCHEM_UPDATE_CHECK="1"):
            for tag,state in (("2.3.1","unconfirmed"),("3.0.0","current"),("3.0.1","new"),("3.10.0","new")):
                with patch.object(updates,"latest",return_value=(tag,"github")):
                    got=updates.check(manual=True)
                    self.assertEqual(got["status"],state)
                    self.assertEqual(got["current"],"3.0")
        self.no_network.assert_not_called()

    def test_version_check_does_not_contact_network_by_default(self):
        with patch.object(updates,"folder",return_value=self.tmp),patch.dict(os.environ,NBCHEM_OFFLINE="",NBCHEM_UPDATE_CHECK=""),patch.object(updates,"latest") as fetch:
            self.assertEqual(updates.check()["status"],"off")
            fetch.assert_not_called()
        self.assertEqual(list(self.tmp.iterdir()),[])

    @contextlib.contextmanager
    def checked_streams(self):
        opened=[]
        def track(*a,**kw):
            item=builtins.open(*a,**kw)
            opened.append(item)
            return item
        with contextlib.ExitStack() as stack:
            for mod in (draw,textbook):
                stack.enter_context(patch.object(mod,"open",side_effect=track,create=True))
            yield
        self.assertTrue(opened)
        self.assertTrue(all(f.closed for f in opened))

    def test_textbook_closes_sidecar_on_success_and_failure(self):
        f=self.file("教材.ocr.json",'["正文"]')
        with self.checked_streams():
            self.assertEqual(textbook.load(str(self.tmp/"教材.pdf")), (["正文"],[]))
        f.write_text('{"',encoding="utf-8")
        with self.checked_streams(),self.assertRaises(json.JSONDecodeError):
            textbook.load(str(self.tmp/"教材.pdf"))

    def test_drawing_closes_example_and_template(self):
        file=self.tmp/"结构模板.json"
        with self.checked_streams(),contextlib.redirect_stdout(io.StringIO()),patch.object(sys,"argv",["draw.py","--new","structure","-o",str(file)]):
            draw.main()
        content=file.read_bytes()
        self.assertEqual(json.loads(content)["type"],"structure")
        with self.checked_streams(),patch.object(sys,"argv",["draw.py","--new","structure","-o",str(file)]),self.assertRaises(SystemExit):
            draw.main()
        self.assertEqual(file.read_bytes(),content)

    def test_textbook_and_material_pdf_can_be_reopened(self):
        try: import pymupdf as fitz
        except ImportError: import fitz
        file=self.tmp/"sample.pdf"
        with fitz.open() as doc:
            doc.new_page().insert_text((30,60),"An exercise about a change in concentration with a constant amount of solute.")
            doc.save(file)
        with patch.object(textbook.tempfile,"gettempdir",return_value=str(self.tmp)):
            with self.checked_streams():
                a,_=textbook.load(str(file))
                self.assertEqual(a,textbook.load(str(file))[0])
        self.assertIn("amount of solute",readdoc.read(str(file)))
        file.rename(self.tmp/"renamed.pdf")
