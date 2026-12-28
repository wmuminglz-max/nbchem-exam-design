"""实验装置图：由元件拼装。单位为磅；元件原点在底部中心，除非另注。"""
import math
import re
import numpy as np
from matplotlib.path import Path
from . import guard
from .common import Canvas, text_size, plt
from .labpen import Pen, LW, TUBE, draw_tube, smooth, sleeve, clean_points
from .labglass import round_flask, neck_ports, gas_bottle, beaker, sep_funnel, condenser
from .labtrain import (burner, stand, gauze, ring_gauze, boat, hard_tube,
                       tube_furnace, tap, tee, adapter, setup_train)


from .labparts import PARTS
from .labobserve import OBSERVE, OBS_SETS
from .labjoints import JOINTS
from .labvessels import VESSELS
from .labelectric import ELECTRIC,setup_electro
from .labseparate import SEPARATE, setup_extract
from .labgas import GAS
from .laboutfit import OUTFIT
from .labbench import BENCH, conical_flask, buchner, stirrer, mantle, crucible, dish
from .labmeasure import paired, makeup, compare, MEASURES, burette, cylinder, volumetric_flask, thermometer
from . import labcatalog, labsvg


class LabCanvas(Canvas):
    def __init__(self):
        super().__init__()
        self.groups = {}

    def save(self, out, dpi=400, pad=6):
        for child in self.ax.get_children():
            child.set_snap(False)
        size = super().save(out,dpi,pad)
        if str(out).lower().endswith(".svg"): labsvg.group(out,self.groups)
        return size

    def text(self, *args, **kwargs):
        return super().text(*args, regular=True, **kwargs)


def test_tube(cv, it, x, y):
    """angle: 0 竖直；加热固体常用 97（管口略向下，向右）。原点为管底。"""
    a = it.get("angle", 0); p = Pen(cv, x, y, ang=-a); w, L = it.get("w", 7), it.get("L", 66); ports = {}
    arc = [(w * math.sin(t), w - w * math.cos(t)) for t in np.linspace(-math.pi / 2, math.pi / 2, 30)]; clip = p.shape([(-w, L)] + arc + [(w, L)], open_top=True)
    p.rim(0,L,w+.67,1.18)
    if it.get("scale"):
        for j in range(13):
            v=1.4*w+j*(L-2.6*w)/12
            p.line([(w-1,v),(w-3.4-(j%3==0)*2.38,v)],lw=.41,dz=.13)
    if it.get("side_arm"):
        p.tube([(w-.31,L-9),(w+16,L-3.8)],dz=.26)
        ports["arm"]=p.port(w+16,L-3.8,(.953,.303))
    if it.get("liquid"):
        gx = [p.g(q)[0] for q in ((-w, 0), (w, 0), (-w, L), (w, L))]; lv = y + L * it["liquid"] * max(math.cos(math.radians(a)), .35); p.liquid(clip, lv, min(gx), max(gx), y - w)
    if it.get("solid"): p.dots(clip, (-w, 1, -w * .05 if a > 45 else w, 22) if a <= 45 else (0, 2, w, 26), 60, r=1.1)
    if it.get("band"):
        u=it["band"]
        if not w+3<u<L-8: raise ValueError("夹持位置 band 须落在试管直壁上，避开管底和管口")
        # 夹片伏在试管上，柄与铁架台横杆相交，玻璃管壁不从夹片上透出。
        p.shape([(-w-9,u-1.1),(-w-.7,u-1.1),(-w-.7,u+1.1),(-w-9,u+1.1)],dz=.36)
        p.circle((-w-9,u),1.6,dz=.42)
        p.circle((-w-9,u),.51,lw=.4,dz=.51)
        p.shape([(-w-.87,u-2.12),(-w-.87,u+2.12),(w+.87,u+2.12),(w+.87,u-2.12)],dz=.37)
        for a in (-w+.83,w-.83):p.line([(a,u-2.1),(a,u+2.1)],lw=.44,dz=.42)
        p.line([(-w+1.6,u-.66),(w-1.6,u-.66)],lw=.37,dz=.45)
        ports["holder"]=p.port(-w-9,u,(-1,0))
    neck_ports(p, it, L, w, 8, L - 9, ports)
    ports["top"]=p.port(0,L)
    return ports,w


def bath(cv, it, x, y, W=36, H=30):
    p=Pen(cv,x,y,z=2.4)
    clip=p.path([(-W,H),(-W,4),(-W,0,-W+4,0),(W-4,0),(W,0,W,4),(W,H)])
    p.liquid(clip,y+H*.8,dz=.11)
    p.rim(0,H,W+1.49,1.48,.26)
    p.stroke([(-W+1.2,H-1.1),(-W+1.2,4),(-W+1.2,1.36,-W+4,1.36),
              (W-4,1.36),(W-1.2,1.36,W-1.2,4),(W-1.2,H-1.1)],lw=.4,dz=.25)


def drying_tube(cv, it, x, y):
    """球形干燥管（横放）：原点为中心。"""
    p = Pen(cv, x, y, ang=it.get("angle", 0)); p.tube([(-34, 0), (-10.1, 0)], dz=.36); a = [(10.5 * math.cos(t), 10.5 * math.sin(t)) for t in np.linspace(.62, 2 * math.pi - .62, 60)]
    clip = p.shape([(28, 6.1)] + a + [(28, -6.1)], open_top=True); p.dots(clip, (-10, -10, 24, 10), 150, r=1.4, fill="white"); p.rubber([(26,-5.4),(26,5.4),(33,6.6),(33,-6.6)],step=1.6,dz=.8); p.tube([(24, 0), (42, 0)])
    return {"left": (p.g((-34, 0)), p.d((-1, 0))), "right": (p.g((42, 0)), p.d((1, 0)))}, 40


