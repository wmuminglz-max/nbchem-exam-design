"""解决部分电脑把宋体集合的第一张字面（特粗体）当作常规体的问题。
直接读取本机集合中常规字面的字形轮廓，不落地字体文件，不随包分发字体。
"""
from functools import lru_cache
from matplotlib import font_manager as fm
from matplotlib.path import Path
from matplotlib.transforms import Affine2D


@lru_cache(maxsize=5)
def _regular(name):
    if name != "Songti SC":
        return None
    source=fm.findfont(fm.FontProperties(family=name))
    if not source.lower().endswith(".ttc"): return None
    try:
        from fontTools.ttLib import TTCollection
        # 只在读取字形与字宽时打开集合。缓存字形后避免整场绘图一直占用文件。
        with open(source,"rb") as stream:
            family=TTCollection(stream,lazy=True)
            for face in family.fonts:
                if face["name"].getDebugName(6)=="STSongti-SC-Regular":
                    return face["head"].unitsPerEm,face.getBestCmap(),face.getGlyphSet(),face["hmtx"].metrics
    except Exception:
        return None


@lru_cache(maxsize=1024)
def _glyph(name,ch):
    from fontTools.pens.basePen import BasePen

    class Outlines(BasePen):
        def __init__(self,glyphs):
            super().__init__(glyphs)
            self.v,self.codes=[],[]

        def _moveTo(self,a):
            self.start=a
            self.v.append(a)
            self.codes.append(Path.MOVETO)

        def _lineTo(self,a):
            self.v.append(a)
            self.codes.append(Path.LINETO)

        def _curveToOne(self,a,b,c):
            self.v.extend([a,b,c])
            self.codes.extend([Path.CURVE4]*3)

        def _qCurveToOne(self,a,b):
            self.v.extend([a,b])
            self.codes.extend([Path.CURVE3]*2)

        def _closePath(self):
            self.v.append(self.start)
            self.codes.append(Path.CLOSEPOLY)

    _,m,g,widths=_regular(name)
    index=m[ord(ch)]
    pen=Outlines(g)
    g[index].draw(pen)
    path=Path(pen.v,pen.codes) if pen.v else None
    return path,widths[index][0]


def regular_run(name,seg,size):
    font=_regular(name)
    if not font or not all(ord(ch) in font[1] for ch in seg): return None
    try:
        scale=size/font[0]
        marks=[]
        x=0.0
        for ch in seg:
            path,w=_glyph(name,ch)
            if path is not None:
                marks.append(path.transformed(Affine2D().scale(scale).translate(x,0)))
            x+=w*scale
        return Path.make_compound_path(*marks) if marks else None,x
    except (KeyError,ValueError,AttributeError,ImportError):
        return None
