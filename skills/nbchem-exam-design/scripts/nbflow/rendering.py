"""定位本地排版引擎。仅给导出进程写临时字体配置，检查 PDF 的可见中文字形。"""
from collections import Counter
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from xml.sax.saxutils import escape
from xml.etree import ElementTree as ET
from zipfile import ZipFile

def office():
    path=shutil.which("soffice") or shutil.which("libreoffice")
    if path:
        return path
    candidates=[Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")]
    if sys.platform=="win32":
        candidates=[Path(os.environ[k])/"LibreOffice"/"program"/"soffice.exe"
                    for k in ("PROGRAMFILES","PROGRAMFILES(X86)") if os.environ.get(k)]
    return next((str(p) for p in candidates if p.is_file()),None)


def font_env(folder):
    """Mac 上部分内置版 soffice 找不到系统中文字体。配置、缓存和用户配置均限本次临时目录。"""
    if sys.platform!="darwin" or os.environ.get("FONTCONFIG_FILE") or not Path("/System/Library/Fonts").is_dir():
        return {}
    folder=Path(folder)
    config=folder/"nbchem-fonts.conf"
    aliases={"宋体":"Songti SC","SimSun":"Songti SC","黑体":"Heiti SC","SimHei":"Heiti SC","楷体":"Songti SC","KaiTi":"Songti SC"}
    xml=['<?xml version="1.0" encoding="UTF-8"?>','<fontconfig>','<dir>/System/Library/Fonts</dir>',
         '<cachedir>'+escape(str(folder/"fontcache"))+'</cachedir>']
    for src,dst in aliases.items():
        xml.append(f'<alias binding="strong"><family>{src}</family><prefer><family>{dst}</family></prefer></alias>')
    xml.append('</fontconfig>')
    config.write_text("\n".join(xml),encoding="utf-8")
    return {"FONTCONFIG_FILE":str(config)}


def paper_profile(folder):
    """仅供本次转换用的新目录。部分版本会将所有内嵌公式放大到 12 磅。"""
    profile = Path(folder) / "lo"
    user = profile / "user"
    user.mkdir(parents=True, exist_ok=True)
    cfg = user / "registrymodifications.xcu"
    if not cfg.exists():
        def props(**pairs):
            return "".join(f'<prop oor:name="{k}" oor:op="fuse"><value>{v}</value></prop>'
                           for k, v in pairs.items())
        # 只改一次性转换配置。部分转换器会忽略 OMML 的 w:rFonts，
        # 单独为公式文字和数字指定字体，避免正文是 Times、同列角标却换了字体。
        fmt = props(BaseSize=10, IndexSize=65, VariableFont="Id1", NumberFont="Id1",
                    TextFont="Id1", FunctionFont="Id1", SerifFont="Id1")
        font = props(Name="Times New Roman", CharSet=1, Family=3, Pitch=2, Weight=5, Italic=0)
        cfg.write_text(
            '<oor:items xmlns:oor="http://openoffice.org/2001/registry">'
            f'<item oor:path="/org.openoffice.Office.Math/StandardFormat">{fmt}</item>'
            '<item oor:path="/org.openoffice.Office.Math/FontFormatList">'
            f'<node oor:name="Id1" oor:op="replace">{font}</node></item>'
            '</oor:items>', encoding="utf-8")
    return profile


def missing(chars):
    """get_text 能提取出汉字不等于字形可见。排查大量 .notdef、同一字形重复、明显字形缺失。"""
    cjk=[(u,f,g) for u,f,g in chars if 0x3400<=u<=0x9fff]
    if len(cjk)<8: return False
    count=Counter((f,g) for _,f,g in cjk)
    return (sum(g==0 for _,_,g in cjk)>=max(4,len(cjk)*.25)
            or len({u for u,_,_ in cjk})>=12 and len(count)<len({u for u,_,_ in cjk})*.3
            or len(cjk)>=25 and count.most_common(1)[0][1]>len(cjk)*.85)


def _trace_problem(doc, start, stop):
    for i in range(start, stop):
        page = doc[i]
        if not hasattr(page, "get_texttrace"): continue
        chars = ((ch[0], run["font"], ch[1]) for run in page.get_texttrace() for ch in run["chars"])
        if missing(chars):
            return f"第 {i+1} 页可能缺少中文字形，请核对导出环境的中文字体"
    return ""


def _glyphs(doc, path):
    """长卷按页检查。部分旧解释器上的 PyMuPDF 连续取大量字形后会在进程退出时崩溃。"""
    if sys.version_info >= (3, 12):
        return _trace_problem(doc, 0, len(doc))
    # 只给本地子进程传 PDF 路径和页码。必须正常退出且返回结果，异常时不放行为通过。
    for start in range(0, len(doc), 4):
        end = min(start + 4, len(doc))
        cmd = [sys.executable, "-B", "-X", "utf8", str(Path(__file__).resolve()),
               "--glyphs", str(Path(path).resolve()), str(start), str(end)]
        check = subprocess.run(cmd, capture_output=True, timeout=60, text=True, encoding="utf-8", errors="replace")
        if check.returncode or not check.stdout.strip():
            return f"第 {start+1} 至 {end} 页的字形检查未正常完成，请核对 PDF 和 PyMuPDF 环境"
        if check.stdout.strip() != "OK":
            return check.stdout.strip()[:150]
    return ""


def pdf_problem(pdf, docx=None):
    try:
        import pymupdf
    except ImportError:
        return ""  # 无法查时，由逐页看图步骤保留待人工。
    try:
        with pymupdf.open(str(pdf)) as doc:
            if not len(doc): return "PDF 没有页面"
            total=0
            for page in doc:
                total+=len(re.findall(r"[\u3400-\u9fff]",page.get_text()))
            problem = _glyphs(doc, pdf)
            if problem: return f"{Path(pdf).name} {problem}"
            if docx and Path(docx).is_file():
                with ZipFile(docx) as z:
                    raw=ET.fromstring(z.read("word/document.xml"))
                words="".join(node.text or "" for node in raw.iter() if node.tag.endswith("}t"))
                expected=len(re.findall(r"[\u3400-\u9fff]",words))
                if expected>=24 and total<expected*.45:
                    return f"{Path(pdf).name} 与 Word 相比缺少大量可读取的中文正文"
    except Exception as e:
        return "无法核对 PDF 中文显示 "+type(e).__name__+" "+str(e)[:100]
    return ""

if __name__ == "__main__" and len(sys.argv) == 5 and sys.argv[1] == "--glyphs":
    import pymupdf
    with pymupdf.open(sys.argv[2]) as doc:
        print(_trace_problem(doc, int(sys.argv[3]), int(sys.argv[4])) or "OK")
