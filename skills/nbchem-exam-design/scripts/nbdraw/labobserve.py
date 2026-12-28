"""观测与操作线稿。温度读数由刻度换算；数显电表、探头、胶管与玻璃件分别保留接口。"""
import math
from .labpen import Pen
from .labmeasure import value
from .labseparate import valve, socket, joint


def thermo_read(cv,it,x,y):
    """温度计局部。液柱上端圆弧的最高点与示值对应，零下同样从下向上递增。"""
    a=value(it,"reading",23.6,-125,405)
    step=it.get("step",1)
    if step not in (.1,.2,.5,1,2,5) or isinstance(step,bool):
        raise ValueError("温度计分度 step 可选 0.1、0.2、0.5、1、2 或 5")
    p=Pen(cv,x,y)
    n=5 if step in (.2,2) else 10
    first=round(a/(n*step))*n-10
    def yy(i):return 9+5.4*(i-first)
    mark=yy(a/step)
    p.shape([(-15,0),(-15,127),(15,127),(15,0)],lw=0)
    for u,w in [(-15,.84),(-13.65,.42),(-7.37,.54),(-2.62,.54),(13.65,.42),(15,.84)]:
        p.line([(u,0),(u,127)],lw=w,dz=.1)
    p.path([(-6.42,0),(-6.42,mark-1.42),(-6.42,mark+.473333333333333,-3.58,mark+.473333333333333,-3.58,mark-1.42),(-3.58,0)],
           fill="k",lw=0,dz=.13)
    for j in range(first,first+21):
        long=j%n==0
        p.line([(-2.24,yy(j)),(13.6 if long else 9.8 if j%5==0 else 5.9,yy(j))],
               lw=.6 if long else .41,dz=.18)
        if long and it.get("numbers",True):
            cv.text(x+19.7,y+yy(j),f"{j*step:g}".replace("-","−"),9.4,ha="left",fixed=True,over=True)
    for v in [0,127]:
        for j in [-15,-5,15]:
            p.stroke([(j-3,v-1.4),(j-1.5,v+1.4),(j,v-1.4),(j+1.5,v+1.4)],dz=.24)
    if it.get("guide"):p.line([(-22,mark),(17,mark)],ls=(0,(2.3,2.1)),lw=.46,dz=.33)
    cv.text(x-19,y+119,"℃",9,ha="right",fixed=True,over=True)
    return dict(surface=p.port(-5,mark),low=p.port(15,9),high=p.port(15,117)),38


def phmeter(cv,it,x,y):
    p=Pen(cv,x,y,z=3.8)
    for a in (-23,23):
        p.shape([(a-3,0),(a-3.6,2.5),(a+3.6,2.5),(a+3,0)])
    p.path([(-34,5),(-34,2,-31,2),(31,2),(34,2,34,5),(31,34),(30.8,37,27,37),
            (-27,37),(-30.8,37,-31,34),(-34,5)])
    p.line([(-33.4,6),(33.4,6)],lw=.41,dz=.22)
    for u,v,b in [(28,32.9,15.1),(26.8,31.7,16.3)]:
        p.shape([(-u,b),(-u+.9,v),(u-.9,v),(u,b)],lw=.49,dz=.19)
    for u in (-22,-14,-6,2,19):
        p.rim(u,10.46,2.05,2.44,dz=.28)
    p.circle((10,10.46),1.21,dz=.29)
    p.shape([(20,37),(20,40),(24,40),(24,37)])
    p.rim(22,40,2.36,1.02)
    p.shape([(20.66,40.51),(20.66,43.7),(23.34,43.7),(23.34,40.51)])
    p.line([(20.81,42.2),(23.24,42.2)],lw=.36,dz=.14)
    a=it.get("display","7.00")
    if a is not None and a!="":
        if type(a) not in (str,int,float) or len(str(a))>6:
            raise ValueError("pH 示值 display 请给不超过六个字符的数值，留空可隐藏")
        try:v=float(a)
        except ValueError:raise ValueError("pH 示值须为数值")
        if not math.isfinite(v):raise ValueError("pH 示值须为有限数")
        cv.text(x-6,y+24,str(a),10.43,fixed=True,over=True)
    cv.text(x+18.5,y+21.35,"pH",7.62,fixed=True,over=True)
    return dict(lead=p.port(22,43.7),screen=p.port(-6,24)),34


