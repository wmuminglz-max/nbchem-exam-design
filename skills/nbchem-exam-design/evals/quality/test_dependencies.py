"""直接解、反推、排除及定项数的相容性。这里测试的是规则，不能替代学科判读。"""
import copy
from helpers import Local
from nbflow import fusion,trial,store,text as T,intent
import nb,intake

Q="出一道题。把有机结构、氢键、化学平衡和实验数据融合到同一判断。"
MODULES=["有机结构","分子间作用力","化学平衡","实验数据"]
BODY="""1．（3 分）根据下述材料判断，正确的是
![结构](图/结构.png)
充分稀释后甲仍有氢键信号而乙没有。
| 样品 | 数据 |
|---|---|
| 甲 | 1 |
A．方案甲
B．方案乙
C．方案丙
D．方案丁"""
SPEC={"选项":list("ABCD"),"多选":False,"融合目标":True}


def record(flags):
    proofs=["甲的羟基连接位置未能确定","乙的数据在临界数值以下","反向取样后最低夹带率过高","该选项取决于两个信号的对应关系"]
    return dict(模块="有机结构",判断依据="即使排除明显错误项，甲和乙的身份仍可交换",可唯一作答=False,
                逐项={letter:dict(符合题意={"0":"否","1":"是","?":"未定"}[flag],理由=proof)
                     for letter,flag,proof in zip("ABCD",flags,proofs)})


def documents():
    masks=dict(结构=record("?00?"),数据=record("????"))
    filled=dict(选项依赖=dict(A=["结构","数据"],B=["数据"],C=["数据"],D=["结构","数据"]),
                撤后反例=dict(结构=dict(另解="A",成立条件="甲乙的身份互换后，低温方案恰能达到限值"),
                          数据=dict(另解="B",成立条件="若常数增加至原来的两倍，升温后的转化率达到限值")))
    return masks,filled


