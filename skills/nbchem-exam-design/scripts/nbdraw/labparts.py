"""常用配件与独立仪器，外露接口均以命名端口返回。"""
import math
from .labpen import Pen,TUBE, smooth
from . import guard


def pipette(cv,it,x,y):
    p=Pen(cv,x,y,it.get("angle",0))
    bulk=it.get("bulb",True)
    w=1.86
    for j in (-1,1):
        q=[(j*.45,0),(j*w,10)]
        if bulk:
            q.extend([(j*w,35),(j*1.8,40,j*6.4,39,j*6.4,47),(j*6.4,61),
                      (j*6.4,68,j*1.8,68,j*w,73)])
        p.stroke(q+[(j*w,106)])
    p.rim(0,106,w+.08,.84)
    if bulk:
        p.line([(-w-.32,84),(w+.32,84)],lw=.77)
        if it.get("mL"):cv.text(*p.g((0,54)),str(it["mL"])+" mL",4.88,rotation=90+it.get("angle",0),fixed=True,over=True)
    else:
        for k in range(41):
            p.line([(-w if k%10==0 else -.6 if k%5==0 else .25,12+2.15*k),(w,12+2.15*k)],lw=.44)
    return dict(tip=p.port(0,0,(0,-1)),top=p.port(0,106)),7


def dropper(cv,it,x,y):
    p=Pen(cv,x,y,it.get("angle",0))
    p.shape([(-.55,0),(-2.15,10),(-2.15,46),(2.15,46),(2.15,10),(.55,0)],open_top=True)
    if it.get("liquid",.5):
        a=it.get("liquid",.5)*40
        p.line([(-1.87,a),(1.87,a)],lw=.51,dz=.11)
        for k in range(10,int(a)-2,4):p.line([(-.86,k),(.86,k)],lw=.34,dz=.11)
    p.path([(-2.4,46),(-2.3,50),(-5,54,-5,65,0,65),(5,65,5,54,2.3,50),(2.4,46),(-2.4,46)])
    p.rim(0,46,3.35)
    if it.get("drop"):
        p.path([(0,-2),(-1,-3,-2.3,-6,0,-6),(2.3,-6,1,-3,0,-2)])
    return dict(tip=p.port(0,0,(0,-1))),5


def long_funnel(cv,it,x,y):
    p=Pen(cv,x,y,it.get("_ang",it.get("angle",0)),z=4.6)
    st=it.get("stem",39)
    if it.get("joint"): p.stopper(0,5.5,7,dz=.08)
    for s in (-1,1):
        p.stroke([(s*1.8,-st),(s*1.8,17),(s*1.8,21,s*10,20,s*10,29),
                  (s*10,32,s*7,34,s*7,36),(s*11,42)],dz=.23)
    p.rim(0,42,11.3)
    return dict(tip=p.port(0,-st,(0,-1)),top=p.port(0,42)),12


def plain_funnel(cv,it,x,y):
    p=Pen(cv,x,y,it.get("angle",0))
    p.shape([(-21,60),(-1.75,26),(-1.75,0),(1.75,3),(1.75,26),(21,60)],open_top=True)
    p.rim(0,60,21.4,1.25)
    if it.get("paper"):
        p.shape([(-17.1,55),(0,26),(17.1,55)],fill=None,lw=.46)
        p.line([(0,26),(-7,55)],lw=.44)
    return dict(tip=p.port(0,1.5,(0,-1)),top=p.port(0,60)),22


def gas_jar(cv,it,x,y):
    p=Pen(cv,x,y)
    w,h=it.get("W",18),it.get("H",55)
    clip=p.path([(-w+3,h),(-w+3,h-6),(-w+3,h-7,-w,h-7,-w,h-10),
                 (-w,2),(-w,0,-w+2,0),(w-2,0),(w,0,w,2),
                 (w,h-10),(w,h-7,w-3,h-7,w-3,h-6),(w-3,h)])
    if it.get("liquid"): p.liquid(clip,y+h*it["liquid"])
    p.stroke([(-w+1.1,4),(-w+1.1,1.26,-w+3.5,1.26),(w-3.5,1.26),(w-1.1,1.26,w-1.1,4)],
             lw=.4,dz=.09)
    p.rim(0,h,w-2.3,1.46)
    if it.get("cover"): p.shape([(-w-2,h+1),(-w-2,h+2.8),(w+2,h+2.8),(w+2,h+1)],dz=.24)
    return dict(top=p.port(0,h)),w+2


