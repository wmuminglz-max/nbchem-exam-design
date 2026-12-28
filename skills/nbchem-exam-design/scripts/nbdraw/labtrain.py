"""气路、加热和支承部件。各件可独立画，也可借端口连接。"""
import math
import numpy as np
from .labpen import Pen, LW, TUBE
from . import guard


def burner(cv,it,x,y):
    p=Pen(cv,x,y,z=2.55)
    k=it.get("size",1.0)
    if not .4<=k<=2: raise ValueError("酒精灯 size 取 0.4 至 2")
    def scale(cmd): return [tuple(k*v for v in row) for row in cmd]
    clip=p.path(scale([(-8,0),(-8,2.5),(-12,8.5,-15,11.7,-15,15),
                       (-15,20,-8.6,22,-3.5,23),(3.5,23),
                       (8.6,22,15,20,15,15),(15,11.7,12,8.5,8,2.5),(8,0),(-8,0)]))
    p.liquid(clip,y+13.1*k,spacing=3.3*k)
    p.line(scale([(-8,2.5),(8,2.5)]),lw=.48)
    p.stroke(scale([(.3,23),(-4.2,17.4,6.8,11,2,5.6)]),lw=1.22*k,dz=.08)
    p.shape(scale([(-3.5,23),(-3.5,26.8),(3.5,26.8),(3.5,23)]))
    if it.get("lit",True):
        p.path(scale([(0,27),(-7.2,27,-1.5,35.7,0,39.5),
                      (2,35.8,7.2,27,0,27)]),lw=.54)
        p.path(scale([(0,27),(-2.7,28.2,-.1,31.7,0,33.7),
                      (.42,31.7,3,28.2,0,27)]),lw=.41,dz=.18)
    else:
        p.path(scale([(-5.1,22),(-4.6,31),(-4.5,33,4.5,33,4.6,31),(5.1,22)]))
    return {"flame":p.port(0,39.5*k)},15*k


def gauze(cv,it,x,y):
    w=it.get("W",21)
    p=Pen(cv,x,y,z=2.82)
    p.hatch([(-w,0),(w,0),(w,-3.1),(-w,-3.1)],step=1.38,lw=.32)
    return {"top":p.port(0,0)},w


def ring_gauze(cv,x,y,w=26):
    gauze(cv,{"W":w},x,y)


