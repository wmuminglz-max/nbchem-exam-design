"""仅对审题副本重排题号、跨页文字和表格选项。保留原稿作证据，不改文件。"""
import re
import unicodedata
from .quantities import num,NUM

HEADER=re.compile(r"^(?:={2,}\s*第\s*\d+\s*页\s*={2,}|【页\s*\d+】|.{0,60}第\s*\d+\s*页.{0,9}共\s*\d+\s*页.*|[-—]{2,}\s*\d{1,3}\s*[-—]{2,})$")
Q=re.compile(rf"^(?:#+\s*)?(?:【?第\s*({NUM})\s*题(?!型|组|图|中|的|和|到|与|至|所|答案|为例)】?[.．、:：]?|【(\d{{1,3}})】|(\d{{1,3}})\s*(?:[．、]|\.(?!\d)))\s*")
# A．2H₂… 的 2 是计量数。B、N 交替连接中 B 是元素，不是选项。
PUNCT=r"(?:[.．]|、(?!\s*[A-Z](?:\s*[、，和与及]|(?:\s*)(?:两|都|分别|原子|元素|交替|之间|均|均为|依次|等|各|间|的相对))))"
OPTION=r"[A-DＡ-Ｄ][ \t]*"+PUNCT
OPT=re.compile(r"^("+OPTION+r")\s*(?:\|\s*)?")
SUB=re.compile(r"^[（(]\s*\d{1,2}\s*[）)]")


def normalize(raw):
    """保留化学上下标；仅规范题号和项号，数字小数点不能切题。"""
    lines=[]
    for row in raw.replace("\r","\n").replace("\u200b","").replace("\ufeff","").splitlines():
        s=row.strip()
        if not s or HEADER.match(s): continue
        # 键入的（A）与表格中的 A) 同样是项号，不改化学式中的括号。
        s=re.sub(r"(^|[\s|；;])(?:[(（]([A-DＡ-Ｄ])[)）]|([A-DＡ-Ｄ])[)）])(?=\s|[\u4e00-\u9fff])",
                 lambda m:m[1]+(m[2] or m[3])+"．",s)
        s=re.sub(r"([；;。])(?="+OPTION+r")",r"\1 ",s)
        if re.match(r"^\|?\s*"+OPTION,s):
            s=s.strip("| ").strip()
        if lines and re.search(r"(?:^|[、;,，；:\s])(?:[A-Z][a-z]?)$",lines[-1]) and re.fullmatch(r"\d{1,3}(?:\.\d+)?[、，,]\s*[A-Z][a-z]?(?:\s*\d+)?",s):
            lines[-1]+=" "+s
            continue
        title=Q.match(s)
        if title:
            ident=num(next(v for v in title.groups() if v))
            s=str(ident)+"． "+s[title.end():]
        pieces=re.split(r"(?<=[^\s])(?:\s*\|\s*|\s+)(?="+OPTION+r")",s)
        for piece in pieces:
            line=piece.strip()
            m=OPT.match(line)
            if m:
                line=unicodedata.normalize("NFKC",m[1][0])+"．"+line[m.end():].strip("| ")
            if not line: continue
            # 表格抽取可能把字母、句点和正文拆开。普通换行只在已识别的选项内合并。
            if lines and re.fullmatch(r"[A-D][．]",lines[-1]) and not (m or Q.match(line) or SUB.match(line)):
                lines[-1]+=line.lstrip("| ")
            elif (lines and OPT.match(lines[-1]) and not (m or Q.match(line) or SUB.match(line))
                  and not re.match(r"^[|%#①-⑨]|^!\[|^图\s*\d|^---",line)):
                lines[-1]+=" "+line
            else: lines.append(line)
    return "\n".join(lines)


def student_text(path):
    """仅取学生可见内容。原文件本身仍供原件核对和格式检查。"""
    from readdoc import read
    from . import checks
    body=read(str(path))
    if str(path).lower().endswith(".md"): body=checks._edition(body)
    return re.split(r"(?m)^\s*(?:#+\s*)?(?:参考答案|标准答案|试题解析|命题档案|答案与解析|答案及解析)\s*[:：]?\s*$",body)[0]
