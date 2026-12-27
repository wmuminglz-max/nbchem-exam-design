"""小型玻璃器皿、比色器具、称量与取样工具。"""
from .labpen import Pen
from .labbench import conical_flask


def iodine_flask(cv,it,x,y):
    base=it.merged(W=26,nw=7,H=43,scale=False)
    ports,w=conical_flask(cv,base,x,y)
    h=base["H"]+11
    a=base["nw"]
    p=Pen(cv,x,y+h,z=3.62)
    p.path([(-a-7,9),(-a-6.3,1.5),(-a-5.8,-1.2,-a+1.1,-1),
            (a-1.1,-1),(a+5.8,-1.2,a+6.3,1.5),(a+7,9)])
    p.rim(0,9,a+7.4,1.43)
    p.shape([(-a+1.17,-7.2),(-a,6.5),(a,6.5),(a-1.17,-7.2)],fill="#eff2f3",dz=.21)
    p.rim(0,6.5,a+.53,1.63,.29)
    p.shape([(-2.58,7.4),(-2.58,10.1),(2.58,10.1),(2.58,7.4)],dz=.31)
    p.rim(0,11.1,5.57,2.8,.35)
    return ports,w


def pear(cv,it,x,y):
    p=Pen(cv,x,y)
    slender=it.get("slender",False)
    w,h=(16,75) if slender else (20.68,57)
    clip=p.path([(-6.13,h),(-5.74,h-13),(-5.74,h-17,-w,h*.52,-w,20),
                 (-w,7,-w*.59,0,0,0),(w*.59,0,w,7,w,20),
                 (w,h*.52,5.74,h-17,5.74,h-13),(6.13,h)])
    p.shape([(-5.51,h-10),(-6.13,h),(6.13,h),(5.51,h-10)],fill="#eff2f3",dz=.22)
    p.rim(0,h,6.73,1.33,.3)
    if it.get("liquid"):p.liquid(clip,y+it["liquid"]*(h-13))
    return dict(top=p.port(0,h)),w


def spoon_flame(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("angle",0))
    for s in (-1,1):
        p.stroke([(s*.68,69),(s*.68,19),(s*.68,14,4,9.6+s*.72),(11,6.43+s*.72)],lw=.54)
    p.path([(10.32,7.34),(10.32,-1,25.8,-2,25.8,7.34),(10.32,7.34)],dz=.31)
    p.stroke([(11.54,7),(11.5,.67,24.65,-.21,24.65,7)],lw=.38,dz=.45)
    p.rim(0,69.3,2.31,1.18)
    if it.get("cover",True):p.rim(0,49.2,18.23,1.36,.6)
    return {"bowl":p.port(18,7.34)},28


def weigh_bottle(cv,it,x,y):
    p=Pen(cv,x,y)
    w,h=19.46,25.27
    clip=p.path([(-w,28),(-w,2.5),(-w,.1,-w+2,.1),(w-2,.1),(w,.1,w,2.5),(w,28)])
    p.stroke([(-w+1.38,h),(-w+1.38,3.46),(-w+1.38,1.53,-w+4,1.53),
              (w-4,1.53),(w-1.38,1.53,w-1.38,3.46),(w-1.38,h)],lw=.43,dz=.12)
    if it.get("solid"):p.dots(clip,(-w+1.4,1.59,w-1.4,h*.35),r=.71,mound=True)
    p.shape([(-17.43,21.42),(-18.38,28),(18.38,28),(17.43,21.42)],fill="#eff2f3",lw=.48,dz=.23)
    p.rim(0,28.82,w+1.5,1.85,.39)
    p.rim(0,30.67,18.2,1.91,.52)
    return {"top":p.port(0,31.66)},22


def drop_bottle(cv,it,x,y):
    p=Pen(cv,x,y)
    clip=p.path([(-6.5,47),(-6.5,40),(-6.5,37,-14,39,-14,33),(-14,2),
                 (-14,0,-11,0),(11,0),(14,0,14,2),(14,33),(14,39,6.5,37,6.5,40),(6.5,47)])
    if it.get("liquid",.53):p.liquid(clip,y+32*it.get("liquid",.53))
    p.rim(0,47,6.98)
    p.shape([(-5,41.4),(-5.8,48.3),(5.8,48.3),(5,41.4)],dz=.24)
    p.path([(-.4,5),(-1.41,12.6),(-1.41,52),(1.41,52),(1.41,12.6),(.4,5)],dz=.41)
    p.path([(-2.74,53),(-2.74,55),(-4.24,59.34,-4.71,68.7,0,68.7),
            (4.71,68.7,4.24,59.34,2.74,55),(2.74,53),(-2.74,53)],dz=.63)
    p.rim(0,52.47,3.52,1.57,.91)
    return dict(top=p.port(0,47)),15


def color_tube(cv,it,x,y):
    p=Pen(cv,x,y)
    clip=p.path([(-6.14,74),(-5.7,65),(-5.7,3.1),(-5.7,.7,-4.5,0,0,0),
                 (4.5,0,5.7,.7,5.7,3.1),(5.7,65),(6.14,74)])
    p.rim(0,74,6.63)
    p.shape([(-4.42,67),(-5.34,75.1),(5.34,75.1),(4.42,67)],fill="#eff2f3",dz=.28)
    p.shape([(-6.51,75.4),(-6.51,78.1),(6.51,78.1),(6.51,75.4)],dz=.42)
    p.line([(-5.61,57),(5.61,57)],dz=.31)
    if it.get("liquid"):p.liquid(clip,y+it["liquid"]*57)
    return dict(mark=p.port(5.61,57),bottom=p.port(0,0,(0,-1))),7


