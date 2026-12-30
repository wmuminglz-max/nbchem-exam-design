"""遮挡、完整解答、教师判分和授权的正反对照。独立角色由测试数据模拟。"""
import copy,os
from pathlib import Path
from support import Trial,put,cli
from nbflow import adapt,adjudicate,blind,trial,change,checks,gates,reasoning,store,student,text
from nbflow.store import Stop
from test_requirements import REV,NEW,KEY
from test_defects import Q1,edits
import stamp

QUESTION="""1．（3分）取 10.0 mL 氯化钙溶液 CaCl2，加入足量硝酸银，生成 4.00 mmol 氯化银沉淀。原液浓度为
A．0.100 mol/L
B．0.200 mol/L
C．0.400 mol/L
D．0.800 mol/L
%t{
## 参考答案与评分细则
|题号|1|
|---|---|
|答案|B|
%t}
"""
FUSION="""1．（3分）表中四次酯水解实验的原酯及 Q/K 依次如下。哪次水解生成可发生银镜反应的羧酸，原酯恰有一个 sp² 杂化的碳，且此刻净反应向水解方向进行？
| 实验 | 酯 | Q/K |
|---|---|---|
| 甲 | HCOOCH3 | 0.4 |
| 乙 | HCOOCH2CH3 | 2.0 |
| 丙 | HCOOCH2CH=CH2 | 0.4 |
| 丁 | CH3COOCH3 | 0.4 |
A．甲
B．乙
C．丙
D．丁
%t{
## 参考答案与评分细则
|题号|1|
|---|---|
|答案|A|
%t}
"""
OPEN="""1．（3分）溶质分子数相同的两份等量滤液分别浓缩至 40 mL 和 10 mL，随后一份快冷，另一份慢冷，晶形不同。
（1）能否认定晶形差异仅由降温速率引起，写出理由。[[浓度也改变，不能归因。]]
"""
def setgoal(form,**k):
    row=dict(用途="推理",可见条件原句="取 10.0 mL 氯化钙溶液",自推关系="每个钙离子对应两个氯离子",最短解法="四毫摩尔除以二再除以十毫升得零点二",采分点="考虑氯与钙之比为二比一",遮去=["数据"])
    row.update(k)
    form.update(row)


def mask(key):
    return {"可唯一作答":True,"判断依据":"其他三项单凭选项就可判断错误","逐项":{k:{"符合题意":v,"理由":reason}
            for k,v,reason in zip("ABCD",key,["氯化钙给两个氯离子","溶液物质的量需要除以体积","体积是总量的分母","钙离子和氯离子数量比不同"])}}


def evidence(**more):
    r={"反例和排除依据":"不可忽略二价金属盐的离子计量关系","新增判断":"先看定量反应能否将氯离子完全沉淀","跨问核对":"主干信息未给出每份盐产生的氯离子数","结论":"成立",
       "可接受表述":"写出另一独立变量并指出未做控制","不给分反例":"只写不正确却没有给出判断的根据",
       "符合题意的集合":"B","逐项依据":dict(zip("ABCD",["错误多除了一次二","先除二再除原液体积","氯离子数误当成盐的量","把除以二错成乘以二"]))}
    r.update(more)
    return r


