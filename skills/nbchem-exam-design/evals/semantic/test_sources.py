"""离线验证查询边界、材料引用及篡改检测。模拟题录没有真实查证效力。"""
import contextlib
import io
import json
import os
import types
import urllib.error
from unittest.mock import patch
from casebase import Case
import intake
import lit
from nbflow import gates,sources,store,report

D="10.1234/chem.dilution"
D2="10.1234/chem.alt"
QUERY="高三课堂练习，依据 DOI "+D+" 改编一道单选题，不配图。"
PAPER="给高三命一道溶液稀释实验题，根据附件论文改编，不配图。"
SEARCH="高三，帮我检索一篇溶液稀释的论文，改编成一道课堂实验题。"
FACT="溶液全部转移至容量瓶后再定容至刻度线"
TITLE="Dilution for a chemistry class"
NOTE=TITLE+"\nDOI "+D+"\n第二节 实验条件\n"+FACT+"。"
META={"DOI":D,"title":[TITLE],"issued":{"date-parts":[[2024]]},"container-title":["Practice"]}
ROW={"出处":"教师提供的稀释实验材料","材料":"原稿.txt","位置":"第二节实验条件","摘录":FACT,
     "题位":"1","用于":"设问核对定容前后溶质的量","数据处理":"浓度数值由教学自拟","DOI":D}


def capture(call,*a,**kw):
    stream=io.StringIO()
    with contextlib.redirect_stdout(stream): result=call(*a,**kw)
    return result,stream.getvalue()


