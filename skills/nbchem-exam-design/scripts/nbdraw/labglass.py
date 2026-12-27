"""磨口玻璃仪器。接头、夹套和管腔分开绘制，所有接口均由同一坐标变换得到。"""
import math
import numpy as np
from .labpen import Pen, smooth, LW, TUBE
from . import guard


def neck_ports(p, it, ytop, hw, ylong, yshort, ports):
    T = it.get("tubes")
    if not T:
        if it.get("stopper"): p.stopper(ytop, hw)
        return
    if not isinstance(T, dict) or len(T) > 4:
        raise ValueError('瓶塞的 tubes 应为 1 至 4 个命名孔，如 {"in":"long","out":"short"}')
    yt = p.stopper(ytop, hw) if it.get("stopper", True) else ytop
    n = len(T)
    xs = np.linspace(-hw*.49, hw*.49, n) if n > 1 else [0]
    for xx, (nm, k) in zip(xs, T.items()):
        if k not in ("long", "short", "hole"):
            raise ValueError(f"瓶塞孔 {nm} 可写 long、short 或 hole")
        if nm in ("top", "left", "right", "arm", "surface", "powder") or "." in nm:
            raise ValueError(f"瓶塞孔 {nm} 与预留端口或分隔符冲突，请另取名")
        if k != "hole":
            st = ylong if k == "long" else yshort
            w = min(TUBE, 2*hw/(n+.6))
            p.tube([(xx, st), (xx, yt+6)], w=w)
            p.line([(xx-w/2, st), (xx+w/2, st)], dz=1.25, lw=.48)
        ports[nm] = p.port(xx, yt+(6 if k != "hole" else 0))


def round_flask(cv, it, x, y):
    """按各颈与圆腹的交点沿外缘走一圈。颈与腹之间没有横穿管腔的弦。"""
    r = it.get("R", 25)
    w = it.get("nw", 10 if len(it.get("tubes", {})) > 1 else min(7, r*.26))
    n = it.get("necks", 1)
    h, spread = it.get("neck", 20), it.get("spread", 38)
    if n not in (1, 2, 3) or r < 9 or w >= r or h < 4:
        raise ValueError("烧瓶须有 1–3 个颈，R ≥ 9，瓶颈半宽 nw 小于 R，颈长 neck ≥ 4")
    sides = it.get("side", "right")
    if n == 2 and sides not in ("left", "right"): raise ValueError("side 只可写 left 或 right")
    ports, legs, wall = {}, [], []
    p = Pen(cv, x, y)
    for j, name in ((-1, "left"), (0, "top"), (1, "right")):
        if j and (n == 1 or n == 2 and sides != name): continue
        a = math.radians(j * spread)
        hw = min(5.5,r*.213) if j else w
        cut = math.asin(hw/r)
        length = r+it.get("side_neck", 13) if j else math.sqrt(r*r-w*w)+h
        legs.append((a,cut,hw,length,name))
    t = -math.pi
    body = []
    for a, cut, hw, length, name in legs:
        if t > a-cut: raise ValueError("瓶颈重合，请增大 spread 或 R，或减小 nw")
        body.extend((r*math.sin(b), r+r*math.cos(b)) for b in np.linspace(t, a-cut, max(4, int(38*(a-cut-t)))))
        q = Pen(cv, x, y+r, ang=-math.degrees(a))
        b = math.sqrt(r*r-hw*hw)
        for dx, dy in ((-hw,b+.8), (-hw,length-6), (-hw-.55,length), (hw+.55,length),
                       (hw,length-6), (hw,b+.8)):
            body.append(tuple(q.d((dx,dy)) + [0,r]))
        ports[name] = q.port(0, length)
        wall.append((q, length, hw, name))
        t = a + cut
    body.extend((r*math.sin(b),r+r*math.cos(b)) for b in np.linspace(t, math.pi, max(20, int(38*(math.pi-t)))))
    if it.get("flat"):
        body=[(a,max(0,b-r*.103*min(1,max(0,(r*.6-b)/(.497*r))))) for a,b in body]
    clip = p.shape(body)
    if it.get("flat"):p.line([(-.45*r,.78),(.45*r,.78)],lw=.36,dz=.18)
    for q, length, hw, name in wall:
        if it.get("ground"):
            q.shape([(-hw+.6,length-8),(-hw-.49,length),(hw+.49,length),(hw-.6,length-8)],
                    fill="#eff2f3",lw=.48,dz=.11)
        q.rim(0,length,hw+.65,1.38)
        if name in it.get("plug", []): q.stopper(length, hw, 7)
    top = math.sqrt(r*r-w*w) + r + h
    if it.get("side_arm"):
        base = top - h*.45
        a = (w-.32, base)
        b = (w+24, base-24*math.tan(math.radians(20)))
        p.tube([a,b], dz=.33)
        q=Pen(cv,x+b[0],y+b[1],ang=-20,z=3.48)
        q.shape([(-8.5,-1.95),(-.5,-1.53),(-.5,1.53),(-8.5,1.95)],lw=.45)
        q.line([(-8.44,-2.26),(-8.44,2.26)],lw=.61,dz=.16)
        ports["arm"] = p.port(*b, (math.cos(math.radians(20)), -math.sin(math.radians(20))))
    liq = it.get("liquid", 0)
    if liq:
        p.liquid(clip, y+2*r*liq, rows=it.get("rows", True))
        ports["surface"] = p.port(0, 2*r*liq)
    if it.get("solid"):
        p.dots(clip, (-r*.66,.25,r*.66,r*.37), r=min(.9,r*.037), mound=True)
        ports["powder"] = p.port(r*.28,r*.18)
    if it.get("stir"): p.rim(0,3.1,5,2.1,.25)
    neck_ports(p, it, top, w, 5, top-min(h*.62,10), ports)
    return ports, r


