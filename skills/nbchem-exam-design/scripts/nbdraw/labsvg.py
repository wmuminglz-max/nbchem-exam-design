"""给 SVG 中的每件仪器、外接导管、引线与文字分组。仅重排本程序刚生成的 XML。"""
from xml.etree import ElementTree as ET
from collections import OrderedDict

NS="http://www.w3.org/2000/svg"


def tag(cv, before, label):
    """一个部件中的每条路径标出归属，按绘制次序记录。"""
    i=len(cv.groups)+1
    key=f"nb-{i:03d}"
    cv.groups[key]=label
    parts = [m for m in cv.ax.get_children() if m not in before]
    for j, artist in enumerate(parts):
        artist.set_gid(key + f"-s{j}")
    # SVG 每件仪器是一个可移动的组。让 PNG、PDF 同样按装配顺序逐件绘制，
    # 组内保留原有层次，同层按插入顺序，避免磨口被后绘制的白底覆盖。
    for rank, artist in enumerate(sorted(parts, key=lambda a: a.get_zorder())):
        artist.set_zorder(i + rank / len(parts))


def group(path, labels):
    tree=ET.parse(path)
    root=tree.getroot()
    root.set("data-nbchem","apparatus")
    body=root.find(".//{"+NS+"}g[@id='axes_1']")
    if body is None: raise ValueError("SVG 缺少仪器画布")
    nodes=OrderedDict()
    for elem in list(body):
        key=elem.get("id","").partition("-s")[0]
        if key not in labels: continue
        if key not in nodes:
            outer=ET.Element("{"+NS+"}g",{"id":key,"data-name":str(labels[key])})
            ET.SubElement(outer,"{"+NS+"}title").text=str(labels[key])
            nodes[key]=outer
        body.remove(elem)
        nodes[key].append(elem)
    for key in labels:
        if key in nodes: body.append(nodes[key])
    for el in list(root):
        if el.tag=="{"+NS+"}metadata": root.remove(el)
    ET.register_namespace("",NS)
    ET.register_namespace("xlink","http://www.w3.org/1999/xlink")
    tree.write(path,encoding="utf-8",xml_declaration=True)
