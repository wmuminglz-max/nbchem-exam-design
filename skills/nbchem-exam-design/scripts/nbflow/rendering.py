"""定位本地排版引擎。仅给导出进程写临时字体配置，检查 PDF 的可见中文字形。"""
from collections import Counter
import hashlib
import io
import json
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


def pdf_filter():
    """命令行直接传一项参数。保留原尺寸，避免线稿和角标被重采样成 JPEG。"""
    options = {
        "UseLosslessCompression": {"type": "boolean", "value": "true"},
        "ReduceImageResolution": {"type": "boolean", "value": "false"},
    }
    return "pdf:writer_pdf_Export:" + json.dumps(options, separators=(",", ":"))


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
        fmt = props(BaseSize=10, IndexSize=65, VariableFont="Id2", NumberFont="Id1",
                    TextFont="Id1", FunctionFont="Id1", SerifFont="Id1")
        font = props(Name="Times New Roman", CharSet=1, Family=3, Pitch=2, Weight=5, Italic=0)
        italic = props(Name="Times New Roman", CharSet=1, Family=3, Pitch=2, Weight=5, Italic=2)
        cfg.write_text(
            '<oor:items xmlns:oor="http://openoffice.org/2001/registry">'
            f'<item oor:path="/org.openoffice.Office.Math/StandardFormat">{fmt}</item>'
            '<item oor:path="/org.openoffice.Office.Math/FontFormatList">'
            f'<node oor:name="Id1" oor:op="replace">{font}</node>'
            f'<node oor:name="Id2" oor:op="replace">{italic}</node></item>'
            '<item oor:path="/org.openoffice.Office.Common/Filter/PDF/Export">'
            + props(UseLosslessCompression="true", ReduceImageResolution="false") +
            '</item></oor:items>', encoding="utf-8")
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


def _critical_content(raw, text, images=None):
    """核对离子与条件所用字符和正文插图。PDF 可把箭头转为路径，坐标与方向另看成品。"""
    import unicodedata
    from readdoc import W, M
    def glyphs(s):
        return Counter(ch for ch in unicodedata.normalize("NFKC",s)
                       if "\u3400" <= ch <= "\u9fff" or ch == "△" or ch.isascii() and ch.isalnum())
    watched = set()
    for tag in (M+"sSubSup", M+"lim", W+"rt", M+"rad", M+"f", M+"sSup", M+"sSub"):
        for el in raw.iter(tag):
            for node in el.iter():
                if node.tag in (M+"t", W+"t"): watched.update(glyphs(node.text or ""))
    if watched:
        # 一处“电解”可能在题干和反应条件中各出现一次，不能只做子串存在性判断。
        expected = glyphs("".join(n.text or "" for n in raw.iter() if n.tag in (M+"t", W+"t")))
        found = glyphs(text)
        missing = sorted(ch for ch in watched if found[ch] < expected[ch])
        if missing:
            return f"与 Word 相比，公式、离子或反应条件涉及的字符数量不足（{'、'.join(missing[:8])}），请检查公式和字体"
    if images is not None:
        pictures = sum(1 for _ in raw.iter("{http://schemas.openxmlformats.org/drawingml/2006/picture}pic"))
        if pictures > images:
            return f"正文嵌图数量不足（Word 有 {pictures} 处，PDF 识别到 {images} 处），请核对图版"
    return ""


def _visible_pixels(data, mask=None):
    """白纸上的 RGB。忽略文件头、色彩通道布局和全透明区不可见的底色。"""
    from PIL import Image
    with Image.open(io.BytesIO(data)) as original:
        if mask:
            rgba = original.convert("RGBA")
            with Image.open(io.BytesIO(mask)) as alpha:
                rgba.putalpha(alpha.convert("L"))
        elif "A" in original.getbands() or "transparency" in original.info:
            rgba = original.convert("RGBA")
        else:
            rgba = None
        if rgba is None:
            rgb = original.convert("RGB")
        else:
            rgb = Image.new("RGB", rgba.size, "white")
            rgb.paste(rgba, mask=rgba.getchannel("A"))
        return rgb.size, hashlib.sha256(rgb.tobytes()).digest()


def _check_png(doc, originals, images):
    """按实际引用次数匹配，无需假定浮动图的绘制顺序。照片原为 JPEG 时不强制转码。"""
    import stamp
    inputs = [x for x in originals if x["字节"].startswith(stamp.SIG)]
    if not inputs:
        return ""
    available = Counter()
    shapes = Counter()
    cache = {}
    for info in images:
        key = info.get("xref", 0)
        if not key: continue
        if key not in cache:
            raw = doc.extract_image(key)
            if not raw: continue
            # 带透明通道的 PNG 在 PDF 中常分成图像和单独的软蒙版。
            mask = raw.get("smask", 0)
            alpha = doc.extract_image(mask)["image"] if mask else None
            cache[key] = (_visible_pixels(raw["image"], alpha), raw.get("ext", ""))
        pixels, ext = cache[key]
        shapes[pixels[0]] += 1
        if ext not in ("jpeg", "jpg"):
            available[pixels] += 1
    for item in inputs:
        match = _visible_pixels(item["字节"])
        if available[match]:
            available[match] -= 1
            continue
        w,h = match[0]
        why = "图片被缩放或丢失" if not shapes[match[0]] else "图片像素、编码或使用次数有变化"
        return (f"插图 {item['名']} 的原图为 {w}×{h} 像素，PDF 中{why}。"
                "请关闭图片降采样和 JPEG 有损压缩，重新导出。")
    return ""