def u_tube(cv, it, x, y):
    p = Pen(cv, x, y); w, D, H = 5.5, 13, 58; o = [(-D - w, H)] + [((D + w) * math.cos(t), D + w + (D + w) * math.sin(t)) for t in np.linspace(math.pi, 2 * math.pi, 50)] + [(D + w, H), (D - w, H)] + [((D - w) * math.cos(t), D + w + (D - w) * math.sin(t)) for t in np.linspace(2 * math.pi, math.pi, 40)] + [(-D + w, H)]
    p.tube([(-D - w - 13, H - 12), (-D - w + .35, H - 12)], dz=.16); p.tube([(D + w - .35, H - 12), (D + w + 13, H - 12)], dz=.16); clip = p.shape(o)
    if it.get("liquid"): p.liquid(clip, y + H * it["liquid"], x - 20, x + 20, y)
    else: p.dots(clip, (-20, 0, 20, H - 16), 330, r=1.4, fill="white")
    for s in (-1, 1): Pen(cv, x + s * D, y).stopper(H, w, 8)
    return {"left": (p.g((-D - w - 13, H - 12)), p.d((-1, 0))), "right": (p.g((D + w + 13, H - 12)), p.d((1, 0)))}, 32


def trough(cv, it, x, y):
    """双壁的水槽和倒置集气瓶。导管绕过水槽口，从液下进入瓶口。"""
    p=Pen(cv,x,y)
    h=it.get("entry",48)
    fill=it.get("fill",40)
    if not 29<=h<=190:raise ValueError("水槽进气口 entry 取 29 至 190")
    if not 10<=fill<=61:raise ValueError("倒置集气瓶内水面 fill 应在 10 至 61 之间")
    clip=p.path([(-40,28),(-40,4),(-40,0,-36,0),(36,0),(40,0,40,4),(40,28)])
    p.liquid(clip,y+22.4)
    p.rim(0,28,41.1,1.58,.18)
    p.stroke([(-38.8,27),(-38.8,4),(-38.8,1.36,-35.9,1.36),(35.9,1.36),
              (38.8,1.36,38.8,4),(38.8,27)],lw=.41,dz=.14)
    clip2=p.path([(2,8),(2,15.4),(2,19,-2,18.4,-2,24),(-2,58.65),(-2,62,1.58,62),
                  (24.42,62),(28,62,28,58.65),(28,24),(28,18.4,24,19,24,15.4),(24,8)],dz=.32)
    p.stroke([(-1.8,57.3),(-1.23,60.42,2,60.42),(24,60.42),(27.23,60.42,27.8,57.3)],lw=.38,dz=.41)
    p.liquid(clip2,y+fill,y0=y+7,dz=.33)
    p.rim(13,8.13,12.22,1.47,.4)
    p.tube([(-30,h),(-30,4.16),(13,4.16),(13,13.8)],w=TUBE,dz=.63,radius=5.24)
    for u,v,r in [(12.8,16.46,.97),(15.14,20.05,1.21),(11.52,23.73,.86),(12.66,28.31,1.19)]:
        if it.get("bubbles",True) and v+r<fill-.51:p.circle((u,v),r,lw=.39,dz=.79)
    return {"in":p.port(-30,h),"surface":p.port(13,fill),"rim":p.port(12,8,(0,-1))},43


def funnel(cv, it, x, y):
    """普通漏斗过滤：漏斗 + 滤纸 + 玻璃棒 + 承接烧杯（漏斗颈紧靠杯壁）。原点为烧杯底中心。"""
    pr, _ = beaker(cv, guard.Spec({"liquid": it.get("filtrate", .3), "W": 23, "H": 42}), x, y+4.5); p = Pen(cv, x - 20.8, y + 60, z=5)
    p.shape([(-24, 32), (-2.2, 0), (-2.2, -30), (2.2, -24), (2.2, 0), (24, 32)], open_top=True, fill="white")
    p.rim(0,32,24.26,1.4)
    clip = p.shape([(-19.58, 27.1), (0, -.5), (19.58, 27.1)], lw=.49, dz=.1)
    p.line([(0,0),(8.3,27.1)],lw=.36,dz=.22)
    p.liquid(clip, y + 60 + 17.2, x - 47, x + 7, y + 58, dz=.15)
    if it.get("rod", True):
        p.line([(6.6, 11.6), (27.4, 54)],lw=2.91,dz=.4)
        p.line([(6.6, 11.6),(27.4, 54)],lw=1.73,color="white",dz=.41)
    if it.get("ring", True): stand(cv, guard.Spec({"H": 112, "base": 96, "clamps": [[72, 51.2,"ring"]]}), x - 72, y)
    return {"top": (p.g((0, 32)), p.d((0, 1)))}, 34


def separation(cv, it, x, y):
    """分液：分液漏斗架在铁圈上，下接烧杯。upper / lower 写两层液体名称。"""
    stand(cv, guard.Spec({"H": 138, "base": 86, "clamps": [[86, 42,"ring"]]}), x - 42, y); beaker(cv, guard.Spec({"liquid": .28, "W": 20, "H": 36}), x + 17.8, y+4.5); f = guard.Spec({"stem": 27, "liquid": .7, "stopper":False}); sep_funnel(cv, f, x, y + 50)
    p = Pen(cv, x, y + 50, z=4.3); yy = 24 + 26; p.line([(-10.4, yy - 6), (10.4, yy - 6)], lw=.74, dz=.2); ports = {"upper": (p.g((6, yy-1)), p.d((1, 0))), "lower": (p.g((2.4, yy - 10)), p.d((1, 0))), "top": (p.g((0, 74)), p.d((0, 1)))}
    for k in ("upper", "lower"):
        if it.get(k): a = ports[k][0]; cv.line([a[0], a[0] + 24], [a[1], a[1] + (4 if k == "upper" else -4)], lw=.43, zorder=12, deco=True); cv.text(a[0] + 26, a[1] + (4 if k == "upper" else -4), it[k], 9.5, ha="left")
    return ports, 46