class Literature(Case):
    def prepare(self,text=NOTE,words=PAPER,**values):
        source=self.file("教师摘录.txt",text)
        self.start(words,dict(任务="文献改题",题量=1),"--file",source)
        self.dump(sources.INDEX,{"依据":[{**ROW,**values}]})
        return self.task()

    def verify(self,t,ok):
        outcome=gates.run(t,["文献"],log=False)["文献"]
        if ok: self.assertEqual(outcome["状态"],gates.OK,outcome)
        else:
            self.assertIn(outcome["状态"],(gates.BAD,gates.NOT),outcome)
            self.assertNotIn("检查程序出错",outcome["说明"])
        return outcome

    def test_only_lookup(self):
        for raw in ("帮我找几篇涉及电池的论文","查一下 DOI "+D,"只推荐三篇候选论文，不出题。","请核对这篇论文的题录和 DOI"):
            self.cmd("start",raw)
            self.assertFalse(self.folder.exists())

    def test_no_literature_on_negative(self):
        for raw in ("不要用文献，帮我出一道化学题","不用找论文，按教材出一道氯水题","别查论文，给我组一份试卷"):
            j=intake.analyse(raw)
            self.assertNotIn("文献方式",j["已说清"])
            self.assertNotEqual(j["任务"],"文献改题")

    def test_use_only_the_uploaded_text(self):
        raw=("想用我发来的这份文献摘录给高三学生做一道单项选择题，放在课堂小练里，考浓度和比例计算，"
             "3 分，不配图。不要上网。先把能用哪句、能设什么问题、哪些数要自己编整理好，"
             "把取材依据存进任务，题和选项先别写，也不用现在做短测。")
        info=dict(任务="文献改题",文献方式="教师材料",范围="浓度和比例计算",年级="高三",用途="课堂小练",
                  题型分组=[dict(题型="单项选择题",数量=1,每题=3)],总分=3,配图="不配图",阶段="仅计划")
        self.start(raw,info,"--file",self.file("条目.txt",NOTE))
        self.dump(sources.INDEX,{"依据":[ROW]})
        self.cmd("sources")
        t=self.task()
        self.assertTrue(t["需求"]["禁止联网"])
        self.assertNotIn("排除",t["需求"])
        self.assertEqual(t["要问"],[])
        self.assertFalse(t.files("设计.json","工具题.txt","试题.md"))
        self.no_network.assert_not_called()

    def test_literature_in_a_paper_is_still_a_task(self):
        for r in ("请核对试卷引用的 DOI "+D,"找几篇文献给我组一套高二试卷。","核对 DOI 后编一道单选题。"):
            self.assertFalse(sources.lookup_only(r))

    def test_seek_no_redundant_prompt(self):
        self.start(SEARCH)
        t=self.task()
        self.assertEqual(t["任务"],"文献改题")
        self.assertEqual(t["需求"]["文献方式"],"代检索")
        self.assertFalse(t["要问"])
        self.assertIn("文献",gates.plan(t))
        self.cmd("next",expect=1)
        self.assertFalse(t.files("工具题.txt","设计.json"))
        self.assertTrue(t.files("文献依据.json"))

    def test_regular_exam_keeps_task(self):
        self.start("高三，找篇论文，按氧化还原反应组一份试卷，课堂练习，方案你定。")
        self.assertEqual(self.task()["任务"],"组卷")
        self.assertIn("文献",gates.plan(self.task()))

    def test_no_fictitious_attachment(self):
        self.start("根据这篇论文编一道高三实验题。")
        t=self.task()
        self.assertIn("素材",[x["字段"] for x in t["要问"]])
        self.cmd("next",expect=3)
        self.cmd("answer","--file",self.file("文章.txt",NOTE))
        self.assertTrue(self.task().files("原稿.txt"))
        self.assertEqual(self.task()["状态"],"进行中")

    def test_only_review_does_not_become_authoring(self):
        self.start("只审这道根据文献改编的原题，不要改题。",{"任务":"审题"},"--file",self.file("试题.txt",NOTE))
        self.assertEqual(self.task()["任务"],"审题")
        self.assertNotIn("文献",gates.plan(self.task()))

    def test_fresh_source_in_task(self):
        self.start("给高三写一道稀释题，不配图。")
        self.assertNotIn("文献",gates.plan(self.task()))
        self.cmd("sources","--enable")
        self.assertIn("文献",gates.plan(self.task()))

    def test_never_go_online_on_next(self):
        self.start(QUERY)
        self.cmd("next",expect=1)
        self.no_network.assert_not_called()
        self.assertNotIn("文献题录",self.task())
        self.assertFalse(self.task().files("校准图.png","设计.json"))

    def test_explicit_network_restriction(self):
        self.start("禁止联网，只用附件论文给高三出一道题。",{"任务":"文献改题","文献方式":"教师材料"},"--file",self.file("论文.txt",NOTE))
        with patch.dict(os.environ,NBCHEM_OFFLINE="0"):
            self.cmd("sources","--doi",D,expect=2)
        self.no_network.assert_not_called()

    def test_teacher_attachment_ok(self):
        t=self.prepare()
        before=self.snap()
        state=self.verify(t,True)
        self.assertIn("未联网",state["说明"])
        self.assertEqual(before,self.snap())
        self.assertIn(sources.INDEX,report.files(t))

    def test_local_no_doi(self):
        t=self.prepare(text=FACT,DOI="")
        self.assertIn("未列 DOI",self.verify(t,True)["说明"])

    def test_local_docx(self):
        from docx import Document
        file=self.tmp/"源文献.docx"; d=Document();d.add_paragraph(NOTE); d.save(file)
        self.start(PAPER,dict(任务="文献改题"),"--file",file)
        self.dump(sources.INDEX,{"依据":[{**ROW,"材料":"原稿.docx"}]})
        self.verify(self.task(),True)

    def test_pdf_page_exact(self):
        try: import pymupdf as fitz
        except ImportError: import fitz
        file=self.tmp/"双页.pdf"
        with fitz.open() as doc:
            doc.new_page().insert_text((30,90),"DOI "+D)
            doc.new_page().insert_text((30,90),"Keep the amount of solute unchanged.")
            doc.save(file)
        self.start(PAPER,dict(任务="文献改题"),"--file",file)
        r={**ROW,"材料":"原稿.pdf","摘录":"amount of solute unchanged"}
        for page in (1,0,3,None,True,2):
            self.dump(sources.INDEX,{"依据":[{**r,"页码":page}]})
            self.verify(self.task(),page==2)

    def test_reject_disconnected_sources(self):
        t=self.prepare()
        for k,bad in (("DOI",D2),("材料","../教师摘录.txt"),("摘录","全部取样后重新倾倒至试管"),("位置","摘要"),("题位","2"),("位置",""),("数据处理","确切"),("用于",""),("摘录",D)):
            with self.subTest(field=k,value=bad):
                self.dump(sources.INDEX,{"依据":[{**ROW,k:bad}]})
                self.verify(t,False)

    def test_missing_sources(self):
        t=self.prepare()
        for data in ([ROW],{"依据":[]},{"依据":[{}]},{"依据":[ROW,{}]},{"依据":[None]}):
            self.dump(sources.INDEX,data)
            self.verify(t,False)

    def test_file_tampering(self):
        t=self.prepare()
        self.verify(t,True)
        old=gates.finger(t,"文献")
        (self.folder/"原稿.txt").write_text(NOTE+"\n改过出处",encoding="utf-8")
        self.assertNotEqual(old,gates.finger(t,"文献"))
        self.verify(t,False)

    def test_source_tampering_invalidates_previous_cache(self):
        t=self.prepare()
        self.assertEqual(gates.run(t,["文献"])["文献"]["状态"],gates.OK)
        self.dump(sources.INDEX,{"依据":[{**ROW,"摘录":"凭记忆编的定容结论"}]})
        self.assertEqual(gates.run(t,["文献"])["文献"]["状态"],gates.BAD)

    def test_doi_alone_cannot_unlock(self):
        self.start(QUERY)
        with patch.dict(os.environ,NBCHEM_OFFLINE="0"),patch.object(lit,"one",return_value=(META,None)):
            self.cmd("sources","--doi",D)
        self.assertEqual(self.task()["文献题录"][D]["状态"],"题录匹配")
        self.verify(self.task(),False)
        self.cmd("next",expect=1)
        self.assertFalse(self.task().files("工具题.txt"))

    def test_online_then_offline_repeat(self):
        self.start(QUERY)
        with patch.dict(os.environ,NBCHEM_OFFLINE="0"),patch.object(lit,"one",return_value=(META,None)):
            self.cmd("sources","--doi",D)
        f=self.file("论文.txt",NOTE)
        self.cmd("sources","--file",f)
        self.dump(sources.INDEX,{"依据":[{**ROW,"材料":"文献材料/论文.txt"}]})
        t=self.task()
        self.assertIn("题录匹配",self.verify(t,True)["说明"])
        self.cmd("sources")
        self.no_network.assert_not_called()
        self.assertIn("文献材料/论文.txt",report.files(t))
        self.dump("设计.json",{"题":[{"题号":"7"}]})
        self.verify(t,False)

    def test_wrong_keyword_record_never_matches(self):
        self.start(QUERY)
        with patch.dict(os.environ,NBCHEM_OFFLINE="0"),patch.object(lit,"get",return_value={"message":{**META,"DOI":D2}}):
            self.cmd("sources","--doi",D,expect=2)
        self.assertEqual(self.task()["文献题录"][D]["状态"],"未核")

    def test_retracted_correction_or_missing(self):
        t=self.prepare()
        for state in ("需复核","已撤稿","未查到"):
            t["文献题录"]={D:{"DOI":D,"状态":state}}
            self.verify(t,False)

    def test_no_omission_of_a_retracted_identifier(self):
        t=self.prepare(DOI="")
        t["文献题录"]={D:{"DOI":D,"状态":"已撤稿"}}
        self.verify(t,False)

    def test_doi_in_citation_must_be_consistent(self):
        t=self.prepare(出处="稀释演示，DOI "+D2)
        self.verify(t,False)
        self.dump(sources.INDEX,{"依据":[{**ROW,"出处":"稀释演示，DOI "+D.upper()}]})
        self.verify(t,True)

    def test_do_not_substitute_a_different_website(self):
        link="https://example.org/record/3"
        self.start("根据该论文 "+link+" 给高三出一道稀释单选题。",
                   {"任务":"文献改题","文献方式":"指定出处"},"--file",self.file("来源.txt",link+"\n"+FACT))
        t=self.task()
        for addr in (link+"0",link):
            self.dump(sources.INDEX,{"依据":[{**ROW,"出处":"说明见"+addr+"。","DOI":""}]})
            self.verify(t,addr==link)

    def test_follow_up_cannot_bypass_selected_source(self):
        self.start(QUERY)
        before=self.snap()
        self.cmd("answer","--set","素材=你定",expect=2)
        self.assertEqual(before,self.snap())

    def test_no_losing_retraction_on_timeout(self):
        self.start(QUERY)
        with patch.dict(os.environ,NBCHEM_OFFLINE="0"):
            with patch.object(lit,"one",return_value=({**META,"updated-by":[{"type":"retraction"}]},None)):
                self.cmd("sources","--doi",D,expect=1)
            with patch.object(lit,"one",side_effect=lit.Net("不可用")):
                self.cmd("sources","--doi",D,expect=2)
        self.assertEqual(self.task()["文献题录"][D]["状态"],"已撤稿")

    def test_no_claim_by_title(self):
        t=self.prepare(摘录=TITLE)
        t["文献题录"]={D:{"DOI":D,"状态":"题录匹配","题名":TITLE}}
        self.verify(t,False)

    def test_matching_candidate_only(self):
        raw="高三，请先给我推荐两篇候选文献，我选后改编一道溶液稀释题。"
        self.start(raw,dict(任务="文献改题",文献方式="先列候选"))
        choices=self.file("候选.json",json.dumps([D,D2]))
        self.cmd("sources","--candidates",choices)
        self.cmd("next",expect=3)
        for q in ("我没选第一篇","先别选第一篇","如果可以选第一篇","我选第二篇","可以选第一篇吗"):
            self.cmd("sources","--choose",1,"--quote",q,expect=3)
            self.assertNotIn("选材决定",self.task())
        self.cmd("sources","--choose",1,"--quote","我选第一篇")
        self.assertEqual(sources.selection(self.task()),D)
        self.assertNotIn("选案决定",self.task())
        self.cmd("sources","--file",self.file("论文.txt",NOTE))
        self.dump(sources.INDEX,{"依据":[{**ROW,"材料":"文献材料/论文.txt","DOI":D2}]})
        self.verify(self.task(),False)
        self.cmd("sources","--candidates",self.file("另一批.json",json.dumps([D2,D])))
        self.assertNotIn("选材决定",self.task())

    def test_file_collisions_and_rebuild(self):
        self.start(QUERY)
        a=self.file("test.txt",NOTE)
        self.cmd("sources","--file",a)
        a.write_text("内容变化",encoding="utf-8")
        self.cmd("sources","--file",a,expect=2)
        twin=self.tmp/"twin"
        self.cmd("rebuild","--to",twin)
        self.assertEqual((twin/"文献材料/test.txt").read_text(encoding="utf-8"),NOTE)
        self.assertFalse((twin/sources.INDEX).exists())