def color_rack(cv,it,x,y):
    p=Pen(cv,x,y,z=2.32)
    p.shape([(-48,0),(-48,3.61),(48,3.61),(48,0)])
    levels=it.get("levels",[1,1,1,1,1])
    if not isinstance(levels,list) or len(levels)!=5 or any(type(v) not in (int,float) or not 0<=v<=1 for v in levels):
        raise ValueError("比色管架 levels 写五个 0 至 1 的液位")
    for s in (-1,1):
        p.shape([(s*48,3.6),(s*48,48),(s*45.56,48),(s*45.56,3.6)])
    ports={}
    for i,lv in enumerate(levels):
        pr,_=color_tube(cv,dict(liquid=lv),x+(i-2)*17.16,y+3.64)
        ports["mark"+str(i+1)]=pr["mark"]
    p.shape([(-48,44.84),(-48,48),(48,48),(48,44.84)],dz=1.6)
    return ports,49


def cuvette(cv,it,x,y):
    p=Pen(cv,x,y)
    p.shape([(-10,0),(-10,53),(9,53),(9,0)])
    p.shape([(9,0),(16.55,5.4),(16.55,58.4),(9,53)],fill="#eff2f3",dz=.07)
    p.shape([(-10,53),(-2.45,58.4),(16.55,58.4),(9,53)],dz=.1)
    p.shape([(-6.19,54.1),(-1.6,57.26),(12.62,57.26),(8.2,54.1)],lw=.42,dz=.21)
    p.line([(-8.63,52.9),(-8.63,1.7),(7.62,1.7),(7.62,52.9)],lw=.37,dz=.33)
    v=it.get("liquid",.68)
    if v:
        h=v*48+1.7
        p.line([(-8.63,h),(7.62,h),(14.1,h+4.83)],lw=.47,dz=.39)
        p.line([(-8.63,h),(-2.28,h+4.83),(14.1,h+4.83)],lw=.37,dz=.39,ls=(0,(3,3)))
    return {"top":p.port(3.28,55.7)},17


def spotplate(cv,it,x,y):
    p=Pen(cv,x,y)
    p.path([(-41,1),(-41,39),(-41,42,-38,42),(38,42),(41,42,41,39),(41,1),
            (41,-2,38,-2),(-38,-2),(-41,-2,-41,1)])
    p.shape([(-39,-1.9),(-37,-4.34),(37,-4.34),(39,-1.9)])
    ports={}
    for j in range(2):
        for i in range(4):
            u,v=-28.5+i*19,29-18*j
            p.circle((u,v),7.2,dz=.1)
            p.stroke([(u-5.27,v+1.7),(u-7.8,v-6.21,u+4.9,v-8.01,u+5.5,v-.18)],lw=.41,dz=.27)
            ports[f"well{j*4+i+1}"]=p.port(u,v)
    return ports,42


def bell(cv,it,x,y):
    p=Pen(cv,x,y)
    p.path([(-25,2),(-25,54),(-25,78,25,78,25,54),(25,2)])
    p.stroke([(-23.7,2),(-23.7,54),(-23.7,76,23.7,76,23.7,54),(23.7,2)],lw=.38,dz=.12)
    p.rim(0,1.35,27.46,2.15)
    p.shape([(-3.5,72),(-3.5,75.63),(3.5,75.63),(3.5,72)],dz=.18)
    p.rim(0,76.75,6.14,2.76,.29)
    return {"top":p.port(0,78)},29


def rubber_bulb(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("angle",-29))
    p.path([(-5,25),(-11,23,-16,16,-16,7),(-16,-12,16,-12,16,7),
            (16,16,11,23,5,25),(-5,25)])
    p.shape([(-4,26),(-.65,46),(.65,46),(4,26)],dz=.33)
    p.rim(0,25.6,5,2.04,.44)
    p.line([(-1,43.8),(1,43.8)],dz=.5,lw=.4)
    return dict(tip=p.port(0,46)),30


def wood_clip(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("angle",-23))
    for s in (1,-1):
        p.path([(-32,s*5),(-32,s*1.86),(6,s*.39),(21,s*.26),(23,s*5.44,29,s*5.44,31,s*.26),
                (35,s*.26),(35,s*3.41),(25,s*6.1),(17,s*4.62),(-32,s*5)],dz=.15)
        p.line([(-29,s*3.24),(-12,s*2.95)],lw=.36,dz=.18)
    p.line([(-11,4.53),(2,0),(15,-4.4)],lw=.85,dz=.31)
    p.circle((2,0),3.57,dz=.42)
    p.circle((2,0),2.37,lw=.43,dz=.48)
    return dict(grip=p.port(26,0,(1,0))),35


def density_flask(cv,it,x,y):
    p=Pen(cv,x,y)
    p.path([(-5.21,41),(-5.21,32),(-5.21,28,-15.88,32,-15.88,13),
            (-15.88,6,-12.1,0,-8.44,0),(8.44,0),(12.1,0,15.88,6,15.88,13),
            (15.88,32,5.21,28,5.21,32),(5.21,41)])
    p.rim(0,41,5.86,1.35)
    p.shape([(-3.8,33.8),(-4.7,42.5),(4.7,42.5),(3.8,33.8)],fill="#eff2f3",dz=.31)
    p.shape([(-4.7,42.5),(-1.98,46.56),(-1.98,55.6),(1.98,55.6),(1.98,46.56),(4.7,42.5)],dz=.46)
    for s in (-1,1):p.line([(s*.5,33.81),(s*.5,55.62)],lw=.35,dz=.58)
    return dict(top=p.port(0,55.6)),18


VESSELS={f.__name__:f for f in (iodine_flask,pear,spoon_flame,weigh_bottle,drop_bottle,color_tube,
        color_rack,cuvette,spotplate,bell,rubber_bulb,wood_clip,density_flask)}
