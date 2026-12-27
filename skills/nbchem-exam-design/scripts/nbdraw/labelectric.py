"""电化学实物线稿。电极、瓷隔膜、接线柱、指针、盐桥与导线各有清楚的边界。"""
import math
from .labpen import Pen
from .labmeasure import value
from .labbench import knob,feet


def terminal(p,u,v):
    p.shape([(u-2.6,v),(u-2.6,v+1.53),(u+2.6,v+1.53),(u+2.6,v)],lw=.51,dz=.27)
    p.shape([(u-1,v+1.53),(u-1,v+5.97),(u+1,v+5.97),(u+1,v+1.53)],lw=.52,dz=.32)
    p.shape([(u-2.34,v+3.15),(u-2.34,v+6.68),(u+2.34,v+6.68),(u+2.34,v+3.15)],dz=.36)
    for j in (-1.15,0,1.15):
        p.line([(u+j,v+3.28),(u+j,v+6.53)],lw=.34,dz=.46)
    return p.port(u,v+6.68)


def electrode(cv,it,x,y):
    p=Pen(cv,x,y,z=4.16)
    w=value(it,"W",4.5,1.46,12)
    h=value(it,"H",52,14,128)
    typ=it.get("style","plate")
    if typ not in ("plate","rod","mesh"):raise ValueError("电极 style 选 plate、rod 或 mesh")
    if typ=="plate":
        p.shape([(-w,0),(-w,h),(w,h),(w,0)],lw=.69)
        p.shape([(w,0),(w+1.89,1.7),(w+1.89,h+1.7),(w,h)],lw=.46)
        p.shape([(-w,h),(-w+1.89,h+1.7),(w+1.89,h+1.7),(w,h)],lw=.46)
    elif typ=="mesh":
        p.hatch([(-w,0),(-w,h),(w,h),(w,0)],step=2.6,lw=.39)
        for i in range(1,int(h/2.1)):
            p.line([(-w,i*2.1),(w,i*2.1)],lw=.28,dz=.13)
    else:
        p.path([(-w,h),(-w,1),(-w,-.4,w,-.4,w,1),(w,h),(-w,h)])
        p.line([(-.59*w,1.2),(-.59*w,h-.42)],lw=.36,dz=.22)
        p.hatch([(0,1.06),(0,h),(w,h),(w,1.06)],step=1.58,lw=.31,edge=.39,dz=.1)
    p.shape([(-w-.96,h-6.36),(-w-.96,h-1.17),(w+1.06,h-1.17),
             (w+1.06,h-6.36)],dz=.38)
    p.circle((0,h-3.76),1.46,lw=.41,dz=.46)
    p.line([(-.74,h-4.52),(.74,h-3.04)],lw=.37,dz=.5)
    p.shape([(-1.25,h-1.22),(-1.25,h+5.22),(1.25,h+5.22),(1.25,h-1.22)],dz=.46)
    p.rim(0,h+5.64,1.81,.94,.64)
    return dict(contact=p.port(0,h+5.9),face=p.port(0,h*.63),bottom=p.port(0,0,(0,-1))),w+2.25


def salt_bridge(cv,it,x,y):
    p=Pen(cv,x,y,z=4.38)
    w=value(it,"W",28,14,84)
    h=value(it,"H",48,17,106)
    p.tube([(-w,0),(-w,h),(w,h),(w,0)],w=7.9,dz=.1,radius=11.3)
    for s in (-1,1):
        u=w*s
        p.hatch([(u-3.56,0),(u-3.56,4.53),(u+3.56,4.53),(u+3.56,0)],step=1.79,lw=.39,dz=.26)
        for v in range(10,int(h-8),6):
            p.line([(u-1.42,v),(u+1.42,v)],lw=.4,dz=.3)
    for j in range(int((w-9)/6)*2+1):
        a=(j-int((w-9)/6))*6.0
        p.line([(a-1.41,h),(a+1.41,h)],lw=.38,dz=.35)
    return dict(left=p.port(-w,0,(0,-1)),right=p.port(w,0,(0,-1)),
                top=p.port(0,h+3.9),gel=p.port(0,h)),w+4


def meter(cv,it,x,y):
    p=Pen(cv,x,y)
    w=27.6
    feet(p,w)
    p.path([(-w,0),(-w,36),(-w,39,-w+3,39),(w-3,39),(w,39,w,36),(w,0),(-w,0)])
    p.shape([(-24,7.4),(-24,35.66),(24,35.66),(24,7.4)],dz=.11)
    for i in range(31):
        t=math.radians(135-3*i)
        v=20.91 if i%5==0 else 22.78
        p.line([(r*math.cos(t),9.86+r*math.sin(t)) for r in (v,24.46)],lw=.47 if i%5==0 else .33,dz=.26)
    a=math.radians(90-value(it,"needle",0,-1,1)*45)
    p.line([(0,9.86),(23.77*math.cos(a),9.86+23.77*math.sin(a))],lw=.61,dz=.29)
    p.circle((0,9.86),1.88,dz=.52)
    p.circle((0,3.51),1.91,dz=.28)
    p.line([(-.96,2.66),(.96,4.36)],lw=.45,dz=.44)
    symbol=it.get("symbol","G")
    if symbol:cv.text(x-17.7,y+13.29,symbol,7.36,over=True,fixed=True)
    return {"left":terminal(p,-18,39),"right":terminal(p,18,39)},28


