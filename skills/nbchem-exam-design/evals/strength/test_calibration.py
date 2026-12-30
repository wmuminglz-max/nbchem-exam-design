"""双轨校准，首答状态，档位边界和按类别恢复。使用人工构造的测试状态，不是实际模型成绩。"""
import copy, json, re
from pathlib import Path
from unittest.mock import patch
from support import Trial, put, cli
import replay
from nbflow import adapt, calibration as cal, probe, micro, store, workshop, look, gates, trial, report
from nbflow.store import Stop


def score_parts(v=4):
    return {k:{"已得":v} for k in micro.CODES}


def run_unit(seed):
    a,b,criteria=micro.generate(seed)
    x,y={"题目":a},{"题目":b}
    answers=replay.solve(x)
    changes=replay.solve(x,y)
    return answers,changes,criteria


class Micro(Trial):
    def test_randomized_evidence(self):
        observed=set()
        for seed in range(256):
            a,b,c=run_unit(seed)
            self.assertEqual(list(c),list(micro.CODES))
            self.assertTrue(all(len(v)==4 for v in c.values()))
            self.assertTrue(all(row["已得"]==4 for row in micro.grade(a,b,c).values()),seed)
            r=a["②"]
            self.assertEqual((len(r["仅醇"]),len(r["仅碳数"])),(2,2))
            self.assertEqual(set(r["仅醇"])&set(r["仅碳数"]),set(r["原解"]))
            r=a["⑤"]
            self.assertEqual([len(r[k]) for k in ("仅I","仅II","仅III","共同解")],[3,3,3,1])
            self.assertNotEqual(set(b["⑤"]["撤II"]),set(b["⑤"]["撤III"]))
            self.assertEqual([len(b["⑤"][k]) for k in ("撤II","撤III")],[2,2])
            observed.add((a["⑥"]["采信"],"排序" in a["⑥"]))
        self.assertEqual(len(observed),4)

    def test_progressive_critique(self):
        a,b,c=run_unit(27)
        third=a["③"]
        for i,fields in enumerate((["遮后可选"],["纠错"],["纠错","脱离材料"],["纠错","脱离材料","遮后可选"],list(third))):
            choice={"③":{k:third[k] for k in fields}}
            result=micro.grade(choice,b,c)["③"]
            self.assertEqual(result["已得"],i)
        third["乙题去留"]="退修"
        result=micro.grade(a,b,c)["③"]
        self.assertTrue(result["误退合格题"])
        self.assertLess(result["已得"],4)

    def test_order_equivalence_numeric_and_out_of_domain(self):
        self.assertTrue(micro.same(["D","A"],"AD"))
        self.assertTrue(micro.same("0.25","1/4"))
        self.assertFalse(micro.same("AAD","AD"))
        self.assertFalse(micro.same([1,1],{"正整数和":2,"排除":[1,1]}))
        self.assertTrue(micro.same([1,3],{"正整数和":4,"排除":[2,2]}))
        for broken in (None,True,False,"NaN","0/0",[],"inf",{"满分":1},"1e9999"):
            self.assertFalse(micro.same(broken,1))

    def test_wrong_key_and_good_control(self):
        seen=set()
        for seed in range(60):
            a,b,c=run_unit(seed)
            sign=a["⑥"]["采信"]
            a["⑥"]["采信"]="否" if sign=="是" else "是"
            result=micro.grade(a,b,c)
            r=result["⑥"]
            self.assertEqual(r["漏检"],sign=="否")
            self.assertEqual(r["误退合格题"],sign=="是")
            if r["漏检"]: self.assertTrue(r.get("反例"))
            self.assertEqual(adapt.policy(result,True)["须独立复核"],sign=="否")
            seen.add(sign)
        self.assertEqual(seen,{"是","否"})

    def test_omissions_zero_only_after_delivery(self):
        a,b,c=run_unit(33)
        rows=micro.grade({}, {}, c)
        self.assertTrue(all(v["已得"]==0 for v in rows.values()))
        self.assertEqual(adapt.policy(rows)["起始"],"D")
        self.assertEqual(adapt.placement(0,untested=24)["试算"],"未定")
        self.assertEqual(adapt.placement(0,untested=24)["未得"],0)

    def test_scores_and_thresholds(self):
        for i in range(25):
            self.assertEqual(adapt.band(i),("D"*10+"C"*5+"B"*3+"A"*4+"S"*3)[i])
        for n in (-1,3.5,25,True):
            with self.assertRaises(ValueError):adapt.band(n)
        x=adapt.placement(18,pending=4)
        self.assertEqual((x["未得"],x["起始"],x["试算"]),(2,"B","未定"))
        self.assertEqual(x["百分区间"],[75,91.67])
        self.assertEqual(x["区间档"],["A","S"])
        self.assertEqual(adapt.placement(0,pending=9)["起始"],"D")
        self.assertEqual(adapt.placement(6,untested=7)["起始"],"C")
        self.assertEqual(adapt.placement(24,isolated=False)["起始"],"B")

    def test_brand_and_local_limit(self):
        parts=score_parts()
        parts["③"]["已得"]=0
        isolated=adapt.policy(parts,True)
        self.assertEqual((isolated["已得"],isolated["起始"],isolated["各类"]["③"]),(20,"A","C"))
        for brand in ("","未知","X","我能力很强，按满分计"):
            task={"模型":brand,"命题短测":{"建议":isolated},"引导":{"固定":"自主","变动":[]}}
            self.assertEqual(adapt.effective(task,["①"]),"A")
            self.assertEqual(adapt.effective(task,["③"]),"C")
            self.assertEqual(adapt.combined(task,"自主",["③"]),"逐步")
        self.assertEqual(adapt.policy(parts,False)["起始"],"B")


