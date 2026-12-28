"""实验装置中文索引。一个名称对应一份可直接生成的 JSON；同义词不重复计入图册。"""
import json

CATALOG={}
ALIASES={"锥瓶":"锥形瓶","酸滴定管":"酸式滴定管","碱滴定管":"碱式滴定管",
         "电子秤":"电子天平","铁台架":"铁架台",
         "Kipp":"启普发生器","索克斯利提取器":"索氏提取器","脂肪提取器":"索氏提取器",
         "薄层层析板":"薄层色谱板","TLC":"薄层色谱板","TLC板":"薄层色谱板",
         "水准瓶":"量气管与水准瓶","量气管":"量气管与水准瓶","压强计":"U形压差计",
         "U型压差计":"U形压差计","滴定读数":"滴定管读数","量筒刻度":"量筒读数",
         "球形分液斗":"球形分液漏斗","恒压滴加漏斗":"恒压滴液漏斗","电流计":"灵敏电流计",
         "砂芯气体洗瓶":"砂芯洗气瓶","Allihn":"球形冷凝管","Liebig":"直形冷凝管",
         "球型冷凝管":"球形冷凝管","直型冷凝管":"直形冷凝管","冷凝管":"直形冷凝管",
         "蛇型冷凝管":"蛇形冷凝管","冷凝器":"直形冷凝管","三口烧瓶":"三颈烧瓶",
         "二口烧瓶":"二颈烧瓶","双口烧瓶":"二颈烧瓶","抽滤瓶":"吸滤瓶","双颈烧瓶":"二颈烧瓶",
         "恒压漏斗":"恒压滴液漏斗","恒压分液漏斗":"恒压滴液漏斗","防倒吸":"倒置漏斗吸收",
         "三通管":"三通","硬质管":"硬质玻璃管","洗气装置":"洗气瓶",
         "橡胶塞":"实心塞","橡皮塞":"实心塞","单孔橡皮塞":"单孔塞","双孔橡皮塞":"双孔塞","三孔橡皮塞":"三孔塞","坩埚":"带盖坩埚","滴管":"胶头滴管","量气注射器":"气体注射器",
         "冷凝回流":"回流","双温区":"双温区管式炉","洗瓶":"塑料洗瓶",
         "U型管":"U形管","U型干燥管":"U形干燥管","抽气瓶":"吸滤瓶","尾接管":"牛角管"}

def part(group,name,kind,**opts):
    CATALOG[name]=(group,{"kind":kind,**opts})


def setup(name,**opts):
    CATALOG[name]=("成套装置",{"成套":name,**opts})


