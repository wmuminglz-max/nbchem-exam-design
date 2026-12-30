"""学生实际可取得的文件。检查包内所有部件、附件、文字与图片来源信息。
不以文本匹配代替读图。光栅页面、未知格式及不能解析的部件保留人工核实。
"""
import io
import os
import re
import unicodedata
import zipfile
from xml.etree import ElementTree as ET

import stamp
from . import text as T

WORDS = re.compile(r"参考答案|标准答案|正确答案(?:是|为|[:：])|答案[:：][A-D]|答案解析|采分点|评分细则|命题意图|命题档案|预估难度|故选[A-D]|教师版|教师用|按这些设定开工|按默认开工|没说的按默认|要改哪一项直接说|校准(?:图|结果|记录|批次)|命题短测|SMILES(?:[:：=]|$)|第\d+题(?:答案为|应选|选)[A-D](?![a-zA-Z])")
STORY=re.compile(r"word/(?:document|header\d*|footer\d*|footnotes|endnotes|comments\w*|glossary/document)\.xml$")
DIRECTORY=re.compile(r"(?:file://|/Users/|/home/|[A-Za-z]:[\\/](?:Users|Documents)[\\/])",re.I)


def normalized(text):
    return re.sub(r"[\s\u200b-\u200f\ufeff_{}]","",unicodedata.normalize("NFKC",str(text)))


def restrictions(task,doc):
    names,flagged=set(),set()
    for row in task.get("约束",[]):
        if row.get("类")!="学生禁示" or row.get("撤销"): continue
        flagged.update(row["值"])
        names.update(row.get("名称",[]))
    extra=[]
    if not flagged: return set(),extra
    ban=set(names) if "名称" in flagged else set()
    labels=set()
    for path in doc.images(False):
        src=task.path(path)
        if not os.path.isfile(src): continue
        for x in (stamp.read(src) or {}).get("结构",[]):
            if not isinstance(x,dict) or not x.get("SMILES"): continue
            smiles=x["SMILES"]
            labels.add(smiles)
            if "SMILES" in flagged and len(smiles)>3: ban.add(smiles)
            if "名称" in flagged and x.get("名称"): ban.add(x["名称"])
            if set(("分子式","化学式")) & flagged:
                try:
                    from rdkit import Chem
                    from rdkit.Chem.rdMolDescriptors import CalcMolFormula
                    mol=Chem.MolFromSmiles(smiles)
                    if mol is None: raise ValueError("结构无效")
                    ban.add(CalcMolFormula(mol))
                except (ImportError,RuntimeError,ValueError):
                    extra.append(f"未能从 {path} 核出禁用分子式")
    if "名称" in flagged and not names: extra.append("待核禁用物质名，请在需求中明确“对象为…”")
    if not labels and flagged-{"名称"}: extra.append("缺少可查的结构记录，请人工复核学生题面")
    if "结构简式" in flagged:
        # 常见缩合式；等价简式仍需审题者按图逐项看。
        ban.add("结构简式:")
        for name in names:
            if name=="乳酸乙酯":
                ban.update(("CH3CH(OH)COOCH2CH3","CH3CH(OH)COOC2H5","CH3CH(OH)C(=O)OCH2CH3","C2H5OOCCH(OH)CH3"))
    return {normalized(x) for x in ban if x},extra


def directly_given(text,answer):
    """目的或结论在叙述中明示。讨论假说、相反观点和选项只是核查线索。"""
    for m in re.finditer(re.escape(answer),text):
        before=text[max(0,m.start()-70):m.start()]
        after=text[m.end():m.end()+52]
        if re.search(r"认为|可能|假设|能否|是否|推断|有人|猜想|若|不一定|并非|不是|判断|观点|[A-D][.、]",before.split("。")[-1]):
            continue
        if re.search(r"为(?:了)?$|以便$|目的(?:是|为|在于)$|作用(?:是|为)$|原因(?:是|为)$|可(?:以)?$|从而$|可用于$|已知[:：]?$|结论(?:是|为|[:：])$",before) and not re.match("吗|是否|还是|[?？]",after): return True
    return False