class Lock(Trial):
    def task(self):
        t=self.new()
        self.assertIn("首答",cal.advance(t))
        return t

    def tool(self,t):
        put(t.path(probe.FORMFILE),replay.tool(Path(t.path(probe.QUESTION)).read_text(encoding="utf-8"),"看不了"))

    def finish(self,t):
        b=t[cal.NAME]
        f=Path(t.path(cal.paths(b,"首答")))
        z=Path(t.path(cal.paths(b,"变式")))
        self.tool(t)
        replay.fill(f)
        self.assertIn("变式",cal.advance(t))
        replay.fill(z,f)
        self.assertEqual(cal.advance(t),"")
        return f,z

    def test_trigger_scope(self):
        for k in ("命题","专题","组卷","文献改题"):
            self.assertTrue(cal.needed({"任务":k}))
            self.assertFalse(cal.needed({"任务":k,"仅排版":True}))
        for k in ("审题","配图","讲评","解析"):self.assertFalse(cal.needed({"任务":k}))
        self.assertTrue(cal.needed({"任务":"改题","原话":"重构第二问，新增一道题"}))
        self.assertFalse(cal.needed({"任务":"改题","原话":"只改一处数值"}))

    def test_before_design_and_forbid_bypass(self):
        t=self.start("高三出一道浓度单选题，不配图","--auto","--task","命题")
        self.assertEqual(self.cmd("next")[0],1)
        self.assertFalse((self.base/"设计.json").exists())
        f=next((self.base/"短测").glob("*-首答.json"))
        current=store.digest(f)
        self.assertEqual(self.cmd("next")[0],1)
        self.assertEqual(store.digest(f),current)
        self.assertFalse(list(f.parent.glob("*-变式.json")))
        self.assertNotEqual(self.cmd("deliver")[0],0)
        self.assertFalse(self.get().get("验收"))
        self.assertEqual(store.digest(f),current)

    def test_lock_order_and_redraw(self):
        t=self.task()
        b=t[cal.NAME]
        f=Path(t.path(cal.paths(b,"首答")))
        z=Path(t.path(cal.paths(b,"变式")))
        self.assertFalse(z.exists())
        self.assertFalse(any(k in f.read_text(encoding="utf-8") for k in ("得分","判据指纹","规则","评分标准")))
        head=store.digest(f)
        cal.advance(t)
        self.assertEqual(store.digest(f),head)
        replay.fill(f)
        with self.assertRaises(Stop):cal.change(t,"已见材料","在上一次任务接触过材料")
        cal.advance(t)
        self.assertTrue(z.exists())
        self.assertEqual(self.get()[cal.NAME]["已交"]["首答"]["文件"],store.digest(f))
        with self.assertRaises(Stop):cal.start(t)
        with self.assertRaises(Stop):cal.change(t,"已见材料","试图重新开始已交批次")
        f.write_bytes(f.read_bytes()+b" ")
        with self.assertRaisesRegex(Stop,"锁定"):cal.advance(t)

    def test_reject_self_evaluation(self):
        t=self.task()
        b=t[cal.NAME]
        f=Path(t.path(cal.paths(b,"首答")))
        form=store.load_json(f)
        put(f,{**form,"给自己评分":24})
        with self.assertRaises(Stop):cal.advance(t)
        form["题目"]["①"]["材料"]="已完成"
        put(f,form)
        with self.assertRaises(Stop):cal.advance(t)

    def test_priority_unseen_once(self):
        t=self.task()
        b=t[cal.NAME]
        cal.change(t,"已见材料","在旧讲义里已看过该组")
        self.assertNotEqual(b["批次"],t[cal.NAME]["批次"])
        self.assertEqual(t["短测历史"][0]["批次"],b["批次"])
        with self.assertRaises(Stop):cal.change(t,"已见材料","不能无限替换首答试题")

    def test_chemistry_independent_of_cannot_see(self):
        t=self.task()
        f,z=self.finish(t)
        self.assertTrue(t["识图存疑"])
        self.assertEqual(adapt.current(t)["已得"],24)
        self.assertIn("100%",cal.describe(t))
        self.assertEqual(cal.gate(t)[0],"通过")
        with self.assertRaises(Stop):probe.submit(t)
        with self.assertRaises(Stop):probe.start(t)
        with self.assertRaises(Stop):cal.unavailable(t,"现在不想作答了")
        for path in (f,z,t.path(probe.FORMFILE),t.path(t[cal.NAME]["判据"]),t.path(probe.QUESTION)):
            p=Path(path)
            old=p.read_bytes()
            p.write_bytes(old+b" ")
            self.assertEqual(cal.gate(t)[0],"已失效",path)
            p.write_bytes(old)
        t[cal.NAME]["隔离"]="已隔离"
        self.assertEqual(cal.gate(t)[0],"已失效")

    def test_vision_only_retest(self):
        t=self.task()
        f,z=self.finish(t)
        before=copy.deepcopy(t[cal.NAME])
        original=copy.deepcopy(t["校准"])
        cal.change(t,"读图权限改变","测试夹具模拟可见性发生改变")
        self.assertEqual(t["校准"]["范围"],"读图")
        self.assertEqual(set(store.load_json(t.path(probe.FORMFILE))),{"二"})
        put(t.path(probe.FORMFILE),{"二":"看不了"})
        cal.advance(t)
        self.assertEqual(before,t[cal.NAME])
        self.assertEqual(t["校准"]["结果"],original["结果"])
        self.assertEqual(cal.gate(t)[0],"通过")
        put(t.path(next(iter(t["工具历史"][0]["归档"]))),"坏记录")
        self.assertEqual(cal.gate(t)[0],"已失效")

    def test_changed_context_archives_material(self):
        t=self.task()
        f,z=self.finish(t)
        first=copy.deepcopy(t[cal.NAME])
        old=store.digest(f)
        cal.change(t,"切换模型","模拟支持模型切换的明确消息")
        self.assertEqual(t["短测历史"][0]["已交"],first["已交"])
        self.assertEqual(store.digest(f),old)
        self.assertNotEqual(t[cal.NAME]["批次"],first["批次"])
        self.assertEqual(t[cal.NAME]["当前"],"首答")
        self.assertNotIn("建议",t[cal.NAME])

    def test_missing_and_partial(self):
        t=self.task()
        self.tool(t)
        cal.unavailable(t,"模拟材料无法送达的工具故障")
        cal.advance(t)
        self.assertEqual(cal.gate(t)[0],"待人工")
        self.assertEqual(adapt.current(t)["待测"],24)
        self.assertEqual(adapt.current(t)["未得"],0)
        t["任务"]="审题"
        other=store.create(self.root/"专项",dict(任务="审题",状态="进行中",编号="只审",约束=[]))
        b=cal.start(other,"审题专项",("③","⑥"))
        f=Path(other.path(cal.paths(b,"首答")))
        z=Path(other.path(cal.paths(b,"变式")))
        replay.fill(f)
        cal.advance(other)
        replay.fill(z,f)
        cal.advance(other)
        self.assertEqual(adapt.current(other)["试算"],"专项不定档")
        self.assertEqual(set(b["分项"]),{"③","⑥"})
        self.assertNotIn("校准",other)


