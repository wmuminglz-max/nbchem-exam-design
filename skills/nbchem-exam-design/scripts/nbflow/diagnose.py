"""不建任务、不排版，给教师返回学生题面的风险、可独立复算的数值及待做的遮材。"""
from pathlib import Path
from . import checks, fusion, reasoning, science, store, text as T


def analyse(file=None,folder=None,request=""):
    from .reading import student_text
    from types import SimpleNamespace
    if file and folder: raise store.Stop("--file 用于单份试题，--dir 用于已有任务。两者选一个")
    if file:
        path=Path(file).resolve()
        if not path.is_file(): raise store.Stop("没有找到要诊断的本地试题")
        fields={}
        fusion.prepare(request,fields)
        task=store.Task(path.parent,{"原话":request,"需求":fields,"独立预检":True})
    else:
        if request: raise store.Stop("已有任务以记录的原话和有效约束为准")
        task=store.find(folder)
        names=task.files("试题.md","原稿.md","原稿.docx","原稿.pdf","原稿.txt")
        if not names: raise store.Stop("任务中尚无试题或原稿")
        path=Path(task.path(names[0]))
    if path.suffix.lower() not in (".txt",".md",".docx",".pdf"):
        raise store.Stop("请提供 .md、.txt、.docx 或 .pdf")
    need=fusion.required(task)
    doc=T.Doc(str(path)) if path.suffix.lower()==".md" else None
    body=student_text(path)
    items=reasoning._chunks(body)
    hints=reasoning.concerns(doc) if doc else reasoning.signals(body)
    # 非标准标题与普通题号可混用，不能只核其中一组。
    canonical={it.no:it for it in doc.items} if doc else {}
    for it in items:
        typed=canonical.get(it.no)
        it.multi=bool(getattr(typed,"multi",False) or T.multiple(it.stem))
    view=SimpleNamespace(items=items,stu=body,letters=doc.letters if doc else {})
    audit=science.inspect(task,view)
    if not items: raise store.Stop("未识别题号，不能据空结果确认题目。请检查文本层或提供可编辑原稿")
    critical=[x for x in hints if x["类型"] in reasoning.HIGH]
    stop=any(x["级别"]=="退回" for x in audit)
    pending=bool(critical or any(x["级别"]=="待核" for x in audit))
    result={"状态":"须返工" if stop else "须逐条处理" if pending else "未触发强制项",
            "识别题数":len(items),"高风险":critical,"其他线索":[x for x in hints if x not in critical],
            "科学性":audit,"需分别遮挡":need,"指定融合题位":task.get("需求",{}).get("融合题位",{}),
            "说明":"仅为预检。无提示不等于通过。需另做完整试答、各模块独立遮挡和反例检查。"}
    return result,1 if stop or pending else 0
