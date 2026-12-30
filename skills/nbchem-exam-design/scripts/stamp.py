#!/usr/bin/env python3
"""给图片盖来源戳：说明这张 PNG 由哪份说明书、哪个程序、画成了哪一版，画出了哪些结构、留了哪些空。只用标准库。
  python stamp.py 图.png [图2.png …]        # 查看
  python stamp.py 试卷.docx                 # 查看 Word 正文里每张图的来源
戳写在 PNG 的文本块里，不改动画面。python-docx、Word、WPS 插入图片时保留原文件，教师版可读回；学生交付件与试做材料单独导出净图。
截图、压缩或另存以后戳会丢失，程序就把它当作来源不明的图。"""
import hashlib, json, struct, sys, zipfile, zlib
import xml.etree.ElementTree as ET

from nbflow import VERSION
TOOL = "NBchem "+VERSION.rsplit(".",1)[0]

SIG, KEY = b"\x89PNG\r\n\x1a\n", b"NBchem"


_PAINT = []


def painter():
    """画图程序与结构名称表的指纹。画法修正以后，按旧画法画的图要重画，不能凭说明书没改就沿用。"""
    if _PAINT: return _PAINT[0]
    import os
    r = os.path.dirname(os.path.abspath(__file__)); h = hashlib.sha256()
    F = [os.path.join(r, "draw.py")] + [os.path.join(r, "nbdraw", f) for f in sorted(os.listdir(os.path.join(r, "nbdraw"))) if f.endswith(".py")] + [os.path.join(r, "..", "assets", "data", "molecules.csv")]
    for f in F:
        if os.path.exists(f):
            with open(f, "rb") as x: h.update(x.read())
    _PAINT.append(h.hexdigest()[:12]); return _PAINT[0]


def vector_key(png):
    """同名装置 SVG 与 PNG 要成对，含任一手改时都应重出图。"""
    from pathlib import Path
    try:
        return hashlib.sha256(Path(png).with_suffix(".svg").read_bytes()).hexdigest()
    except OSError:
        return None


def canon(x): return hashlib.sha256(json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:16]


def chunks(b):
    """→ [(类型, 数据, 起点, 终点)]；不是 PNG 或已损坏时返回空列表。"""
    if b[:8] != SIG: return []
    i, out = 8, []
    while i + 12 <= len(b):
        n = struct.unpack(">I", b[i:i + 4])[0]
        if i + 12 + n > len(b): return []
        out.append((b[i + 4:i + 8], b[i + 8:i + 8 + n], i, i + 12 + n)); i += 12 + n
    return out


def image_key(data):
    """校对图片文件本身，同时忽略自己的标记，防止换了图却沿用旧元数据。"""
    return hashlib.sha256(b"".join(data[s:e] for t,x,s,e in chunks(data)
                          if not (t==b"iTXt" and x.startswith(KEY+b"\0")))).hexdigest()[:24]


def student_bytes(data):
    """校验用途后导出独立的白底 PNG。只保留可见像素和印刷分辨率，绝不改母图。"""
    from io import BytesIO
    from PIL import Image
    if (read(data) or {}).get("版本")=="教师版":
        raise ValueError("教师版图不能作为学生题图")
    with Image.open(BytesIO(data)) as img:
        if img.format not in ("PNG","JPEG") or getattr(img,"n_frames",1)!=1:
            raise ValueError("学生图目前只接收单幅 PNG 或 JPEG，请先核对来源并转换")
        rgba=img.convert("RGBA")
        visible=Image.new("RGB",rgba.size,"white")
        visible.paste(rgba,mask=rgba.getchannel("A"))
        dpi=img.info.get("dpi")
        buf=BytesIO()
        kwargs={"dpi":dpi} if dpi and all(0<x<100000 for x in dpi) else {}
        visible.save(buf,"PNG",**kwargs)
        return buf.getvalue()


def student_file(path):
    with open(path,"rb") as f: return student_bytes(f.read())


def write(path, info):
    with open(path, "rb") as f: b = f.read()
    C = chunks(b)
    if not C: return False
    info = {**info, "图像": image_key(b)}
    d = KEY + b"\0\0\0\0\0" + json.dumps(info, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    new = struct.pack(">I", len(d)) + b"iTXt" + d + struct.pack(">I", zlib.crc32(b"iTXt" + d))
    keep = [b[s:e] for t, x, s, e in C if not (t == b"iTXt" and x.startswith(KEY + b"\0"))]
    with open(path, "wb") as f: f.write(SIG + keep[0] + new + b"".join(keep[1:]))
    return True


def read(src):
    """路径或字节 → 戳的内容；没有就返回 None。"""
    if not isinstance(src, (bytes, bytearray)):
        with open(src, "rb") as f: src = f.read()
    for t, x, _, _ in chunks(bytes(src)):
        if t == b"iTXt" and x.startswith(KEY + b"\0"):
            try:
                v=json.loads(x[len(KEY) + 5:].decode("utf-8"))
                if not isinstance(v,dict) or ("图像" in v and v["图像"]!=image_key(bytes(src))): return None
                return v
            except ValueError: return None
    return None


R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"; A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"; V = "{urn:schemas-microsoft-com:vml}"


def in_docx(path):
    """Word 正文里真正引用的图片，按出现次序：[{名, 字节, 戳, 指纹}]。压缩包里没有被引用的媒体文件不算。"""
    out = []
    with zipfile.ZipFile(path) as z:
        rel = {}
        for r in ET.fromstring(z.read("word/_rels/document.xml.rels")):
            if r.get("Type", "").endswith("/image") and r.get("TargetMode") != "External": rel[r.get("Id")] = r.get("Target")
        for e in ET.fromstring(z.read("word/document.xml")).iter():
            i = e.get(R + "embed") if e.tag == A + "blip" else e.get(R + "id") if e.tag == V + "imagedata" else None
            if i not in rel: continue
            t = rel[i]; n = t.lstrip("/") if t.startswith("/") else "word/" + t
            try: b = z.read(n)
            except KeyError: out.append(dict(名=t, 字节=b"", 戳=None, 指纹="")); continue
            out.append(dict(名=t.rsplit("/", 1)[-1], 字节=b, 戳=read(b), 指纹=hashlib.sha256(b).hexdigest()[:16]))
    return out


def tell(s):
    if not s: return "没有来源戳：不是本工具画的，或者压缩、截图过"
    m = [x.get("标签") or x.get("SMILES") for x in s.get("结构", [])]
    return f"{s.get('类型')}｜{s.get('版本')}｜结构 {len(m)} 个" + (f"（{'、'.join(map(str, m))}）" if m else "") + (f"｜空框 {'、'.join(s['空框'])}" if s.get("空框") else "") + ("｜故意画错：" + s["故意"] if s.get("故意") else "") + f"｜说明书 {s.get('源')}"


if __name__ == "__main__":
    import nbenv  # noqa: F401  统一控制台编码
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"): print(__doc__); sys.exit()
    for p in sys.argv[1:]:
        if p.lower().endswith(".docx"): [print(f"{p}　{x['名']}：{tell(x['戳'])}") for x in in_docx(p)]
        else: print(f"{p}：{tell(read(p))}")
