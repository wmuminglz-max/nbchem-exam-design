"""支承、夹持、加热与称量。轮廓按试卷缩印比例绘制，握柄、拧紧件与活动关节分开。"""
import math
from .labpen import Pen
from .labbench import feet, knob
from .labmeasure import value


def link(p,a,b,width=2.6,dz=.1):
    p.line([a,b],lw=width+.98,dz=dz)
    p.line([a,b],lw=width,dz=dz+.01,color="white")


def lift(cv,it,x,y):
    p=Pen(cv,x,y,z=1.89)
    w=value(it,"W",30,16,50)
    h=value(it,"H",31,16,68)
    for v in (0,h-2.63):
        p.shape([(-w,v),(-w,v+2.63),(w,v+2.63),(w,v)])
        p.line([(-w,v+1.27),(w,v+1.27)],lw=.35,dz=.1)
    for i in range(2):
        a,b=(3.94,h/2) if i==0 else (h/2,h-3.94)
        for s in (1,-1):
            link(p,(s*(w-5),a),(-s*(w-5),b),1.85,.21 if s<0 else .1)
            p.circle((s*(w-5),a),1.32,dz=.31)
            p.circle((s*(w-5),b),1.32,dz=.31)
        p.circle((0,(a+b)/2),1.29,dz=.33)
    p.shape([(-w+6,h/2-.76),(w+4,h/2-.76),(w+4,h/2+.76),(-w+6,h/2+.76)],lw=.45,dz=.19)
    for j in range(3):
        u=w+3.9+1.14*j
        p.shape([(u,h/2-3.16),(u,h/2+3.16),(u+1.14,h/2+3.16),(u+1.14,h/2-3.16)],lw=.49)
    return {"top":p.port(0,h)},w+8


def tripod(cv,it,x,y):
    p=Pen(cv,x,y,z=1.84)
    w,h=22,it.get("H",48)
    if h<25:raise ValueError("三脚架高度 H 至少 25")
    for s in (1,-1):
        link(p,(s*(w-3.4),h-1.3),(s*(w+5.35),1),1.21)
        p.rim(s*(w+5.35),.61,1.94,1.1,.15)
    if it.get("back",True):link(p,(0,h-1.2),(0,5.4),1.14,.01)
    p.rim(0,h-1.2,w,2.4,.21)
    if it.get("mesh"):
        p.hatch([(-w-3,h),(-w-3,h+2.74),(w+3,h+2.74),(w+3,h)],step=1.55,dz=.33)
        h+=2.74
    return {"top":p.port(0,h)},w+7.6


def triangle(cv,it,x,y):
    p=Pen(cv,x,y)
    c=[(-21,0),(21,0),(0,35.5)]
    for i,(a,b) in enumerate(zip(c,c[1:]+c[:1])):
        angle=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
        d=math.dist(a,b)
        t=Pen(cv,x+a[0],y+a[1],angle)
        for e in (-.4,.4): t.line([(-4,e),(d+4,e)],lw=.35)
        t.shape([(4.58,-2.33),(4.58,2.33),(d-4.58,2.33),(d-4.58,-2.33)],dz=.3)
        for u in (5.99,d-5.99):t.line([(u,-2.2),(u,2.2)],lw=.37,dz=.45)
    return {"top":p.port(0,12)},27


def bunsen(cv,it,x,y):
    p=Pen(cv,x,y)
    p.path([(-16,0),(-15,3.4),(-14.2,4.65,-6.25,5.64,-5.36,10),
            (5.36,10),(6.25,5.64,14.2,4.65,15,3.4),(16,0),(-16,0)])
    p.line([(-15.6,2),(15.6,2)],lw=.44,dz=.06)
    p.shape([(-4.16,8),(-4.16,54),(4.16,54),(4.16,8)],dz=.14)
    p.rim(0,53.7,4.44,1.32,.31)
    p.rim(0,8.64,5.04,1.55,.27)
    p.shape([(-5.5,15),(-5.5,26),(5.5,26),(5.5,15)],dz=.25)
    p.rim(0,20.7,2.35,3.26,.35)
    p.line([(-5.5,24.65),(5.5,24.65)],lw=.32,dz=.42)
    p.line([(-5.5,16.5),(5.5,16.5)],lw=.32,dz=.42)
    p.tube([(4.07,11.85),(18,11.85)],dz=.31)
    from .labbench import barb
    inlet=barb(p,17.44,11.85,dz=.41)
    if it.get("lit"):
        p.path([(0,54.4),(-7.9,55.3,-1.8,70.1,0,80.3),(1.8,70.1,7.9,55.3,0,54.4)])
        p.path([(0,54.4),(-3.11,55.4,-1.4,60.8,0,66.8),(1.4,60.8,3.11,55.4,0,54.4)],dz=.2)
    return dict(inlet=inlet,top=p.port(0,54.43)),26.5


