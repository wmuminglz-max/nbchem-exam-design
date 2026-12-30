"""仅排版原题。保留题文和原有的教师材料，不创建答案或评分模板。"""
import re
from . import text as T
from .store import Stop


def request(text):
    text=text.replace("学生卷","学生版").replace("教师卷","教师版")
    off=r"(?:不要|不交|不用|不出|无需|不需要|不提供|不生成|不含)(?:给|出|交付|提供)?"
    yes=re.sub(off+"(?:学生版|教师版)","",text)
    labels={k for k in ("学生版","教师版") if k in yes}
    if "师生" in yes or re.search("学生和教师|学生与教师|教师和学生",yes) or len(labels)>1: return "学生版教师版分开"
    if labels: return next(iter(labels))
    if re.search(off+"教师版",text): return "学生版"
    if re.search(off+"学生版",text): return "教师版"
    return ""


def editions(t,doc):
    if not t.get("仅排版"): return ("学生版","教师版")
    version=t.get("需求",{}).get("排版版别","")
    if version in ("教师版","学生版"): return (version,)
    if not version and doc and not re.search(r"(?m)^\s*%t(?:\{|\s)|\[\[",doc.src): return ("学生版",)
    return ("学生版","教师版")


def from_original(t):
    from readdoc import read
    files=t.files("原稿.md","原稿.txt","原稿.docx","原稿.pdf")
    if len(files)!=1: raise Stop("仅排版时需要唯一的原稿")
    s=read(t.path(files[0])).strip()
    if not s: raise Stop("原稿没有可读内容，先核原件",4)
    if not files[0].endswith((".txt",".md")):
        imgs=iter(sorted(t.files("图/原图-*.*"),key=lambda x:int(re.search(r"原图-(\d+)",x)[1])))
        def image(m):
            path=next(imgs,None)
            return f"![]({path}){{cm=6}}" if path else "[图]"
        s=re.sub(r"\[图\]",image,s)
        s=re.sub(r"(?m)^=== 第\d+页 ===\n?","",s)
    # 已有师生标记的原文件完整保留。纯文本的答案区移动到教师侧，正文一字不改。
    if not re.search(r"(?m)^\s*%t(?:\{|\s)",s):
        section=re.search(r"(?m)^[ \t　]*(?:#+\s*)?(?:[一二三四五六]、)?[ \t　]*(?:参考答案|标准答案|答案(?:与|及|[：:]|[ \t　]*$)|评分细则|命题档案|(?:试题)?(?:逐个?[项问题])?解析[ \t　]*[：:]?[ \t　]*$)",s)
        if section:
            s=s[:section.start()].rstrip()+"\n%t{\n"+s[section.start():].strip()+"\n%t}"
    return s.strip()+"\n"


def compare(t,doc):
    """学生题干的精细定位由 change.gate 完成。这里另核教师区和整份原稿的图片顺序。"""
    import build_paper
    from .change import clean
    s=from_original(t)
    issues=[]
    def canonical(text):
        return clean(re.sub(r"(?m)^\s*(?:%space\s+\d+|---)\s*$|^[ \t]*#+[ \t]*","",text))
    try:
        for teacher,current in ((False,doc.stu),(True,doc.tea)):
            expected=build_paper.edition(s,teacher)
            if canonical(expected)!=canonical(current) or [x[1] for x in T.IMG.findall(expected)]!=[x[1] for x in T.IMG.findall(current)]:
                issues.append(("教师区" if teacher else "学生区")+"的题文、图序或原有答案改变。仅排版需保留原稿，不新增、删改答案")
    except SystemExit as exc: raise Stop(str(exc)) from exc
    return issues
