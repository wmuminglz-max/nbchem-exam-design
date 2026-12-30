"""离线排版回归。使用独立的合成题段，直接核对 DOCX 及打印 PDF，不签发试卷。"""
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

import pymupdf as fitz
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import intake
from nbflow import editions,figures,gates,math_check as mc, math_render as mr, needs,publish,rendering,store,text as T
from readdoc import M,W

SOURCE=r"""# 立方晶胞　排版核对
1．（2 分）已知体心立方晶胞的原子半径 <i>r</i>＝75√3 pm，摩尔质量 <i>M</i>＝64.8 g/mol。
设晶胞棱长为 <i>a</i>，体对角线 AB 的长度为 √3<i>a</i>。沿体对角线排列的原子相切。
（1）AB＝√3<i>a</i>＝[[4<i>r</i>||4]]，<i>a</i>＝[[300||4]] pm。
%space 2
%s ---
2．（2 分）下表中各晶胞的棱长均为 $a$。比较所列距离。
| 结构 | 简单立方 | 体心立方 | 面心立方 | NaCl 型 | CsCl 型 | 金刚石型 |
|---|---|---|---|---|---|---|
| 最近邻距离 | $a$ | √3<i>a</i>/2 | √2<i>a</i>/2 | <i>a</i>/2 | √3<i>a</i>/2 | √3<i>a</i>/4 |
（1）找出表中距离相同的两种结构，写出它们的名称 [[体心立方与氯化铯型||14]]。
%space 2
%s ---
3．（2 分）右图是面心立方晶胞的一个面。实线表示相切原子中心的连线。
::: ![图 1　$r=101\sqrt{2}\,\mathrm{pm}$](图/晶面.png){cm=3.0}
（1）求棱长 $a$＝[[404||4]] pm，并列出计算式。
:::
%space 3
%t{
---
## 参考答案与评分细则
| 空 | 答案 | 分 | 细则 |
|---|---|---|---|
| 1（1） | $4r$，300 | 2 | 相切关系与棱长各 1 分 |
| 2（1） | 体心立方与氯化铯型 | 2 | 每种结构 1 分 |
| 3（1） | 404 | 2 | 相切关系与棱长各 1 分 |
## 解析
1．体对角线上有两个端点半径和一个直径，故 $a=\frac{4\times75\sqrt{3}}{\sqrt{3}}\,\mathrm{pm}=300\,\mathrm{pm}$。
2．两种结构最近邻的中心距都是体对角线长的一半，中心粒子的种类可以不同。
3．同一面的对角线经过面心，故 $\sqrt{2}a=4r$，解得 $a=\frac{4r}{\sqrt{2}}=404\,\mathrm{pm}$。
> 易错点与讲评建议　先在图上标出相切方向，辨明所用的是体对角线还是面对角线。
> 补充推导　以 cm 为棱长单位，每个晶胞含四个原子时，$\rho=\frac{4M}{N_{A}a^{3}}$，故 $a=\sqrt[3]{\frac{4M}{\rho N_{A}}}$。
%t}
"""
WORDS="高二晶胞课后作业，学生版三页，一张 A3 纸双面拼印，第四面留白。教师版保留完整题干与详细解析。"


def build(folder):
    request=intake.analyse(WORDS,auto=True,task="命题")
    fields=request["已说清"]
    task=store.create(folder,dict(编号="测试",任务="命题",需求=fields,原话=WORDS,约束=needs.extract(WORDS,fields,"命题")))
    config=dict(type="scene",元素=[
        dict(画="折线",点=[[-34,-34],[34,-34],[34,34],[-34,34],[-34,-34]],虚线=True),
        dict(画="折线",点=[[-34,-34],[34,34]],粗=1.3),
        *[dict(画="圆",x=x,y=y,r=3,填充="黑") for x,y in ((-34,-34),(34,-34),(34,34),(-34,34),(0,0))]])
    store.write_json(task.path("图/晶面.json"),config)
    for name,ok,log in figures.draw_all(task): assert ok,(name,log)
    names=["成品/核对-"+role for role in editions.BOTH]
    def render(text):
        source=Path(task.path("试题.md"))
        source.write_text(text,encoding="utf-8")
        errors=publish.render(task,source,names)
        assert not errors,errors
        assert len(publish.active(task))==5
        doc=T.Doc(source)
        for mode,name in zip((False,True),names):
            word=task.path(name+".docx")
            assert not mc.errors(word),mc.errors(word)
            assert not mc.compare(doc.tea if mode else doc.stu,word)
            assert not rendering.pdf_problem(task.path(name+".pdf"),word)
        for gate in ("嵌图","泄答","版面"):
            state,_,issues,ask=gates._run(gate,gates.Ctx(task))
            assert state==gates.OK,(gate,state,issues,ask)
        for row in task["约束"]:
            if row["类"] in ("页数","拼版","教师内容"):
                state,note=editions.verify(task,row,publish.active(task))
                assert state=="通过",note
        with ZipFile(task.path(names[0]+".docx")) as z: same=[z.read("word/document.xml")]
        for suffix in (".pdf","-A3双面.pdf"):
            with fitz.open(task.path(names[0]+suffix)) as pdf:
                same.extend(pg.get_pixmap(dpi=120).digest for pg in pdf)
        with fitz.open(task.path(names[1]+".pdf")) as pdf: return same,len(pdf)

    first,n=render(SOURCE)
    word=task.path(names[0]+".docx")
    xml=mc.read(word)
    assert not any("√" in (t.text or "") for t in xml.iter(W+"t"))
    assert len(list(xml.iter(M+"rad")))==8
    assert len(list(xml.iter(M+"f")))==5
    assert len(list(xml.iter(W+"drawing")))==1
    pdf=task.path(names[0]+".pdf")
    for page_index,what in ((0,"根号"),(1,"分数线")):
        with fitz.open(pdf) as final:
            page=final[page_index]
            signs=[c for c in mr.glyphs(page) if c.c=="√"]
            candidates=[r for r in mr.rules(page) if r.width<29 and
                        (any(abs(c.right-r.x0)<1.5 and 3<c.y-r.y0<36 for c in signs)==(page_index==0))]
            assert candidates,what
            # 白色遮盖只改最终可见内容。文字、原矢量横线及其坐标都还在。
            for rect in candidates:
                page.draw_rect(fitz.Rect(rect.x0,rect.y0-.6,rect.x1,rect.y1+.6),color=None,fill=(1,1,1))
            broken=folder/("遮住"+what+".pdf")
            final.save(broken)
        issue=rendering.pdf_problem(broken,word)
        assert what in issue,(what,issue)
    extra="> 教师补充　质量保持不变。若棱长放大为原来的两倍，体积增至原来的八倍，密度相应减小。\n"
    after,m=render(SOURCE.replace("%t}",extra*48+"%t}"))
    assert n<m and first==after,(n,m)
    print(f"教师版 {n} 页增至 {m} 页，学生版 Word 正文、A4 与 A3 像素不变。")
    print("原生公式、可见横线与分版隔离均通过。")


if __name__=="__main__":
    if not __debug__: raise SystemExit("请启用断言后复验")
    with tempfile.TemporaryDirectory(prefix="nbchem-math-") as root:
        build(Path(root))
