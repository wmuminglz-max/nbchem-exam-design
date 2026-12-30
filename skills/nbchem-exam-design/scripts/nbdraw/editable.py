"""导出 ChemDraw 能继续编辑的 .cdxml：结构、文字、反应箭头、弯箭头都按图上位置放好。

样式取 ACS Document 1996。杂原子写明氢数、芳环写成单双键交替、反应箭头写成新旧两种标记，这三条做法参考并改写自
Google DeepMind Science Skills（Chemistry 1.1.0，Apache License 2.0）的 chemdraw_cdxml.py 与 reaction_to_cdxml.py，见 assets/licenses/NOTICE.md。"""
import math, re
from xml.sax.saxutils import escape
from rdkit import Chem
from .common import runs, text_size

BOND = 14.4
HEAD = f"""<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE CDXML SYSTEM "http://www.cambridgesoft.com/xml/cdxml.dtd" >
<CDXML Name="ACS Document 1996" BoundingBox="0 0 %.2f %.2f" WindowPosition="0 0" WindowSize="0 0" FractionalWidths="yes" InterpretChemically="yes"
 ShowAtomQuery="yes" ShowAtomStereo="no" ShowAtomEnhancedStereo="yes" ShowAtomNumber="no" ShowBondQuery="yes" ShowBondRxn="yes" ShowBondStereo="no"
 ShowTerminalCarbonLabels="no" ShowNonTerminalCarbonLabels="no" HideImplicitHydrogens="no" LabelFont="4" LabelSize="10" LabelFace="96"
 CaptionFont="4" CaptionSize="10" HashSpacing="2.5" MarginWidth="1.6" LineWidth="0.6" BoldWidth="2" BondLength="{BOND}" BondSpacing="18" ChainAngle="120"
 LabelJustification="Auto" CaptionJustification="Left" color="0" bgcolor="1">
<colortable><color r="1" g="1" b="1"/><color r="0" g="0" b="0"/></colortable>
<fonttable><font id="4" charset="iso-8859-1" name="Times New Roman"/><font id="5" charset="gb2312" name="SimSun"/></fonttable>
<page id="1" BoundingBox="0 0 %.2f %.2f">
"""