def reagent_bottle(cv,it,x,y):
    p=Pen(cv,x,y)
    w,h=it.get("W",18),it.get("H",46)
    a=w*(.63 if it.get("wide") else .31)
    clip=p.path([(-a,h+10),(-a,h+4),(-a,h-2,-w,h+2,-w,h-4),(-w,3),
                 (-w,0,-w+3,0),(w-3,0),(w,0,w,3),(w,h-4),(w,h+2,a,h-2,a,h+4),(a,h+10)])
    if it.get("solid"): p.dots(clip,(-w,.35,w,.39*h),r=1.1,mound=True)
    elif it.get("liquid"): p.liquid(clip,y+h*it["liquid"])
    p.rim(0,h+10,a+1)
    p.shape([(-a*.86,h+6),(-a,h+11.5),(-a-2,h+11.5),(-a-2,h+15),
             (a+2,h+15),(a+2,h+11.5),(a,h+11.5),(a*.86,h+6)],dz=.45)
    if it.get("text"):
        p.shape([(-w+2,19),(w-2,19),(w-2,33),(-w+2,33)],lw=.48,dz=.24)
        cv.text(x,y+26,it["text"],8,over=True)
    return dict(top=p.port(0,h+10)),w


def tube_link(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("angle",0))
    style=it.get("style","elbow")
    shapes={"straight":[(-26,0),(26,0)], "elbow":[(-20,18),(16,18),(16,-19)],
            "bridge":[(-19,-18),(-19,18),(19,18),(19,-18)],
            "swan":[(-20,-19),(-20,10),(5,10),(5,-11),(24,-11)],
            "u":[(-14,26),(-14,-20),(14,-20),(14,26)],
            "adapter":[(-29,15),(0,5),(11,-18)]}
    if style not in shapes: raise ValueError("玻璃导管 style 可写 "+", ".join(shapes))
    pts=shapes[style]
    p.tube(pts,radius=it.get("radius",14 if style=="u" else 6))
    if style=="adapter":
        for a,b in ((pts[0],pts[1]),(pts[-1],pts[-2])):
            d=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
            q=Pen(cv,*p.g(a),ang=it.get("angle",0)+d,z=4.3)
            q.shape([(0,-4.2),(11,-3.2),(11,3.2),(0,4.2)])
    def end(a,b):
        t=math.atan2(a[1]-b[1],a[0]-b[0])
        return p.port(*a,(math.cos(t),math.sin(t)))
    return dict(start=end(pts[0],pts[1]),end=end(pts[-1],pts[-2])),29


def plug(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("_ang",it.get("angle",0)))
    w=it.get("W",11)
    n=it.get("holes",0)
    if n not in (0,1,2,3): raise ValueError("塞子 holes 可为 0 至 3")
    p.stopper(0,w,12)
    ports={}
    for i in range(n):
        a=(i-(n-1)/2)*w*.64
        p.tube([(a,-3.55),(a,8.6)],w=3.6)
        ports["hole"+str(i+1)]=p.port(a,8.6)
    return ports,w+1


def watch_glass(cv,it,x,y):
    p=Pen(cv,x,y)
    p.path([(-27,7),(-11,-2,11,-2,27,7),(8,.32,-8,.32,-27,7)])
    if it.get("solid"):
        clip=p.path([(-16,12),(-16,3.1),(-7,1.3,7,1.3,16,3.1),(16,12)],lw=0,fill=None)
        p.dots(clip,(-15,1.6,15,9.5),r=.72,mound=True)
    return dict(top=p.port(0,7)),27


def column(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("_ang",it.get("angle",0)))
    kind=it.get("style","vigreux")
    if kind not in ("vigreux","packed"): raise ValueError("分馏柱 style 选 vigreux 或 packed")
    h=it.get("H",92)
    if h<52: raise ValueError("分馏柱 H 至少 52")
    p.shape([(-4,0),(-3.4,-10),(3.4,-10),(4,0)])
    p.shape([(-4,h),(-5,h+10),(5,h+10),(4,h)])
    p.rim(0,h+10,5.1)
    for s in (-1,1):
        pts=[(s*3.2,0),(s*3.2,5),(s*6,10)]
        if kind=="vigreux":
            for k in range(6):
                yy=12+(k+(.45 if s==1 else 0))*(h-28)/6
                pts.extend([(s*6,yy),(s*.52,yy+5),(s*6,yy+2.4)])
        pts.extend([(s*6,h-9),(s*3.2,h-4),(s*3.2,h)])
        p.line(pts)
    if kind=="packed":
        clip=p.shape([(-6,10),(-6,h-9),(6,h-9),(6,10)],fill=None,lw=0)
        p.dots(clip,(-6,10,6,h-9),r=1.3)
    return dict(top=p.port(0,h+10),bottom=p.port(0,-10,(0,-1))),6