def stand(cv,it,x,y):
    p=Pen(cv,x,y,z=1.45)
    h,base=it.get("H",150),it.get("base",62)
    p.shape([(-12,0),(-9.5,4.5),(base-2.5,4.5),(base,0),(base-6.4,0),
             (base-7.8,1.52),(-4.4,1.52),(-6.2,0)])
    p.line([(-9.9,3.46),(base-2.1,3.46)],lw=.42,dz=.05)
    p.path([(-1.26,4.5),(-1.26,h),(-1.24,h+.86,1.24,h+.86,1.26,h),(1.26,4.5)])
    p.shape([(-3.48,4.5),(-3.48,6.28),(-2.37,6.28),(-2.37,8.17),
             (2.37,8.17),(2.37,6.28),(3.48,6.28),(3.48,4.5)],dz=.14)
    p.line([(-3.3,6.28),(3.3,6.28)],lw=.43,dz=.22)
    ports={"top":p.port(0,h)}
    for i,clamp in enumerate(it.get("clamps",[])):
        if not isinstance(clamp,(tuple,list)) or len(clamp) not in (2,3):
            raise ValueError("clamps 的一项写 [离底高度,伸出长度]，第三项可写 jaw、ring、saddle 或 rod")
        e,l=clamp[:2]
        mode=clamp[2] if len(clamp)==3 else "rod"
        if mode not in ("jaw","ring","rod","saddle"): raise ValueError("夹头选 jaw、ring、saddle 或 rod")
        if not 4.5<e<h:guard.issue("固定夹要在铁架台底座和立杆顶部之间")
        d=1 if l>=0 else -1
        p.shape([(-9*d,e-.81),(l,e-.81),(l,e+.81),(-9*d,e+.81)],lw=.53,dz=.1)
        p.shape([(-3.12,e-2.85),(-3.12,e+2.85),(3.12,e+2.85),(3.12,e-2.85)],dz=.22)
        p.circle((0,e),1.47,lw=.49,dz=.3)
        p.line([(-.79,e-.8),(.79,e+.8)],lw=.36,dz=.36)
        p.line([(-5*d,e+1),(-5*d,e+3.4)],lw=.75,dz=.25)
        p.rim(-5*d,e+3.6,1.37,.94,.29)
        if mode=="jaw":
            p.shape([(l-12*d,e-1.35),(l-12*d,e+1.35),(l-5.36*d,e+1.35),
                     (l-5.36*d,e-1.35)],dz=.31)
            p.circle((l-6.6*d,e),.67,lw=.39,dz=.39)
            for s in (-1,1):
                p.shape([(l-5.54*d,e),(l-1.2*d,e+s*3.23),(l+.3*d,e+s*3.23),
                         (l+.3*d,e+s*1.88),(l-1.35*d,e+s*1.88)],lw=.48,dz=.42)
                p.rim(l-.04*d,e+s*2.59,.68,.96,.48)
        if mode=="saddle":
            # 斜置直形冷凝管下的转轴和托夹，托面随夹套倾斜。
            arm=Pen(cv,x+l,y+e,ang=-20,z=1.72)
            arm.shape([(-.88,0),(-.88,3.39),(.88,3.39),(.88,0)],lw=.48)
            arm.shape([(-5,3.35),(-5,4.6),(5,4.6),(5,3.35)],lw=.47,dz=.08)
            arm.circle((0,0),1.74,lw=.51,dz=.12)
            arm.circle((0,0),.68,lw=.41,dz=.17)
        if mode=="ring":
            p.shape([(l-13*d,e-.82),(l+13*d,e-.82),(l+13*d,e+.82),
                     (l-13*d,e+.82)],dz=.28,lw=.51)
        ports["clamp"+str(i+1)]=p.port(l,e,(d,0))
    return ports,base


def boat(cv,it,x,y):
    """原点为舟底中心，载样堆按弧形包络铺出。"""
    p=Pen(cv,x,y,z=3.7)
    w=it.get("W",17)
    if type(w) not in (int,float) or not math.isfinite(w) or not 3.8 < w <= 150:
        raise ValueError("瓷舟半宽 W 应大于 3.8，且不超过 150")
    p.shape([(-w,3),(-w+3.8,0),(w-3.8,0),(w,3)],lw=.52)
    if it.get("solid",True):
        clip=p.shape([(-w+3,3),(-w+3,10),(w-3,10),(w-3,3)],fill=None,lw=0)
        p.dots(clip,(-w+3,3,w-3,9.3),r=.59,dz=.25,mound=True)
    return {"powder":p.port(0,5.4),"bottom":p.port(0,0,(0,-1))},w