def gas_bottle(cv, it, x, y):
    it = it.merged(tubes={"in":"long","out":"short"}, liquid=.45)
    p = Pen(cv,x,y)
    w,h = it.get("W",18), it.get("H",40)
    a = it.get("nw",w*.54)
    if not 4.8 <= a < w or h <= 14: raise ValueError("洗气瓶的 W 要大于颈半宽 nw，且 nw ≥ 4.8，H > 14")
    clip = p.path([(-a,h+13), (-a,h+7),(-a,h+4,-w,h+5,-w,h-3),
                   (-w,3),(-w,0,-w+3,0),(w-3,0),(w,0,w,3),
                   (w,h-3),(w,h+5,a,h+4,a,h+7),(a,h+13)])
    ports = {"top":p.port(0,h+13)}
    p.rim(0,h+13,a+.6,1.5)
    p.line([(-a,h+10.7),(a,h+10.7)], lw=.45)
    if it.get("solid"):
        p.dots(clip,(-w,0,w,h*.75),r=1.03)
    elif it["liquid"]:
        level = h*it["liquid"]
        p.liquid(clip,y+level)
        ports.update(surface=p.port(0,level), liquid=p.port(w*.44,level*.6))
    neck_ports(p,it,h+13,a,3.4,h+5.6,ports)
    return ports,w