class Doc:
    def __init__(self, box, pad=36):
        self.x0, self.y1, self.pad = box[0], box[3], pad
        self.W, self.H = box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad; self.n = 1; self.o = []; self.steps = []; self.near = []

    def id(self): self.n += 1; return self.n

    def p(self, x, y): return x - self.x0 + self.pad, self.y1 - y + self.pad          # CDXML 的纵轴向下

    def mol(self, m, x, y):
        m = Chem.Mol(m)
        for a in m.GetAtoms(): a.SetAtomMapNum(0)
        cf = m.GetConformer(); Chem.WedgeMolBonds(m, cf)
        try: Chem.Kekulize(m, clearAromaticFlags=True)
        except Exception: pass
        L = [(cf.GetAtomPosition(b.GetBeginAtomIdx()) - cf.GetAtomPosition(b.GetEndAtomIdx())).Length() for b in m.GetBonds() if b.GetBeginAtom().GetAtomicNum() and b.GetEndAtom().GetAtomicNum()]
        k = BOND / (sum(L) / len(L)) if L else 9.6
        P = [(cf.GetAtomPosition(i).x * k, cf.GetAtomPosition(i).y * k) for i in range(m.GetNumAtoms())]
        cx, cy = ((min(c) + max(c)) / 2 for c in zip(*P)); f = self.id(); N = {}; s = []; Q = []
        for a in m.GetAtoms():
            i = a.GetIdx(); N[i] = self.id(); u, v = self.p(P[i][0] - cx + x, P[i][1] - cy + y); Q.append((u, v)); z = a.GetAtomicNum(); t = ""
            at = f' Element="{z}"' if z not in (0, 6) else ""
            if z not in (0, 6) or a.GetFormalCharge(): at += f' NumHydrogens="{a.GetTotalNumHs()}"'              # 不写会被当成缺氢，标红框
            if a.GetFormalCharge(): at += f' Charge="{a.GetFormalCharge()}"'
            if a.GetIsotope(): at += f' Isotope="{a.GetIsotope()}"'
            w = a.GetProp("_displayLabel").strip() if a.HasProp("_displayLabel") else ""
            if z == 0 and w:
                lab = self.runs(re.sub("<sub>(.*?)</sub>", r"_{\1}", w), 10)      # f 字符串里写反斜杠，3.12 以前的 Python 读不了
                at += ' NodeType="GenericNickname" GenericNickname="R"'; t = f'<t p="{u - 3.5:.2f} {v + 3.5:.2f}">{lab}</t>'
            s.append(f'<n id="{N[i]}" p="{u:.2f} {v:.2f}"{at}>{t}</n>' if t else f'<n id="{N[i]}" p="{u:.2f} {v:.2f}"{at}/>')
        for b in m.GetBonds():
            t, d = b.GetBondType(), b.GetBondDir(); B = Chem.BondType
            at = {B.DOUBLE: ' Order="2"', B.TRIPLE: ' Order="3"', B.DATIVE: ' Order="dative"'}.get(t, "")
            at += {Chem.BondDir.BEGINWEDGE: ' Display="WedgeBegin"', Chem.BondDir.BEGINDASH: ' Display="WedgedHashBegin"', Chem.BondDir.UNKNOWN: ' Display="Wavy"'}.get(d, "")
            s.append(f'<b id="{self.id()}" B="{N[b.GetBeginAtomIdx()]}" E="{N[b.GetEndAtomIdx()]}"{at}/>')
        X, Y = zip(*Q); self.o.append(f'<fragment id="{f}" BoundingBox="{min(X):.2f} {min(Y):.2f} {max(X):.2f} {max(Y):.2f}">' + "".join(s) + "</fragment>")
        self.near.append((f, min(X), max(X), min(Y), max(Y)))

    def runs(self, s, size):
        o = ""
        for t, lv, it, bo in runs(s):
            for q in re.findall(r"[\u2e80-\u9fff\uff00-\uffef\u3000-\u303f]+|[^\u2e80-\u9fff\uff00-\uffef\u3000-\u303f]+", t):
                cn = ord(q[0]) >= 0x2e80; o += f'<s font="{5 if cn else 4}" size="{size:g}" face="{(1 if bo else 0) + (2 if it and not cn else 0) + {0: 0, -1: 32, 1: 64}[lv]}">{escape(q)}</s>'
        return o

    def text(self, x, y, s, size, ha, va):
        L = str(s).split("\n"); H = text_size(s, size)[1]; top = {"center": y + H / 2, "top": y, "bottom": y + H}[va]
        for i, l in enumerate(L):
            if not l.strip(): continue
            u, v = self.p(x, top - size * .86 - i * size * 1.35); j = {"center": "Center", "left": "Left", "right": "Right"}[ha]
            self.o.append(f'<t id="{self.id()}" p="{u:.2f} {v:.2f}" CaptionJustification="{j}" Justification="{j}">{self.runs(l, size)}</t>')

    def line(self, p, q, dash=False):
        (a, b), (c, d) = self.p(*p), self.p(*q)
        self.o.append(f'<graphic id="{self.id()}" GraphicType="Line"{" LineType=" + chr(34) + "Dashed" + chr(34) if dash else ""} BoundingBox="{c:.2f} {d:.2f} {a:.2f} {b:.2f}"/>')

    def arrow(self, p, q, dbl=False, two=False):
        (a, b), (c, d) = self.p(*p), self.p(*q); g, w = self.id(), self.id(); kind = "Equilibrium" if dbl else "Resonance" if two else "FullHead"
        self.o.append(f'<graphic id="{g}" SupersededBy="{w}" GraphicType="Line" ArrowType="{kind}" HeadSize="1000" BoundingBox="{c:.2f} {d:.2f} {a:.2f} {b:.2f}"/>')
        h = 'ArrowheadHead="HalfLeft" ArrowheadTail="HalfLeft" ArrowShaftSpacing="300"' if dbl else 'ArrowheadHead="Full"' + (' ArrowheadTail="Full"' if two else "")
        self.o.append(f'<arrow id="{w}" FillType="None" ArrowheadType="Solid" {h} HeadSize="1000" ArrowheadCenterSize="875" ArrowheadWidth="250" Head3D="{c:.2f} {d:.2f} 0" Tail3D="{a:.2f} {b:.2f} 0"/>')
        self.steps.append((w, a, b, c, d))

    def curve(self, P, e=2, sg=1):
        """弯箭头：四个贝塞尔控制点；e=1 为单电子的半箭头（鱼钩）。"""
        Q = [self.p(*P[i]) for i in (0, 0, 1, 2, 3, 3)]; head = "Full" if e == 2 else ("HalfLeft" if sg > 0 else "HalfRight")
        self.o.append(f'<curve id="{self.id()}" FillType="None" ArrowheadType="Solid" ArrowheadHead="{head}" HeadSize="800" ArrowheadCenterSize="700" ArrowheadWidth="200" CurvePoints="' + " ".join(f"{u:.2f} {v:.2f}" for u, v in Q) + '"/>')

    def dump(self):
        for w, a, b, c, d in self.steps:                                                                    # 箭头两端最近的结构登记为反应物、生成物
            def pick(x, y, sx, sy):
                L = [(math.hypot(max(l - x, 0, x - r), max(t - y, 0, y - e)), f) for f, l, r, t, e in self.near if ((l + r) / 2 - x) * sx + ((t + e) / 2 - y) * sy > 0]
                return min(L)[1] if L and min(L)[0] < 60 else None
            r, p = pick(a, b, a - c, b - d), pick(c, d, c - a, d - b)
            if r and p: self.o.append(f'<scheme id="{self.id()}"><step id="{self.id()}" ReactionStepReactants="{r}" ReactionStepProducts="{p}" ReactionStepArrows="{w}"/></scheme>')
        return HEAD % (self.W, self.H, self.W, self.H) + "\n".join(self.o) + "\n</page></CDXML>\n"


def write(cv, path):
    """cv：画完的 Canvas（带绘图记录）。"""
    d = Doc(cv.b)
    for k, *a in cv.log:
        if k == "mol": d.mol(*a)
        elif k == "text": d.text(*a)
        elif k == "line":
            for i in range(len(a[0]) - 1): d.line((a[0][i], a[1][i]), (a[0][i + 1], a[1][i + 1]), a[2])
        elif k == "arrow": d.arrow(*a)
        elif k == "curve": d.curve(*a)
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(d.dump())
