"""实验台线稿。接管、筛板、夹具和加热器可在单件与成套图中共用。"""
import math
from .labpen import Pen,TUBE
from .labglass import neck_ports
from .labmeasure import value


def barb(p,x,y,direction=1,dz=.42,n=3,pitch=2.85):
    """软管接口上的止滑节。"""
    for i in range(n):
        a=x+direction*i*pitch
        b=a+direction*pitch
        p.shape([(a,y-2.18),(b,y-1.50),(b,y+1.50),(a,y+2.18)],lw=.52,dz=dz)
    return p.port(x+direction*n*pitch,y,(direction,0))


def conical_flask(cv,it,x,y):
    p=Pen(cv,x,y)
    w,h=it.get("W",25),it.get("H",46)
    neck=it.get("nw",10 if len(it.get("tubes",{}))>1 else 8)
    arm=it.get("side_arm",False)
    if w<neck+5 or neck<3 or h<19:raise ValueError("锥形瓶颈 nw 至少为 3，W 至少比 nw 大 5，H 至少为 19")
    t=h+11
    clip=p.path([(-neck-.55,t),(-neck,t-3),(-neck,h+1),(-neck,h-3,-neck-.33,h-4,-neck-1.8,h-7.7),
                 (-w+.94,7.8),(-w-1,2.62,-w+.3,0,-w+5,0),
                 (w-5,0),(w-.3,0,w+1,2.62,w-.94,7.8),
                 (neck+1.8,h-7.7),(neck+.33,h-4,neck,h-3,neck,h+1),(neck,t-3),(neck+.55,t)])
    p.rim(0,t,neck+.94,1.34)
    p.stroke([(-w+1.4,1.6),(-w+2.9,1.1,-w+5.6,1.2),
              (w-5.6,1.2),(w-2.9,1.1,w-1.4,1.6)],lw=.37,dz=.19)
    ports={"top":p.port(0,t)}
    if arm:
        # 加厚瓶壁与支管平滑相交，上端留出承接布氏漏斗的空间。
        a=h+1.3
        for s in (-1,1):
            p.stroke([(s*(neck+2.5),h-13),(s*(w-2.3),7.7),(s*w,2.6,s*(w-4.9),1.5)],lw=.4,dz=.17)
            p.stroke([(neck,a+s*4.2),(neck,a+s*2,neck+1.5,a+s*1.53,neck+3.5,a+s*1.53),
                      (neck+8.45,a+s*1.53)],dz=.32)
        p.line([(neck,a-2.41),(neck,a+2.44)],color="white",lw=.82,dz=.27)
        ports["arm"]=barb(p,neck+8.45,a)
    lv=it.get("liquid",0)
    if lv:
        p.liquid(clip,y+lv*h,rows=it.get("rows",True))
        ports["surface"]=p.port(0,h*lv)
        ports["liquid"]=p.port(w*.41,h*lv*.53)
    if it.get("solid"):
        p.dots(clip,(-.75*w,1.5,.75*w,9),r=.84,mound=True)
        ports["powder"]=p.port(0,5)
    if it.get("scale",False):
        for k in range(7):
            v=8+k*(h-19)/6
            u=w-2-(w-neck-2)*(v-7.8)/(h-15.5)
            p.line([(u-2.3-(k%2==0)*3,v),(u,v)],lw=.38,dz=.18)
    if it.get("stir"):p.rim(0,3.1,5,2.2,.24)
    neck_ports(p,it,t,neck,6,h-3,ports)
    return ports,max(w,neck+17.1 if arm else w)