KINDS = {k: v for k, v in globals().items() if callable(v) and k in ("round_flask conical_flask gas_bottle beaker test_tube sep_funnel condenser burner stirrer mantle drying_tube u_tube hard_tube buchner thermometer burette stand dish trough funnel volumetric_flask cylinder crucible separation".split())}
HALF = dict(round_flask=26, conical_flask=25, gas_bottle=18, beaker=27, test_tube=8, burner=15, drying_tube=40, u_tube=32, hard_tube=62, burette=8, stand=10, dish=26, trough=41, stirrer=30, funnel=72, volumetric_flask=22, cylinder=15, crucible=17, separation=52)


def route(p,dp,q,dq,H=None):
    """先沿接头方向离开，再作直角弯。斜颈不会被竖管硬插。"""
    def at(v,d,h): return v+d*((h-v[1])/d[1])
    a,b = dp[1]>.70,dq[1]>.70
    if a and b:
        h=H if H is not None else max(p[1],q[1])+8
        if h < max(p[1],q[1]): raise ValueError("横管高度 h 低于端口，请增大 h 或写 via 指定走线")
        return clean_points([p,at(p,dp,h),at(q,dq,h),q])
    if a and not b: return route(q,dq,p,dp,H)[::-1]
    if b:
        if p[1]>q[1]+1 and H is None:
            r=[p]
            if abs(dp[1])>.09:
                r.append(p+dp*min(12,abs(q[0]-p[0])*.5))
            return clean_points(r+[at(q,dq,r[-1][1]),q])
        h=H if H is not None else q[1]+9
        if h<q[1]: raise ValueError("横管高度 h 低于接口")
        m=p[0]+np.sign(dp[0])*min(8,abs(p[0]-q[0])/2)
        return clean_points([p,(m,p[1]),(m,h),at(q,dq,h),q])
    if abs(p[1]-q[1])<.01: return clean_points([p,q])
    m=(p[0]+q[0])/2
    return clean_points([p,(m,p[1]),(m,q[1]),q])


# ---------- 成套装置：只写药品和目的，仪器与导管自动配好 ----------
def _need(s, *ks):
    for k in ks:
        if not s.get(k): raise ValueError(f"成套装置“{s['成套']}”要写“{k}”")


def _lab(L, spec):
    """给一串仪器编 A、B、C…；编号写 false 则不编。"""
    seq=spec.get("编号", True)
    if not isinstance(seq,bool) and (not isinstance(seq,(list,str)) or len(seq)!=len(L)):
        raise ValueError(f"编号 请写 true、false 或连续 {len(L)} 个标号")
    if seq:
        for k,i in enumerate(L):i["label"]=str(seq[k]) if seq is not True else chr(65+k)
    return L


def setup_gas(s):
    """制气：{"成套":"制气","固体":"MnO2","液体":"浓盐酸","加热":true,"净化":["饱和食盐水","浓硫酸"],"反应":"铁粉","反应加热":true,"收集":"向上排空气","尾气":"NaOH溶液"}；写上"气体":"Cl2"会核对干燥剂、收集法和尾气"""
    solid, liq, dry, react, col, tail = s.get("固体"), s.get("液体"), [d for d in ([s["净化"]] if isinstance(s.get("净化"), str) else s.get("净化") or [])], s.get("反应"), s.get("收集"), s.get("尾气")
    if not solid: raise ValueError("制气要写“固体”；有液体再写“液体”")
    I, T = [], []
    s.get("加热")                                      # 只有固体时本来就要加热，写不写都一样
    if liq: I += [{"kind": "round_flask" if s.get("加热") else "conical_flask", "id": "g", "liquid": .3, "solid": True, "tubes": {"fun": "hole", "out": "short"}, **({"heat": "burner"} if s.get("加热") else {}), "content": f"{liq}\n{solid}" if s.get("标药品", True) else None}]; last = "g.out"
    else: I += [{"kind": "test_tube", "id": "g", "angle": 97, "solid": True, "tubes": {"out": "short"}, "heat": "burner", "content": solid if s.get("标药品", True) else None}]; last = "g.out"
    solidDry = ("碱石灰", "无水CaCl2", "无水氯化钙", "P2O5", "五氧化二磷", "无水CuSO4", "无水硫酸铜")
    for k, d in enumerate(dry):
        if any(q in guard.autofmt(d).replace("_{", "").replace("}", "") for q in solidDry): I.append({"kind": "u_tube", "id": f"d{k}", "content": d}); T.append([last, f"d{k}.left"]); last = f"d{k}.right"
        else: I.append({"kind": "gas_bottle", "id": f"d{k}", "content": d}); T.append([last, f"d{k}.in"]); last = f"d{k}.out"
    if react: I.append({"kind": "hard_tube", "id": "r", **({"heat": "burner"} if s.get("反应加热", True) else {}), "content": react}); T.append([last, "r.left"]); last = "r.right"
    if col:
        if "向上" in col: I.append({"kind": "gas_bottle", "id": "c", "liquid": 0}); T.append([last, "c.in"]); last = "c.out"
        elif "向下" in col: I.append({"kind": "gas_bottle", "id": "c", "liquid": 0, "tubes": {"in": "short", "out": "long"}}); T.append([last, "c.in"]); last = "c.out"
        elif "排水" in col: I.append({"kind": "trough", "id": "c"}); T.append([last, "c.in"]); last = None
        else: raise ValueError("“收集”可写：向上排空气、向下排空气、排水")
    if tail:
        if not last: raise ValueError("排水法收集后不再接尾气吸收")
        if s.get("防倒吸", True): I.append({"kind": "beaker", "id": "t", "funnel": True, "liquid": .5, "content": tail})
        else: I.append({"kind": "beaker", "id": "t", "tube_in": True, "liquid": .5, "content": tail})
        T.append([last, "t.in"]); last = None
    if last: T.append({"from": last, "open": "right", "text": s.get("去向", "")})
    _lab(I, s)
    if liq: I.insert(1, {"kind": "sep_funnel", "on": "g.fun", "stem": 36 if s.get("加热") else 30, "joint": False})
    txt = guard.autofmt(" ".join(map(str, dry))); gas = str(s.get("气体", ""))
    if gas:
        g = re.sub(r"[_{}]", "", guard.autofmt(gas)); D = " ".join(dry)
        for bad, why in (({"NH3"}, ("浓硫酸", "P2O5", "五氧化二磷", "氯化钙", "CaCl2")), ({"Cl2", "SO2", "CO2", "HCl", "H2S", "NO2"}, ("碱石灰", "NaOH", "CaO", "生石灰"))):
            if g in bad and any(w in D for w in why): guard.issue(f"{g} 会与净化试剂反应，换干燥剂或除杂试剂（现为 {D}）")
        if g in ("NO", "C2H4", "CO", "N2") and col and "空气" in col: guard.issue(f"{g} 不宜用排空气法收集")
        if g in ("NH3", "HCl", "SO2", "NO2") and col and "排水" in col: guard.issue(f"{g} 不能用排水法收集")
        if g in ("NH3", "H2", "CH4") and col and "向上" in col: guard.issue(f"{g} 密度比空气小，应向下排空气")
        if g in ("Cl2", "SO2", "CO2", "HCl", "NO2", "O2") and col and "向下" in col: guard.issue(f"{g} 密度比空气大，应向上排空气")
        if g in ("Cl2", "SO2", "H2S", "NO2", "NO", "CO") and not tail: guard.issue(f"{g} 有毒，要写“尾气”处理")
    return I, T, []


