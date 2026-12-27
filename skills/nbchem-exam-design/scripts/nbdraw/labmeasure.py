"""试卷中的计量仪器。整件表示外形，读数专图按给定刻度计算液面与弯月面。"""
import math

from .labpen import Pen


def value(it, key, default, low, high):
    a=it.get(key,default)
    if type(a) not in (int,float) or not math.isfinite(a) or not low<=a<=high:
        raise ValueError(f"{key} 须在 {low:g} 到 {high:g} 之间")
    return a


def meniscus(p,w,level,rise,kind="凹",dz=.35):
    """正视图只描一条液面轮廓。凹面以最低点、凸面以最高点定位，两端接内壁。"""
    if kind not in ("凹","凸","平"):
        raise ValueError("meniscus 写 凹、凸 或 平")
    a={"凹":1,"凸":-1,"平":0}[kind]*rise
    if not a:
        p.line([(-w,level),(w,level)],lw=.63,dz=dz)
        return
    p.stroke([(-w,level+a),(-w,level+.11*a,-w*.43,level,0,level),
              (w*.43,level,w,level+.11*a,w,level+a)],lw=.63,dz=dz)


def tick(p,x,y,length,lw=.42,dz=.26):
    p.line([(x-length,y),(x,y)],lw=lw,dz=dz)


def reading(cv,it,x,y):
    """刻度局部放大。先定显示范围，再由同一线性映射求液面，避免手放线条造成读数偏差。"""
    typ=it.get("style","burette")
    if typ not in ("burette","cylinder","pipette"):
        raise ValueError("读数形式 style 选 burette、pipette 或 cylinder")
    down=typ!="cylinder"
    step=value(it,"step",.1 if down else 1,.001,10)
    capacity=value(it,"capacity",25 if down else 100,step*10,2000)
    a=value(it,"reading",min((12.36 if down else 32.6),capacity),0,capacity)
    n=it.get("major",10)
    if type(n) is not int or n not in (5,10):
        raise ValueError("major 取 5 或 10，每大格含多少小格")
    count=round(capacity/step)
    if abs(count*step-capacity)>1e-6 or count%n:
        raise ValueError("capacity 须为大格容量的整数倍")
    span=min(2*n,count)
    offset=round(a/(n*step))*n-span//2
    offset=max(0,min(count-span,offset))
    p=Pen(cv,x,y)
    w=18.5 if down else 23.5
    height=103
    def pos(z): return 10+height*((1-(z-offset)/span) if down else (z-offset)/span)
    def level(z):return pos(z/step)
    mark=level(a)
    for s in (-1,1):
        p.line([(s*w,0),(s*w,123)],lw=.87)
        p.line([(s*(w-1.6),0),(s*(w-1.6),123)],lw=.39)
    # 省略符只落在管壁处，避免与刻度或液面混淆。
    for end in (0,123):
        for u in (-w,w):
            p.stroke([(u-3.4,end-1.5),(u-1.7,end+1.5),(u,end-1.5),(u+1.7,end+1.5)],lw=.64)
    labels=it.get("numbers",True)
    for i in range(offset,offset+span+1):
        main=i%n==0
        v=pos(i)
        tick(p,w-1.65,v,(13.4 if main else 9.2 if n==10 and i%5==0 else 5.55),.63 if main else .44)
        if main and labels:
            cv.text(x+w+4,y+v,f"{i*step:g}",10,ha="left",over=True,fixed=True)
    meniscus(p,w-1.62,mark,3.7,it.get("meniscus","凹"))
    if it.get("guide"):
        # 向右延伸至刻度，保留中央一段实线的唯一读数位置。
        p.line([(-w-12,mark),(-4,mark)],lw=.45,ls=(0,(2.4,1.65)),dz=.51)
        p.line([(4,mark),(w+1.6,mark)],lw=.45,ls=(0,(2.4,1.65)),dz=.51)
    unit=it.get("unit","mL")
    if unit:cv.text(x-w-3.2,y+115,unit,8.6,ha="right",over=True,fixed=True)
    return {"surface":p.port(0,mark),"low":p.port(w,pos(offset),(1,0)),
            "high":p.port(w,pos(offset+span),(1,0))},w+22