def tube_furnace(cv,it,x,y):
    """原点在管身下缘。各炉段独立剖线，石英管腔贯通，瓷舟所在区可选。"""
    n=it.get("zones",2)
    if type(n) is not int or not 1<=n<=3: raise ValueError("管式炉 zones 取整数 1、2 或 3")
    width,space=it.get("zone_width",43.4),it.get("space",6.5)
    if not 26<=width<=120 or not 3<=space<=40:
        raise ValueError("单个炉段的宽度 zone_width 取 26 至 120，段间距 space 取 3 至 40")
    half=(n*width+(n-1)*space)*.5
    h=9.55
    p=Pen(cv,x,y+h)
    names=it.get("zone_labels",[])
    if names is True: names=["管式炉"+i for i in "ⅠⅡⅢ"[:n]]
    if names and (not isinstance(names,list) or len(names)!=n):
        raise ValueError("zone_labels 须与炉段数相同，或写 true 自动标 Ⅰ、Ⅱ、Ⅲ")
    loc=it.get("boat",1)
    if loc is not False and (type(loc) is not int or not 1<=loc<=n):
        raise ValueError(f"瓷舟 boat 的区号从 1 到 {n}，不画瓷舟请写 false")
    if not loc and it.get("solid"): raise ValueError("未放瓷舟不能指定舟内样品，请设置 boat")
    ports={"bottom":p.port(0,-h,(0,-1))}
    for j in range(n):
        a=-half+(width+space)*j
        b=a+width
        t=(a+b)/2
        for s in (-1,1):
            p.hatch([(a,s*h),(b,s*h),(b,s*28.2),(a,s*28.2)],step=2.65,lw=.27,edge=.54,dz=-.16)
        ports["zone"+str(j+1)]=p.port(t,28.2)
        if names and names[j]:
            p.line([(t,22.4),(t,33.9)],lw=.46,dz=.2)
            cv.text(x+t,y+h+35.6,names[j],9.0,va="bottom")
        if j+1==loc:
            w=min(19,.44*width)
            pr,_=boat(cv,{"W":w,"solid":it.get("solid",True)},x+t,y+.94)
            ports.update(boat=pr["bottom"],powder=pr["powder"])
    for s in (-1,1):
        p.line([(-half-8,s*h),(half+8,s*h)])
        a=s*(half+6.8)
        p.rubber([(a,-h+.4),(a,h-.4),(a+s*6.6,h-.4),(a+s*6.6,-h+.4)],step=1.16,edge=.55)
        p.rubber([(s*half,-h),(s*half,h),(s*(half+4.6),h),(s*(half+4.6),-h)],
                step=1.16,edge=.56,dz=.18)
        # 玻管插入端有端面，外接段从塞子外缘起。
        p.shape([(s*(half-4.6),-1.68),(s*half,-1.68),(s*half,1.68),(s*(half-4.6),1.68)],dz=.28,lw=.46)
        p.tube([(s*(half+4.6),0),(s*(half+17.7),0)],dz=.32)
        ports["left" if s<0 else "right"]=p.port(s*(half+17.7),0,(s,0))
    return ports,half+17.7


def hard_tube(cv,it,x,y):
    length=it.get("L",92)
    if length<40: raise ValueError("硬质管长度 L 至少 40 磅")
    if it.get("furnace"):
        n=it.get("zones",1)
        if "L" in it and type(n) is int and n>0 and "zone_width" not in it:
            it["zone_width"]=(length-24-(n-1)*6.5)/n
        it.setdefault("zones",1)
        return tube_furnace(cv,it,x,y)
    p=Pen(cv,x,y+7.5)
    a=length/2
    for s in (-1,1):
        p.line([(-a,s*7.5),(a,s*7.5)])
        p.rubber([(s*(a-4),-6.9),(s*(a-4),6.9),(s*(a+5),8.1),(s*(a+5),-8.1)],step=1.7)
        p.tube([(s*(a-9),0),(s*(a+15),0)])
    ports={"left":p.port(-a-15,0,(-1,0)), "right":p.port(a+15,0,(1,0)), "bottom":p.port(0,-7.5,(0,-1))}
    if it.get("solid",True):
        pr,_=boat(cv,{"W":min(16,a-10)},x,y+.8)
        ports.update(boat=pr["bottom"],powder=pr["powder"])
    return ports,a+15


def tee(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("angle",0))
    u=TUBE/2
    length=it.get("L",24)
    p.line([(-12,-u),(12,-u)])
    for s in (-1,1):
        p.line([(s*12,u),(s*u,u),(s*u,length)])
    if it.get("text"):
        a,b,c=(p.g((0,length+v)) for v in (3,14,19))
        cv.arrow(b,a,style="->",lw=.68,ms=5.3)
        cv.text(*c,it["text"],9.4)
    return {"left":p.port(-12,0,(-1,0)), "right":p.port(12,0,(1,0)), "branch":p.port(0,length)},12