def syringe(cv,it,x,y):
    p=Pen(cv,x,y,it.get("angle",0))
    p.shape([(-43,-1.65),(-32,-1.65),(-32,-7),(25,-7),(25,-8.9),
             (27,-8.9),(27,8.9),(25,8.9),(25,7),(-32,7),(-32,1.65),(-43,1.65)],open_top=True)
    slide=it.get("position",.70)
    if not 0<=slide<=1: raise ValueError("注射器 position 取 0 至 1")
    u=-30+slide*49
    p.shape([(u,-6.8),(u,6.8),(u+4,6.8),(u+4,-6.8)],fill="k",dz=.1)
    p.shape([(u+4,-2.8),(u+4,2.8),(u+62,2.8),(u+62,7),(u+64,7),
             (u+64,-7),(u+62,-7),(u+62,-2.8)],dz=.2)
    for i in range(26): p.line([(-29+i*2,7),(-29+i*2,3.2 if i%5==0 else 5.1)],lw=.43,dz=.32)
    return dict(tip=p.port(-43,0,(-1,0))),max(44,u+64)


def mortar(cv,it,x,y):
    p=Pen(cv,x,y)
    p.shape([(-12,0),(12,0),(11,3),(-11,3)])
    p.path([(-26,18),(-23,-3,23,-3,26,18),(23,24,-23,24,-26,18)])
    p.path([(-24,18),(-20,22,20,22,24,18),(18,13,-18,13,-24,18)],dz=.1)
    p.path([(-8,14.72),(-9,17,-4,21,0,22),(20,42),(24,44,27,41,26,38),
            (4,18),(2,14.7),(-8,14.72)],dz=.32)
    return {},27


def bottle_wash(cv,it,x,y):
    p=Pen(cv,x,y)
    clip=p.path([(-8,46),(-8,43),(-8,39,-16,40,-16,32),(-16,3),(-16,0,-13,0),
                 (13,0),(16,0,16,3),(16,32),(16,40,8,39,8,43),(8,46)])
    p.liquid(clip,y+33*it.get("liquid",.66))
    p.hatch([(-9,44),(-9,49),(9,49),(9,44)],step=2)
    p.tube([(-9,3),(-6,21),(0,45),(0,60),(23,75),(29,68)],radius=4)
    return dict(tip=p.port(29,68,(.65,-.76))),30


def rack(cv,it,x,y):
    p=Pen(cv,x,y)
    p.shape([(-38,0),(-38,3),(38,3),(38,0)])
    for s in (-1,1): p.shape([(s*34,3),(s*34,34),(s*37,34),(s*37,3)])
    for u in (-24,-8,8,24):
        q=Pen(cv,x+u,y)
        clip=q.path([(-5.55,52),(-5.55,9),(-5.55,1,5.55,1,5.55,9),(5.55,52)],dz=.1)
        if it.get("liquid"): q.liquid(clip,y+40*it["liquid"],dz=.115)
        q.rim(0,52,6)
    p.shape([(-38,34),(-38,38),(38,38),(38,34)],dz=.25)
    return {},38


def rod(cv,it,x,y):
    p=Pen(cv,x,y,it.get("angle",-32))
    length=it.get("L",63)
    p.path([(-1.14,0),(-1.14,length),(-1.1,length+1.7,1.1,length+1.7,1.14,length),
            (1.14,0),(1.14,-1.6,-1.14,-1.6,-1.14,0)])
    return dict(top=p.port(0,length),bottom=p.port(0,0,(0,-1))),length*.75


def water_bath(cv,it,x,y):
    p=Pen(cv,x,y)
    w,h=it.get("W",31),it.get("H",35)
    clip=p.path([(-w,h),(-w,4),(-w,0,-w+4,0),(w-4,0),(w,0,w,4),(w,h)])
    p.rim(0,h,w+1.34,1.37)
    p.stroke([(-w+1.27,h-.84),(-w+1.27,4),(-w+1.27,1.27,-w+4,1.27),(w-4,1.27),
              (w-1.27,1.27,w-1.27,4),(w-1.27,h-.84)],lw=.39,dz=.14)
    if it.get("liquid",.65): p.liquid(clip,y+it.get("liquid",.65)*h)
    return dict(top=p.port(0,h)),w


PARTS={f.__name__:f for f in (pipette,dropper,long_funnel,plain_funnel,gas_jar,
       reagent_bottle,tube_link,plug,watch_glass,column,syringe,mortar,bottle_wash,
       rack,rod,water_bath)}