def setup_reflux(s):
    """回流：{"成套":"回流","瓶内":"反应物","加热":"水浴","搅拌":true,"滴加":"溴乙烷","温度计":true,"通入":"N2","尾气":"NaOH溶液"}"""
    ext = [k for k in ("滴加", "温度计", "通入") if s.get(k)]
    if len(ext) > 2: raise ValueError("三颈烧瓶除冷凝管外只剩两个口，“滴加”“温度计”“通入”最多写两个")
    heat = {"水浴": "bath", "油浴": "bath", "热水浴": "bath", "冰水浴": "bath", "酒精灯": "burner", "电热套": "mantle", "磁力搅拌": "stirrer", True: "bath"}.get(s.get("加热", "水浴"))
    if not heat: raise ValueError("“加热”可写：水浴、油浴、冰水浴、酒精灯、电热套、磁力搅拌")
    I = [{"kind": "round_flask", "id": "f", "necks": 1 + len(ext), "R": 27, "liquid": .42, "heat": heat, "content": s.get("瓶内"), **({"stir": True} if s.get("搅拌") else {})}, {"kind": "condenser", "id": "k", "on": "f.top", "style": "ball", "water_side": -1 if "滴加" in ext else 1, "water":s.get("标水向",True), **({"cap": True} if s.get("尾气") else {})}]; side = ["right", "left"]; T, N = [], []
    for k, e in enumerate(ext):
        o = f"f.{side[k]}"
        if e == "滴加": I.append({"kind": "sep_funnel", "id": "l", "on": o, "pressure": True, "stem": 20})
        elif e == "温度计": I.append({"kind": "thermometer", "id": "h", "on": o, "stem": 51})
        else: I.append({"kind": "gas_in", "id": "n", "on": o, "text": s["通入"]})
    if s.get("支架",True):
        # 水浴、加热套等各自的高度与 draw_apparatus 中烧瓶基准高度一致。
        z={"bath":6,"burner":47,"mantle":2,"stirrer":16.5}[heat]
        dy={"mantle":9.8,"stirrer":2}.get(heat,0)
        z+=dy
        I[0].update(x=0,y=4.5+dy)
        I.insert(0,dict(kind="stand",id="s",x=-65,H=z+156,base=105,clamps=[[z+123,59.24,"jaw"]]+([[49.94,42]] if heat=="burner" else [])))
    if s.get("滴加"): N.append({"at": "l.liquid", "text": s["滴加"], "to": [36, 7]})
    if s.get("尾气"): I.append({"kind": "beaker", "id": "t", "funnel": True, "content": s["尾气"], "dx": 46 if s.get("滴加") else 7}); T.append(["k.end", "t.in"])
    return I, T, N