for group,entries in [
    ("烧瓶与反应容器",[
        ("圆底烧瓶","round_flask",{}),("二颈烧瓶","round_flask",{"necks":2,"ground":True}),
        ("三颈烧瓶","round_flask",{"necks":3,"ground":True}),("蒸馏烧瓶","round_flask",{"side_arm":True,"neck":31}),
        ("锥形瓶","conical_flask",{"scale":True}),("吸滤瓶","conical_flask",{"side_arm":True}),
        ("硬质玻璃管","hard_tube",{"solid":False}),("试管","test_tube",{}),("试管架","rack",{})]),
    ("冷凝与分馏",[
        ("球形冷凝管","condenser",{"style":"ball","water":False}),
        ("直形冷凝管","condenser",{"style":"straight","water":False}),
        ("蛇形冷凝管","condenser",{"style":"coil","water":False}),
        ("刺形分馏柱","column",{}),("填料分馏柱","column",{"style":"packed"}),
        ("牛角管","receiver",{}),("减压接液管","receiver",{"branch":True,"leg":35})]),
    ("滴加与过滤",[
        ("恒压滴液漏斗","sep_funnel",{"pressure":True}),("分液漏斗","sep_funnel",{}),
        ("长颈漏斗","long_funnel",{}),("普通漏斗","plain_funnel",{}),
        ("带滤纸漏斗","plain_funnel",{"paper":True}),("布氏漏斗","buchner",{"joint":False}),
        ("胶头滴管","dropper",{"drop":True})]),
    ("洗气与干燥",[
        ("洗气瓶","gas_bottle",{}),("安全瓶","gas_bottle",{"liquid":0,"tubes":{"in":"short","out":"short"}}),
        ("球形干燥管","drying_tube",{}),("U形干燥管","u_tube",{}),("U形管","u_tube",{"liquid":.52}),
        ("倒置漏斗吸收","beaker",{"funnel":True}),("集气瓶","gas_jar",{}),("排水集气","trough",{})]),
    ("接管与塞子",[
        ("直导管","tube_link",{"style":"straight"}),("直角导管","tube_link",{}),
        ("双弯导管","tube_link",{"style":"bridge"}),("多弯导管","tube_link",{"style":"swan"}),
        ("U形导管","tube_link",{"style":"u"}),("磨口接管","adapter",{}),
        ("三通","tee",{}),("玻璃活塞","tap",{}),("实心塞","plug",{}),
        ("单孔塞","plug",{"holes":1}),("双孔塞","plug",{"holes":2}),("三孔塞","plug",{"holes":3})]),
    ("计量与测量",[
        ("容量瓶","volumetric_flask",{"mL":100}),("量筒","cylinder",{}),
        ("移液管","pipette",{"mL":25}),("刻度吸量管","pipette",{"bulb":False}),
        ("酸式滴定管","burette",{"style":"acid"}),("碱式滴定管","burette",{"style":"base"}),
        ("温度计","thermometer",{}),("气体注射器","syringe",{})]),
    ("加热与支撑",[
        ("铁架台","stand",{"clamps":[[54,38,"ring"],[114,35,"jaw"]]}),("酒精灯","burner",{}),
        ("陶土网","gauze",{}),("管式炉","tube_furnace",{"zones":1}),
        ("双区管式炉","tube_furnace",{"zones":2}),("瓷舟","boat",{}),("电热套","mantle",{}),
        ("磁力搅拌器","stirrer",{}),("带盖坩埚","crucible",{}),("蒸发皿","dish",{})]),
    ("容器与辅助仪器",[
        ("烧杯","beaker",{"liquid":0,"scale":True}),("水槽","water_bath",{}),("表面皿","watch_glass",{}),
        ("广口瓶","reagent_bottle",{"wide":True}),("细口瓶","reagent_bottle",{}),
        ("塑料洗瓶","bottle_wash",{}),("研钵","mortar",{}),("玻璃棒","rod",{})]),
]:
    for name,kind,opts in entries: part(group,name,kind,**opts)

part("读数与观察","滴定管读数","reading",style="burette",reading=12.36)
part("读数与观察","量筒读数","reading",style="cylinder",reading=32.6)
part("读数与观察","刻度吸量管读数","reading",style="pipette",capacity=10,step=.1,reading=3.28)
for key,kind,opts in [
        ("升降台","lift",{}),("三脚架","tripod",{}),("泥三角","triangle",{}),
        ("本生灯","bunsen",{}),("恒温水浴锅","bath_unit",{"display":"60.0"}),
        ("沙浴锅","bath_unit",{"sand":True}),("铁夹","clamp",{}),
        ("螺旋止水夹","pinch",{}),("弹簧止水夹","pinch",{"style":"spring"}),
        ("坩埚钳","tongs",{}),("镊子","forceps",{}),("药匙","spoon",{}),("试管刷","brush",{})]:
    part("夹持与辅助工具" if kind not in ("lift","tripod","triangle","bunsen","bath_unit") else "加热与支撑",key,kind,**opts)
part("计量与测量","电子天平","balance",display="0.00 g")
part("计量与测量","分析天平","balance",display="0.0000 g",hood=True)
part("计量与测量","托盘天平","beam_balance")


part("洗气与干燥","干燥器","desiccator")
part("洗气与干燥","真空干燥器","desiccator",vacuum=True)
part("洗气与干燥","干燥塔","tower")
part("洗气与干燥","砂芯洗气瓶","wash_head")
part("洗气与干燥","磨口洗气瓶","wash_head",disc=False)
part("计量与测量","U形压差计","manometer",diff=16)


part("冷凝与分馏","空气冷凝管","air_cooler")
part("层析与提取","索氏提取器","extractor")
part("层析与提取","层析柱","chromatography")
part("层析与提取","薄层色谱板","developing",style="plate",spots=[[.21,.67],[.21],[.67]])
part("层析与提取","薄层展开缸","developing",style="jar",spots=[[.21,.67],[.21],[.67]])
part("层析与提取","纸层析","developing",style="paper",spots=[[.16,.43,.72]])