def source(cv,it,x,y):
    p=Pen(cv,x,y)
    feet(p,34)
    p.shape([(-34,0),(-34,32),(34,32),(34,0)])
    p.shape([(-32,2),(-32,30),(32,30),(32,2)],dz=.1,lw=.37)
    p.shape([(-29,12),(-29,27),(1,27),(1,12)],dz=.18)
    if it.get("display"):cv.text(x-14,y+19.5,it["display"],7.26,over=True,fixed=True)
    knob(p,16,18,7.2,.28)
    for i in range(13):
        t=math.radians(i*20-30)
        p.line([(16+r*math.cos(t),18+r*math.sin(t)) for r in (9.28,10.94)],lw=.42,dz=.38)
    p.shape([(-29,4),(-29,8.7),(-21,8.7),(-21,4)],dz=.39)
    for u in (-12,-6):p.circle((u,6.5),1.18,dz=.27)
    ports={"left":terminal(p,-19,32),"right":terminal(p,19,32)}
    reverse=it.get("reverse",False)
    if it.get("polarity",True):
        for sign,xpos in zip(("−","+") if reverse else ("+","−"),(-12,12)):
            cv.text(x+xpos,y+36,sign,8.4,fixed=True,over=True)
    return ports,34


def membrane(cv,it,x,y):
    p=Pen(cv,x,y,z=4.03)
    h=value(it,"H",52,16,142)
    p.hatch([(-1.78,0),(-1.78,h),(1.78,h),(1.78,0)],step=2.6,lw=.36)
    p.rim(0,h,2.2,1.23,.39)
    return {"top":p.port(0,h),"center":p.port(0,h*.5)},3


def setup_electro(s,bridge):
    """图中导线与玻璃管分开，两个接线柱端点各接一根导线。"""
    left,right=s.get("左极"),s.get("右极")
    if bridge:
        I=[dict(kind="beaker",id=j,x=u,y=0,W=32,H=51,liquid=.71) for j,u in (("l",-46),("r",46))]
        I.append(dict(kind="salt_bridge",id="bridge",x=0,y=15,H=50,W=29))
        off=55
        instrument=dict(kind="meter",id="dev",x=0,y=82,needle=s.get("指针",0),symbol="G")
        labels=[(-67,14,s.get("左液")), (67,14,s.get("右液"))]
        dx=18
    else:
        I=[dict(kind="beaker",id="bath",x=0,y=0,W=53,H=50,liquid=.7)]
        if s.get("隔膜",True):I.append(dict(kind="membrane",id="m",x=0,y=.7,H=51))
        off=31
        instrument=dict(kind="source",id="dev",x=0,y=81,polarity=s.get("标极性",True),
                        reverse=s.get("左负",False),display=s.get("示数",""))
        labels=[(-42,13,s.get("左液")), (42,13,s.get("右液"))]
        dx=19
    for sign,name,key in ((-1,"e1","左极形状"),(1,"e2","右极形状")):
        I.append(dict(kind="electrode",id=name,x=sign*off,y=6.6,H=53,style=s.get(key,"plate")))
    I.append(instrument)
    T=[]
    for u,i,terminal_name in ((-1,"e1","left"),(1,"e2","right")):
        T.append(dict(wire=True,**{"from":i+".contact","to":"dev."+terminal_name},
                      via=([[u*off,143],[u*dx,143]] if bridge else [[u*off,72.5],[u*45,72.5],[u*45,133],[u*dx,133]])))
    N=[]
    for i,v,k in (("e1",left,-1),("e2",right,1)):
        if v:N.append(dict(at=i+".face",text=v,to=[k*33,20]))
    for a,b,c in labels:
        if c:N.append(dict(at=[a,b],text=c,to=[math.copysign(27,a),-2]))
    if bridge and s.get("盐桥"):
        N.append(dict(at="bridge.gel",text=s["盐桥"],to=[23,9]))
    if not bridge and s.get("膜名"):
        if not s.get("隔膜",True):raise ValueError("无隔膜时不能标膜名")
        N.append(dict(at="m.center",text=s["膜名"],to=[0,34]))
    return I,T,N


ELECTRIC={f.__name__:f for f in (electrode,salt_bridge,meter,source,membrane)}
