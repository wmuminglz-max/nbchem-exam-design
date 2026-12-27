"""磨口接头、支管、气体与水路附件。坐标原点取在下接口或三通中心。"""
from .labpen import Pen
from .labbench import barb
from .labseparate import socket,joint


def fork(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("angle",0))
    if it.get("switch"):
        p.tube([(-21,0),(21,0)],dz=.1)
        p.tube([(0,0),(0,17)],dz=.11)
        p.circle((0,0),5.61,dz=.27)
        p.circle((0,0),4.26,dz=.35)
        p.line([(-4.05,0),(0,0),(0,4.05)],lw=1.18,dz=.5)
        p.rim(0,-6.52,6.5,1.86,.38)
        return {"left":p.port(-21,0,(-1,0)),"right":p.port(21,0,(1,0)),"top":p.port(0,17)},22
    w=1.61
    for s in (-1,1):
        p.stroke([(s*w,-23),(s*w,-2),(s*w,.8,s*3.4,2.34),(s*19.24,18.18)])
        p.stroke([(0,3.67),(s*17.12,20.49)])
    return {"bottom":p.port(0,-23,(0,-1)),"left":p.port(-18.18,19.33,(-.707,.707)),
            "right":p.port(18.18,19.33,(.707,.707))},20


def glass_head(cv,it,x,y):
    ang=it.get("_ang",it.get("angle",0))
    p=Pen(cv,x,y,ang=ang,z=4.1)
    typ=it.get("style","distill")
    if typ not in ("claisen","distill","thermo","reducer","inlet","sealed"):
        raise ValueError("玻璃接头类型有 claisen、distill、thermo、reducer、inlet、sealed")
    joint(p,0)
    ports={"bottom":p.port(0,-8,(0,-1))}
    if typ=="sealed":
        p.path([(-2.7,.6),(-3.27,5.2),(-7.9,6.02,-7.62,9.33,-4,9.7),
                (4,9.7),(7.62,9.33,7.9,6.02,3.27,5.2),(2.7,.6)])
        return ports,8
    if typ=="inlet":
        p.tube([(0,-31),(0,19),(14,19)],dz=.32)
        ports["in"]=barb(p,13.9,19,dz=.44)
        ports["tip"]=p.port(0,-31,(0,-1))
        return ports,23
    if typ=="thermo":
        p.shape([(-3.12,.1),(-3.12,10.4),(-5.36,13),(-5.36,20),
                 (5.36,20),(5.36,13),(3.12,10.4),(3.12,.1)],dz=.21)
        for j in range(3):p.rim(0,14.5+1.93*j,5.5,1.06,.29)
        p.shape([(-6,19),(-6,25),(6,25),(6,19)],dz=.34)
        for j in range(-5,6):p.line([(j,19),(j,25)],lw=.32,dz=.41)
        p.rim(0,25.67,4.44,1.41,.41)
        ports["top"]=p.port(0,25.67)
        return ports,7
    if typ=="reducer":
        for s in (-1,1):p.stroke([(s*3.51,.2),(s*3.51,6),(s*3.51,9,s*7.01,8,s*7.01,13)])
        socket(p,22,7.98)
        ports["top"]=p.port(0,22)
        return ports,9
    for s in (-1,1):p.line([(s*3.56,.53),(s*3.56,34)],lw=.63)
    socket(p,43,5.42)
    ports["top"]=p.port(0,43)
    if typ=="claisen":
        p.tube([(3.52,9.4),(21.12,19.4),(21.12,34)],w=6.61,dz=.15,radius=4.21)
        a=Pen(cv,*p.g((21.12,34)),ang=ang,z=4.3)
        socket(a,9,5.44)
        ports["side"]=a.port(0,9)
        return ports,28
    a=Pen(cv,*p.g((3.45,26.47)),ang=ang-110,z=4.63)
    a.tube([(0,0),(0,22.5)],w=5.6,dz=.08)
    socket(a,31.5,w=5.23)
    ports["arm"]=a.port(0,31.5)
    return ports,37


def drying_arm(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("angle",0),z=4.25)
    bent=it.get("bent",False)
    if bent:
        p.tube([(0,-3.2),(0,15),(16,15)],w=3.6,dz=.13,radius=5.3)
        joint(p,0)
    else:p.tube([(-4,15),(16,15)],w=3.6,dz=.13)
    clip=p.path([(60,23),(18,23),(14.55,23,14,16.78),(14,13.22),
                 (14,8.84,16.61,7,19,7),(60,7)])
    p.dots(clip,(20,7.28,54,22.69),r=.94,dz=.1)
    for u in (17.5,55.65):p.hatch([(u,8.1),(u,21.91),(u+2.12,21.91),(u+2.12,8.1)],step=1.53,dz=.23)
    q=Pen(cv,*p.g((60,15)),ang=it.get("angle",0)-90,z=4.52)
    q.rim(0,0,8.34)
    if not bent:
        q.stopper(0,8,8.23)
        q.tube([(0,-1.86),(0,13)],w=3.6)
    return {"left":p.port(0,-8,(0,-1)) if bent else p.port(-4,15,(-1,0)),
            "right":p.port(60 if bent else 73,15,(1,0)),"bed":p.port(32,16)},74


def aspirator(cv,it,x,y):
    p=Pen(cv,x,y)
    p.path([(-3.57,62),(-3.57,50),(-9,49,-9,44),(-9,31),(-9,27,-4.2,25,-4.2,21),
            (-4.2,0),(4.2,0),(4.2,21),(4.2,25,9,27,9,31),(9,44),(9,49,3.57,50,3.57,50),
            (3.57,62)])
    for s in (-1,1):
        p.stroke([(s*2.43,62),(s*2.43,48),(s*.65,37)],lw=.53,dz=.22)
        p.stroke([(s*3.11,0),(s*1.05,26),(s*3.51,32)],lw=.53,dz=.22)
    p.tube([(8.74,36.48),(18,36.48)],dz=.33)
    p.rim(0,62,4.74,1.65)
    for j in range(3):p.rim(0,57-j*2.53,3.8,1.02)
    return dict(inlet=p.port(0,62),out=p.port(0,0,(0,-1)),side=barb(p,18,36.48)),27


def balloon(cv,it,x,y):
    p=Pen(cv,x,y,it.get("_ang",it.get("angle",0)))
    p.path([(-2.61,0),(-2.61,4.5),(-3.28,11,-17.24,17.1,-17.24,31.76),
            (-17.24,55.27,17.24,55.27,17.24,31.76),
            (17.24,17.1,3.28,11,2.61,4.5),(2.61,0)])
    p.rim(0,0,3.1,1.81)
    p.stroke([(-14.35,35),(-14.1,40,-10.46,44,-7.56,44.65)],lw=.42,dz=.1)
    return {"mouth":p.port(0,0,(0,-1))},18


def sintered(cv,it,x,y):
    p=Pen(cv,x,y,z=4.12)
    p.path([(-15,57),(-15,30),(-15,26.6,-12,25.62),(-2.3,21.2),(-2.3,1),
            (2.3,2.43),(2.3,21.2),(12,25.62),(15,26.6,15,30),(15,57)])
    p.rim(0,57,16)
    matrix=p.shape([(-14.82,30),(-14.82,35),(14.82,35),(14.82,30)],lw=.47,dz=.24)
    p.dots(matrix,(-14.8,30,14.8,35),r=.62,dz=.32)
    return dict(top=p.port(0,57),plate=p.port(0,32.5),tip=p.port(0,1.7,(0,-1))),18


JOINTS={f.__name__:f for f in (fork,glass_head,drying_arm,aspirator,balloon,sintered)}