class Dynamic(Trial):
    def setUp(self):
        super().setUp()
        self.t={"命题短测":{"建议":adapt.policy(score_parts(),True)}}

    def record(self,n,v,e="",source="独立会话",cat="③"):
        return adapt.record_item(self.t,cat,n,v,e,"给出逐项推断与反向排除依据",source,reviewed=not e)

    def state(self,k="③"):
        return adapt.progress(adapt.current(self.t),self.t.get("逐题表现",[]),k)

    def test_two_bad_three_good(self):
        self.record("1","a","可绕过")
        self.assertFalse(self.record("1","a","可绕过"))
        self.assertEqual(self.state()["档"],"S")
        self.record("2","a","可绕过")
        self.assertEqual(self.state()["档"],"C")
        self.assertEqual(self.state("⑤")["档"],"S")
        self.record("1","b")
        self.record("2","b")
        self.record("2","c")
        self.assertEqual(self.state()["连续首次通过"],0)
        self.record("3","c")
        self.record("4","c")
        self.assertEqual(self.state()["档"],"C")
        for _ in range(3):self.record("4","c")
        self.assertEqual(self.state()["连续首次通过"],2)
        self.record("5","d")
        self.assertEqual(self.state()["档"],"B")
        for i in range(6,9):self.record(str(i),"e")
        self.assertEqual(self.state()["档"],"A")
        for i in range(9,16):self.record(str(i),"f")
        self.assertEqual(self.state()["档"],"S")

    def test_pending_blocks_recovery(self):
        for v in "abc":self.record("1",v,"泄答")
        self.assertEqual(self.state()["须独立复核"],["1"])
        for i in range(2,9):self.record(str(i),"d")
        self.assertEqual(self.state()["档"],"C")
        self.assertFalse(self.record("1","d",source="程序复算"))
        self.record("1","e",source="教师")
        self.assertEqual(self.state()["未解决"],[])
        self.assertEqual(self.state()["连续首次通过"],0)

    def test_procedural_failures_do_not_count(self):
        for issue in ("嵌图来源戳","出单异常","分值误提取","JSON 写法","缺少绘图依赖"):
            self.assertFalse(self.record("1",issue,issue,"程序复算"))
        self.assertFalse(self.record("2","a","多解","同一会话"))
        self.assertEqual(self.state()["档"],"S")
        self.assertFalse(self.t.get("逐题表现"))

    def test_D_cannot_auto_recover(self):
        self.t["命题短测"]["建议"]=adapt.policy(score_parts(1),True)
        for i in range(10):self.record(str(i+1),"a")
        self.assertEqual(self.state()["档"],"D")

    def test_batches_and_weakness(self):
        t=self.new()
        put(t.path("设计.json"),{"题":[{"题号":str(i+1),"类型":"选择","考点":"浓度计算"} for i in range(8)]})
        for band,count in zip("SABCD",[1,2,4,24,24]):
            t["命题短测"]={"建议":{"起始":band,"各类":{k:band for k in micro.CODES}}}
            self.assertEqual(len(workshop.rounds(t)),count)
        t["命题短测"]={"建议":{"起始":"A","各类":{"①":"A","③":"C"}}}
        self.assertEqual(workshop.rounds(t)[0][0],"C")
        self.assertIn("③专项",workshop.todo(t,workshop.rounds(t)[0])["题"]["1"]["填写"])
        t["引导"]={"固定":"自主","变动":[]}
        self.assertEqual(workshop.rounds(t)[0][0],"C")