def inspect(path,doc=None,banned=()):
    """强证据直接退回。对未能解析的部分仅给出待核，不报通过。"""
    must,ask=[],[]
    name=os.path.basename(path)
    def flag(loc,msg): must.append(f"{name} · {loc}　{msg}")
    def manual(loc,msg): ask.append(f"{name} · {loc}　{msg}")
    def scan(loc,raw,visible=False):
        text=normalized(raw)
        # 叙事实验中的“用”是动词。只豁免明确的仪器加实验动作，其他标记仍在全句扫描。
        narrative=re.sub(r"教师用(?=(?:[0-9.]+(?:mL|L|g)的?)?(?:[\u4e00-\u9fff]{0,5})(?:管|瓶|杯|筒|天平|棒|计|仪|漏斗|坩埚|纸|灯)(?:向|将|在|测|称|滴|量|取|倒|搅|夹|加|装|移|做|观察|记录))","教师使用",text) if visible else text
        m=WORDS.search(narrative)
        if m: flag(loc,"学生版含“"+m[0]+"”")
        if DIRECTORY.search(text): flag(loc,"含本机路径")
        for x in banned:
            if x and x in text: flag(loc,f"命中禁用信息“{x}”")
        if "结构简式:" in banned and re.search(r"(?:CH[23]|C2H5)(?:[-—]?(?:CH[23]?|COO|OH|CO|\(OH\)|O|C2H5)){2,}",text):
            manual(loc,"疑有文字结构简式，请核对题给对象")
        if visible and doc is not None:
            for it in doc.items:
                for b in it.blanks:
                    answer=T.norm(b["ans"])
                    if "[图]" in answer or len(answer)<4 or answer.replace(".","").isdigit(): continue
                    if normalized(answer) in text:
                        if directly_given(text,normalized(answer)) and re.search("作用|目的|原因|好处|为何|理由|为什么|意义|结论",T.norm(b["line"])):
                            flag(loc,f"第 {it.no} 题{b['label']}所求结论已由学生材料直接给出“{answer[:28]}”，删除后复核")
                            continue
                        manual(loc,f"第 {it.no} 题{b['label']}的答案片段“{answer[:28]}”也出现在材料中，核查是否可以直接抄得分")
    try:
        scan("文件名",name)
        if str(path).lower().endswith(".docx"):
            word(path,scan,flag,manual)
        elif str(path).lower().endswith(".pdf"):
            pdf(path,scan,flag,manual)
        else: manual("文件类型","尚未支持")
    except Exception as e:
        manual("文件读取",f"关键部分无法核对，{type(e).__name__} {str(e)[:90]}")
    return list(dict.fromkeys(must)),list(dict.fromkeys(ask))


def word(path,scan,flag,manual):
    from PIL import Image
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if len(set(names))!=len(names): flag("包结构","含同名部件")
        if "word/document.xml" not in names: manual("包结构","缺少正文")
        if z.comment: scan("压缩包注释",z.comment.decode("utf-8","replace"))
        for n in names:
            scan("部件名",n)
            data=z.read(n)
            if n.startswith(("word/embeddings/","word/activeX/","word/comments","word/vbaProject","word/afchunk")):
                flag(n,"含批注、嵌入附件或未经核实的内容")
            if n.startswith("word/media/"):
                try:
                    if data.startswith(stamp.SIG):
                        chunks=stamp.chunks(data)
                        if not chunks or chunks[-1][0]!=b"IEND" or chunks[-1][3]!=len(data):
                            flag(n,"PNG 数据不完整或有尾随载荷")
                        for kind,body,_,_ in chunks:
                            if kind in (b"tEXt",b"iTXt",b"zTXt",b"eXIf"):
                                flag(n,"嵌图含来源戳或文字属性 "+kind.decode())
                                scan(n,body.decode("utf-8","ignore"))
                    with Image.open(io.BytesIO(data)) as im:
                        if im.getexif() or im.info.get("comment"): flag(n,"嵌图有 EXIF 或注释")
                        im.load()
                    with Image.open(io.BytesIO(data)) as im: im.verify()
                except Exception as exc: manual(n,f"媒体文件无法核实，{type(exc).__name__}")
                continue
            if n.endswith((".xml",".rels")):
                try: root=ET.fromstring(data)
                except ET.ParseError:
                    manual(n,"无法读取 XML")
                    continue
                story=bool(STORY.fullmatch(n))
                scan(n,"".join(root.itertext()),story)
                for comment in re.findall(rb"<!--(.*?)-->",data,re.S): scan(n,comment.decode("utf-8","replace"))
                attrs=[]
                for e in root.iter():
                    tag=e.tag.rsplit("}",1)[-1]
                    if story and tag in ("ins","del","delText","moveFrom","moveTo"):
                        flag(n,"存在修订痕迹")
                    if story and tag in ("vanish","webHidden","specVanish") and not any(x in ("0","false","off") for x in e.attrib.values()):
                        flag(n,"存在隐藏文字")
                    if tag=="Relationship" and e.get("TargetMode")=="External":
                        (flag if e.get("Type","").endswith("/image") else manual)(n,"有外部引用，请核实内容")
                    if tag in ("docPr","cNvPr"):
                        for k,v in e.attrib.items():
                            if k in ("descr","name","title") and re.search("答案|教师|SMILES",v,re.I):
                                flag(n,"图片名或替代文字提示了答案")
                    attrs.extend(e.attrib.values())
                scan(n+" 属性","\n".join(attrs))
            elif n.endswith((".txt",".html",".htm",".json",".svg")):
                scan(n,data.decode("utf-8","replace"))
            elif n.endswith((".bin",".dat")): manual(n,"有无法直接复核的二进制内容")