class Fusion(Local):
    def test_joint_obligation(self):
        J=intake.analyse(Q,intent={"任务":"命题","题量":1,"补充要求":[Q]})
        self.assertEqual(J["已说清"]["融合模块"],MODULES)
        self.assertFalse(fusion.mentioned("已学完有机结构、化学平衡。不要融合氢键和实验数据。"))
        self.assertEqual(fusion.mentioned("已学完有机结构、实验设计，本题仅融合热化学和电化学。"),["电化学","热化学"])

    def test_positions(self):
        f={"题量":"5 题"}
        fusion.prepare("第1—2题融合有机结构和氢键，第4题（2）融合热化学和电化学。",f)
        t={"需求":f}
        self.assertEqual(set(fusion.required(t,"1")),set(MODULES[:2]))
        self.assertEqual(fusion.required(t,"3"),[])
        self.assertEqual(fusion.required(t,"4（1）"),[])
        self.assertEqual(set(fusion.required(t,"4（2）①")),{"电化学","热化学"})
        self.assertEqual(fusion.for_item(t,"4"),fusion.required(t,"4（2）①"))
        with self.assertRaises(store.Stop): fusion.prepare("第6题融合有机结构和氢键。",f)
        with self.assertRaises(store.Stop): fusion.prepare("融合。",{},dict(融合模块=["氢键","氢键"]))

    def test_each_question(self):
        f={}
        fusion.prepare("每题均须融合电化学和热化学。",f)
        t={"需求":f}
        spec={"1":dict(题号="1"),"2（1）":dict(题号="2"),"2（2）":dict(题号="2")}
        self.assertEqual(list(fusion.assigned(t,spec)),[("1",["1"]),("2",["2（1）","2（2）"])])

    def test_design_before_drafting(self):
        self.start(Q,dict(任务="命题",组=[["单选",1,3]]))
        t=self.task()
        nb.scaffold(t,"设计")
        card=store.load_json(t.path("设计.json"))
        row=card["题"][0]
        self.assertEqual(list(row["撤后分歧"]),MODULES)
        self.assertTrue(intent.design_issues(t))
        row["撤后分歧"]=dict(zip(MODULES,(
            "无法分清邻位和对位的结构标签，目标会对调",
            "稀释后两组吸收信号无法对应到具体物质",
            "定量接触后水相中的剩余比例有两种可能",
            "不知道两种溶剂的分配比就不能排序")))
        store.write_json(t.path("设计.json"),card)
        self.assertEqual(intent.design_issues(t),[])
        row["撤后分歧"]["化学平衡"]="仅凭表中已经给出的数据即可选出D"
        self.assertTrue(fusion.intentions(t,card))

    def test_missing_or_substituted(self):
        t={"需求":{"融合模块":MODULES}}
        m=fusion.automatic(MODULES,BODY)
        self.assertEqual(m["实验数据"],"表格")
        self.assertEqual(m["有机结构"],"图")
        self.assertIn("氢键",m["分子间作用力"])
        self.assertEqual(m["化学平衡"],"禁用推理")
        for key,token in (("化学平衡",None),("分子间作用力","图"),("有机结构","禁用推理"),("化学平衡","数据")):
            alt=m.copy()
            if token:alt[key]=token
            else:del alt[key]
            with self.subTest(key=key),self.assertRaises(store.Stop):
                fusion.mapping(t,SPEC,{"模块遮挡":alt},BODY,"1")

    def test_remove_only_one_material(self):
        it=T.Item("1",BODY.replace("A．方案甲","![图二](图/实验.png)\n![复图](图/结构.png)\n|次序|数值|\n|---|---|\n|二|7|\nA．方案甲"))
        t={"需求":dict(融合模块=MODULES)}
        case=fusion.automatic(MODULES,it.text)
        with self.assertRaises(store.Stop):fusion.mapping(t,SPEC,dict(模块遮挡=case),it.text,"1")
        case.update(有机结构="图#1",实验数据="表格#2")
        self.assertTrue(fusion.mapping(t,SPEC,dict(模块遮挡=case),it.text,"1"))
        result=fusion.material(it,"有机结构","图#1",trial._masked,trial.clean)
        self.assertNotIn("结构.png",result)
        self.assertIn("实验.png",result)
        result=fusion.material(it,"实验数据","表格#2",trial._masked,trial.clean)
        self.assertIn("样品",result)
        self.assertNotIn("|二|7|",result)
        self.assertIn("A．方案甲",result)
        with self.assertRaises(store.Stop):fusion.single_source(it,"图#3",trial.clean)

    def test_select_one_by_elimination(self):
        for order in ("000?","???1","0001"):
            r=record(order)
            with self.subTest(order=order),self.assertRaises(store.Stop): trial.mask_status(SPEC,r,"1")
            r["可唯一作答"]=True
            self.assertEqual(trial.mask_status(SPEC,r,"1"),"可绕过")
        self.assertFalse(trial.mask_status(SPEC,record("?00?"),"1"))

    def test_fixed_multi_count(self):
        for clue in ("恰有两项正确","只有两个选项符合题意","选出2项正确的说法","正确的选项共有两项"):
            self.assertTrue(T.multiple(clue),clue)
        self.assertIsNone(T.choice_count("有两个或两个以上答案"))
        fixed={**SPEC,"多选":True,"应选数":2}
        for seq in ("00??","?1?1"):
            with self.assertRaises(store.Stop):trial.mask_status(fixed,record(seq),"1")
            self.assertEqual(trial.mask_status({**SPEC,"多选":True},record(seq),"1"),"")

    def test_not_enough_to_claim_unknown(self):
        cases,final=documents()
        self.assertFalse(fusion.dependencies(SPEC,final,"1",cases,"D"))
        for alt in (None,{"另解":"D","成立条件":"与原题相同的完整条件仍然适用"},{"另解":"B","成立条件":"改变结构的身份，换一种可能成立的假设"}):
            modified=copy.deepcopy(final)
            modified["撤后反例"]["结构"]=alt
            with self.assertRaises(store.Stop):
                fusion.dependencies(SPEC,modified,"1",cases,"D")

    def test_paths_predict_different_verdict(self):
        cases,final=documents()
        final["选项依赖"]["B"]=["结构","数据"]
        with self.assertRaises(store.Stop):fusion.dependencies(SPEC,final,"1",cases,"D")
        cases,final=documents()
        final["选项依赖"]["A"]=[]
        self.assertEqual(fusion.dependencies(SPEC,final,"1",cases,"D"),"可绕过")
        cases,final=documents()
        final["选项依赖"]["D"]=[["结构"],["数据"]]
        self.assertEqual(fusion.dependencies(SPEC,final,"1",cases,"D"),"可绕过")

    def test_wrong_count_counterexample(self):
        p={**SPEC,"多选":True,"应选数":2}
        cases,final=documents()
        cases["结构"]=record("??0?")
        final["选项依赖"]["B"]=["结构","数据"]
        with self.assertRaises(store.Stop):fusion.dependencies(p,final,"1",cases,"BD")

    def test_bypass_and_open_witness(self):
        r=record("????")
        r["判断依据"]="我仍然能够直接排除其余三项并锁定D"
        with self.assertRaises(store.Stop): fusion.mask_evidence(SPEC,r,"1","D")
        with self.assertRaises(store.Stop): fusion.mask_evidence({"选项":[]},record("????"),"1","")
        self.assertFalse(fusion.bypass("只剩甲乙两种可能，无法唯一确定目标物"))

    def test_same_spelled_requirement_not_duplicated(self):
        f={"题量":"1 题"}
        fusion.prepare(Q,f,dict(融合模块=["有机结构","氢键","化学平衡","实验数据"]))
        self.assertEqual(f["融合模块"],["有机结构","氢键","化学平衡","实验数据"])

    def test_teacher_negation(self):
        for raw in ("不融合氢键和化学平衡。","这次不需要强制融合。","融合题暂时取消。","不用跨模块。","不做知识融合。"):
            with self.subTest(raw=raw):
                fields=intake.analyse("出一道题。"+raw,intent=dict(任务="命题",题量=1))["已说清"]
                self.assertNotIn("融合",fields)
                self.assertEqual(fusion.required({"原话":raw,"需求":fields},"1"),[])
                with self.assertRaises(store.Stop):
                    intake.analyse(raw,intent=dict(任务="命题",融合模块=["氢键","化学平衡"]))
        self.assertEqual(fusion.mentioned("不用融合有机结构和氢键，只需融合电化学和热化学。"),["电化学","热化学"])

    def test_declared_location_and_unlisted_module(self):
        f={"题量":"4 题"}
        fusion.prepare("有机结构、氢键与化学平衡的融合题放在最后。",f,{"融合题位":{"4":["有机结构","氢键"]}})
        self.assertEqual(set(fusion.required({"需求":f},"4")),{"有机结构","氢键","化学平衡"})
        self.assertFalse(fusion.required({"需求":f},"3"))
        with self.assertRaises(store.Stop):
            fusion.prepare(Q,{},dict(融合模块=["有机结构和氢键","化学平衡"]))

    def test_limits_change_candidate_count(self):
        for text,sizes in (('至少有两项正确',[2,3,4]),('有两个或两个以上选项符合题意',[2,3,4]),('有2至3项满足要求',[2,3]),("有两个或三个选项正确",[2,3])):
            self.assertTrue(T.multiple(text),text)
            self.assertIsNone(T.choice_count(text))
            self.assertEqual(T.size_limits(text),sizes)
            p={**SPEC,"多选":True,"可选项数":sizes}
            self.assertEqual(fusion.remaining(p,0,2),1)
            with self.assertRaises(store.Stop): trial.mask_status(p,record("00??"),"1")
            self.assertEqual(trial.mask_status(p,record("?1?1"),"1"),"")
            self.assertGreater(fusion.remaining(p,2,0),1)

    def test_explicit_relation_hidden_with_table_still_visible(self):
        body=BODY.replace("充分稀释后","分配比在实验范围内保持不变。\n充分稀释后")
        m=fusion.automatic(MODULES,body)
        self.assertEqual(m["化学平衡"],"分配比在实验范围内保持不变")
        visible=fusion.material(T.Item("1",body),"化学平衡",m["化学平衡"],trial._masked,trial.clean)
        self.assertNotIn("保持不变",visible)
        self.assertIn("| 样品 |",visible)
        self.assertIn("氢键",visible)

    def test_target_validation_with_multiple_tables_and_images(self):
        raw=BODY.replace("A．方案甲","![第二张](图/装置.png)\n补充测量\n| 读数 | 测量值 |\n|---|---|\n| 碱 | 5 |\nA．方案甲")
        t,doc=self.make(raw,need=dict(融合模块=MODULES,融合="跨模块"))
        code="1"
        spec={code:{**SPEC,"题号":"1","风险":{},"目标":"融合","要求遮挡":True,"需图":True,"材料":raw,"模块":MODULES}}
        row=trial._plan(t,spec)["逐问"][code]
        row["模块遮挡"].update(有机结构="图#1",实验数据="表格#2")
        row.update(可见条件原句="充分稀释后",自推关系="推断甲乙的邻位取代与信号归属",最短解法="由实验数值结合平衡模型选出方案",采分点="认出羟基位置并核算",融合分=3)
        trial._checkplan(t,doc,spec,{code:row})
        cases=list(fusion.cases(t,spec,{code:row},doc,trial.clean))
        self.assertEqual([c[2] for c in cases],MODULES)
        self.assertNotIn("图",[c[3] for c in cases])
        row["模块遮挡"]["实验数据"]="表格#9"
        with self.assertRaises(store.Stop): trial._checkplan(t,doc,spec,{code:row})

    def test_unrelated_question_does_not_leak_modules(self):
        s='第一问考有机结构，第二问考分子间作用力，第三问才融合有机结构和化学平衡。'
        fields=intake.analyse(s,intent={'任务':'命题','题量':1,'融合题位':{'1（3）':['有机结构','化学平衡']}})['已说清']
        self.assertEqual(fields['融合题位'],{'1（3）':['有机结构','化学平衡']})
        self.assertNotIn('分子间作用力',fields['融合模块'])

    def test_separate_open_prompts(self):
        for head,n in (('只出一道大题，',1),('第2题，',2)):
            f={'题量':str(n)+' 题'}
            fusion.prepare(head+'第一问融合有机结构和化学平衡，第二问融合电化学和反应速率。',f)
            self.assertEqual(f['融合题位'],{str(n)+'（1）':['有机结构','化学平衡'],str(n)+'（2）':['电化学','反应速率']})

    def test_rejected_module_and_double_negative(self):
        prefix='融合有机结构和分子间作用力，'
        for x in ('别涉及化学平衡','不要加入化学平衡','别把化学平衡算进来','不得引入化学平衡','不考化学平衡'):
            f={}
            fusion.prepare(prefix+x,f)
            self.assertEqual(f['融合模块'],['有机结构','分子间作用力'],x)
        self.assertIn('化学平衡',fusion.mentioned(prefix+'不能不考化学平衡。'))
        with self.assertRaises(store.Stop):
            fusion.prepare(prefix+'别涉及化学平衡。',{},dict(融合模块=MODULES))

    def test_quoted_examples_and_final_list(self):
        self.assertEqual(fusion.mentioned('“用化学平衡与电化学融合”是隔壁班的要求，我这里把有机结构和氢键结合起来。'),MODULES[:2])
        self.assertEqual(set(fusion.mentioned('有机化学做主线，跨模块融合有机、结构、原理，不考反应速率。')),{'有机结构','物质结构','反应原理'})

    def test_independent_calibration(self):
        known='另经标定，同一溶质在同一种溶剂与水之间的 <i>D</i> 在实验范围内保持不变。'
        text='首次测得的分配比为2。'+known+'保留水相。'
        self.assertEqual(fusion.automatic(['化学平衡'],text)['化学平衡'],known)
        text='另经标定，首次测得的分配比为2，<i>D</i> 在实验范围内保持不变。'
        self.assertNotIn('为2',fusion.automatic(['化学平衡'],text)['化学平衡'])
