"""定位本地排版引擎。仅给导出进程写临时字体配置，检查 PDF 的可见中文字形。"""
from collections import Counter
import os
from pathlib import Path
import re
import shutil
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


def missing(chars):
    """get_text 能提取出汉字不等于字形可见。排查大量 .notdef、同一字形重复、明显字形缺失。"""
    cjk=[(u,f,g) for u,f,g in chars if 0x3400<=u<=0x9fff]
    if len(cjk)<8: return False
    count=Counter((f,g) for _,f,g in cjk)
    return (sum(g==0 for _,_,g in cjk)>=max(4,len(cjk)*.25)
            or len({u for u,_,_ in cjk})>=12 and len(count)<len({u for u,_,_ in cjk})*.3
            or len(cjk)>=25 and count.most_common(1)[0][1]>len(cjk)*.85)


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
                if hasattr(page,"get_texttrace"):
                    chars=((ch[0],v["font"],ch[1]) for v in page.get_texttrace() for ch in v["chars"])
                    if missing(chars):
                        return f"{Path(pdf).name} 第 {page.number+1} 页可能缺少中文字形，请核对导出环境的中文字体"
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
