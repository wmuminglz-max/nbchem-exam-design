"""3.0.1 专项。工作目录全部由用例创建，所有网络访问都会中断测试。"""
import os
import sys
from pathlib import Path

os.environ.update(NBCHEM_OFFLINE="1",NBCHEM_UPDATE_CHECK="0")
HOME=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(HOME/"evals"/"semantic"))
sys.path.insert(0,str(HOME/"scripts"))
from casebase import Case
from nbflow import store,text as T


class Local(Case):
    def make(self,raw,words="",need=None):
        self.folder.mkdir(exist_ok=True)
        src=self.folder/"试题.md"
        src.write_text(raw,encoding="utf-8")
        return store.Task(self.folder,dict(任务="命题",编号="测试",原话=words,需求=need or {},约束=[])),T.Doc(src)