def beaker(cv, it, x, y):
    p = Pen(cv, x, y)
    w,h = it.get("W",24),it.get("H",44)
    ports = {"top":p.port(0,h)}
    clip = p.path([(-w-5,h-1.8), (-w-1.4,h), (w+2,h), (w,h-4), (w,7.3),
                   (w,2,w-2,0,w-7.1,0),(-w+7.1,0),(-w+2,0,-w,2,-w,7.3),
                   (-w,h-8),(-w,h-6,-w-5,h-1.8)])
    p.stroke([(-w+2,2.67),(-w+3,1.22,-w+7.1,1.22),(w-7.1,1.22),
              (w-3,1.22,w-2,2.67)],lw=.36,dz=.07)
    if it.get("scale"):
        for k in range(9):
            z=h*(.17+.079*k)
            p.line([(w-4.15-(k%2==0)*3.2,z),(w-1.61,z)],lw=.43,dz=.18)
    level = h*it.get("liquid",.5)
    if level:
        p.liquid(clip, y+level)
        ports.update(surface=p.port(0,level), liquid=p.port(-.60*w,level*.4))
    if it.get("solid"):
        p.dots(clip,(-w*.8,1,w*.8,6),r=.86,mound=True)
    if it.get("stir"):
        p.rim(0,3.43,7.14,2.69,.42)
        p.shape([(-.63,1.86),(.63,1.86),(.63,5.01),(-.63,5.01)],lw=.41,dz=.5)
    inlet = h+it.get("extension",14)
    if it.get("funnel"):
        if level <= 0: guard.issue("倒置漏斗下没有吸收液，请核对 liquid")
        if it.get("tube_in"): raise ValueError("烧杯选 funnel 或 tube_in 其中一种")
        b = min(w*.817,17.8)
        e = level + .58 - it.get("depth",0)
        if abs(it.get("depth",0)) > 1.25: guard.issue("倒置漏斗口与液面相距较远，请核对 depth")
        if e < -1 or e >= h: raise ValueError("倒置漏斗口超出烧杯，请核对 depth")
        neck = e + max(12, b*1.43)
        inlet = max(inlet, neck+5)
        p.path([(-TUBE/2,inlet),(-TUBE/2,neck),(-b,e),(b,e),(TUBE/2,neck),(TUBE/2,inlet)], dz=.4)
        p.rim(0,e,b,1.23,.5)

        ports["rim"] = p.port(0,e-.615,(0,-1))
    elif it.get("tube_in"):
        p.tube([(0,5),(0,inlet)])
    ports["in"] = p.port(0,inlet)
    return ports,w+5


def sep_funnel(cv,it,x,y):
    """分液漏斗与恒压滴液漏斗。阀芯、阀柄、顶塞、平衡臂、磨口逐件绘制。"""
    p = Pen(cv,x,y,ang=it.get("_ang",it.get("angle",0)),z=4)
    pressure = it.get("pressure",False)
    st = it.get("stem",24)
    w = it.get("W",9 if pressure else 13.6)
    low = 26
    hi = it.get("H",55 if pressure else 42)+low
    if not 5 <= w <= 22 or hi < 52: raise ValueError("漏斗的 W 建议 8 至 14，H 不小于 26")
    j = 1.9
    a = min(w*.57, 4.7)
    form=it.get("form","pear")
    if form not in ("pear","globe","cylinder"):raise ValueError("漏斗形状 form 选 pear、globe 或 cylinder")
    if pressure or form=="cylinder":
        clip = p.path([(-j,low-2),(-j,low+1),(-w,low+3,-w,low+7,-w,low+10),
                       (-w,hi-6),(-w,hi-1,-a,hi),(-a,hi+8),(a,hi+8),(a,hi),
                       (w,hi-1,w,hi-6),(w,low+10),(w,low+7,w,low+3,j,low+1),(j,low-2)])
        # 管口在液面上方，另一端接在旋塞下方。管腔从两处轮廓内伸出。
        if pressure:
            p.tube([(w-1,hi-4),(w+6.2,hi-4),(w+6.2,11),(j-.44,7.5)],w=3.1,dz=.3,radius=5.8)
    elif form=="globe":
        z=(low+hi)/2
        clip=p.path([(-j,low-2),(-j,low+1),(-w*.6,low+1,-w,low+9,-w,z),
                     (-w,z+11,-w*.6,hi-2,-a,hi),(-a,hi+8),(a,hi+8),(a,hi),
                     (w*.6,hi-2,w,z+11,w,z),(w,low+9,w*.6,low+1,j,low+1),(j,low-2)])
    else:
        clip = p.path([(-j,low-2),(-j,low+2),(-w*.44,low+10,-w,hi-21,-w,hi-13),
                       (-w,hi-5,-w*.64,hi-3,-a,hi),(-a,hi+8),(a,hi+8),(a,hi),
                       (w*.64,hi-3,w,hi-5,w,hi-13),(w,hi-21,w*.44,low+10,j,low+2),(j,low-2)])
    level = it.get("liquid",.6)
    if level:
        z = low+6 + (hi-low-13)*level
        p.liquid(clip,p.g((0,z))[1])
    p.rim(0,hi+8,a+.85,1.3)
    if it.get("stopper", True):
        p.shape([(-a+.45,hi+8.7),(-a,hi+11.4),(a,hi+11.4),(a-.45,hi+8.7)],dz=.6)
        p.circle((0,hi+14.0),2.56,dz=.61)
    if it.get("joint"):
        p.shape([(-4.3,1),(-3.1,-7.8),(3.1,-7.8),(4.3,1)],dz=.48)
        p.rim(0,1,4.5,1.3,.56)
    p.path([(-j,low-2.32),(-j,12),(-1.28,10),(-1.28,-st),(1.28,-st+1.75),
            (1.28,9),(j,10),(j,low-2.32)],dz=.65)
    p.line([(-1.28,-st),(1.28,-st+1.75)],lw=.4,dz=.71)
    # 玻璃活塞
    v = Pen(cv,*p.g((0,18.0)),ang=-45+it.get("_ang",it.get("angle",0)),z=5.1)
    v.rim(0,0,6.0,2.08,.05)
    v.circle((0,0),3.78,dz=.09)
    v.circle((0,0),2.49,lw=.49,dz=.10)
    if pressure:
        p.line([(1.81,7.56),(2.4,7.74)],lw=1.62,dz=.74,color="white")
    p.line([(-2.35,18.7),(2.35,18.7)],lw=.44,dz=1.27)
    p.line([(-2.35,17.3),(2.35,17.3)],lw=.44,dz=1.27)
    ports = {"top":p.port(0,hi+8),"tip":p.port(0,-st,(0,-1)), "valve":p.port(0,18)}
    if level:
        ports.update(surface=p.port(0,z),liquid=p.port(0,low+4+(z-low-4)*.46))
    return ports,w+(6.5 if pressure else 0)