def tap(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("angle",0))
    p.tube([(-14,0),(14,0)],dz=0)
    p.shape([(-11.8,-2.15),(-11.8,2.15),(11.8,2.15),(11.8,-2.15)],dz=.08)
    for s in (-1,1):
        p.line([(1.2*s,2.2),(1.2*s,5.1)],lw=.44,dz=.12)
    p.shape([(-2.6,5.1),(-2.6,10.7),(2.6,10.7),(2.6,5.1)],dz=.1)
    p.line([(0,10.6),(0,-4.3)],lw=.49,dz=.15)
    p.circle((0,-5.5),1.48,lw=.49,dz=.16)
    return {"left":p.port(-14,0,(-1,0)), "right":p.port(14,0,(1,0))},14


def adapter(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("_ang",it.get("angle",0)),z=4.3)
    h=it.get("L",6)
    p.shape([(-4.45,0),(-3.05,-7.6),(3.05,-7.6),(4.45,0)],dz=.2)
    p.rim(0,0,4.8,1.46,.26)
    p.tube([(0,-10.5),(0,h)],dz=.4)
    return {"end":p.port(0,h)},5


def setup_train(s):
    """管式炉图示。各标签均由命题者指定，节点可被附加 notes 引用。"""
    n=s.get("温区",2)
    if type(n) is not int or not 1<=n<=3: raise ValueError("温区只能取 1、2 或 3")
    names=s.get("区名",True)
    label=s.get("标药品",True)
    loc=s.get("舟位",1)
    liquids,solid,wash,feed,sample,tail=[s.get(k) for k in ("液体","固体","洗气液","通入","样品","吸收液")]
    if loc is False and sample: raise ValueError("不画瓷舟时请去掉样品标注")
    fx,fy=43.5,43.8
    y=81.35
    zone=(43.4*n+(n-1)*6.5)
    start=208.0
    mid=start+17.7+zone/2
    end=mid+zone/2+17.7
    I=[
        dict(kind="stand",id="support",x=13.5,H=134,base=57,clamps=[[41.9,28],[80.6,17.5]]),
        dict(kind="burner",id="lamp",x=42.9,y=4.5,size=.868),
        dict(kind="gauze",id="mesh",x=43,y=fy,W=13.3),
        dict(kind="round_flask",id="flask",x=fx,y=fy,R=17.35,necks=3,neck=15.4,nw=4.45,side_neck=15.6,
             spread=29.5,liquid=.315,solid=True,rows=False,plug=["left"]),
        dict(kind="sep_funnel",id="drop",on="flask.top",pressure=True,stem=10,H=55,W=8.0,liquid=.72),
        dict(kind="adapter",id="outlet",on="flask.right",L=5),
        dict(kind="gas_bottle",id="wash",x=139,y=2,W=16,H=39,liquid=.68),
        dict(kind="tap",id="tap",x=165,y=y),
        dict(kind="tee",id="tee",x=193,y=y,L=25.4,text=feed),
        dict(kind="tube_furnace",id="oven",x=mid,y=y-9.55,zones=n,zone_labels=names,
             boat=loc,solid=loc is not False),
        dict(kind="beaker",id="sink",x=end+40,y=2,W=19.9,H=59.1,liquid=.48,funnel=True,extension=9.5),
    ]
    T=[{"from":"outlet.end","to":"wash.in","h":115.4,"sleeve":[[1,.70,21.8]]},
       ["wash.out","tap.left"],["tap.right","tee.left"],["tee.right","oven.left"],
       {"from":"oven.right","to":"sink.in","sleeve":[[0,.47,23.5]]}]
    N=[]
    if label:
        for pos,txt,to in [("drop.liquid",liquids,[27,10]),("flask.powder",solid,[23,8]),
                           ("wash.liquid",wash,[14,11]),("sink.liquid",tail,[-15,13])]:
            if txt: N.append(dict(at=pos,text=txt,to=to,size=8.9))
        if sample:
            if loc==1: N.append(dict(at="oven.boat",text=sample,off=[-16,0],to=[-10,-14],size=8.9))
            else: N.append(dict(at="oven.boat",text=sample,off=[-3,0],to=[-10,-30],size=8.9))
    return I,T,N