def bath_unit(cv,it,x,y):
    p=Pen(cv,x,y,z=2.1)
    w,h=36,35
    h=value(it,"H",h,25,70)
    sand=it.get("sand",False)
    feet(p,w,0)
    p.shape([(-w,0),(-w,h),(w,h),(w,0)])
    p.line([(-w,11.5),(w,11.5)],lw=.51,dz=.21)
    p.rim(0,h,w+1.6,1.64,.22)
    clip=p.path([(-w+2,h),(-w+2,17),(-w+2,14,-w+5,14),(w-5,14),
                 (w-2,14,w-2,17),(w-2,h)],dz=.28)
    if sand:p.dots(clip,(-w+2,14.5,w-2,h-4),r=.78,dz=.41)
    else:
        p.liquid(clip,y+14+(h-14)*it.get("liquid",.72),dz=.37)
        p.tube([(-29,16.6),(29,16.6)],w=2.25,dz=.49)
    p.shape([(-29,2.55),(-29,8.7),(-10,8.7),(-10,2.55)],dz=.26)
    if it.get("display"):cv.text(x-19.5,y+5.6,it["display"],4.8,fixed=True,over=True)
    for v in (7,13):
        p.circle((v,5.6),1.21,dz=.31)
    knob(p,25,5.6,3.2,.22)
    return {"top":p.port(0,h)},39


def pinch(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("angle",0))
    style=it.get("style","screw")
    if style=="screw":
        p.path([(-8,0),(-13,0,-13,22,-8,22),(9,22),(9,18.85),
                (-7,18.85),(-9.38,16.04,-9.38,5.4,-7,3.3),(9,3.3),(9,0),(-8,0)])
        p.shape([(-1.16,11),(-1.16,30),(1.16,30),(1.16,11)],dz=.14)
        p.rim(0,30.5,6.5,2,.23)
        for i in range(5):p.line([(-1.13,22.58+i*1.38),(1.13,23.44+i*1.38)],lw=.32,dz=.25)
        p.rim(0,10,6.48,2.13,.29)
        p.circle((0,6.06),2.77,dz=.24)
    elif style=="spring":
        p.stroke([(-8,0),(11,0),(16,.18,16,7.82,11,8),(-11,8),(-15.5,8,-15.5,3,-11,3),
                  (10,3),(15,3,15,19,8,25),(3,30,-2,29,-5,25),(-10,19,-14,12,-12,5)],lw=1.34)
        p.circle((1.4,21),3.47,lw=1.05)
        p.rim(-7.3,11,6,1.85,.31)
        p.rim(8,11,6,1.85,.31)
    else:raise ValueError("止水夹 style 选 screw 或 spring")
    return {},17


def clamp(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("angle",0))
    p.rim(-16,0,18.45,2.2)
    p.shape([(-5,-2),(-5,2),(4,2),(4,-2)],dz=.2)
    for s in (-1,1):
        p.path([(0,0),(16,s*6),(17,s*8,23,s*9,26,s*6),(28,s*7.72),
                (25,s*11.8,18,s*11.81,14.21,s*8),(0,s*2),(0,0)],dz=.31)
        p.rim(23,s*8.7,3.86,1.67,.45)
    p.circle((1,0),1.44,dz=.38)
    p.shape([(9.2,-7.4),(9.2,11),(10.6,11),(10.6,-7.4)],lw=.43,dz=.56)
    p.rim(9.9,11.52,3.42,1.6,.71)
    return dict(grip=p.port(22,0,(1,0))),36


def tongs(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("angle",-26))
    for s in (-1,1):
        p.stroke([(-33,6*s),(-41,1*s,-53,3*s,-52,9*s),
                  (-51,16*s,-37,14*s,-33,6*s),(-31,2*s),(-23,1*s),(0,0),
                  (14,-7.5*s),(19,-14*s,31,-13*s,36,-6*s),(42,-9.6*s)],lw=1.58)
        p.stroke([(27,-11.76*s),(32,-10.93*s,36,-6*s)],lw=2.44)
    p.circle((0,0),2.3,lw=.65,dz=.21)
    p.line([(-.81,-.83),(.81,.83)],lw=.45,dz=.28)
    return {},54


