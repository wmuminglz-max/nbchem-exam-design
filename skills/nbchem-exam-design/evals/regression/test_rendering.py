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