def burette(cv,it,x,y):
    """酸式画带锥芯的玻璃旋塞，碱式画短胶管以及胶管内一粒可见的玻璃珠。"""
    p=Pen(cv,x,y)
    h=value(it,"L",122,68,380)
    w=4.06
    a=it.get("style","acid")
    if a not in ("acid","base"): raise ValueError("滴定管 style 请写 acid 或 base")
    top=h-8
    bot=30
    p.path([(-w-.74,h),(-w,h-2.4),(-w,bot-1),(-w,bot-3.3,-1.52,bot-3.6,-1.52,bot-6),
                 (-1.52,20),(1.52,20),(1.52,bot-6),(1.52,bot-3.6,w,bot-3.3,w,bot-1),
                 (w,h-2.4),(w+.74,h)])
    p.rim(0,h,w+.45,1.1)
    lv=it.get("liquid",.83)
    if lv:
        y0=max(22.5,min(h-2.2,h*lv))
        meniscus(p,w-.22,y0,1.25)
    # 整支只标示长、中、短线。精确读数使用 reading。
    intervals=50 if h>=112 else 30
    for j in range(intervals+1):
        yy=top-j*(top-bot)/intervals
        tick(p,w,yy,5.2 if j%10==0 else 3.64 if j%5==0 else 1.94,.46 if j%5==0 else .32)
        if j==0 and it.get("zero",True):cv.text(x-2.54,y+yy,"0",3.68,fixed=True,over=True)
    p.path([(-1.54,13.8),(-1.54,7.1),(-.51,.3),(.51,.3),(1.54,7.1),(1.54,13.8)],dz=.18)
    if a=="acid":
        p.line([(-1.52,22),(-1.52,13)],dz=.19)
        p.line([(1.52,22),(1.52,13)],dz=.19)
        p.shape([(-6.2,14),(-6.2,19.5),(5.3,20.2),(5.3,13.3)],dz=.29)
        p.shape([(-7,15.3),(-7,18.2),(-6.2,18.2),(-6.2,15.3)],dz=.41)
        p.path([(-7,15),(-7.12,14.42,-8.19,14.42,-8.19,15),(-8.19,18.5),(-8.19,19.22,-7,19.22,-7,18.5),(-7,15)],dz=.47)
        p.shape([(5.32,14.93),(7.7,14.93),(7.7,18.62),(5.32,18.62)],dz=.4)
        p.path([(7.5,12.1),(7.5,21.35),(7.5,22.3,9.64,22.3,9.64,21.35),
                (9.64,12.1),(9.64,11.2,7.5,11.2,7.5,12.1)],dz=.46)
        for s in (-1,1): p.line([(s*.78,14.3),(s*.78,19.82)],lw=.41,dz=.5)
    else:
        for s in (-1,1):
            p.rim(0,16.8+s*5.3,1.82,1.22,dz=.29)
        p.path([(-2.17,23.1),(-2.17,20),(-2.17,19.12,-3.11,18.61,-3.11,16.8),
                (-3.11,15.2,-2.17,14.77,-2.17,13.63),(-2.17,10.4),(2.17,10.4),
                (2.17,13.63),(2.17,14.77,3.11,15.2,3.11,16.8),
                (3.11,18.61,2.17,19.12,2.17,20),(2.17,23.1),(-2.17,23.1)],dz=.43)
        for s in (-1,1):
            for u in (11.6,20.6):
                p.line([(s*1.28,u-1.1),(s*1.28,u+2.4)],lw=.4,dz=.5)
        p.circle((0,16.8),2.23,lw=.57,dz=.52)
        p.stroke([(-1.46,16.9),(-1.36,18.02,-.48,18.26)],lw=.35,dz=.59)
    if it.get("drop"):
        p.path([(0,-1.3),(-.43,-2.5,-2.08,-4.25,0,-4.6),(2.08,-4.25,.43,-2.5,0,-1.3)])
    return dict(tip=p.port(0,0,(0,-1)),top=p.port(0,h),valve=p.port(0,16.8,(1,0)),
                zero=p.port(w,top,(1,0))),10


def cylinder(cv,it,x,y):
    p=Pen(cv,x,y)
    h=value(it,"H",83,46,240)
    w=value(it,"W",9.45,5.6,22)
    p.shape([(-w-5.6,0),(-w-6.9,1.87),(-w-4.1,3.8),(w+4.1,3.8),(w+6.9,1.87),(w+5.6,0)])
    p.line([(-w-6.5,1.55),(w+6.6,1.55)],lw=.41,dz=.03)
    p.shape([(-w-1.6,3.8),(-w-.05,6.53),(w+.05,6.53),(w+1.6,3.8)])
    p.path([(-w-3.75,h+.3),(-w-1.5,h-1.55,-w,h-1.97,-w,h-5),
            (-w,7.9),(-w,6.5,-w+1.7,6.5),(w-1.7,6.5),(w,6.5,w,7.9),(w,h-3),
            (w+1.45,h),(-w+.45,h),(-w-3.75,h+.3)])
    p.line([(-w+.68,h-1.13),(w+.9,h-1.13)],lw=.37,dz=.07)
    for i in range(1,51):
        tick(p,w,7.8+i*(h-15)/50,w*(.81 if i%10==0 else .57 if i%5==0 else .29),.42 if i%5==0 else .3)
    v=it.get("liquid",.57)
    if v:
        top=7.8+v*(h-15)
        meniscus(p,w-.23,top,1.67)
        p.line([(-w+1.2,9),(-w+1.2,top-.4)],lw=.39,dz=.11)
    return dict(top=p.port(0,h),mark=p.port(w,h-7.2,(1,0))),w+7


