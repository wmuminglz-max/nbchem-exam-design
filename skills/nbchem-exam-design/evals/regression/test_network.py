"""跨图计步。覆盖分支、汇合、重叠的第一步、异构体、限步口径和未改处的 Word 原图顺序。"""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from PIL import Image
from docx import Document

HERE=Path(__file__).parent.resolve()
sys.path.insert(0,str(HERE.parents[1]/"scripts"))
import nb,route
from nbflow import needs, network, store, change
from nbflow.text import Doc


def compound(s):
    return {"smiles":s}

def arrow():
    return {"arrow":["已知"],"核据":"样题中已明确给出这一结构变化"}

def chain(*mol):
    row=[]
    for s in mol:
        if row: row.append(arrow())
        row.append(compound(s))
    return dict(type="scheme",rows=[row])

def branched():
    one=chain("Cc1ccccc1","O=C(O)c1ccccc1","O=C(Cl)c1ccccc1")
    two=chain("OC(=O)c1ccccc1","CCOC(=O)c1ccccc1")
    two["rows"][0][1:1]=[{"plus":1},compound("CCO")]
    two["rows"].append(chain("N#Cc1ccccc1","NCc1ccccc1")["rows"][0])
    two["turns"]=[{"right":["已知②"],"核据":"题给的第二个结构变化"}]
    three=chain("ClC(=O)c1ccccc1","O=C(NCc1ccccc1)c1ccccc1")
    three["rows"][0][1:1]=[{"plus":1},compound("c1ccccc1CN")]
    return [("甲",one),("乙",two),("丙",three)]


class Network(unittest.TestCase):
    def test_three_diagrams(self):
        self.assertEqual(network.analyse(branched()),[("甲、乙、丙",5,6)])

    def test_first_repeated(self):
        cases=branched()
        cases[1][1]["rows"][0][:0]=[compound("Cc1ccccc1"),arrow()]
        self.assertEqual(network.analyse(cases)[0][1:],(5,6))

    def test_pair_swapped(self):
        cases=branched()
        last=cases[-1][1]["rows"][0]
        last[0],last[2]=last[2],last[0]
        self.assertEqual(network.analyse(cases)[0][1:],(5,6))

    def test_group_mismatch(self):
        cases=branched()
        for _,x in cases:x["路线组"]="同一题"
        cases[1][1]["rows"][0][0]=compound("CC(=O)O")
        cases[1][1]["rows"][1][2]=compound("Nc1ccccc1")
        with self.assertRaisesRegex(ValueError,"无法接通"):
            network.analyse(cases)

    def test_ethanol_independent(self):
        self.assertEqual(len(network.analyse([("甲",chain("CCO","CC=O")),("乙",chain("CCO","C=C"))])),2)

    def test_two_alternatives(self):
        a=chain("CCO","CC=O"); b=chain("C=C","CC=O")
        with self.assertRaises(network.Ambiguous):
            network.analyse([("甲",a),("乙",b)])
        a["路线组"]="第一方案"; b["路线组"]="第二方案"
        self.assertEqual(len(network.analyse([("甲",a),("乙",b)])),2)

    def test_positional_isomers_not_joined(self):
        a=chain("Cc1ccccc1","Cc1ccc(O)cc1")
        b=chain("Cc1ccccc1O","O=C(O)c1ccccc1O")
        self.assertEqual(len(network.analyse([("甲",a),("乙",b)])),2)

    def test_connection_across_sheets(self):
        a=chain("CCO","CC=O");b=chain("CC=O","CC(=O)O")
        self.assertEqual(network.analyse([("甲",a),("乙",b)])[0][1:],(2,2))

    def test_equation_exempt(self):
        eq=chain("CCO","CC=O")
        eq["方程式"]=True
        self.assertEqual(network.analyse([("仅方程式",eq)]),[])

    def test_loop(self):
        with self.assertRaises(network.Ambiguous):
            network.analyse([("循环",chain("CCO","CC=O","CCO"))])

    def test_render_group(self):
        a=json.loads((HERE/"protect.json").read_text(encoding="utf-8"))
        a["路线组"]="练习"
        result=route.prepare(a)
        self.assertNotIn("路线组",result["教师"])
        self.assertNotIn("路线组",result["学生"] or {})
        a["路线组"]=2
        with self.assertRaisesRegex(ValueError,"路线组"):
            route.prepare(a)

    def test_limit_language(self):
        for words,k,total in [("最长五步",5,False),("限4步",4,False),("最长路径为三步",3,False),("总计不超过5步",5,True),("合计6步以内",6,True)]:
            x=needs.extract(words,{},"命题")[0]
            self.assertEqual(x["值"],k)
            self.assertEqual(x.get("口径")=="合计",total)

    def test_count_which_limit(self):
        with tempfile.TemporaryDirectory() as d:
            t=store.create(d,{"任务":"命题"})
            for name,data in branched():store.write_json(t.path("图",name+".json"),data)
            self.assertEqual(network.assess(t,5)[0],"通过")
            self.assertEqual(network.assess(t,4)[0],"未通过")
            self.assertEqual(network.assess(t,5,True)[0],"未通过")
            self.assertEqual(network.assess(t,6,True)[0],"通过")

    def test_changed_only_docx_image_order(self):
        with tempfile.TemporaryDirectory() as d:
            temp=Path(d); original=Document()
            original.add_paragraph("18．（3分）判断下列装置的用途。")
            for i,color in enumerate(["black","gray"]):
                f=temp/f"{i}.png";Image.new("RGB",(80,45),color).save(f)
                original.add_picture(str(f))
            original.add_paragraph("（1）装置有何作用？")
            source=str(temp/"老师的试卷.docx")
            original.save(source)
            t=store.create(str(temp/"题"),{"任务":"改题","约束":[{"类":"只改","值":"末问"}]})
            nb.materials(t,[source]); self.assertTrue(nb.draft(t))
            store.write_json(t.path("改动.json"),{"改动":[{"位置":"末问","原来":"装置有何作用","现在":"哪种装置适用","原因":"增加一个取舍判断，指出装置差异"}]})
            path=Path(t.path("试题.md"))
            body=path.read_text(encoding="utf-8").replace("装置有何作用","哪种装置适用")
            path.write_text(body,encoding="utf-8")
            self.assertEqual(change.gate(t,Doc(str(path)),{})[0],[])
            path.write_text(body.replace("原图-1","原图-0").replace("原图-2","原图-1").replace("原图-0","原图-2"),encoding="utf-8")
            self.assertTrue(any("原图" in s for s in change.gate(t,Doc(str(path)),{})[0]))