def _side_arm(p, side, height, width):
    """接水支管与外套相切，末端有三节宝塔口。"""
    s, y, w = side, height, width
    extent = w+6.1
    for j in (-1,1):
        p.stroke([(s*w, y+j*5.0),(s*w,y+j*2.05,s*(w+1.45),y+j*1.52,s*(w+3.45),y+j*1.52),
                  (s*extent,y+j*1.52)], dz=.11)
    for k in range(3):
        a = extent+2.85*k
        b = a+2.9
        p.shape([(s*a,y-2.12),(s*b,y-1.48),(s*b,y+1.48),(s*a,y+2.12)],lw=.56,dz=.16)
    return p.port(s*(extent+8.6),y,(s,0))


def condenser(cv,it,x,y):
    """原点在近端磨口。球泡和蛇管均为一条连续通道，水口按旋转后的实际高度排序。"""
    angle = it.get("angle",90)
    p = Pen(cv,x,y,ang=angle-90,z=3.55)
    style = it.get("style","straight")
    if style not in ("ball","straight","coil"):
        raise ValueError("冷凝管 style 选 ball（球形）、straight（直形）、coil（蛇形）")
    L = it.get("L",96 if it.get("on") else 117)
    n = it.get("bulbs",4) if style == "ball" else it.get("turns",6) if style == "coil" else 0
    if L < 56 or L > 450 or type(n) is not int or (style!="straight" and not 2 <= n <= 12):
        raise ValueError("冷凝管长 L 应为 56 至 450，球泡数 bulbs 或盘曲数 turns 为 2 至 12 的整数")
    lo, hi = .103*L, L*.875
    w = min(8.3,max(5.65,(L+18)*.051))
    inner = 2.42 if style == "straight" else w*.38
    outer = .79*w
    if style == "coil": w = max(w,7.6)
    if n and (hi-lo-6)/n < (8.2 if style == "ball" else 5.8):
        raise ValueError("冷凝管过短，增大 L 或减少球泡、盘曲数")
    if it.get("joint"):
        p.rim(0,0,outer+.94,1.55,dz=.14)
    # 内磨口和外磨口。与烧瓶相接时近端伸进去，裸管也保留锥度。
    tint="#eff2f3" if it.get("ground",not it.get("on")) else "white"
    p.shape([(-.74*outer,-9),(-.88*outer,0),(.88*outer,0),(.74*outer,-9)],fill=tint,dz=.15)
    if it.get("on") and not it.get("joint"):
        p.tube([(0,-10.2),(0,-7.65)],dz=.18)
    p.shape([(-.86*outer,L-2),(-outer,L+8),(outer,L+8),(.86*outer,L-2)],fill=tint,dz=.15)
    p.rim(0,L+8,outer+.5,1.9,dz=.21)
    if it.get("cap"):
        p.stopper(L+9,outer,h=6,dz=.62)
        p.tube([(0,L+4.2),(0,L+12.25)],dz=.76)
    for s in (-1,1):
        p.stroke([(s*.74*outer,0),(s*.74*outer,lo)], dz=.08)
        p.stroke([(s*.9*outer,L-2),(s*.9*outer,hi)],dz=.08)
    # 水套只在两肩收口，不用长横线封住冷凝通道。
    bore = 1.17 if style == "coil" else inner+.97
    for sign in (-1,1):
        for u,neck in ((lo,.74*outer),(hi,.9*outer)):
            p.line([(sign*max(w-2,neck),u),(sign*bore,u)],lw=.46)
    # 支管的缺口直接开在夹套上，管腔线不穿过支口。
    side = it.get("water_side",1)
    if side not in (1,-1): raise ValueError("water_side 只可取 1 或 -1")
    same = it.get("same_side",abs(p.d((0,1))[1])>.7)
    if not same and "water_side" not in it and p.d((1,0))[1]>0: side=-1
    y1,y2 = lo+min(8.3,(hi-lo)*.145), hi-min(8.3,(hi-lo)*.145)
    near = side if same or p.d((0,1))[1]>=0 else -side
    arms=[(near,y1),(near if same else -near,y2)]
    for s in (-1,1):
        path=[(s*(w-2),lo),(s*w,lo,s*w,lo+2.6)]
        for sign,yy in arms:
            if s==sign:
                p.stroke(path+[(s*w,yy-5)])
                path=[(s*w,yy+5)]
        p.stroke(path+[(s*w,hi-2.6),(s*w,hi,s*(w-2),hi)])
    ends=[_side_arm(p,s,t,w) for s,t in arms]
    if style == "coil":
        # 交替半周，转弯处两侧共用竖直切线。内外壁取同一条曲线描边。
        dy=(hi-lo-4)/(2*n)
        turns=[(0,lo)]+[((-1)**k*(w-2.35),lo+2+(k+.5)*dy) for k in range(2*n)]+[(0,hi)]
        path=turns[:1]
        for (x0,y0),(x1,y1) in zip(turns,turns[1:]):
            a=min(.51*dy,.54*(y1-y0))
            path.append((x0,y0+a,x1,y1-a,x1,y1))
        p.stroke(path,lw=2.34,dz=.42,capstyle="butt")
        p.stroke(path,lw=1.22,dz=.43,ec="white",capstyle="butt")
    else:
        for s in (-1,1):
            path=[(s*(inner+.97),lo),(s*inner,lo+1.1,s*inner,lo+2.3)]
            if style=="ball":
                step = (hi-lo-5)/n
                for j in range(n):
                    u = lo+2.5+j*step
                    a,b = u+.092*step,u+.908*step
                    m = (a+b)/2
                    bmax = s*min(.82*w,inner+(b-a)*.223)
                    path.extend([(s*inner,a),
                                 (s*(inner+.3),a+step*.046,bmax,a+.138*step,bmax,m),
                                 (bmax,b-.138*step,s*(inner+.3),b-step*.046,s*inner,b)])
            path += [(s*inner,hi-2.3),(s*inner,hi-1.1,s*(inner+.97),hi)]
            p.stroke(path, lw=.56, dz=.15)
    ports={"start":p.port(0,-9,(0,-1)),"end":p.port(0,L+(12.25 if it.get("cap") else 9))}
    ends.sort(key=lambda a:a[0][1])
    water = it.get("water",True)
    if water and abs(ends[0][0][1]-ends[1][0][1])<.1:
        guard.issue("两个水口等高，无法按高度标进出水，请调整 angle、same_side 或关闭 water")
    for j, (g,d) in enumerate(ends):
        ports[("water_in","water_out")[j]]=(g,d)
        if water:
            pos = g+d*(5 if abs(d[0])>.6 else 7)
            cv.text(*pos,("进水","出水")[j],8.3,
                    ha="center" if abs(d[0])<=.6 else ("left" if d[0]>0 else "right"))
    return ports,w+15
