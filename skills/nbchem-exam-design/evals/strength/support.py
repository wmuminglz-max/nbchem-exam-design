"""2.3 的增量试验。只用临时目录，禁用联网检查。"""
from contextlib import redirect_stdout, redirect_stderr
import io, os, json, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
os.environ.update(NBCHEM_OFFLINE="1",NBCHEM_UPDATE_CHECK="0")
import nb
from nbflow import store,text

def put(p,value):
    p=Path(p)
    p.parent.mkdir(parents=True,exist_ok=True)
    if isinstance(value,str): p.write_text(value,encoding="utf-8")
    else: store.write_json(p,value)
    return p


def cli(folder,*words):
    stream=io.StringIO()
    with redirect_stdout(stream),redirect_stderr(stream):
        status=nb.main([*map(str,words),"--dir",str(folder)])
    return status,stream.getvalue()


class Trial(unittest.TestCase):
    def setUp(self):
        ctx=tempfile.TemporaryDirectory(prefix="nb23-")
        self.addCleanup(ctx.cleanup)
        self.root=Path(ctx.name)
        self.base=self.root/"任务"

    def start(self,words,*args):
        status,out=cli(self.base,"start",words,*args)
        self.assertIn(status,(0,3),out)
        return store.read(self.base)

    def cmd(self,*args):
        result=cli(self.base,*args)
        self.assertNotIn("Traceback",result[1])
        return result

    def get(self):
        return store.read(self.base)

    def doc(self,raw):
        return text.Doc(str(put(self.base/"试题.md",raw)))

    def new(self,kind="命题",**extra):
        return store.create(self.base,dict(编号="单元用例",任务=kind,状态="进行中",原话="教师要求",环境="通用",需求={},约束=[],**extra))