def ph_probe(cv,it,x,y):
    p=Pen(cv,x,y,z=4.16)
    # 玻璃膜泡、内管、液接界、加液孔、旋帽与电缆护套。
    p.path([(-3.5,12),(-3.5,8),(-3.5,6,-1.86,6,-1.86,4.86),
            (-4.36,-1.38,4.36,-1.38,1.86,4.86),(1.86,6,3.5,6,3.5,8),(3.5,12)])
    p.path([(-4.4,66),(-4.4,9.1),(-4.4,8,-3.5,8),(3.5,8),(4.4,8,4.4,9.1),(4.4,66)],dz=.12)
    for a in (-1,1):
        p.line([(a*1.63,8),(a*1.63,58.5)],lw=.41,dz=.16)
    p.line([(0,58.5),(0,14.9)],lw=.56,dz=.17)
    p.hatch([(3.06,10.8),(4.45,10.8),(4.45,14.2),(3.06,14.2)],step=1.18,dz=.24,edge=.42)
    p.rim(0,55.8,4.64,1.92,.29)
    p.circle((-2.92,52.83),.71,lw=.45,dz=.26)
    p.shape([(-5.31,59.3),(-5.31,70.82),(5.31,70.82),(5.31,59.3)],dz=.51)
    for a in range(-4,5,2):p.line([(a,66.1),(a,70.3)],lw=.37,dz=.56)
    p.rim(0,65,5.16,1.39,.65)
    p.shape([(-2.85,70.82),(-1.3,79),(1.3,79),(2.85,70.82)])
    for v in (72.3,74.3,76.3):
        d=(79-v)*.19+1.3
        p.line([(-d,v),(d,v)],lw=.39,dz=.56)
    return dict(lead=p.port(0,79),bulb=p.port(0,2.41),junction=p.port(4.21,12.5)),6


def hofmann(cv,it,x,y):
    """左右集气管截面相同，气柱长度按各自标尺值成比例。中间管为加液、平衡用。"""
    p=Pen(cv,x,y)
    for s,key,default in [(-1,"left",20),(1,"right",10)]:
        a=s*26
        q=Pen(cv,x+a,y)
        v=value(it,key,default,0,25)
        # 两侧竖管与连通横管直接连通，分支处留开口。
        clip=q.path([(-1.66,108),(-1.66,102),(-1.66,99,-7,99,-7,95),
                     (-7,4),(7,4),(7,95),(7,99,1.66,99,1.66,102),(1.66,108)])
        q.liquid(clip,y+94-2.64*v,spacing=4.4)
        for i in range(26):
            q.line([(s*6.98,94-2.64*i),(s*(1.27 if i%5==0 else 4.34),94-2.64*i)],
                   lw=.46 if i%5==0 else .35,dz=.13)
        for i in (0,10,20):
            if it.get("numbers",True):cv.text(x+a+s*9.52,y+94-2.64*i,str(i),6.72,ha="left" if s==1 else "right",fixed=True,over=True)
        q.tube([(0,104),(0,121)],w=3.3,dz=.13)
        valve(q,109.7)
        q.rubber([(-6.7,8.4),(-7.85,0),(7.85,0),(6.7,8.4)],step=1.66,dz=.45)
        q.rim(0,5,7.45,1.51,.68)
        q.line([(0,-7.1),(0,12)],lw=.97,dz=.79)
        q.shape([(-1.35,10),(-1.35,20.8),(1.35,20.8),(1.35,10)],dz=.81)
        q.line([(0,10.2),(0,20.6)],lw=.39,dz=.95)
        q.circle((0,-8.3),1.23,dz=.82)
    p.tube([(-19.8,17),(19.8,17)],w=6.17,dz=.29)
    bowl=p.path([(-6.15,123),(-3.9,117.2),(-9,114,-13.3,111.6,-13.3,103.4),
                 (-13.3,91.57,-3.04,92,-3.04,86),(-3.04,16.6),
                 (3.04,16.6),(3.04,86),(3.04,92,13.3,91.57,13.3,103.4),
                 (13.3,111.6,9,114,3.9,117.2),(6.15,123)],dz=.35)
    p.liquid(bowl,y+107,dz=.36,spacing=4.4)
    p.line([(-2.73,16.6),(2.73,16.6)],lw=1,color="white",dz=.46)
    for a in (-16,-11,-6,6,11,16):
        p.line([(a-1.3,17.1),(a+1.3,17.1)],lw=.33,dz=.5)
    p.rim(0,123,6.39,1.44,dz=.57)
    ports={"top":p.port(0,123)}
    for s,key in ((-1,"left"),(1,"right")):
        ports[key]=p.port(s*26,121)
        ports[key+"_lead"]=p.port(s*26,-9.53,(0,-1))
    return ports,43