def buchner(cv,it,x,y):
    p=Pen(cv,x,y,z=4)
    r=value(it,"W",18,10,38)
    t=value(it,"H",40,32,62)
    joint=it.get("joint",True)
    if joint:
        p.stopper(0,8,8,dz=.12)
        p.rim(0,4.3,9,1.23,.19)
    # 连续侧壁、支承滤纸的多孔筛板、斜切管口。
    clip=p.path([(-r,t),(-r,23.5),(-r,21.9,-r+1.5,21.01),(-4.58,12.18),
                 (-3.34,11.45,-3.34,9.14),(-3.34,-19.5),(3.34,-16.5),(3.34,9.14),
                 (3.34,11.45,4.58,12.18),(r-1.5,21.01),(r,21.9,r,23.5),(r,t)],dz=.22)
    p.rim(0,t,r+1.2,1.65,.29)
    for s in (-1,1):
        p.stroke([(s*(r-1.05),t-.85),(s*(r-1.05),23.2),(s*3.65,13.3),
                  (s*2.33,12.2,s*2.33,10.1),(s*2.33,-17.85+s*1.08)],lw=.36,dz=.3)
    p.shape([(-r+1.1,23.1),(r-1.1,23.1),(r-1.1,25.02),(-r+1.1,25.02)],lw=.44,dz=.3)
    n=int((r-2)/1.63)
    for i in range(-n,n+1):
        u=i*(r-2.9)/n
        p.shape([(u-.5,23.07),(u+.5,23.07),(u+.5,25.09),(u-.5,25.09)],lw=0,dz=.35)
        for s in (-1,1): p.line([(u+s*.5,23.12),(u+s*.5,25)],lw=.32,dz=.4)
    cake=it.get("cake",False)
    if it.get("paper",cake):p.line([(-r+1.38,25.68),(r-1.38,25.68)],lw=.68,dz=.5)
    if cake:
        a=r-1.55
        dust=p.path([(-a,26.2),(-a,29.75),(-a*.7,31.2,-a*.41,29.1,0,30.38),
                     (a*.45,31.79,a*.53,29.64,a,30.3),(a,26.2)],lw=.4,dz=.42)
        p.dots(dust,(-a,26.15,a,31.4),r=.61,dz=.5)
    return dict(top=p.port(0,t),tip=p.port(0,-18,(0,-1)),plate=p.port(r*.36,24),
                cake=p.port(r*.47,28.3)),r+2


def knob(p,x,y,r,dz=.2):
    p.circle((x,y),r+.83,lw=.38,dz=dz)
    p.circle((x,y),r,lw=.59,dz=dz+.01)
    p.line([(x-.74*r,y+.62*r),(x-.32*r,y+.27*r)],lw=.72,dz=dz+.08)


def feet(p,w,z=.1):
    for s in (-1,1):
        p.shape([(s*(w-10),0),(s*(w-9),-2),(s*(w-3),-2),(s*(w-2),0)],lw=.49,dz=z)


def stirrer(cv,it,x,y):
    p=Pen(cv,x,y,z=2.4)
    feet(p,29)
    p.path([(-31,0),(-30,9.8),(-29.75,11.5,-28.1,11.5),(28.1,11.5),
            (29.75,11.5,30,9.8),(31,0),(-31,0)])
    p.shape([(-23.2,11.5),(-23.2,13.7),(23.2,13.7),(23.2,11.5)])
    p.rim(0,14.85,26.6,2.3)
    for a in (-18.1,18.1):
        knob(p,a,5.6,3.08)
        for deg in range(22,166,28):
            b=math.radians(deg)
            p.line([(a+j*math.cos(b),5.6+j*math.sin(b)) for j in (4.51,5.2)],lw=.37,dz=.17)
    p.shape([(-7,3.21),(-7,8.62),(4.18,8.62),(4.18,3.21)],lw=.54,dz=.28)
    p.circle((8,5.66),1.27,dz=.31)
    p.line([(-30.5,1.34),(30.5,1.34)],lw=.37,dz=.14)
    return {"top":p.port(0,16)},31


def mantle(cv,it,x,y):
    p=Pen(cv,x,y,z=2.36)
    r=value(it,"R",26,12,48)
    w=r+6
    h=r+2
    p.path([(-w,h),(-w+2.1,7.4),(-w+2.6,.6,-w+8,0), (w-8,0),(w-2.6,.6,w-2.1,7.4),
            (w,h),(-w,h)])
    # 衬层按烧瓶球腹半径作圆弧，剖线裁剪到保温层内。
    outer=[(r*math.cos(math.pi*j/42),h-r*math.sin(math.pi*j/42)) for j in range(43)]
    undo=[((r+3.45)*math.cos(math.pi*j/42),h-(r+1.76)*math.sin(math.pi*j/42)) for j in range(42,-1,-1)]
    p.shape(outer+[(r+1,h+.72)],lw=0,dz=.17)
    p.line([(-r,h),(r,h)],color="white",lw=1.06,dz=.18)
    p.hatch(outer+undo,step=1.95,edge=.51,lw=.3,dz=.19)
    for s in (-1,1):p.rim(s*(r+3.25),h,3.24,1.45,.24)
    p.shape([(-w+4,0),(-w+4,-9.8),(w-4,-9.8),(w-4,0)],dz=.18)
    p.shape([(-w+8,-6.8),(-w+8,-3),(-w+15,-3),(-w+15,-6.8)],dz=.22)
    knob(p,w-10,-4.8,2.48,.3)
    p.circle((w-17,-4.7),.87,fill="k",dz=.3)
    return {"top":p.port(0,h)},w+1