def page_order(pdf,docx):
    """根据页码和可见位置核正文图次序，不把 PDF 内部 xref 顺序当阅读顺序。"""
    import stamp
    try:
        import pymupdf as fitz
        want=[_visible_pixels(x["字节"]) for x in stamp.in_docx(docx)]
        found=[]
        with fitz.open(str(pdf)) as doc:
            cache={}
            for page in doc:
                pictures=[]
                for info in page.get_image_info(xrefs=True):
                    ref=info.get("xref")
                    if not ref: return "",f"学生 PDF 第 {page.number+1} 页有内联图，逐图核对位置"
                    if ref not in cache:
                        raw=doc.extract_image(ref)
                        mask=raw.get("smask",0)
                        cache[ref]=_visible_pixels(raw["image"],doc.extract_image(mask)["image"] if mask else None)
                    pictures.append((info["bbox"],cache[ref]))
                # 横向并排的图可能有不同的高度，先按中心行分组。
                lines=[]
                for box,pixel in sorted(pictures,key=lambda a:a[0][1]+a[0][3]):
                    center=(box[1]+box[3])/2
                    if not lines or center-lines[-1][0]>5: lines.append((center,[]))
                    lines[-1][1].append((box[0],pixel))
                for _,line in lines: found.extend(px for _,px in sorted(line))
        if len(found)!=len(want):
            return f"学生 PDF 有 {len(found)} 处图片，Word 有 {len(want)} 处，核对重复、缺漏和多余图",""
        if Counter(want)!=Counter(found): return "学生 PDF 与 Word 图像尺寸或像素不同",""
        if want!=found: return "学生 PDF 图在可见页面上的次序与 Word 不同，请核对对应题位",""
        return "",""
    except (ImportError, OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
        return "",f"学生 PDF 图序未能解析，需逐页核对，{type(exc).__name__}"


def pdf_problem(pdf, docx=None):
    try:
        import pymupdf
    except ImportError:
        return ""  # 无法查时，由逐页看图步骤保留待人工。
    try:
        with pymupdf.open(str(pdf)) as doc:
            if not len(doc): return "PDF 没有页面"
            text = "\n".join(page.get_text() for page in doc)
            total = len(re.findall(r"[\u3400-\u9fff]",text))
            problem = _glyphs(doc, pdf)
            if problem: return f"{Path(pdf).name} {problem}"
            if docx and Path(docx).is_file():
                with ZipFile(docx) as z:
                    raw=ET.fromstring(z.read("word/document.xml"))
                words="".join(node.text or "" for node in raw.iter() if node.tag.endswith("}t"))
                expected=len(re.findall(r"[\u3400-\u9fff]",words))
                if expected>=24 and total<expected*.45:
                    return f"{Path(pdf).name} 与 Word 相比缺少大量可读取的中文正文"
                has_pics = raw.find(".//{http://schemas.openxmlformats.org/drawingml/2006/picture}pic") is not None
                pics = [a for p in doc for a in p.get_image_info(xrefs=True)] if has_pics else []
                issue = _critical_content(raw, text, len(pics))
                if not issue:
                    from . import math_render
                    issue = math_render.problem(doc, raw)
                if not issue and has_pics:
                    import stamp
                    issue = _check_png(doc, stamp.in_docx(docx), pics)
                if issue: return f"{Path(pdf).name} {issue}"
    except Exception as e:
        return "无法核对 PDF 文字与插图 "+type(e).__name__+" "+str(e)[:100]
    return ""

if __name__ == "__main__" and len(sys.argv) == 5 and sys.argv[1] == "--glyphs":
    import pymupdf
    with pymupdf.open(sys.argv[2]) as doc:
        print(_trace_problem(doc, int(sys.argv[3]), int(sys.argv[4])) or "OK")


def breaks(pdf,teacher=False):
    """按实际导出的 PDF 回查跨页，不用 Word 分页属性推断最终版面。"""
    import re
    must,ask=[],[]
    try:
        try: import pymupdf as fitz
        except ImportError: import fitz
        previous=""
        with fitz.open(str(pdf)) as doc:
            for page in doc:
                body=[re.sub(r"\s","",s) for s in page.get_text("text",sort=True).splitlines() if s.strip() and
                      not re.search(r"第\s*\d+\s*页.{0,12}共\s*\d+\s*页",s)]
                if not body: previous=""; continue
                n=page.number+1
                first=body[0]
                if previous and re.match(r"^D[.．、](?!\d)",first) and re.search(r"(?:^|\n)C[.．、](?!\d)",previous):
                    must.append(f"第 {n} 页首只有 D 项，上一页已有 C 项，请把末两项一起排")
                caption=re.match(r"^第(\d+)题图(?:[(（]?\d+[）)]?)?$",first)
                if previous and caption and page.get_image_info() and not teacher:
                    ask.append(f"第 {n} 页从第 {caption[1]} 题图开始，核对引导句与题图是否应同页")
                if teacher and previous and n==len(doc) and len("".join(body))<=65 and not page.get_image_info():
                    ask.append(f"教师版末页仅少量文字，核对是否有必要单独分页")
                previous="\n".join(body[-10:])
    except (ImportError,TypeError,ValueError,RuntimeError,OSError,AttributeError):
        ask.append("未能取得各页阅读顺序，须目视核对选项、表格和图注的分页")
    return must,ask