class Tools(Case):
    def test_one_retry_after_service_failure(self):
        url="https://api.openalex.org/works"
        bad=urllib.error.HTTPError(url,503,"busy",{},io.BytesIO(b""))
        with patch.dict(os.environ,NBCHEM_OFFLINE="0"),patch.object(lit.time,"sleep") as sleep:
            with patch("urllib.request.urlopen",side_effect=[bad,io.BytesIO(b'{"results":[]}')]) as opened:
                self.assertEqual(lit.oa_get(url),{"results":[]})
                self.assertEqual(opened.call_count,2)
                sleep.assert_called_once_with(2)

    def test_no_early_retry_when_rate_limited(self):
        url="https://api.openalex.org/works"
        bad=urllib.error.HTTPError(url,429,"busy",{"Retry-After":"600"},io.BytesIO(b""))
        with patch.dict(os.environ,NBCHEM_OFFLINE="0"),patch.object(lit.time,"sleep") as sleep:
            with patch("urllib.request.urlopen",side_effect=bad) as opened:
                with self.assertRaisesRegex(lit.Net,"600"): lit.oa_get(url)
                opened.assert_called_once()
                sleep.assert_not_called()

    def test_no_request_even_for_non_literature(self):
        for fn in (lit.get,lit.oa_get):
            with self.assertRaises(lit.Net): fn("https://api.openalex.org/works")
        self.assertEqual(lit.lookup(D)["状态"],"未核")
        self.no_network.assert_not_called()

    def test_status_discloses_no_secret(self):
        with patch.dict(os.environ,OPENALEX_API_KEY="local-secret"):
            rc,out=capture(lit.status,None)
        self.assertEqual(rc,0); self.assertNotIn("local-secret",out)
        self.no_network.assert_not_called()

    def test_openalex_credential_domain_guard(self):
        with patch.dict(os.environ,OPENALEX_API_KEY="local-secret",NBCHEM_OFFLINE="0"):
            with self.assertRaises(lit.Net): lit.oa_get("https://api.openalex.org.example.invalid/works")
            self.no_network.assert_not_called()

    def test_abstract_fallback(self):
        index={"evidence":[2,4],"Use":[0],"the":[1],"for":[3]}
        with patch.object(lit,"one",return_value=(META,None)),patch.object(lit,"oa_get",return_value={"doi":"https://doi.org/"+D,"abstract_inverted_index":index}):
            rc,text=capture(lit.verify,[D],abstract=True,as_json=True)
        self.assertEqual(rc,0)
        row=json.loads(text)[0]
        self.assertEqual(row["摘要"],"Use the evidence for evidence")
        self.assertEqual(row["摘要来源"],"OpenAlex")

    def test_native_abstract_first(self):
        with patch.object(lit,"one",return_value=({**META,"abstract":"<p>Test &amp; review</p>"},None)),patch.object(lit,"oa_get") as oa:
            row=lit.lookup(D,True)
        self.assertEqual(row["摘要"],"Test & review")
        self.assertEqual(row["摘要来源"],"Crossref"); oa.assert_not_called()

    def test_abstract_not_an_error_when_absent(self):
        with patch.object(lit,"one",return_value=(META,None)),patch.object(lit,"oa_get",return_value=None):
            rc,text=capture(lit.verify,[D],abstract=True)
        self.assertEqual(rc,0); self.assertIn("无摘要",text)

    def test_timeout_distinguished_from_not_found(self):
        for pair,status in [((None,None),1),((None,"已登记"),0),((META,None),0)]:
            with patch.object(lit,"one",return_value=pair): self.assertEqual(capture(lit.verify,[D])[0],status)
        with patch.object(lit,"one",side_effect=lit.Net("offline")):
            self.assertEqual(capture(lit.verify,[D])[0],2)

    def test_abstract_timeout_partial_result(self):
        with patch.object(lit,"one",return_value=(META,None)),patch.object(lit,"oa_get",side_effect=lit.Net("受限")):
            rc,text=capture(lit.verify,[D],True,as_json=True)
        self.assertEqual(rc,2); self.assertEqual(json.loads(text)[0]["状态"],"题录匹配")

    def test_retracted_oa_is_blocked(self):
        with patch.object(lit,"one",return_value=(META,None)),patch.object(lit,"oa_get",return_value={"is_retracted":True}):
            self.assertEqual(capture(lit.verify,[D],True)[0],1)

    def test_retraction_title_not_keyword(self):
        self.assertNotIn("已撤稿",lit.flags({"title":["Retracted papers in chemistry journals"]}))
        self.assertIn("已撤稿",lit.flags({"title":["RETRACTED: research report"]}))

    def test_doi_and_link_cleanup(self):
        line=f"出处：https://doi.org/{D}?utm_source=demo。{D.upper()}以及 DOI:10.3456/a(b))。"
        self.assertEqual(list(lit.identifiers(line)),[D,"10.3456/a(b)"])
        self.assertEqual(lit.normalize("DOI: https://DX.doi.org/10.1234/a%28b%29#x"),"10.1234/a(b)")

    def test_invalid_id_not_submitted(self):
        with patch.object(lit,"one") as called:
            self.assertEqual(capture(lit.verify,["not-a-doi"])[0],1)
            called.assert_not_called()

    def test_duplicates_single_query(self):
        with patch.object(lit,"one",return_value=(META,None)) as called:
            code,data=capture(lit.verify,[D,"https://doi.org/"+D.upper(),"doi:"+D],as_json=True)
            self.assertEqual(len(json.loads(data)),1)
            called.assert_called_once()

    def test_journal_filter_kept(self):
        args=types.SimpleNamespace(words="chemistry",n=2,journal="Another",all=False,since=2020)
        with patch.object(lit,"get",return_value={"message":{"items":[META]}}):
            rc,text=capture(lit.search,args)
        self.assertNotIn(TITLE,text)

    def test_open_filter_not_substituted(self):
        opt=types.SimpleNamespace(n=2,words="chemistry",all=False,since=2020)
        with patch.dict(os.environ,NBCHEM_OFFLINE="0"),patch.object(lit,"oa_get",side_effect=lit.Net("限流")),patch.object(lit,"search") as regular:
            self.assertRaises(lit.Net,lit.oa,opt)
            regular.assert_not_called()

    def test_extract_only_text(self):
        f=self.file("试题.md","材料\n"+NOTE+"\n"+D.upper())
        status,text=capture(lit.check,types.SimpleNamespace(file=f,extract=True))
        self.assertEqual(status,0); self.assertEqual(text.count(D),1)
        self.no_network.assert_not_called()

    def test_docx_hyperlink_and_split_runs(self):
        from docx import Document
        from docx.opc.constants import RELATIONSHIP_TYPE as RT
        f=self.tmp/"test.docx";d=Document();p=d.add_paragraph("DOI ")
        p.add_run("10.1234/");p.add_run("chem.dilution")
        p.part.relate_to("https://doi.org/"+D2,RT.HYPERLINK,is_external=True)
        d.save(f)
        rc,text=capture(lit.check,types.SimpleNamespace(file=f,extract=True))
        self.assertEqual(rc,0);self.assertIn(D,text); self.assertIn(D2,text)

    def test_pdf_local(self):
        try: import pymupdf as fitz
        except ImportError: import fitz
        f=self.tmp/"题目.pdf"
        for blank in (True,False):
            with fitz.open() as doc:
                p=doc.new_page()
                if not blank: p.insert_text((20,50),"DOI "+D)
                doc.save(f)
            rc,text=capture(lit.check,types.SimpleNamespace(file=f,extract=True))
            self.assertEqual(rc,2 if blank else 0)
            if not blank: self.assertIn(D,text)
        self.no_network.assert_not_called()