def setup_distill(s):
    """整套蒸馏的瓶颈、支管、温度计和冷凝管用同一标高。"""
    h={"酒精灯":"burner","电热套":"mantle"}.get(s.get("加热","酒精灯"))
    if not h:raise ValueError("蒸馏加热可选 酒精灯 或 电热套")
    # 以支管端口为起点，沿冷凝管走 58.6 磅，再沿外法线退至托夹轴心。
    rad=math.radians(20)
    arm_y=51.5+25+math.sqrt(25**2-6.5**2)+30*.55-24*math.tan(rad)
    depth=(102+18)*.051+4.6
    pivot_x=30.5+58.6*math.cos(rad)-depth*math.sin(rad)
    pivot_y=arm_y-58.6*math.sin(rad)-depth*math.cos(rad)
    parts=[dict(kind="stand",id="s",x=-51,H=162,base=84,clamps=[[124,44.6,"jaw"]]),
           dict(kind="stand",id="s2",x=64,H=84,base=53,clamps=[[pivot_y,pivot_x-64,"saddle"]])]
    if h=="burner":
        parts[0]["clamps"].append([50,31])
    else:
        parts.append(dict(kind="lift",id="lift",x=0,y=4.5,H=35.2))
    parts.extend([dict(kind="round_flask",id="f",x=0,y=4.5 if h=="burner" else 49.5,
                      liquid=.4,solid=True,side_arm=True,neck=30,stopper=True,heat=h,content=s.get("瓶内")),
                  dict(kind="thermometer",id="h",on="f.top",stem=13.5,up=32,joint=False),
                  dict(kind="condenser",id="k",on="f.arm",angle=-20,L=102,water=s.get("标水向",True)),
                  dict(kind="conical_flask",id="r",H=36,x=149.81,liquid=.24,content=s.get("接收")),
                  dict(kind="receiver",id="adapter",on="k.end",angle=-20,leg=31)])
    return parts,[],[]


def setup_titrate(s):
    """滴定：{"成套":"滴定","滴定管":"0.1000 mol/L NaOH标准溶液","锥形瓶":"待测液、酚酞","碱式":true}"""
    _need(s, "滴定管", "锥形瓶")
    return [{"kind": "stand", "id": "s", "x": -34, "H": 196, "base": 70, "clamps": [[168, 30,"jaw"], [128, 30,"jaw"]]}, {"kind": "conical_flask", "id": "f", "x": 0, "y": 4.5, "liquid": .3}, {"kind": "burette", "id": "b", "x": 0, "y": 68, "drop":s.get("液滴", False), "style": "base" if s.get("碱式") else "acid"}], [], [
        {"at": [3.5, 165], "text": s["滴定管"], "to": [22, 6]}, {"at": [14, 12], "text": s["锥形瓶"], "to": [24, 8]}]


def setup_suction(s):
    """抽滤：{"成套":"抽滤","滤饼":"粗产品"}"""
    return [{"kind": "conical_flask", "id": "f", "W": 28, "H": 50, "side_arm": True, "liquid": .22, "content": "吸滤瓶" if s.get("标仪器", True) else None}, {"kind": "buchner", "id": "b", "on": "f.top", "cake":bool(s.get("滤饼"))}, {"kind": "gas_bottle", "id": "s", "liquid": 0, "tubes": {"in": "short", "out": "short"}, "dx": 14, "content": "安全瓶" if s.get("标仪器", True) else None}], [["f.arm", "s.in"], {"from": "s.out", "open": "right", "text": "接抽气泵"}], ([{"at": "b.cake", "text": s["滤饼"], "to": [26, 6]}] if s.get("滤饼") else [])


def gas_in(cv, it, x, y):
    """插入侧口的通气管，外端画进气箭头。"""
    p = Pen(cv, x, y, ang=it.get("_ang", 0), z=5); p.stopper(0, 5.5, 7, dz=.4); p.tube([(0, -34), (0, 20)], w=4, dz=.6); e = p.g((0, 20)); d = p.d((0, 1)); a = e + d * 24; cv.arrow(tuple(a), tuple(e + d * 3)); w = text_size(str(it.get("text", "")), 10)[0]
    cv.text(a[0] + (d[0] > 0 and 1 or -1) * (w / 2 + 2), a[1] + 6, it.get("text", ""), 10); return {"end": (e, d)}, 6


SETUPS = {"制气": setup_gas, "回流": setup_reflux, "蒸馏": setup_distill, "滴定": setup_titrate, "抽滤": setup_suction}
def setup_filter(s):
    return [{"id":"f","kind":"funnel","rod":s.get("玻璃棒",True),"filtrate":s.get("液面",.30)}], [], []


def setup_layers(s):
    return [{"id":"f","kind":"separation","upper":s.get("上层"),"lower":s.get("下层")}],[],[]


SETUPS.update(过滤=setup_filter,分液=setup_layers,管式炉=setup_train)
KINDS.update(PARTS)
KINDS.update(BENCH)
KINDS.update(OUTFIT)
KINDS.update(GAS)
KINDS.update(OBSERVE)
SETUPS.update(OBS_SETS)
HALF.update(thermo_read=38,phmeter=34,ph_probe=6,hofmann=43,cold_finger=28,separator=37,safety_funnel=44,funnel_stand=37,filler=26,petri=33)
KINDS.update(JOINTS)
HALF.update(fork=24,glass_head=9,drying_arm=7,aspirator=27,balloon=19,sintered=18)
KINDS.update(VESSELS)
HALF.update(iodine_flask=27,pear=21,spoon_flame=28,weigh_bottle=22,drop_bottle=16,color_tube=8,color_rack=49,cuvette=17,spotplate=42,bell=29,rubber_bulb=30,wood_clip=36,density_flask=18)
KINDS.update(ELECTRIC)
SETUPS.update(盐桥原电池=lambda s:setup_electro(s,True),隔膜电解池=lambda s:setup_electro(s,False))
HALF.update(electrode=8,salt_bridge=33,meter=28,source=34,membrane=4)
KINDS.update(SEPARATE)
SETUPS.update(索氏提取=setup_extract)
HALF.update(extractor=30,air_cooler=7,chromatography=11,developing=42)
HALF.update(gas_meter=22,bubbler=24,kipp=40)
HALF.update(desiccator=40,tower=32,wash_head=27,manometer=19)
HALF.update(lift=38,tripod=30,triangle=27,bunsen=26,bath_unit=39,clamp=36,tongs=54,forceps=34,spoon=46,brush=42,balance=35,beam_balance=54)
KINDS.update(MEASURES)
SETUPS.update(滴定前后读数=paired,容量瓶定容=makeup,启普发生器对照=compare)
HALF.update(reading=46, cylinder=17, burette=10)
HALF.update(rack=38,water_bath=31,syringe=46,tube_link=29,bottle_wash=30)