def volumetric_flask(cv,it,x,y):
    p=Pen(cv,x,y)
    # level 兼容早期写法，0 对应瓶腹与颈相接附近，24 对应单刻线。
    fraction=it.get("liquid",1)
    z=value(it,"level",max(-40,fraction*65-41),-40,40)
    clip=p.path([(-4.9,90),(-4.05,81),(-4.05,49),(-4.05,39,-11,36,-16.3,29.2),
                 (-24,18.6,-21.1,6.8,-12.7,1.64),(-11.3,.72,-9.4,.4,-8.3,.4),
                 (8.3,.4),(9.4,.4,11.3,.72,12.7,1.64),
                 (21.1,6.8,24,18.6,16.3,29.2),(11,36,4.05,39,4.05,49),(4.05,81),(4.9,90)])
    p.rim(0,90,5.5,1.48)
    if it.get("stopper",True):
        p.shape([(-3.38,82.5),(-4.35,90.8),(4.35,90.8),(3.38,82.5)],dz=.24)
        p.shape([(-4.68,91),(-4.68,93.64),(4.68,93.64),(4.68,91)],dz=.28)
        p.path([(-2.1,93.64),(-2.6,96,-5.7,95.8,-5.7,98),(-5.7,101,5.7,101,5.7,98),
                (5.7,95.8,2.6,96,2.1,93.64),(-2.1,93.64)],dz=.37)
    p.line([(-4.68,65),(4.68,65)],lw=.82,dz=.31)
    if fraction:
        if z>5:
            meniscus(p,3.93,41+z,1.4)
            if it.get("rows",True): p.liquid(clip,y+41+z,spacing=5,dz=.01,surface=False)
        else: p.liquid(clip,y+41+z)
    if it.get("mL"):cv.text(x,y+19,f"{it['mL']} mL",6.9,fixed=True,over=True,bg="white",pad=.8)
    ports=dict(top=p.port(0,90),mark=p.port(4.68,65,(1,0)))
    if fraction:ports["surface"]=p.port(0,41+z)
    return ports,21


def thermometer(cv,it,x,y):
    p=Pen(cv,x,y,ang=it.get("_ang",it.get("angle",0)),z=5)
    st=value(it,"stem",30,3,240)
    up=value(it,"up",34,12,200)
    if it.get("joint"):p.stopper(0,5.5,7,dz=.1)
    w=1.83
    p.path([(-w,-st+2),(-w,up),(-w,up+2,w,up+2,w,up),(w,-st+2),
            (w,-st-1,-w,-st-1,-w,-st+2)],dz=.44)
    p.path([(-1.06,-st+3),(-2.4,-st+1,-2.3,-st-3,0,-st-3),
            (2.3,-st-3,2.4,-st+1,1.06,-st+3),(-1.06,-st+3)],dz=.57,fill="k",lw=.4)
    p.line([(-.43,-st),(-.43,up-3)],lw=.33,dz=.6)
    p.line([(-.43,-st),(-.43,up*.47)],lw=.87,dz=.66)
    a=6.2 if it.get("on") else -st+6
    for j in range(int((up-a-3)/1.53)+1):
        tick(p,w,a+j*1.53,1.74 if j%5==0 else .83,.38 if j%5==0 else .28,.73)
    return dict(top=p.port(0,up+1),bulb=p.port(0,-st,(0,-1))),3


def paired(s):
    c=value(s,"量程",25,1,100)
    start=value(s,"初读数",.48,0,c)
    end=value(s,"终读数",20.16,0,c)
    if start>end:raise ValueError("同一滴定管的终读数不能小于初读数，请检查数据或另画换液步骤")
    opts=dict(style="burette",capacity=c,step=s.get("分度",.1),guide=s.get("辅助线",False),
              meniscus=s.get("弯月面","凹"))
    return [dict(id="before",kind="reading",x=0,reading=start,label="滴定前",**opts),
            dict(id="after",kind="reading",x=104,reading=end,label="滴定后",**opts)],[],[]


def makeup(s):
    size=value(s,"容量",100,1,2000)
    offset=value(s,"偏差",-1.55,-7,7)
    return [dict(id="fl",kind="volumetric_flask",x=0,y=0,level=24+offset,mL=f"{size:g}",stopper=False),
            dict(id="d",kind="dropper",x=0,y=99,liquid=.65,drop=True)],[],[]


def compare(s):
    return [dict(id="l",kind="kipp",x=0,y=0,active=True,label=s.get("左图","甲")),
            dict(id="r",kind="kipp",x=140,y=0,active=False,label=s.get("右图","乙"))],[],[]


MEASURES={f.__name__:f for f in (reading,burette,cylinder,volumetric_flask,thermometer)}