def cold_finger(cv,it,x,y):
    """冷指内管通至下端，回水从外腔上端引出。"""
    p=Pen(cv,x,y,z=4.17)
    p.path([(-5.65,20),(-5.65,14,-6.4,14,-6.4,9),(-6.4,-49),
            (-6.4,-60,6.4,-60,6.4,-49),(6.4,9),(6.4,14,5.65,14,5.65,20),
            (5.65,25),(5.65,29,3.3,29),(-3.3,29),(-5.65,29,-5.65,25),(-5.65,20)])
    p.rim(0,10.36,6.42,1.25,.25)
    p.shape([(-7.43,10),(-6.52,-3.1),(6.52,-3.1),(7.43,10)],fill=None,dz=.14)
    for s in (-1,1):p.line([(s*5.31,-2.92),(s*5.31,-48)],lw=.31,dz=.2)
    p.stroke([(-5.31,-48),(-5.31,-59,5.31,-59,5.31,-48)],lw=.38,dz=.22)
    p.tube([(0,-49),(0,37),(17.6,37)],w=3.37,dz=.31)
    p.tube([(5.4,20),(17.6,20)],w=3.37,dz=.31)
    for h in (20,37):
        for k in range(3):
            a=17.4+k*3.3
            p.shape([(a,h-2.19),(a,h+2.19),(a+3.26,h+1.61),(a+3.26,h-1.61)],dz=.43)
    return {"water_in":p.port(27.3,37,(1,0)),"water_out":p.port(27.3,20,(1,0)),
            "joint":p.port(0,0,(0,-1))},28


def separator(cv,it,x,y):
    """分水器。支臂上端与分水管连通，下端的磨口接烧瓶。"""
    p=Pen(cv,x,y,z=4.1)
    q=Pen(cv,x+30,y,z=4.1)
    joint(p,0)
    p.path([(-4,0),(-4,52),(-4,58,0,60,5,60),(23.3,60),(23.3,51.7),(6,51.7),
            (4,51.7,4,49.7),(4,0)],dz=.11)
    clip=q.path([(-4.09,71),(-4.09,67),(-4.09,64,-6.9,64,-6.9,61),
                 (-6.9,8),(-6.9,5,-1.66,5,-1.66,2.3),(-1.66,-16.4),(1.66,-14.8),
                 (1.66,2.3),(1.66,5,6.9,5,6.9,8),(6.9,61),(6.9,64,4.09,64,4.09,67),(4.09,71)])
    socket(q,78)
    q.line([(-6.9,52.08),(-6.9,59.68)],lw=1.42,color="white",dz=.41)
    h=8+value(it,"liquid",.38,0,1)*42
    if it.get("filled",True):
        q.liquid(clip,y+h,y0=y-3,dz=.08,spacing=3.65)
        q.line([(-6.61,51),(6.61,51)],lw=.44,dz=.16)
    for j in range(21):
        q.line([(6.7,9+j*1.94),(1.53 if j%5==0 else 4.33,9+j*1.94)],lw=.44 if j%5==0 else .33,dz=.31)
    valve(q,-3,.56)
    return dict(top=q.port(0,78),joint=p.port(0,0,(0,-1)),tap=q.port(0,-3),surface=q.port(0,h)),37


