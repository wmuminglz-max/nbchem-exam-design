"""分离、提取和层析线稿。接口、虹吸管、柱床、液面、起点及斑点使用可复核的几何坐标。"""
import math
from .labpen import Pen
from .labmeasure import value


def socket(p,y,w=5.39):
    p.shape([(-w+.92,y-9),(-w,y),(w,y),(w-.92,y-9)],dz=.2)
    p.rim(0,y,w+.7,1.33,.25)


def joint(p,y,w=4.65):
    p.shape([(-w+.94,y-8),(-w,y),(w,y),(w-.94,y-8)],dz=.17)
    p.rim(0,y,w+.2,1.36,.29)


def valve(p,v,dz=.43):
    for s in (-1,1):
        p.line([(s*2.66,v+s*2.4),(s*4.78,v+s*4.51)],lw=2.4,dz=dz)
        p.line([(s*2.66,v+s*2.4),(s*4.78,v+s*4.51)],lw=1.4,color="white",dz=dz+.02)
    p.circle((0,v),3.74,dz=dz+.07)
    p.circle((0,v),2.44,lw=.45,dz=dz+.12)
    for s in (-1,1):
        p.line([(-2.21,v+.68*s),(2.21,v+.68*s)],lw=.44,dz=dz+.15)


def extractor(cv,it,x,y):
    """索氏提取器。下磨口接蒸气上升臂，细虹吸管的回流支路接入下口。"""
    p=Pen(cv,x,y,z=4.04)
    frac=value(it,"liquid",.4,0,.86)
    joint(p,0)
    p.path([(-3.5,0),(-3.5,8.14),(-3.3,11.7,-6.4,11.7,-6.4,14.2),
            (-6.4,18.3),(6.4,18.3),(6.4,14.2),(6.4,11.7,3.3,11.7,3.5,8.14),(3.5,0)],dz=.14)
    shell=p.path([(-6.54,85),(-6.54,81),(-6.4,78.32,-14.11,79.78,-14.11,73.76),
                  (-14.11,21.76),(-14.11,14.4,14.11,14.4,14.11,21.76),
                  (14.11,73.76),(14.11,79.78,6.4,78.32,6.54,81),(6.54,85)],dz=.21)
    men=18.1+frac*52
    if frac:p.liquid(shell,y+men,dz=.29)
    socket(p,94.01,7.25)
    # 上升管连通烧瓶和筒顶空间。
    p.tube([(-3.32,6),(-26.83,15.28),(-26.83,69.9),(-13.9,69.9)],w=5,dz=.52,radius=7.9)
    # 虹吸最高点低于滤纸筒口，下端接入磨口上方。
    p.tube([(13.92,20.76),(18.44,20.76),(18.44,58.8),(26.51,58.8),
            (26.51,13.82),(3.18,5.1)],w=2.83,dz=.53,radius=4.12)
    if it.get("thimble",True):
        basket=p.path([(-10.51,64),(-10.51,25.6),(-10.51,17.72,10.51,17.72,10.51,25.6),
                       (10.51,64)],lw=.52,dz=.33)
        p.stroke([(-9.21,64),(-9.21,25.7),(-9.21,19.3,9.21,19.3,9.21,25.7),(9.21,64)],lw=.38,dz=.39)
        p.line([(-10.51,64),(-9.21,64)],lw=.5,dz=.4)
        p.line([(10.51,64),(9.21,64)],lw=.5,dz=.4)
        if frac:p.liquid(basket,y+men,dz=.35)
        if it.get("sample",True):
            bed=p.shape([(-9.12,23.49),(-9.12,36.83),(9.12,36.83),(9.12,23.49)],lw=0,fill=None)
            p.dots(bed,(-9.1,23.5,9.12,36.86),r=.81,dz=.45,mound=True)
    return dict(top=p.port(0,94),bottom=p.port(0,-8,(0,-1)),siphon=p.port(26.5,39.8,(1,0)),
                vapor=p.port(-26.8,50,(-1,0)),basket=p.port(9.91,44.8),sample=p.port(2,30.84)),30


def air_cooler(cv,it,x,y):
    p=Pen(cv,x,y,it.get("angle",90)-90,z=3.9)
    h=value(it,"L",96,30,320)
    joint(p,0)
    for s in (-1,1):
        p.stroke([(s*3.1,0),(s*3.1,7.3),(s*3.1,10.5,s*5.81,10.9,s*5.81,14.53),
                  (s*5.81,h-19),(s*5.81,h-15,s*3.76,h-15,s*3.76,h-11),(s*3.76,h-9)])
    socket(p,h)
    return {"start":p.port(0,-8,(0,-1)),"end":p.port(0,h)},7