KINDS.update(gas_in=gas_in, tap=tap, tee=tee, adapter=adapter, gauze=gauze,
             boat=boat, tube_furnace=tube_furnace)
HALF.update(tee=12, tap=14, adapter=5, gauze=21, boat=17, tube_furnace=65, condenser=23)


def comparison(spec):
    """按实际墨迹边界摆放 2 至 6 件单件，基线对齐。低于基线的接口、量器读数及外伸接头计入尺寸。"""
    names=spec.get("对照")
    if not isinstance(names,list) or not 2<=len(names)<=6:
        raise ValueError("对照 请用 2 至 6 件的中文名单，如 [\"量筒\",\"容量瓶\"]")
    if any(k in spec for k in ("成套","仪器","items","tubes")):
        raise ValueError("对照 只排独立器件。需要连管请改用 items 或 成套")
    labels=spec.get("标名称",False)
    seq=spec.get("编号",True)
    if not (isinstance(seq,bool) or isinstance(seq,(list,str)) and len(seq)==len(names)):
        raise ValueError("编号 写 true、false 或与件数相同的编号")
    result=[]
    fs=spec.get("fontsize",10)
    pos=0
    for j,key in enumerate(names):
        name=labcatalog.resolve(key)
        raw=labcatalog.preset(name)
        if "成套" in raw or "对照" in raw:raise ValueError(f"对照 只选单件，“{name}”可改用多图组合 panel")
        it=guard.Spec(raw["items"][0])
        num=chr(65+j) if seq is True else str(seq[j]) if seq else ""
        ref=LabCanvas()
        try:
            KINDS[it["kind"]](ref,it,0,0)
            x0,y0,x1,_=ref.b
        finally:
            plt.close(ref.fig)
        width=max(49, x1-x0+12, len(name)*(fs-1)+10, len(num)*fs+8)
        mid=(x0+x1)/2
        it.update(id=chr(97+j),x=pos+width/2-mid,
                  y=-y0)
        if num:it["label"]=num
        if labels:it["content"]=name
        if num or labels:it["label_dx"]=mid
        result.append(it)
        pos+=width
    spec["items"]=result
    return spec


def expand(spec):
    """把“成套”说明书换成元件清单；items、tubes、notes 里另写的内容会追加上去。"""
    if "对照" in spec:return comparison(spec)
    if "仪器" in spec:
        if "成套" in spec or "items" in spec: raise ValueError("单件用 仪器，成套或多件用 成套 或 items")
        it=spec.get("参数",guard.Spec())
        if not isinstance(it,dict): raise ValueError('参数 要写成对象，如 {"water":false}')
        it["仪器"]=spec["仪器"]
        it["id"]="a"
        spec["items"]=[it]
    if not spec.get("成套"): return spec
    if spec.get("成套") not in SETUPS and spec.get("成套")!="双温区管式炉":
        raise ValueError("未知成套名，请运行 draw.py --parts 成套装置")
    if spec["成套"]=="双温区管式炉":
        spec["成套"]="管式炉"
        if spec.get("温区",2)!=2: raise ValueError("双温区管式炉的温区数须为 2")
    I, T, N = SETUPS[spec["成套"]](spec); clean = lambda d: {k: v for k, v in d.items() if v is not None}
    spec["items"] = [guard.Spec(clean(i)) for i in I] + list(spec.get("items", [])); spec["tubes"] = T + list(spec.get("tubes", [])); spec["notes"] = [guard.Spec(n) for n in N] + list(spec.get("notes", [])); return spec