def safety_funnel(cv,it,x,y):
    """安全漏斗的弯管有独立液封，管道与梨形缓冲球平滑过渡。"""
    p=Pen(cv,x,y,z=4.3)
    p.path([(-1.58,0),(-1.58,49),(-1.58,53,-7.7,53,-7.7,60),
            (-7.7,70,7.7,70,7.7,60),(7.7,53,1.58,53,1.58,49),(1.58,0)])
    p.tube([(0,67.52),(0,76),(17.6,76),(17.6,49),(32.2,49),(32.2,80)],w=3.22,radius=7,dz=.2)
    p.path([(30.59,79.4),(30.59,85,22,84,22,94),(22,96),
            (42.4,96),(42.4,94),(42.4,84,33.81,85,33.81,79.4)],dz=.29)
    p.rim(32.2,96,10.82,1.4,.37)
    if it.get("seal",True):
        for a in (17.6,32.2):
            for j in range(3):
                p.line([(a-1,61-2.53*j),(a+1,61-2.53*j)],lw=.53 if not j else .32,dz=.39)
        for a in (21,24.91,28.8):p.line([(a-.41,50.41 if a!=24.91 else 49),
                                         (a+.41,50.41 if a!=24.91 else 49)],lw=.43,dz=.4)
    return dict(top=p.port(32.2,96),tip=p.port(0,0,(0,-1))),44


def funnel_stand(cv,it,x,y):
    p=Pen(cv,x,y,z=2.2)
    p.shape([(-35.5,0),(-35.5,4.3),(35.5,4.3),(35.5,0)])
    p.line([(-35.5,1.55),(35.5,1.55)],lw=.4,dz=.13)
    p.shape([(-2.61,4.31),(-2.61,96),(2.61,96),(2.61,4.31)])
    p.line([(-1.19,4.31),(-1.19,96)],lw=.36,dz=.13)
    p.shape([(-36.1,72),(-32.3,78.52),(32.3,78.52),(36.1,72)],dz=.3)
    p.shape([(-36.1,72),(-36.1,68.54),(36.1,68.54),(36.1,72)],dz=.3)
    for s in (-1,1):
        u=20.62*s
        p.path([(u-10,75.19),(u-10,77.53,u+10,77.53,u+10,75.19),
                  (u+10,72.85,u-10,72.85,u-10,75.19)],lw=.52,dz=.39)
        p.stroke([(u-8.33,74.25),(u-3.38,75.64,u+3.38,75.64,u+8.33,74.25)],lw=.43,dz=.45)
    p.shape([(-5.41,67.13),(-5.41,81.4),(5.41,81.4),(5.41,67.13)],dz=.54)
    p.circle((0,74.3),2.36,dz=.66)
    p.rim(0,74.3,3.51,1.1,.71)
    return dict(left=p.port(-20.62,75.19),right=p.port(20.62,75.19)),37


def filler(cv,it,x,y):
    """三阀安全吸球。排气、吸液、放液三处玻璃珠单独绘制。"""
    p=Pen(cv,x,y)
    p.path([(-4.2,0),(-4.2,10),(-2.45,12),(-2.45,29),
            (-22,34,-22,59,-3.35,65),(-3.35,79),(3.35,79),(3.35,65),
            (22,59,22,34,3.35,29),(3.35,12),(4.2,10),(4.2,0),(-4.2,0)])
    p.stroke([(-12.61,49),(-11.36,57,-7,58.55,-5.82,59.91)],lw=.43,dz=.16)
    p.path([(3,16.8),(18.2,16.8),(18.2,24.7),(18.2,28,23.4,28,23.4,24.7),
            (23.4,14.31),(23.4,11.2,19.9,11.2),(3,11.2)],dz=.18)
    for u,v,s in ((0,72,"A"),(.4,22.3,"S"),(12,14,"E")):
        p.circle((u,v),4.29,dz=.4)
        p.circle((u,v),2.84,lw=.44,dz=.49)
        if it.get("letters",True):
            cv.text(x+u+(0 if s=="E" else -7.71), y+v-(8.61 if s=="E" else 0),s,6.7,fixed=True,over=True)
    p.rim(0,1.16,4.31,1.27,.4)
    p.line([(-4.19,9.93),(4.19,9.93)],lw=.44,dz=.4)
    return dict(joint=p.port(0,0,(0,-1)),exhaust=p.port(0,79)),26