def chromatography(cv,it,x,y):
    """层析柱。柱床上方保留溶剂，样品带位置从柱底到柱顶按比例标示。"""
    p=Pen(cv,x,y)
    p.path([(-1.2,0),(-1.2,18.7),(-1.2,25.2,-8.53,24.01,-8.53,30.59),
            (-8.53,106),(8.53,106),(8.53,30.59),(8.53,24.01,1.2,25.2,1.2,18.7),
            (1.2,1.68),(-1.2,0)])
    p.rim(0,106,9.23)
    p.hatch([(-8.23,29),(-8.23,31.3),(8.23,31.3),(8.23,29)],step=1.81,dz=.22)
    bed=p.shape([(-8.2,31.3),(-8.2,84.65),(8.2,84.65),(8.2,31.3)],lw=.36,dz=.11)
    p.dots(bed,(-8.2,31.32,8.22,84.65),r=.82,dz=.2)
    bands=it.get("bands",[.25,.75])
    for i,q in enumerate(bands):
        if type(q) not in (int,float) or not .04<q<.96:raise ValueError("柱上每条色带的位置 bands 应在 0.04 到 0.96 之间")
        v=31.3+53.35*q
        p.hatch([(-8.31,v-2.23),(-8.31,v+2.23),(8.31,v+2.23),(8.31,v-2.23)],step=1.8,
                reverse=bool(i%2),dz=.35)
    for i in range(3):
        p.line([(-8.32,97-i*4),(8.32,97-i*4)],lw=.52 if not i else .35,
               ls="-" if not i else (0,(4,6)),dz=.11)
    valve(p,16)
    return dict(tip=p.port(0,.8,(0,-1)),top=p.port(0,106),bed=p.port(7,58)),11


def developing(cv,it,x,y):
    """由 Rf 计算点心。可选薄层板、展开缸或悬挂滤纸条。"""
    p=Pen(cv,x,y)
    style=it.get("style","plate")
    if style not in ("plate","jar","paper"):raise ValueError("层析形式 style 选 plate、jar 或 paper")
    dots=it.get("spots",[[.21,.67],[.21],[.67]])
    if not isinstance(dots,list) or not 1<=len(dots)<=6:raise ValueError("spots 按 1 至 6 列斑点分列")
    w=6+len(dots)*7
    jar=style!="plate"
    if jar:
        a=w+5.83
        clip=p.path([(-a,92),(-a,3.24),(-a,0,-a+3.52,0),(a-3.52,0),(a,0,a,3.24),(a,92)])
        p.liquid(clip,y+12.2,spacing=3.6)
        p.rim(0,92,a+1.84,2.23)
        if style=="paper":
            p.rim(0,86.45,a-1.64,1.27)
            p.shape([(-w,6),(-w,87.54),(w,87.54),(w,6)],dz=.35)
            p.rim(0,86.45,w,.85,.4)
        else:p.shape([(-w,2.3),(-w,80),(w,80),(w,2.3)],dz=.33)
        p.line([(-w,12.2),(w,12.2)],lw=.42,dz=.4)
    else:
        p.shape([(-w,1),(-w,80),(w,80),(w,1)])
    origin,front=17.5,73
    for u in (origin,front):
        p.line([(-w+1,u),(w-1,u)],lw=.44,ls=(0,(4,3)) if u==front else "-",dz=.48)
    ports=dict(origin=p.port(w,origin),front=p.port(w,front))
    for i,points in enumerate(dots):
        a=(i-(len(dots)-1)*.5)*14
        if not isinstance(points,list):raise ValueError("每列 spots 用列表，例如 [[0.28],[0.55]]")
        p.line([(a,origin+.94),(a,origin-.94)],lw=.55,dz=.5)
        for k,frac in enumerate(points):
            if type(frac) not in (int,float) or not 0<=frac<=1:
                raise ValueError("层析斑点的比移值 Rf 须在 0 至 1 之间")
            h=origin+frac*(front-origin)
            p.path([(a-2.8,h),(a-2.8,h-3,a+2.8,h-3,a+2.8,h),(a+2.8,h+3,a-2.8,h+3,a-2.8,h)],
                   fill="k",dz=.72,lw=.32)
            ports[f"spot{i+1}_{k+1}"]=p.port(a,h)
    return ports,w+9


def setup_extract(s):
    labels=s.get("标仪器",True)
    I=[dict(kind="stand",id="s",x=-62,H=252,base=98,clamps=[[100,55.52,"jaw"],[236,56.21,"jaw"]]),
       dict(kind="lift",id="base",x=0,y=4.5,H=26),
       dict(kind="round_flask",id="f",x=0,y=40.3,heat="mantle",R=22,neck=18,liquid=.47,solid=True),
       dict(kind="extractor",id="e",on="f.top",liquid=s.get("液位",.46)),
       dict(kind="condenser",id="k",on="e.top",style="ball",bulbs=4,L=76,water=s.get("标水向",True))]
    N=[]
    if labels:N=[dict(at="e.vapor",to=[-14,7],text="蒸气管",size=8.3),
                 dict(at="e.siphon",to=[18,9],text="虹吸管",size=8.3)]
    if s.get("样品"):N.append(dict(at="e.sample",text=s["样品"],to=[42,-14]))
    if s.get("瓶内"):N.append(dict(at=[8,56],text=s["瓶内"],to=[29,-8]))
    return I,[],N


SEPARATE={f.__name__:f for f in (extractor,air_cooler,chromatography,developing)}