def draw_apparatus(spec, out):
    """{"items":[{"id","kind",...,"label":"A","content":"饱和食盐水","heat":"burner|bath|mantle|stirrer"}],
      "tubes":[["a.out","b.in"], {"from":"b.out","to":"c.in","h":高度}, {"from":"c.out","open":"right","text":"尾气处理"}],
      "notes":[{"at":[x,y]|"a.top","text":"…","to":[dx,dy]}]}
    位置：给 "on":"a.top" 则接在该端口上；给 "x"/"y" 则用绝对坐标；都不给则从左到右自动排列。"""
    spec = expand(spec)
    if not isinstance(spec.get("items"),list) or not spec["items"]:
        raise ValueError("实验装置应写 仪器、成套 或非空的 items")
    for it in spec["items"]:
        if not isinstance(it,dict): raise ValueError("items 中每件都应写成对象")
        labcatalog.item(it)
    # 右侧口有漏斗时把未指定方向的水嘴移向空侧，保证标注留白。
    crowded = {v.get("on","").partition(".")[0] for v in spec["items"]
               if v.get("kind")=="sep_funnel" and v.get("on","").endswith(".right")}
    for v in spec["items"]:
        if v.get("kind")=="condenser" and v.get("on","").partition(".")[0] in crowded:
            v.setdefault("water_side",-1)
    cv = LabCanvas(); ports, X, info = {}, None, []; gap = spec.get("gap", 22); fs = spec.get("fontsize", 10); foot = []
    def port(s):
        i, _, n = s.partition(".")
        if i not in ports or n not in ports[i]: raise ValueError(f"找不到端口 {s}；可用：" + "; ".join(f"{a}: {list(b)}" for a, b in ports.items()))
        return ports[i][n]
    occupied = set()
    def reserve(ref):
        if not isinstance(ref,str) or "." not in ref: raise ValueError("接口用 编号.端口 表示，例如 w.in")
        if ref in occupied: raise ValueError(f"端口 {ref} 被重复占用，分支请用三通 tee")
        occupied.add(ref)
    # 单件图仍随器身成组，组合图的塞面在所有接管之后、题注之前绘制。
    seals = []
    assembled = len(spec["items"]) > 1 or bool(spec.get("tubes"))
    for k,it in enumerate(spec["items"]):
        before=set(cv.ax.get_children())
        cv.stopper_faces = [] if assembled else None
        kind = it["kind"]; iid = it.get("id", chr(97 + k))
        if iid in ports: raise ValueError(f"仪器 id {iid} 重复，请为每一件取独立编号")
        if not isinstance(iid,str) or not iid.strip() or "." in iid or any(ord(c)<32 for c in iid): raise ValueError("id 应为非空文字且不包含点号")
        if "liquid" in it and (not isinstance(it["liquid"],(int,float)) or not 0<=it["liquid"]<=1): raise ValueError(f"{iid} 液面 liquid 应在 0 至 1 之间")
        if kind=="burette" and it.get("style","acid") not in ("acid","base"):
            raise ValueError("滴定管 style 请写 acid 或 base")
        if kind=="gas_bottle":
            purpose=it.get("purpose","wash")
            if purpose not in ("wash","displace"):
                raise ValueError("瓶的 purpose 可选 wash（洗气）或 displace（排水量气）")
            level=it.get("liquid",.45)
            if purpose=="displace":
                if not level or it.get("solid"): guard.issue("排水量气瓶须有液体")
                it.setdefault("tubes",{"in":"short","out":"long"})
            if level and not it.get("solid"):
                height=it.get("H",40)
                if "long" in it.get("tubes",{"in":"long","out":"short"}).values() and level*height<=3.4:
                    guard.issue("瓶内液位未浸没长管，核对 liquid")
        if kind not in KINDS: raise ValueError(f"kind 可用：{list(KINDS)}")
        if "on" in it:
            reserve(it["on"])
            (x, y), d = port(it["on"]); x += it.get("dx", 0); y += it.get("dy", 0); tilt = math.degrees(math.atan2(d[1], d[0])) - 90
            it.setdefault("_ang", tilt if abs(tilt) < 60 else 0)        # 随侧口倾斜
            it.setdefault("joint", abs(tilt) < 60 and it["on"].split(".")[1] in ("top", "left", "right"))
            if kind == "condenser" and "angle" not in it: it["angle"] = 90 + it["_ang"]
        else:
            hw = it.get("L", 92) / 2 + 20 if kind == "hard_tube" else HALF.get(kind, 20)
            if kind=="tube_furnace" or kind=="hard_tube" and it.get("furnace"):
                count=it.get("zones",2 if kind=="tube_furnace" else 1)
                hw=max(hw, (count*it.get("zone_width",43.4)+(count-1)*it.get("space",6.5))/2+17.7)
            if kind == "test_tube" and it.get("angle", 0) > 45: hw = 4
            if it.get("heat") == "bath": hw = 37
            elif it.get("heat"): hw = max(hw, 31)
            x = it["x"] if "x" in it else (0 if X is None else X + gap + hw + it.get("dx", 0)); y = it.get("y", 0); ht = it.get("heat")
            if kind in ("hard_tube","tube_furnace") and "y" not in it: y = 62
            if kind=="tube_furnace" and count==3 and len(spec["items"])>1 and "x" not in it:
                guard.note("三温区装置较宽，请核对试卷中缩放后的字号")
            if kind == "hard_tube" and ht == "burner":
                burner(cv, {}, x, y - 46); y - 46 > 2 and Pen(cv, x, 0, z=2).shape([(-20, 0), (-20, y - 46.5), (20, y - 46.5), (20, 0)], fill="#d6d6d6")
            elif ht == "burner":
                burner(cv, {"size":it.get("burner_size",1.0)}, x + it.get("heat_dx", 14 if kind == "test_tube" and it.get("angle", 0) > 45 else 0), y)
                y += 47
                if kind in ("round_flask", "conical_flask", "beaker"): ring_gauze(cv, x, y)
                if kind == "test_tube" and it.get("angle", 0) > 45: y += 8
                if kind == "crucible":                                   # 泥三角 + 三脚架
                    y -= 5; t = Pen(cv, x, y); t.line([(-27, 9), (27, 9)], lw=1.5); [t.line([(s * 11, 9), (s * 19, 9)], lw=3.6) for s in (-1, 1)]; [t.line([(s * 27, 9), (s * 30, -42)], lw=1.4) for s in (-1, 1)]
                if kind == "dish":                                       # 三脚架托住蒸发皿
                    t = Pen(cv, x, y); [t.line([(s * 18.5, 8.5), (s * 27, 8.5), (s * 30, -47)], lw=1.4) for s in (-1, 1)]
            elif ht == "bath": bath(cv, {}, x, y); y += 6
            elif ht == "stirrer": stirrer(cv, {}, x, y); y += 16.5
            elif ht == "mantle": mantle(cv, {"R":it.get("R",25)}, x, y); y += 2
            elif ht and ht != "none": raise ValueError("heat 可用：burner bath mantle stirrer")
        pr, half = KINDS[kind](cv, it, x, y); ports[iid] = pr
        labsvg.tag(cv,before,f"{iid} · {kind}")
        if cv.stopper_faces:
            seals.append((iid, kind, cv.stopper_faces))
        if "on" not in it:
            r = x + (it.get("L", 66) + 18 if kind == "test_tube" and it.get("angle", 0) > 45 else max(half, 31 if it.get("heat") in ("mantle", "stirrer") else 37 if it.get("heat") == "bath" else 0)); X = r if X is None else max(X, r)
        if it.get("label") or it.get("content"): foot.append((x + it.get("label_dx", 0), it, y))
    for i,t in enumerate(spec.get("tubes", [])):
        before=set(cv.ax.get_children())
        if not isinstance(t,(list,dict)) or isinstance(t,list) and len(t)!=2:
            raise ValueError("每根导管要给出两个端口或 from/to")
        src,dst = t if isinstance(t,list) else (t.get("from"), t.get("to"))
        reserve(src)
        if dst:
            reserve(dst)
            if isinstance(t,dict) and "open" in t: raise ValueError("to 与 open 不能同时使用")
            if src.split(".")[0]==dst.split(".")[0]: guard.issue("同一件仪器的接口接回自身，请核对端口")
        directions=((src,"out"),(dst,"in")) if dst else ((src,t.get("dir","out")),)
        for ref,side in directions:
            key,slot=ref.split(".",1)
            v=next((q for j,q in enumerate(spec["items"]) if q.get("id",chr(97+j))==key),None)
            if v and v["kind"]=="gas_bottle" and v.get("liquid",.45)>0 and not v.get("solid"):
                tube=v.get("tubes",{"in":"long","out":"short"}).get(slot)
                disp=v.get("purpose")=="displace"
                if tube in ("long","short") and (tube=="long") != ((side=="in") != disp):
                    rule="排水量气瓶应短进长出" if disp else "洗气瓶应长进短出"
                    guard.issue(f"{rule}，请核对接口 {ref}")
        t = {"from": t[0], "to": t[1]} if isinstance(t, list) else t; p, dp = port(t["from"])
        if t.get("to"):
            q,dq=port(t["to"])
            q=q-dq*t.get("into",0)
            via=t.get("via")
            if via and "h" in t: raise ValueError("via 和 h 只写一个，避免走线冲突")
            pts=clean_points([p,*via,q]) if via else route(p,dp,q,dq,t.get("h"))
            if t.get("wire"):
                if "sleeve" in t:raise ValueError("导线不使用玻璃导管的套管参数 sleeve")
                vs,cs=smooth(pts,t.get("radius",7))
                Pen(cv,z=6.2).shape(vs,codes=cs,open_top=True,fill=None,lw=.81)
            else:
                width=t.get("w",TUBE)
                draw_tube(cv,pts,width,6,t.get("radius",5))
                sleeve(cv,pts,t.get("sleeve"),width)
        else:
            if t.get("open","right") not in ("left","right") or t.get("dir","out") not in ("in","out"): raise ValueError("open 只可写 left 或 right，dir 只可写 in 或 out")
            s = {"right": 1, "left": -1}.get(t.get("open", "right"), 1); L = t.get("len", 26); P = [p, (p[0], p[1] + 5), (p[0] + s * L, p[1] + 5)] if dp[1] > .7 else [p, (p[0] + s * L, p[1])]; P = np.array([tuple(a) for a in P], float)
            if t.get("tube", True): draw_tube(cv, P, TUBE, 6)
            e = P[-1]; a, b = (e[0] + s * 3, e[1]), (e[0] + s * 18, e[1])
            if t.get("dir", "out") == "out": cv.arrow(a, b)
            else: cv.arrow(b, a)
            if t.get("text"): cv.text(b[0] + s * 3, e[1], t["text"], fs, ha="left" if s > 0 else "right")
        labsvg.tag(cv,before,("导线 " if t.get("wire") else "导管 ")+str(i+1))
    for iid, kind, faces in seals:
        before=set(cv.ax.get_children())
        taken={ref.split(".",1)[1] for ref in occupied if ref.startswith(iid+".")}
        for face in faces:
            face(taken)
        labsvg.tag(cv,before,f"{iid} · {kind} · 橡皮塞")
    before=set(cv.ax.get_children())
    base = (cv.b[1] if "对照" in spec else min([0,cv.b[1]] + [y for *_, y in foot])) - 7
    for x, it, _ in foot:
        yy = base
        if it.get("label"): cv.text(x, yy, it["label"], fs, va="top"); yy -= fs * 1.4
        if it.get("content"): cv.text(x, yy, it["content"], fs - 1, va="top")
    labsvg.tag(cv,before,"题注")
    for i,n in enumerate(spec.get("notes", [])):
        before=set(cv.ax.get_children())
        a = np.array(port(n["at"])[0] if isinstance(n["at"], str) else n["at"], float) + np.array(n.get("off", [0, 0])); b = a + np.array(n.get("to", [28, 14])); cv.line([a[0], b[0]], [a[1], b[1]], lw=.43, zorder=12, deco=True); s = 1 if b[0] >= a[0] else -1
        cv.text(b[0] + s * 2, b[1], n["text"], n.get("size", fs - .5), ha="left" if s > 0 else "right")
        labsvg.tag(cv,before,f"引线 {i+1}")
    before=set(cv.ax.get_children())
    if spec.get("caption"): cv.text((cv.b[0] + cv.b[2]) / 2, cv.b[1] - 6, spec["caption"], fs, va="top")
    labsvg.tag(cv,before,"图题")
    if spec.get("show_ports"): info = [f"{a}: " + ", ".join(f"{k}({v[0][0]:.0f},{v[0][1]:.0f})" for k, v in b.items()) for a, b in ports.items()]
    return cv.save(out, spec.get("dpi", 400)), info