class TrialForms(Trial):
    def test_attribution_depends_on_actual_question(self):
        t=self.new()
        d=self.doc(OPEN)
        p=trial.targets(t,d)["1（1）"]
        row=evidence(同时改变的条件=["冷却前浓度","降温速率"],能否唯一归因="不能",结论="证据不足")
        self.assertEqual(trial.verdict(p,row,d,"1（1）"),"")
        self.assertEqual(trial.verdict(p,dict(row,能否唯一归因="能"),d,"1（1）"),"争议")
        d=self.doc(OPEN.replace("能否认定晶形差异仅由降温速率引起","据此确定晶形不同的唯一原因"))
        p=trial.targets(t,d)["1（1）"]
        self.assertEqual(trial.verdict(p,row,d,"1（1）"),"条件缺失")
        d=self.doc(OPEN.replace("10 mL","40 mL").replace("能否认定晶形差异仅由降温速率引起","在其余条件相同时确定晶形不同的唯一原因"))
        p=trial.targets(t,d)["1（1）"]
        self.assertEqual(trial.verdict(p,dict(row,同时改变的条件=["降温速率"],能否唯一归因="能",结论="成立"),d,"1（1）"),"")
    def test_eliminating_two_is_not_unique(self):
        p={"选项":list("ABCD"),"多选":False}
        row=mask(["未定","未定","否","否"])
        self.assertRaises(Stop,trial.mask_status,p,row,"3")
        self.assertEqual(trial.mask_status(p,dict(row,可唯一作答=False),"3"),"")
        self.assertEqual(trial.mask_status(p,mask(["未定","否","否","否"]),"3"),"可绕过")
        self.assertEqual(trial.mask_status(p,mask(["否"]*4),"3"),"无解")
        self.assertEqual(trial.mask_status(p,mask(["是","是","否","否"]),"3"),"多解")
        p["多选"]=True
        self.assertEqual(trial.mask_status(p,dict(mask(["是","未定","否","否"]),可唯一作答=False),"3"),"")
    def test_separate_masked_versions(self):
        from PIL import Image
        t=self.new()
        f=self.base/"图/题图原稿.png"
        Image.new("RGB",(80,50),"gray").save(f)
        stamp.write(str(f),{"版本":"学生版","结构":[{"SMILES":"CCO"}]})
        d=self.doc(QUESTION.replace("A．0.100","![答案乙醇](图/题图原稿.png)\nA．0.100"))
        spec=trial.targets(t,d)
        plan=trial._plan(t,spec)["逐问"]
        setgoal(plan["1"],用途="读图",遮去=["图","数据","足量硝酸银"])
        trial._checkplan(t,d,spec,plan)
        sheet,files=trial._maskfiles(t,d,spec,plan,"v3",True)
        rows=sheet["逐问"]
        self.assertEqual(len(rows),3)
        def read(no):
            return Path(t.path(rows["1·遮"+str(no)]["题面"])).read_text(encoding="utf-8")
        self.assertIn("10.0 mL",read(1))
        self.assertNotIn("![",read(1))
        self.assertIn("图1.png",read(2))
        self.assertNotIn("10.0",read(2))
        self.assertIn("CaCl2",read(2))
        self.assertNotIn("足量硝酸银",read(3))
        self.assertIn("4.00",read(3))
        self.assertTrue(all("0.100" in read(i) and "答案" not in read(i) for i in (1,2,3)))
        self.assertTrue(all(stamp.read(t.path(k)) is None for k in files if k.endswith(".png")))
        put(Path(t.path(rows["1·遮2"]["题面"])).parent/"提示.txt","参考答案")
        self.assertRaises(Stop,trial._maskfiles,t,d,spec,plan,"v3")
        for bad in [["0.100 mol/L"],["数据","数据"],["缺失原文"],["下列"],["表格"]]:
            self.assertRaises(Stop,trial._masked,d.item(1),bad)
    def test_every_band_must_block(self):
        t=self.new("改题")
        t["约束"]=[{"类":"只改","值":"1B项"}]
        put(t.path("原稿.txt"),Q1)
        put(t.path("改动.json"),edits(("1B项","红色","蓝色"),("1A项","铁可溶于","锌可溶于")))
        for level in "SABCD":
            t["命题短测"]={"建议":{"起始":level}}
            self.assertTrue(change.gate(t,self.doc(Q1.replace("铁可溶于","锌可溶于").replace("红色","蓝色")),{})[0])
            d=self.doc(QUESTION)
            spec=trial.targets(t,d)["1"]
            self.assertEqual(trial.verdict(spec,evidence(符合题意的集合="AB"),d,"1"),"多解")
            self.assertEqual(trial.verdict(spec,evidence(符合题意的集合=[]),d,"1"),"无解")
            self.assertEqual(trial.verdict(spec,evidence(符合题意的集合="C"),d,"1"),"正确集合不符")
            self.assertEqual(trial.verdict(spec,evidence(结论="泄答",来源题位="题干",来源原句="足量硝酸银",受影响采分点="体积换算"),d,"1"),"泄答")
            self.assertRaises(Stop,trial.verdict,spec,evidence(结论="泄答",来源题位="题干",来源原句="教师稿参考答案",受影响采分点="计量"),d,"1")
    def test_multiselect_exact_set(self):
        t=self.new()
        d=self.doc(QUESTION.replace("|B|","|BD|"))
        self.assertRaises(Stop,trial.targets,t,d)
        d=self.doc(QUESTION.replace("|B|","|BD|").replace("取 10","（多选）取 10"))
        p=trial.targets(t,d)["1"]
        self.assertTrue(p["多选"])
        for value in ("DB","B、D",["D","B"]):
            self.assertEqual(trial.verdict(p,evidence(符合题意的集合=value),d,"1"),"")
        self.assertEqual(trial.verdict(p,evidence(符合题意的集合="D"),d,"1"),"正确集合不符")
        for v in (["B","D","D"],["B",2],"XYZ",""):
            self.assertRaises(Stop,trial.verdict,p,evidence(符合题意的集合=v),d,"1")
    def test_relevant_point_and_ingredient_limits(self):
        t=self.new()
        d=self.doc(FUSION)
        spec=trial.targets(t,d)
        t["需求"].update(主线="有机",融合="结构、原理",有机最低分=2,融合最低分=1,难度="相对拔高",时长="6分钟")
        plan=trial._plan(t,spec)["逐问"]
        row=plan["1"]
        setgoal(row,用途="融合",可见条件原句="水解生成可发生银镜反应的羧酸",自推关系="只有甲酸酯满足水解所得酸能发生银镜反应",
                最短解法="按甲酸酯去丁，按杂化去丙，再按Q小于K排除乙",采分点="甲酸酯筛选与碳杂化、平衡方向共同选择甲",遮去=["表格"],
                有机主线分=3,融合分=2,撤结构后="丙的甲酸酯也能水解，甲丙均可",撤原理后="乙的甲酸酯也符合杂化，恢复甲乙",
                对标题=True,参照卷和题位="模拟训练卷第12题",参照最短解="只需看酯的酸端结构",新增判断="需再看杂化碳数和水解净方向",预计分钟=3)
        self.assertEqual(trial._checkplan(t,d,spec,plan)["融合分"],2)
        for changes in (dict(采分点="计算溶液体积与浓度之比"),dict(融合分=4),dict(有机主线分=1),dict(融合分=0),dict(撤结构后=""),dict(撤原理后=row["撤结构后"]),
                        dict(预计分钟=7),dict(参照卷和题位="一般训练题"),dict(对标题=False),dict(参照最短解=row["最短解法"])):
            self.assertRaises(Stop,trial._checkplan,t,d,spec,{"1":dict(row,**changes)})
    def test_generic_calculation_not_organic(self):
        t=self.new()
        d=self.doc(QUESTION)
        spec=trial.targets(t,d)
        t["需求"].update(主线="有机")
        plan=trial._plan(t,spec)["逐问"]
        setgoal(plan["1"],有机主线分=3)
        self.assertRaisesRegex(Stop,"通用计算",trial._checkplan,t,d,spec,plan)
    def test_no_unauthorized_relaxation_at_D(self):
        t=self.new()
        for words in ("必须原创","方案你定","不得改编","只可原创，不能改编","按原卷风格"):
            t["原话"]=words
            self.assertFalse(adjudicate.authority(t))
        t["原话"]="可按已审定原型改编，保持选考水平。"
        self.assertTrue(adjudicate.authority(t))

    def full(self,dispute=False):
        t=self.new()
        d=self.doc(QUESTION)
        from nbflow import VERSION
        t["版本"]=VERSION
        def form(phase):
            self.assertIn("模型填写",trial.advance(t,d,phase))
            path=self.base/trial._file(t,t["逐题审查"],phase)
            sheet=store.load_json(path)
            sheet["提交"]=True
            return path,sheet,sheet["逐问"]["1"]
        p,s,r=form("目标")
        setgoal(r)
        put(p,s)
        self.assertFalse(trial.advance(t,d,"目标"))
        self.assertRaises(Stop,blind.prepare,t,d)
        p,s,r=form("遮材")
        r.update(mask(["未定"]*4),可唯一作答=False,判断依据="盐溶液体积和沉淀量都未知，无法求浓度")
        put(p,s)
        self.assertFalse(trial.advance(t,d,"遮材"))
        self.assertEqual(trial.stage(t,d,"遮材")[0],"通过")
        blind.prepare(t,d)
        p=t.path("盲做.json")
        s=store.load_json(p)
        s["答卷"]["1"].update(答案="B",怎么得到的="每个钙离子对应两个氯离子，应取沉淀量的一半",遮住图能否作答="能")
        put(p,s)
        self.assertFalse(blind.submit(t,d)[0])
        dst=t.path("盲做/已交答卷.json")
        os.replace(p,dst)
        t.pop("待做",None)
        t["答卷记录"]=store.digest(dst)
        p,s,r=form("核问")
        r.update(evidence(结论="争议" if dispute else "成立"))
        put(p,s)
        self.assertFalse(trial.advance(t,d,"核问"))
        return t,d
    def test_dispute_only_and_teacher_authority(self):
        t,d=self.full(True)
        self.assertEqual(trial.stage(t,d,"核问")[0],"待人工")
        name=adjudicate.prepare(t,d)
        p=t.path(name)
        form=store.load_json(p)
        self.assertEqual(list(form["逐问"]),["1"])
        form.update(提交=True,角色="同一会话",审校人="模拟裁定员",来源="同源")
        r=form["逐问"]["1"]
        r.update(核查原句="取 10.0 mL 氯化钙溶液",裁定依据="正确选项对应体积基准和每式量两份氯离子的计量关系",决定="保留")
        for role in ("同一会话","独立会话"):
            put(p,dict(form,角色=role))
            self.assertRaises(Stop,adjudicate.submit,t,d)
        form.update(角色="教师",来源="教师")
        bad=copy.deepcopy(form)
        bad["逐问"]["1"]["试做答案"]="C"
        put(p,bad)
        self.assertRaises(Stop,adjudicate.submit,t,d)
        put(p,form)
        adjudicate.submit(t,d)
        self.assertEqual(trial.stage(t,d,"核问")[0],"通过")
        self.assertRaises(Stop,adjudicate.submit,t,d)
        r["决定"]="退修"
        put(p,form)
        self.assertEqual(trial.stage(t,d,"核问")[0],"已失效")
        new=self.doc(QUESTION.replace("10.0","20.0"))
        self.assertEqual(trial.stage(t,new,"核问")[0],"已失效")
    def test_does_not_send_previous_solution(self):
        t,d=self.full()
        self.assertEqual(trial.stage(t,d,"核问")[0],"通过")
        self.assertRaises(Stop,adjudicate.prepare,t,d)
        put(self.base/"盲做/答案.txt","答案B")
        self.assertEqual(blind.gate(t,d)[0],"已失效")
        self.assertRaises(Stop,blind.prepare,t,d,True)
        (self.base/"盲做/答案.txt").unlink()
        blind.prepare(t,d,True)
        self.assertEqual(set(t.files("盲做/*")),{"盲做/题面.md"})
        self.assertTrue(t.files("逐题/已归档-*.json"))
        self.assertTrue(blind.intact(t))
    def test_anonymous_question_and_equivalent_solution(self):
        t=self.new("解析")
        d=self.doc(OPEN)
        blind.prepare(t,d)
        self.assertNotIn("浓度也改变",(self.base/"盲做/题面.md").read_text())
        f=self.base/"盲做.json"
        data=store.load_json(f)
        data["答卷"]["1（1）"].update(答案="不能，结晶开始前两份溶液的浓度不相同。",怎么得到的="两份拥有相同量溶质但体积差四倍，改变两个变量")
        put(f,data)
        bad,wait,notes=blind.submit(t,d)
        self.assertFalse(bad)
        self.assertTrue(wait)
        self.assertRaises(Stop,blind.judge,t,d,"1（1）=一致|同学指出浓度不同并否定唯一归因；2=一致|不相关的第二个问题不应提交")
        self.assertTrue(blind.state(t,d)[1])
        self.assertEqual(blind.judge(t,d,"1（1）=一致|体积比指出另一变量浓度也不同并否定唯一归因"),([],[]))