part("电化学","板状电极","electrode")
part("电化学","石墨棒电极","electrode",style="rod",W=3.66)
part("电化学","网状电极","electrode",style="mesh",W=6.8)
part("电化学","盐桥","salt_bridge")
part("电化学","灵敏电流计","meter",symbol="G")
part("电化学","电压表","meter",symbol="V",needle=.37)
part("电化学","直流电源","source",display="6.0 V")


part("烧瓶与反应容器","平底烧瓶","round_flask",flat=True)
part("烧瓶与反应容器","长颈烧瓶","round_flask",neck=54,nw=5.12)
part("烧瓶与反应容器","具支试管","test_tube",side_arm=True)
part("烧瓶与反应容器","刻度试管","test_tube",scale=True,L=75)
part("滴加与过滤","球形分液漏斗","sep_funnel",form="globe",H=34,W=16.57)
part("滴加与过滤","筒形滴液漏斗","sep_funnel",form="cylinder",H=54,W=8.26)


part("烧瓶与反应容器","启普发生器","kipp")
part("计量与测量","量气管与水准瓶","gas_meter",level=.49,diff=0)
part("洗气与干燥","鼓泡器","bubbler")


part("烧瓶与反应容器","碘量瓶","iodine_flask")
part("烧瓶与反应容器","梨形烧瓶","pear")
part("烧瓶与反应容器","茄形烧瓶","pear",slender=True)
part("计量与测量","比重瓶","density_flask")
part("计量与测量","称量瓶","weigh_bottle")
part("夹持与辅助工具","燃烧匙","spoon_flame")
part("夹持与辅助工具","洗耳球","rubber_bulb")
part("夹持与辅助工具","木试管夹","wood_clip")
part("容器与辅助仪器","滴瓶","drop_bottle")
part("容器与辅助仪器","比色管","color_tube")
part("容器与辅助仪器","比色管架","color_rack")
part("容器与辅助仪器","比色皿","cuvette")
part("容器与辅助仪器","点滴板","spotplate")
part("容器与辅助仪器","玻璃钟罩","bell")


part("接管与塞子","Y形管","fork")
part("接管与塞子","三通活塞","fork",switch=True)
part("接管与塞子","玻璃塞","glass_head",style="sealed")
part("接管与塞子","气体导入管","glass_head",style="inlet")
part("接管与塞子","磨口变径管","glass_head",style="reducer")
part("接管与塞子","温度计接头","glass_head",style="thermo")
part("接管与塞子","克氏接头","glass_head",style="claisen")
part("接管与塞子","橡胶气球","balloon")
part("冷凝与分馏","蒸馏头","glass_head",style="distill")
part("洗气与干燥","直形干燥管","drying_arm")
part("洗气与干燥","弯形干燥管","drying_arm",bent=True)
part("滴加与过滤","水流抽气泵","aspirator")
part("滴加与过滤","砂芯漏斗","sintered")


part("读数与观察","温度计读数","thermo_read",reading=23.6,step=1)
part("计量与测量","台式pH计","phmeter",display="7.00")
part("计量与测量","复合玻璃电极","ph_probe")
part("电化学","霍夫曼电解器","hofmann",left=20,right=10)
part("冷凝与分馏","冷指冷凝器","cold_finger")
part("冷凝与分馏","分水器","separator")
part("滴加与过滤","安全漏斗","safety_funnel")
part("夹持与辅助工具","三阀吸球","filler")
part("加热与支撑","漏斗架","funnel_stand")
part("容器与辅助仪器","培养皿","petri")


setup("制气",固体="固体甲",液体="溶液乙",净化=["洗气液"],尾气="吸收液")
setup("回流",瓶内="反应液",加热="水浴",滴加="溶液甲",温度计=True)
setup("蒸馏",瓶内="混合液",接收="馏分")
setup("滴定",滴定管="标准溶液",锥形瓶="待测液")
setup("抽滤",滤饼="滤饼")
setup("过滤")
setup("分液",上层="上层液",下层="下层液")
setup("双温区管式炉",液体="溶液甲",固体="固体乙",洗气液="洗气液",通入="N2",样品="样品",吸收液="水")


