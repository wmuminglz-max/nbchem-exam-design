"""语义与文献工作流测试。每个用例一个隔离目录。联网函数由用例主动模拟。"""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.update(NBCHEM_OFFLINE="1", NBCHEM_UPDATE_CHECK="0")
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
import nb
from nbflow import store


class Case(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix="语义 复查-")
        self.addCleanup(temp.cleanup)
        self.tmp=Path(temp.name)
        self.folder=self.tmp/"本次 任务"
        net=patch("urllib.request.urlopen",side_effect=AssertionError("离线用例发起了网络请求"))
        self.no_network=net.start()
        self.addCleanup(net.stop)

    def cmd(self,*args,expect=0):
        out=io.StringIO()
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(out):
            rc=nb.main([str(x) for x in args]+["--dir",str(self.folder)])
        self.assertEqual(expect,rc,out.getvalue()[-900:])
        return out.getvalue()

    def start(self,words,info=None,*opts,expect=0):
        extra=[]
        if info is not None:
            self.info=self.tmp/"理解.json"
            store.write_json(self.info,info)
            extra=["--intent",self.info]
        return self.cmd("start",words,*extra,*opts,expect=expect)

    def task(self):
        return store.read(self.folder)

    def dump(self,rel,data):
        store.write_json(self.folder/rel,data)

    def snap(self):
        return {str(f.relative_to(self.folder)):store.digest(f) for f in self.folder.rglob("*") if f.is_file()}

    def file(self,rel,text):
        p=self.tmp/rel
        p.write_text(text,encoding="utf-8")
        return p

    def new_doc(self,changes):
        doc=json.loads(self.info.read_text(encoding="utf-8"))
        doc.update(changes)
        store.write_json(self.info,doc)