def forceps(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("angle",-35))
    p.path([(-30,0),(-30,1.7),(-24,2.25),(-14,2.25),(16,6.15),(34,2.73),
            (16,3.95),(-22,0), (16,-3.95),(34,-2.73),(16,-6.15),(-14,-2.25),(-24,-2.25),
            (-30,-1.7),(-30,0)])
    for u in range(-3,8,2):
        for s in (-1,1):p.line([(u,s*(1.9+.126*u)),(u,s*(3.54+.126*u))],lw=.32,dz=.1)
    return {},34


def spoon(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("angle",-34))
    p.path([(-27,1.85),(-34,7.8,-48,7.9,-48,0),(-48,-7.9,-34,-7.8,-27,-1.85),
            (28,-1.85),(32,-4.86,41,-4.85,41,0),(41,4.85,32,4.86,28,1.85),(-27,1.85)])
    p.stroke([(-29,0),(-39,9,-53,0,-42,-4.16),(-37,-5.36,-32,-2.5,-29,0)],lw=.38,dz=.12)
    p.stroke([(30,0),(36,-4.2,40,-2.15,39.54,.6),(39,3.7,34,3.32,30,0)],lw=.4,dz=.12)
    return {},46


def brush(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("angle",-32))
    p.circle((-37,0),3.26,lw=.74)
    p.line([(-33.74,0),(39,0)],lw=1.22)
    for i in range(28):
        a=9+i*1.09
        b=7.16 if i<22 else math.sqrt(7.16**2-(i-22)**2)
        p.line([(a-1.06,-b),(a+1,b)],lw=.44,dz=.18)
    for j in range(-3,4):
        p.line([(36,0),(36+6*math.cos(j*.32),6*math.sin(j*.32))],lw=.37)
    return {},42


def balance(cv,it,x,y):
    p=Pen(cv,x,y)
    feet(p,34)
    p.shape([(-34,0),(-34,15),(34,15),(34,0)])
    p.shape([(-34,15),(-31,22),(31,22),(34,15)],dz=.1)
    p.rim(0,23.4,25.5,2.8,.15)
    p.shape([(-28.5,3),(-28.5,12.5),(-.42,12.5),(-.42,3)],dz=.18)
    if it.get("display"):cv.text(x-14.5,y+7.64,it["display"],6.38,over=True,fixed=True)
    for j in range(3):
        p.circle((8+8.42*j,7.8),2.61,dz=.24)
    if it.get("hood"):
        p.shape([(-31,22),(-31,78),(31,78),(31,22)],fill=None)
        for s in (-1,1):
            p.line([(s*28,24.8),(s*28,76)],lw=.46,dz=.25)
            p.rim(s*28,52,.71,7.3,.4)
        p.rim(0,78,31.6,2.35,.38)
    return dict(top=p.port(0,24.8)),35


def beam_balance(cv,it,x,y):
    p=Pen(cv,x,y)
    p.shape([(-28,0),(-25,5),(25,5),(28,0)])
    p.shape([(-12,5),(-5,17),(5,17),(12,5)])
    p.shape([(-42,16),(-42,20),(42,20),(42,16)],dz=.27)
    p.shape([(-11,27),(-11,35),(11,35),(11,27)],dz=.07)
    for i in range(-6,7):p.line([(i*1.43,34),(i*1.43,30.4 if i%3==0 else 32.2)],lw=.4,dz=.16)
    p.shape([(-1.28,18),(0,33),(1.28,18)],fill="k",lw=.2,dz=.36)
    p.circle((0,18),1.74,dz=.43)
    for s in (-1,1):
        p.shape([(s*33,12),(s*33,31),(s*37,31),(s*37,12)],dz=.41)
        p.shape([(s*30,30.5),(s*30,33.7),(s*40,33.7),(s*40,30.5)],dz=.48)
        q=Pen(cv,x+s*35,y)
        q.path([(-17.6,39),(-16.42,32,16.42,32,17.6,39),(-17.6,39)],dz=.56)
        q.rim(0,39,17.52,1.2,.62)
        p.shape([(s*41.4,17.25),(s*47,17.25),(s*47,18.84),(s*41.4,18.84)],dz=.34)
        for j in range(3):p.line([(s*(43+j),15.1),(s*(43+j),20.25)],lw=.9,dz=.49)
    for k in range(31):
        tick=k*.89+3.2
        p.line([(tick,19.91),(tick,17.6 if k%5==0 else 18.76)],lw=.42,dz=.6)
    p.shape([(4,15.2),(4,20.64),(7,20.64),(7,15.2)],dz=.74)
    return dict(left=p.port(-35,39.6),right=p.port(35,39.6)),54


OUTFIT={f.__name__:f for f in (lift,tripod,triangle,bunsen,bath_unit,pinch,
        clamp,tongs,forceps,spoon,brush,balance,beam_balance)}