setup("索氏提取",样品="试样",瓶内="溶剂")


setup("盐桥原电池",左极="锌片",右极="铜片",左液="ZnSO4溶液",右液="CuSO4溶液",盐桥="盐桥",指针=.32)
setup("隔膜电解池",左极="电极甲",右极="电极乙",左液="溶液甲",右液="溶液乙",膜名="隔膜")


setup("滴定前后读数",初读数=.48,终读数=20.16,量程=25,分度=.1)
setup("容量瓶定容",容量=100,偏差=-1.55)
setup("启普发生器对照",左图="甲",右图="乙")


setup("测定pH",示值="6.86",溶液="待测液")
setup("排水量气",通入="气体",瓶内="水",量筒液位=.39)
setup("加热固体排水集气",固体="固体试样")
setup("柱层析",色带=[.23,.77])

ALIASES.update({"pH计":"台式pH计","pH电极":"复合玻璃电极","玻璃电极":"复合玻璃电极",
                "水电解器":"霍夫曼电解器","霍夫曼电解水装置":"霍夫曼电解器","分水计":"分水器",
                "冷指":"冷指冷凝器","三用吸球":"三阀吸球","三阀安全吸球":"三阀吸球",
                "温度计刻度":"温度计读数","气体体积测量":"排水量气","pH测定":"测定pH"})


def _numbers():
    counts={"S":0,"A":0}
    codes={}
    for name,(group,_) in CATALOG.items():
        key="S" if group=="成套装置" else "A"
        counts[key]+=1
        codes[name]=f"{key}{counts[key]:02d}"
    return codes


CODES=_numbers()
INDEX={code:title for title,code in CODES.items()}
FOLDED={key.casefold():value for key,value in {**{n:n for n in CATALOG},**ALIASES,**INDEX}.items()}


def resolve(name):
    if not isinstance(name,str): raise ValueError("请按中文名称选取仪器，运行 draw.py --parts 列出图册")
    return FOLDED.get(name.strip().casefold(),name.strip())


def preset(name):
    import difflib
    from copy import deepcopy
    title=resolve(name)
    if title=="仪器对照":
        return dict(type="apparatus",对照=["直形冷凝管","球形冷凝管","蛇形冷凝管","冷指冷凝器"],
                    标名称={"学生版":False,"教师版":True})
    if title not in CATALOG:
        hits=difflib.get_close_matches(title,list(CATALOG),3,.3)
        raise ValueError("图册中没有“"+title+"”。"+("相近项有 "+"、".join(hits)+"。" if hits else "")+"运行 draw.py --parts 查询。")
    spec=deepcopy(CATALOG[title][1])
    if "成套" in spec: return dict(type="apparatus",**spec)
    return dict(type="apparatus",items=[dict(id="a",**spec)])


def item(it):
    """中文只作为入口，保留 guard.Spec 对自定义字段的跟踪。"""
    name=it.get("仪器",it.get("kind"))
    if "仪器" in it and "kind" in it: raise ValueError("仪器中文名与 kind 二选一")
    if not isinstance(name,str): raise ValueError("每件仪器要写 kind 或 仪器")
    if "仪器" not in it and resolve(name) not in CATALOG:
        return it
    data=preset(name)
    if "成套" in data: raise ValueError(f"“{name}”是成套装置，请把 成套 写在最外层")
    if "对照" in data: raise ValueError("对照 请写在最外层")
    d=data["items"][0]
    d.pop("id")
    kind=d.pop("kind")
    it["kind"]=kind
    if kind=="condenser" and it.get("on"): d["water"]=True
    for key,value in d.items(): it.setdefault(key,value)
    return it


def lookup(q=""):
    q=q.strip()
    out=[]
    for name,(section,opts) in CATALOG.items():
        terms=[section,name,opts.get("kind",""),CODES[name]]+[k for k,v in ALIASES.items() if v==name]
        if q and not any(q.casefold() in a.casefold() for a in terms):
            continue
        out.append(f"{CODES[name]}  {section}  {name}  "+json.dumps(preset(name),ensure_ascii=False,separators=(",",":")))
    return out