def crucible(cv,it,x,y):
    p=Pen(cv,x,y)
    clip=p.path([(-14.52,24),(-12.2,12.6,-10,2.03,-6.3,.41),(-4.87,-.13,4.87,-.13,6.3,.41),
                 (10,2.03,12.2,12.6,14.52,24)])
    p.rim(0,24,15.32,1.3)
    p.stroke([(-13.4,23.5),(-8.7,.58,-6,1.37),(6,1.37),(8.7,.58,13.4,23.5)],lw=.36,dz=.11)
    if it.get("solid",True):p.dots(clip,(-10.2,1.56,10.2,8.82),r=.86,mound=True)
    if it.get("lid",True):
        p.path([(-15.4,24.9),(-14.81,27.42,-8.4,29.72,-2.6,29.76),(2.6,29.76),
                (8.4,29.72,14.81,27.42,15.4,24.9),(-15.4,24.9)],dz=.39)
        p.path([(-2.38,29.77),(-1.64,31),(-3.8,32.67,-2.1,33.1),
                (2.1,33.1),(3.8,32.67,1.64,31),(2.38,29.77),(-2.38,29.77)],dz=.46)
    return dict(top=p.port(0,33.1)),16


def dish(cv,it,x,y):
    p=Pen(cv,x,y)
    clip=p.path([(-26.1,21.3),(-22.55,21.5,-21.1,20),(-19.23,-6.3,19.4,-6.3,22,20.4),
                 (22.91,21.48),(19.61,21.48),(-19,21.48),(-26.1,21.3)])
    p.stroke([(-20.08,19.87),(-17.72,-4.12,17.72,-4.12,20.83,20.32)],lw=.35,dz=.36)
    if it.get("liquid",.56):p.liquid(clip,y+20*it.get("liquid",.56))
    return dict(top=p.port(0,21)),27


def receiver(cv,it,x,y):
    """牛角管上口在冷凝管出液端，末端垂直，磨口锥体与管腔分别绘制。"""
    angle=value(it,"angle",-20,-50,0)
    leg=value(it,"leg",29,24,76)
    p=Pen(cv,x,y,z=5.2)
    q=Pen(cv,x,y,ang=angle,z=5.3)
    m=15*math.tan(math.radians(angle))
    p.tube([(0,0),(15,m),(15,-leg+6.6)],w=5.1,dz=.02,radius=7.9)
    q.shape([(-.36,-4.7),(10.6,-3.52),(13.4,-2.61),(13.4,2.61),
             (10.6,3.52),(-.36,4.7)],lw=.57,dz=.18)
    q.line([(-.36,-4.82),(-.36,4.82)],lw=.61,dz=.22)
    p.path([(12.45,-leg+7.65),(12.45,-leg+5.2),(13.62,-leg),
            (16.07,-leg+1.81),(17.55,-leg+5.2),(17.55,-leg+7.65)],dz=.45)
    if it.get("branch"):
        p.tube([(17.2,-leg+11.7),(26.8,-leg+11.7)],dz=.54)
        outlet=barb(p,26.8,-leg+11.7,dz=.78)
    ports={"tip":p.port(15,-leg,(0,-1)),"start":q.port(-.4,0,(-1,0))}
    if it.get("branch"):ports["side"]=outlet
    return ports,36 if it.get("branch") else 18


BENCH={f.__name__:f for f in (conical_flask,buchner,stirrer,mantle,crucible,dish,receiver)}