def petri(cv,it,x,y):
    p=Pen(cv,x,y)
    def oval(w,v,h,dz,edge=.57):
        p.path([(-w,v),(-w,v+h*1.33,w,v+h*1.33,w,v),(w,v-h*1.33,-w,v-h*1.33,-w,v)],
               dz=dz,fill=None,lw=edge)
    p.stroke([(-30,16),(-30,6.22),(-30,-1.65,30,-1.65,30,6.22),(30,16)],dz=.1)
    p.stroke([(-28.75,16),(-28.75,6.36),(-28.75,-.14,28.75,-.14,28.75,6.36),(28.75,16)],lw=.4,dz=.13)
    oval(30,16,5.39,.14)
    if it.get("lid",True):
        p.path([(-31.86,18.2),(-31.86,11.53),(-31.86,4.37,31.86,4.37,31.86,11.53),(31.86,18.2)],dz=.22)
        oval(31.86,18.2,5.62,.29)
        oval(30.53,18.2,4.49,.32,.41)
        p.stroke([(-30,11.53),(-30,5.45,30,5.45,30,11.53)],lw=.38,dz=.33)
    else:oval(28.75,16,4.37,.19,.4)
    return dict(top=p.port(0,16)),33



def setup_ph(s):
    items=[dict(kind="phmeter",id="p",x=-99,y=0,display=s.get("示值","6.86")),
           dict(kind="beaker",id="b",x=0,y=2,W=22,H=41,liquid=.64,scale=True,heat="stirrer",stir=True),
           dict(kind="stand",id="s",x=45,H=109,base=18,clamps=[[85,-42.68,"jaw"]]),
           dict(kind="ph_probe",id="e",x=-2,y=25.88)]
    notes=[]
    if s.get("溶液"):notes.append(dict(at="b.liquid",text=s["溶液"],to=[-24,21]))
    return items,[dict(**{"from":"p.lead","to":"e.lead"},wire=True,radius=13,h=121)],notes


def setup_displace(s):
    """测体积用短管进气、长管排水。该用途下瓶中的液体流出，不按洗气瓶判定。"""
    items=[dict(kind="gas_bottle",id="b",x=0,H=59,W=23,purpose="displace",tubes={"supply":"short","drain":"long"},
                liquid=.83,content=s.get("瓶内","水")),
           dict(kind="cylinder",id="c",x=73,H=62,liquid=s.get("量筒液位",.39),content=s.get("收集液"))]
    return items,[{"from":"b.supply","open":"left","dir":"in","text":s.get("通入","气体"),"len":23},
                  {"from":"b.drain","to":"c.top","into":8,"h":101,"sleeve":True}],[]


def setup_collect(s):
    items=[dict(kind="stand",id="s",x=-21,H=80,base=91,clamps=[[69.98,74.39,"rod"]]),
           dict(kind="test_tube",id="a",x=0,y=4.5,L=79,angle=96,solid=True,heat="burner",
                heat_dx=13,band=52,burner_size=1.196,tubes={"out":"short"}),
           dict(kind="trough",id="b",x=161,entry=33,fill=s.get("瓶内水面",33))]
    notes=([dict(at=[12,54.88],text=s["固体"],to=[23,32])] if s.get("固体") else [])
    return items,[{"from":"a.out","to":"b.in","via":[[131,45.73]],"sleeve":[[0,.49,16]],"radius":4.6}],notes


def setup_column(s):
    items=[dict(kind="stand",id="s",x=-37,H=166,base=64,
                clamps=[[146,28.5,"jaw"],[94,28.5,"jaw"]]),
           # 层析柱的斜口留在接收瓶口上方，避免瓶沿遮挡。
           dict(kind="chromatography",id="a",x=0,y=55,bands=s.get("色带",[.23,.77])),
           dict(kind="conical_flask",id="b",x=0,y=4.5,H=36,W=18,liquid=.28)]
    notes=[]
    if s.get("标仪器",True):
        notes=[dict(at=[4,147],to=[19,6],text="洗脱液"),
               dict(at="a.bed",to=[16,5],text="固定相"),
               dict(at=[2,71],to=[21,7],text="活塞"),
               dict(at=[4.1,10],to=[19,6],text="流出液")]
    return items,[],notes


OBSERVE={f.__name__:f for f in (thermo_read,phmeter,ph_probe,hofmann,cold_finger,separator,
                                 safety_funnel,funnel_stand,filler,petri)}
OBS_SETS={"测定pH":setup_ph,"排水量气":setup_displace,"加热固体排水集气":setup_collect,"柱层析":setup_column}