def _decode(raw):
    # 页文字由 PDF 引擎解码。额外检查未显示的 UTF-8、UTF-16 和十六进制属性。
    yield raw.decode("utf-8","ignore")
    if b"\xfe\xff" in raw: yield raw.split(b"\xfe\xff",1)[1].decode("utf-16-be","ignore")
    for word in re.findall(rb"<([0-9A-Fa-f]{8,})>",raw):
        if len(word)%2: continue
        data=bytes.fromhex(word.decode())
        if data.startswith(b"\xfe\xff"): yield data.decode("utf-16","ignore")
        else: yield data.decode("utf-8","ignore")


def pdf(path,scan,flag,manual):
    try: import pymupdf as fitz
    except ImportError: import fitz
    with fitz.open(str(path)) as d:
        if not len(d) or d.needs_pass: manual("文档","页面不可读")
        if d.embfile_count(): flag("附件","学生 PDF 嵌有文件")
        scan("文档属性",str(d.metadata)+d.get_xml_metadata())
        scan("书签",str(d.get_toc()))
        for page in d:
            loc=f"第 {page.number+1} 页"
            raw=page.get_text()
            scan(loc,raw,True)
            # PDF 可能先绘制主字体，再补另一字体的字。按坐标重排正文，原始层仍全查。
            try: visible=page.get_text("text",sort=True)
            except TypeError: visible=raw
            if normalized(visible)!=normalized(raw): scan(loc,visible,True)
            if not raw.strip(): manual(loc,"无可读文字层，需目视核对")
            if any(a.get("type")==3 and a.get("chars") for a in page.get_texttrace()):
                manual(loc,"含不可见文字层，请核对可见页与隐藏层")
            for a in page.annots() or []:
                scan(loc+" 批注",str(a.info))
                if a.type[1]=="FileAttachment": flag(loc,"PDF 批注有附件")
                else: manual(loc,"有批注，请检查是否适合发放")
            for widget in page.widgets() or []: scan(loc+" 表单",str(widget.field_value)+str(widget.field_name))
            for link in page.get_links(): scan(loc+" 链接",str(link))
        for i in range(1,d.xref_length()):
            loc=f"对象 {i}"
            try:
                obj=d.xref_object(i)
                scan(loc,obj)
                if re.search(r"/(?:EmbeddedFile|Filespec|JavaScript|Launch)\b",obj): flag(loc,"嵌入文件或可执行动作")
                for s in _decode(obj.encode("utf-8")): scan(loc,s)
                if not d.xref_is_stream(i): continue
                if re.search(r"/Subtype\s*/Image\b|/Length1\s+\d+",obj): continue
                raw=d.xref_stream(i)
                if raw:
                    for s in _decode(raw): scan(loc+" 数据流",s)
            except Exception as exc: manual(loc,f"对象流不能解析，{type(exc).__name__}")


def inspect_task(task,doc):
    from .publish import active
    banned,ask=restrictions(task,doc)
    must=["学生题面含教师区标题，请将答案、解析和命题档案移至教师区"] if getattr(doc,"leak",False) else []
    from .editions import imposed
    files=[f for f in active(task) if (imposed(f) or "学生版" in f and not f.endswith(("教师版.docx","教师版.pdf"))) and f.endswith((".docx",".pdf"))]
    if not files: return ["尚无可核实的学生文件"],ask
    for f in files:
        m,a=inspect(task.path(f),doc,banned)
        must.extend(m)
        ask.extend(a)
    return list(dict.fromkeys(must)),list(dict.fromkeys(ask))
