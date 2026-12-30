#!/usr/bin/env python3
"""开工前问清需求：读用户的原话，分出已经说清的、必须问的、可以用默认值的，生成一轮提问。只用标准库。

  python scripts/intake.py "帮我出几道化学题"
  python scripts/intake.py "高二选必2第二章说理题，不要晶体和配位，简单点"
  python scripts/intake.py "帮我讲评这次月考" --file 成绩.xlsx 试卷.docx     用户附了文件时写上
  python scripts/intake.py "原话" --answers "1A 2C 3B"     用户按编号回答后，合成需求卡（原话要和第一次相同）
  python scripts/intake.py "原话" --answers "你定"          用户说“你定”“都行”：全用推荐项
  python scripts/intake.py "原话" --set 范围=选必1第三章 题量=6   用户用自己的话回答的项
  python scripts/intake.py "原话" --json                   输出 JSON，有选项卡片的环境（如 AskUserQuestion）直接用
  python scripts/intake.py "原话" --auto                   不能提问的场合：缺项用默认值，不能代替授权，列出假设

输出分两块：给 Agent 看的分析，和一段可以原样发给用户的话。发出问题后就停下，等用户回答。
会话模型先读上下文并用 --intent 理解.json 交给程序核算。--set 留给教师的自由补答。
"""
import argparse, json, re, sys
from nbflow.quantities import num, NUM as _QN, POINTS

BOOKS = {   # 人教版（2019 年版）五册章名，已与教材目录核对
    "必修第一册": {1: "物质及其变化", 2: "海水中的重要元素——钠和氯", 3: "铁 金属材料", 4: "物质结构 元素周期律"},
    "必修第二册": {5: "化工生产中的重要非金属元素", 6: "化学反应与能量", 7: "有机化合物", 8: "化学与可持续发展"},
    "选择性必修1": {1: "化学反应的热效应", 2: "化学反应速率与化学平衡", 3: "水溶液中的离子反应与平衡", 4: "化学反应与电能"},
    "选择性必修2": {1: "原子结构与性质", 2: "分子结构与性质", 3: "晶体结构与性质"},
    "选择性必修3": {1: "有机化合物的结构特点与研究方法", 2: "烃", 3: "烃的衍生物", 4: "生物大分子", 5: "合成高分子"},
}
SEL = [("选择性必修1", r"选择性必修\s*第?\s*[1一]|选必\s*第?\s*[1一]|选修\s*[1一四](?!\d)|化学反应原理"),
       ("选择性必修2", r"选择性必修\s*第?\s*[2二]|选必\s*第?\s*[2二]|选修\s*[2二](?!\d)|物质结构与性质"),
       ("选择性必修3", r"选择性必修\s*第?\s*[3三]|选必\s*第?\s*[3三]|选修\s*[3三五](?!\d)|有机化学基础")]
REQ = [("必修第一册", r"必修\s*第?\s*[1一]\s*册?|必修上"), ("必修第二册", r"必修\s*第?\s*[2二]\s*册?|必修下")]
TOPICS = [   # (关键词, 范围名, 册, 章)；只收不易误认的说法
    (r"晶胞", "晶胞", "选择性必修2", 3), (r"晶体", "晶体", "选择性必修2", 3), (r"配位|配合物|超分子", "配合物与超分子", "选择性必修2", 3),
    (r"杂化|键角|空间结构|价层电子对|分子的?极性|极性分子|氢键|范德华力|手性", "分子结构与性质", "选择性必修2", 2),
    (r"电子排布|轨道表示式|电离能|电负性", "原子结构与性质", "选择性必修2", 1),
    (r"反应热|焓变|盖斯|热化学方程式", "化学反应的热效应", "选择性必修1", 1),
    (r"反应速率|化学平衡|平衡常数|平衡移动|反应历程|活化能", "化学反应速率与化学平衡", "选择性必修1", 2),
    (r"电离平衡|盐类?水解|沉淀溶解|Ksp|pH|滴定|缓冲|分布系数", "水溶液中的离子反应与平衡", "选择性必修1", 3),
    (r"原电池|电解|电化学|电池|金属腐蚀|电极反应", "化学反应与电能", "选择性必修1", 4),
    (r"有机推断|合成路线|官能团|同分异构|有机", "有机化学", "选择性必修3", None),
    (r"硫及其化合物|二氧化硫|浓硫酸|氮及其化合物|硝酸|氨气|氮的氧化物|无机非金属材料", "化工生产中的重要非金属元素", "必修第二册", 5),
    (r"钠及其化合物|过氧化钠|碳酸钠|氯及其化合物|氯气|次氯酸", "钠和氯", "必修第一册", 2),
    (r"离子浓度", "离子浓度", None, None),
    (r"物质的量浓度|溶液的稀释|稀释与定容", "物质的量浓度", "必修第一册", 2),
    (r"物质的量(?!浓度)|阿伏加德罗", "物质的量", "必修第一册", 2),
    (r"铁及其化合物|亚铁|铁盐|金属材料", "铁 金属材料", "必修第一册", 3),
    (r"氧化还原|离子反应|离子方程式|物质的分类", "物质及其变化", "必修第一册", 1),
    (r"周期律|周期表|化学键|元素推断", "物质结构 元素周期律", "必修第一册", 4),
    (r"工艺流程|化工流程", "工艺流程（综合）", None, None), (r"实验", "化学实验（综合）", None, None),
    (r"反应原理", "反应原理（综合）", "选择性必修1", None), (r"物质结构|物构", "物质结构（综合）", "选择性必修2", None),
    (r"元素化合物", "元素化合物（综合）", None, None)]
TYPES = [("说理题", r"说理|简答|解释原因|原因分析"), ("压轴题", r"压轴"), ("单选", r"单选|(?<!非)选择题"), ("多选", r"多选|不定项"),
         ("非选择大题", r"大题|非选择|综合题|主观题"), ("实验题", r"实验题|实验探究"), ("计算题", r"计算题"),
         ("有机推断题", r"有机推断|推断题"), ("工艺流程题", r"工艺流程题|流程题"), ("填空题", r"填空")]
USES = [("课后作业", r"作业|课后"), ("课堂学案", r"(?:课堂|导)?学案"), ("课堂练习", r"课堂(?!学案)|课上|随堂|上课用"), ("校本周练",r"校本周练"), ("周练",r"(?<!校本)周练"), ("周测",r"周测"), ("单元测验", r"单元测|小测|测验"),
        ("月考", r"月考"), ("期中考试", r"期中"), ("期末考试", r"期末"), ("联考", r"联考"),
        ("选考模拟", r"模拟|押题|适应性"), ("复习讲义", r"二轮|一轮|三轮|复习|讲义"), ("竞赛启蒙", r"竞赛"), ("课件", r"课件|PPT|ppt")]
PROV = r"北京|天津|上海|重庆|河北|山西|辽宁|吉林|黑龙江|江苏|安徽|福建|江西|山东|河南|湖北|湖南|广东|广西|海南|四川|贵州|云南|陕西|甘肃|青海|宁夏|新疆|内蒙古|西藏"
TASKS = {   # 必问：缺了就问；宜问：还有名额时问；big：成品大、返工代价高，必问齐了也问宜问
    "命题": dict(must=["年级", "范围"], should=["题型", "用途", "难度"], next="references/handbook.md“命题主流程”第 1 步"),
    "专题": dict(must=["年级", "范围"], should=["用途", "难度", "题量"], next="references/topic-design.md"),
    "组卷": dict(must=["年级", "用途"], should=["卷型", "范围", "难度"], big=True, next="references/blueprint.md 与 typography.md"),
    "文献改题": dict(must=["素材"], should=["年级", "题型", "用途"], next="references/context-literature.md"),
    "讲评": dict(must=["材料"], should=["数据", "年级"], next="references/item-analysis.md"),
    "审题": dict(must=["材料"], should=[], next="references/review-checklist.md"),
    "改题": dict(must=["材料"], should=["改法"], next="references/review-checklist.md 与 item-writing.md"),
    "解析": dict(must=["材料"], should=["交付"], next="references/explain-scoring.md"),
    "配图": dict(must=["画什么"], should=[], next="references/drawing.md 开头“照着做的五步”"),
}
ORDER = ["年级", "进度", "范围", "排除", "题型", "题量", "难度", "用途", "卷型", "时长", "教材", "配图", "素材", "材料", "数据", "改法", "画什么", "规格", "交付"]


def short(v):
    return v.replace("选择性必修", "选必").replace("必修第一册", "必修一").replace("必修第二册", "必修二")


# 改一道已有的题：说到题中某一处，又说要改，就是改题，不能当成重新命题或组卷
PART = r"第\s*[（(]?\s*[0-9一二三四五六七八九十]+\s*[）)]?\s*(?:小?问|小题|空|题)|最后一?(?:小?问|空|题)|末[问空]|小问|设问|问法|题干|这[道个]?(?:大|小|选择|有机|实验)?题|原题|选项|答案|解析|路线|细则|这[份套张].{0,6}(?:卷|题)|图[里中]"
EDIT = r"只改|修改|改编|改[一改]?下|改改|改[成为写短长简难得的掉]|换[一个成掉种]|缩短|压缩|精简|降.{0,4}难|提高.{0,3}难度|加难|重[做设写构]|补[上充全]|删[掉去]|简化|调整|优化|不(?:是)?(?:很|太)?满意|太[难易长简]|偏[难易]|润色"
NEW = r"(?:想要|需要|给我|出|命|编|来|组|设计|生成|写)(?:制|成)?(?:一|几|两|三|四|五|六|七|八|九|十|[0-9]|套|份|个|道|点|些)"
LIT = r"(文献|论文|新闻|时事|报道|研究|DOI|doi).{0,20}(改|编|出|命|变).{0,8}题|10\.\d{4,}/"
ORGANIC = r"合成路线|有机合成|有机推断|有机.{0,6}路线|路线.{0,10}有机|官能团(?:的)?保护|脱保护|键线式|结构简式"
NOFIG = r"纯文字|只用文字|(?:不需要|不必|无需|不要|不用|别|不|无)(?:再)?(?:配|画|绘制|绘|加|插|带)?图(?!例|注|题|标|名|中|中文字)"



# “套”也可量装置；先看交付物。题号、用途（如“试卷用图”）不等于出题。
_DRAW = r"重画|重绘|补画|补绘|绘制|绘出|画出|画一下|画|绘一|作图|作一张图|制图|出图(?=[:：，,]|$)|配图(?=[:：，,]|$)"
_FIGURE = r"装置|仪器|示意图|结构式|结构简式|键线式|电子式|晶胞|曲线|路线图|配图|线稿|图"
_EXAM_ACTION = (
    r"(?:(?<![画绘标])出|命制|组|编写|编制|编|改编|设计|拟|写|做|生成|完成|制作|给我|要|来)(?:一|几|两|[\d三四五六七八九十]+)?"
    r"(?:道|份|套|张|组|个)?[^，。；,;！!？?\n]{0,24}?(?:试卷|模拟卷|考卷|练习卷|单元卷|月考卷|期中卷|期末卷|"
    r"试题|选择题|填空题|判断题|大题|小题|实验题|综合题|计算题|推断题|题组|练习题|题目|题(?!图))"
    r"|出题|命题|编题|改题|审题|组卷|另出|评分细则|评分标准|要求学生|请学生|让学生画"
    r"|(?:出|编|组|来|做|要|拟)一(?:套|份|张)(?:卷|练习|测试)|一套(?:选择题|填空题|练习题)"
    r"|(?:附|配|加|给|带)(?:上|带)?(?:一|几|两|[0-9三四五六七八九十]+)道"
)


WORKSHEET = r"(?:出|制作|做|布置|生成|给我|命制|编写|设计|来)(?:一|1)?(?:份|套|张|次)?[^，,。；;\n画绘]{0,24}(?<!用于)(?<!供)(?:作业|学案)(?!用的|上用的|用图|配图|插图|中的图|的图)"


def drawing_target(text):
    """None 表示没有单独要图；空串表示只说了画图；其余保留对象和附加要求。"""
    t = re.sub(r"\s+", "", text).strip("。！!？?，,；;")
    # 不把“用于试卷”“不要出题”“不用组卷”当成第二项交付。
    t = re.sub(r"(?:不要|不用|无需|不必|不需要|别|不)(?:再)?(?:给我|帮我)?(?:(?:出|编|组|做|给|写|生成)(?:一[道份套张])?(?:试卷|试题|卷子|卷|题目|题)|命题|改题|审题|写解析|给答案|评分细则|试题|题目|试卷)", "", t)
    t = re.sub(r"(?:也)?(?:不要|不用|无需|不必|别)(?:再)?问(?:年级|用途|卷型|进度|任何问题)(?:[、和与](?:年级|用途|卷型|进度))*", "", t)
    # “不要图例”“不要画水流箭头”限定画面内容；“不要画图”才是否定绘图任务。
    t = re.sub(r"[,，]?(?:用于|供|给|用来)(?:化学)?(?:组卷|命题|出题)(?:用)?(?=$|[，,。；;])", "", t)
    t = re.sub(r"^(?:为|给)(?:一|这|那)道题配图[，,：:](?=.+)", "", t)
    if re.search(NOFIG+"|只审|仅点评",t):
        return None
    neg = re.search(r"(?:不必|无需|不要|不用|不需|别|不)(?:再)?(?:画|绘|作图|配图|制图)", t)
    if neg and not re.search(_DRAW, t[:neg.start()]): return None
    clean = re.sub(r"(?:给|为|用于|用在|放在|供)?(?:这份|这套|这道|这张)?(?:高[一二三123])?(?:化学)?"
                   r"(?:试卷|考卷|模拟卷|月考卷|实验题|选择题|试题|第\d+题)(?:中|上|里|用|的)?(?=用|的|配图|补画|画|绘|插图)", "", t)
    clean = re.sub(r"(?:用于|用在|供|放进|放在)(?:高[一二三123])?(?:化学)?(?:试卷|考卷|模拟卷|第\d+题)(?:使用|中|上)?$", "", clean)
    clean = re.sub(r"(?:(?:这份|该)?试卷)?第[0-9一二三四五六七八九十]+题(?:中|里)?的?", "", clean)
    clean = re.sub(r"(?:试卷|考卷|试题|试卷中|题目)用的?", "", clean)
    clean = re.sub(r"(?:(?:作为|用于|用作|供|放在|用在)(?:高[一二三123]|高考|选考)?(?:化学)?(?:试卷|选考试卷|考卷)(?:插图|中|上)?|给学生做题用|这道题的)", "", clean)
    if re.search(_EXAM_ACTION, clean) or re.search(LIT, clean) or re.search(WORKSHEET,clean):
        return None
    if re.search(r"审查|审校|挑错|勘误|找错|校对|有没有(?:错|问题)|只改|只动|修改意见|给出解析|写一份解析|补齐答案",clean):
        return None
    action = re.search(_DRAW, t)
    if not action and re.search(_FIGURE, t):
        action = re.search(r"生成|制作|作一|做一|提供|给出|给我|来一|想要|需要|只要|我要|补上|配上|配一|要一", t)
    if action:
        obj = t[action.end():].strip("，,：:。！!")
        obj = re.sub(r"^图[，,：:]+", "", obj)
    elif re.fullmatch(r"(?:一[套幅张])?[\w\-（）()]{1,24}(?:装置图|示意图|结构图|读数图|键线式|结构式|电子式|曲线图)",t) and not re.search("判断|正确|错误|说明|如何|为什么|分析|下列|检查|评价|比较|试题|试卷",t):
        obj = t
    else:
        return None
    # 倒装“把蒸馏装置画出来”仍有明确对象。长短不作判断，“苯”“量筒”都有效。
    if action and obj in ("", "来", "出来", "一下") and re.search("把|将", t[:action.start()]):
        obj = re.split("把|将", t[:action.start()])[-1]
    obj = re.sub(r"[,，]?(?:作为|用于|用作|供|放在|用在)(?:高[一二三123]|高考|选考)?(?:化学)?(?:试卷|选考试卷|考卷)(?:插图|中|上|使用|用)?(?:的|$)|[,，]?给学生做题用$", "", obj)
    obj = re.sub(r"^(?:一下|给我|生成|制作|一[个张幅套组只支件台根]|[个张套支幅只根件]|台(?!式))+", "", obj)
    obj = re.sub(r"(?:谢谢|一下|吧|好吗|可以吗|就行|即可|出来|来)$", "", obj).strip("，,。！!？?")
    # 语序可能是“用电热套，画一套蒸馏装置”。不能只取动词后的名词而丢掉限制。
    if action and obj:
        pre = re.sub(r"(?:请你?|帮(?:我|忙)|给我|直接|[，,。；;：:])+$","",t[:action.start()])
        heater = re.search(r"(?:使用|改用|用|采用)(电热套|酒精灯)(?:加热)?$",pre)
        if heater and not re.search(r"不|别|不要|不用|禁|改成|换为|换成|附|按照|照着|参考|再接|标|隐藏",pre):
            obj=heater[1]+obj
        elif re.search(r"参考|附件|原图|如图|按图|照着|根据|沿用|保留|换成|改成|改用|采用|不带|不要|不用|标明|标出|隐藏|去掉|不标|[0-9](?:mL|ml|℃)|用(?:油浴|水浴|酒精灯|电热套)|冷凝管|加热|[左右]侧|从[左右]|无字|无标注",pre):
            obj = pre + "，" + obj
    if action and not obj and re.search(r"装置|结构|示意|曲线|晶胞|电子式",t[:action.start()]):
        obj=t[:action.start()].strip("，,")
    if re.fullmatch(r"(?:一|点|些|个|一份)?(?:化学|实验|黑白|简单|标准|漂亮|好看|高清|清晰|写实|专业|的|用的|试卷用)*"
                    r"(?:图|图像|图片|仪器|装置|装置图|配图|示意图|线稿|曲线图|结构式|结构图|图形|图表|图纸|图案|图示)?", obj):
        return ""
    return obj


def revising(t):
    if re.search(r"只改|只动", t): return True
    if re.search(NEW, t) or re.search(LIT, t) or re.search(r"重画|(?:解析|细则|评分标准|参考答案)\s*补|补.{0,4}(?:解析|细则|评分)", t): return False
    return bool(re.search(PART, t) and re.search(EDIT, t))


_EL=r"(?:选择性必修|选必)第?[一二三123]册?(?:[、与和及](?:(?:选择性必修|选必)第?)?[一二三123]册?)*"
_REQ=r"(?<!选择性)必修(?:两册|[一1][、与和及]?(?:必修)?[二2]册?|第?[一二12]册?)?"
_NOTDONE=r"(?:都|还|尚|暂|均)?(?:没有|未|没)(?:学完|学过|学|教|上|开始)"
_NOTLEARNED=rf"(?:{_EL}|选择性必修|选必){_NOTDONE}|{_NOTDONE}(?:{_EL}|选择性必修|选必)"


def progress(t):
    """保留学习边界。单独一册、不完整的学习和限制考查范围分别记录。"""
    s=re.sub(r"\s+","",t).translate(str.maketrans("１２３","123"))
    done=r"(?:都|均|全部|刚|已|已经|刚刚){0,3}(?:学完|上完|教完|学过|讲完|结束)"
    start=r"(?:已经|已|刚|只|仅|才)(?:学完|上完|教完|学过|讲完)了?"
    chapter=rf"(?:{_EL}|{_REQ})第[一二三四五六七八1-8]章(?:第[一二三四五1-5]节)?"
    m=re.search(rf"({chapter}){done}|{start}({chapter})",s)
    if m: return "已学到"+(m[1] or m[2])
    # 进度中出现的章号和其他选必册号不要混用。
    def unit(m):
        return (m[1] or m[2]).translate(str.maketrans("一二三","123"))
    m=re.search(rf"({_EL}){done}|{start}({_EL})(?![第章节、])",s)
    if m:
        ns=re.findall("[123]",unit(m))
        return "选择性必修"+"、".join(dict.fromkeys(ns))+" 学完"
    m=re.search(rf"({_REQ}){done}|{start}({_REQ}|第[一二12]册)(?![第一二12章节、])",s)
    if m:
        v=unit(m)
        if "1" in v and "2" not in v: return "必修第一册学完"
        if "2" in v and "1" not in v: return "必修第二册学完"
        return "必修两册学完"
    m=re.search(rf"(?:才|刚|仅|只|已)?(?:学到|讲到|上到)了?((?:{_EL}|{_REQ})(?:第[一二三四五六七八1-8]章(?:第[一二三四五1-5]节)?)?)",s)
    if m: return "已学到"+m[1]
    m=re.search(_NOTLEARNED,s)
    if m: return m[0]
    m=re.search(rf"({_REQ}|第[一二12]册){_NOTDONE}|{_NOTDONE}({_REQ}|第[一二12]册)",s)
    if m: return m[0] if "必修" in m[0] else m[0].replace("第","必修第")
    m=re.search(rf"(?:仅|只)(?:考|用|限|学了)({_REQ})|(?:选必|选择性必修)刚开始",s)
    if m: return "仅限"+m[1] if m[1] else m[0]
    return ""


def compulsory_only(p):
    return bool(re.search(r"(?<!选择性)必修|(?:选必|选择性必修)(?:刚开始|(?:都|还|尚|暂|均)?(?:没有|未|没))",p)) or bool(re.search(_NOTLEARNED,p) and not elective_ids(p))


def elective_ids(p):
    p=re.sub(r"\s+","",p).translate(str.maketrans("一二三１２３","123123"))
    return {x for m in re.finditer(_EL,p) for x in re.findall("[123]",m[0])}


def conflicts(fields):
    rng=fields.get("范围","")
    grade=fields.get("年级")
    elective=re.search(r"选择性必修|选必",rng) or any(v and v.startswith("选择性必修") and re.search(p,rng) for p,_,v,_ in TOPICS)
    p=fields.get("进度","")
    if elective and re.search(r"(?<!选择性)必修(?!选择性)",rng) and not re.search(r"选择性必修|选必",rng):
        # 必修已有机、原电池、速率等基础内容，遇到明确必修章节不要只凭宽泛主题追问。
        from nbflow import scope
        elective=any(r["最早"].startswith("选必") and not r.get("必修") and re.search(r["词"],rng) for r in scope.table())
    ids=elective_ids(rng)|{v[-1] for regex,_,v,_ in TOPICS if v and v.startswith("选择性必修") and re.search(regex,rng)}
    denied=elective_ids(p) if re.search(_NOTDONE,p) else set()
    if elective and (grade in ("高一","学考") or compulsory_only(p) or ids&denied):
        limit="、".join(x for x in (grade,p) if x)
        return [("超进度",f"按{limit or '当前进度'}，范围里有尚未确认学过的选择性必修内容")]
    return []


# 设计卡用“选择/大题”，保留教师的细分题型与顺序供配分、留白和逐题核验。
_QTYPE=(r"非选择(?:大)?题|单项选择题?|多项选择题?|单选题?|多选题?|选择题?|"
        r"(?:计算|实验|有机|综合|推断)?大题|填空题?|简答题?|计算题|实验(?:探究)?题|"
        r"有机(?:推断|合成)题|推断题|综合题|分析题|主观题|工艺流程题|说理题")
_PART=re.compile(
    rf"(?<![第每这那\d一二两三四五六七八九十])({_QN})\s*(?:道|个|题)\s*(?:为|是)?\s*(?:四选一)?({_QTYPE})"
    rf"|(?<![非单多])({_QTYPE})\s*(?:有|共|为|[:：])?\s*({_QN})\s*(?:道|个|题)(?!分)"
    rf"|(?<![非单多])({_QTYPE})\s*[×xX*✕]\s*({_QN})(?!\d|\s*分)(?:\s*(?:道|个|题))?"
    rf"|(?<![第每这那\d一二两三四五六七八九十])({_QN})\s*[×xX*✕]\s*({_QTYPE})")
_TOTAL=re.compile(rf"(?<![第每这那\d一二两三四五六七八九十])({_QN})\s*(?:道\s*题|小题|个题|题)(?!型|图|号|中选|任选)")
_PER=re.compile(rf"\s*([,，]?)\s*[（(]?\s*(各(?:自)?(?:占|为|计)?|每(?:小|道)?题(?:共|为|计)?|每道(?:为|计)?|[为占])?\s*({_QN})\s*{POINTS}")


def _family(raw):
    if raw.startswith(("单项","单选","四选一")):return "单选"
    if raw.startswith(("多项","多选")):return "多选"
    if raw.startswith("选择"):return "选择"
    return "大题"


def _section_parts(t):
    """每个数字只归属一个题型，避开‘第 1 题’等序号。分值保存源位置供台账使用。"""
    result=[]
    for m in _PART.finditer(t):
        if re.search(r"(?:第|每|这|那)\s*$",t[:m.start()]): continue
        qty=num(m[1] or m[4] or m[6] or m[7])
        raw=m[2] or m[3] or m[5] or m[8]
        if not qty: continue
        g=dict(类型=_family(raw),题型=raw,数量=qty,起=m.start(),止=m.end())
        p=_PER.match(t,m.end())
        rate=p and re.match(r"\s*(?:[/／]\s*(?:小?题|道)|每(?:题|道))",t[p.end():])
        if p and (p[2] or rate or qty==1 and not p[1]) and num(p[3]):
            g.update(每题=num(p[3]),分位=p.start(3),原句=t[m.start():p.end()+(rate.end() if rate else 0)],逗号=bool(p[1]),标志=p[2] or "")
        result.append(g)
    if result:
        last=result[-1]
        if last.get("逗号") and last.get("标志","").startswith("每") and not any("每题" in g for g in result[:-1]):
            # 列完题型后统一写“每题 N 分”，仍作用于全卷。
            last.pop("每题",None)
    return result


def _quantities(t):
    """明示的总数优先，部分清单只约束该部分，不缩减整张卷。"""
    sections=_section_parts(t)
    totals=[]
    for m in _TOTAL.finditer(t):
        if any(g["起"]<=m.start()<g["止"] for g in sections): continue
        lead=t[max(0,m.start()-16):m.start()].rstrip()
        if re.search(r"(?:第|这|那|其中|各|另|再|每|至少|至多|前|后|最后|含有|包含|任选|最多|不超过)$",lead):continue
        value=num(m[1])
        if value:
            strong=bool(re.search(r"(?:共|共计|合计|总计|总数|总题数|一共|题量)(?:为|是|[:：])?\s*$",lead))
            totals.append((strong,value))
    explicit=next((n for strong,n in totals if strong),totals[0][1] if totals else None)
    # 页数和配图的上下限不影响已经确定的各组题量。
    def bounded(g):
        left=t[max(0,g["起"]-16):g["起"]].rstrip()
        right=t[g["止"]:g["止"]+12].lstrip()
        return (re.search(r"(?:至少|至多|不超过|不少于|最多|任选|或|至|到|[–~～-])$",left)
                or re.match(r"(?:以上|以内|以下|至|到|[–~～-])",right))
    sections=[g for g in sections if not bounded(g)]
    if "其中" in t:
        pos=t.index("其中")
        head=[g for g in sections if g["起"]<pos]
        if head:sections=head
    count=sum(g["数量"] for g in sections)
    if sections and explicit and count<explicit:
        rest=re.search(r"(?:其余|剩下|其他)(?:题目?|小题)?\s*(?:均|全|都)?(?:为|是|用|做|出)?\s*("+_QTYPE+r")",t)
        if rest:sections.append(dict(题型=rest[1],数量=explicit-count,类型=_family(rest[1])))
    return explicit,sections


def _counts(sections):
    counts={}
    for g in sections:
        kind=g["类型"]
        counts[kind]=counts.get(kind,0)+g["数量"]
    return counts


def allocated_scores(text):
    """明确的同一组题分只能约束该组，不能把最后一题的分值当作整卷总分。"""
    total,groups=_quantities(text)
    if total and total!=sum(g["数量"] for g in groups):return {}
    out={}
    offset=0
    for g in groups:
        n=g["数量"]
        if "每题" in g and (len(groups)>1 or not g.get("标志","").startswith(("每","各"))):
            out[g["分位"]]=(range(offset+1,offset+n+1),g["原句"])
        offset+=n
    return out


def _set_counts(t,fields,note,odd):
    total,groups=_quantities(t)
    if total:fields["题量"]=f"{total} 题"
    if not groups:return
    counts=_counts(groups)
    subtotal=sum(counts.values())
    if total and subtotal>total:
        # 不自动压缩。给教师同时展示按分项合计与按原总数折算的具体方案。
        arranged=[{k:g[k] for k in ("类型","数量","题型","每题") if k in g} for g in groups]
        reduced=[dict(g,数量=g["数量"]*total//subtotal) for g in arranged]
        left=total-sum(g["数量"] for g in reduced)
        order=sorted(range(len(groups)),key=lambda i: -(groups[i]["数量"]*total%subtotal))
        for i in order[:left]:reduced[i]["数量"]+=1
        proposed="、".join(f"{g['数量']}道{g['题型']}" for g in reduced)
        odd.append(("题数冲突",f"题型合计 {subtotal} 题，超过明确的 {total} 题。保留总数会按比例调整为{proposed}"))
        fields["_分项"]=[arranged,[g for g in reduced if g["数量"]]]
        return
    if not total:fields["题量"]=f"{subtotal} 题"
    if total and subtotal<total:
        note.append(f"已明确 {subtotal} 题的题型，剩余 {total-subtotal} 题按完整原话安排")
    else:
        fields["题型分组"]=[{k:g[k] for k in ("类型","数量","题型","每题") if k in g} for g in groups]
    fields["题型数量"]=counts


def _layout_only(text):
    """只排版时保留原稿。命题中的版面要求或补解析中的排版要求不改变主任务。"""
    direct=re.search(r"(?:只|仅|单纯)(?:需|要|做|帮我|重新|调整)*(?:重?排版|排一下版|排卷|排一下试卷)|(?:原题|原文)不动.{0,6}排版",text)
    if not direct: return False
    active=re.sub(r"(?:不用|不需|不必|不再|不要|无需|不|别|禁止)(?:再|另)?(?:改题|出题|组卷|命题|审题|重写|新编|补充?解析|写解析|出卷|改编)","",text)
    if re.search(r"(?:只|仅)(?:审题|改|动)|讲评|(?:补充?|写出|给出|添加|新增|编写|提供)(?:答案[及和与]?)?(?:逐项)?解析|(?:出|命制|编制|设计|新编|另写)\s*[一二两三四五六七八九十几\d]+\s*(?:道|题|份|套)",active): return False
    if re.search("排版(?:时|要|需|请|上|清楚|整齐|美观|方面|保持|留)",active) and re.search("组卷|组(?:一|1)?(?:份|套|张)|命题|出题|出卷|改编|专题|审题|出.*题",active):return False
    return True


# 仅对明确提出的新题识别扩展意图，不能把“不要新增第 2 题”用作新增授权。
NEW_ACTION=r"(?:新增|另出|另写|另编|加编|增编|再出|再编|新编|原创|新出|加出|补出)"
def positive_actions(text):
    # 原稿归属、创作历史和“原创性”不能用作增题授权。
    text=re.sub(r"(?:原来|原本|之前|已经|保留|保持|沿用|来自|原有|这份|这道|这套|是我|本人|我们|老师|教师|个人|自己)(?:的|这份|这道|这套|亲自|所){0,3}(?:原创|新编|新增)(?:的|性)?", "", text)
    text=re.sub(r"(?:原创性|原创度|(?:新编|原创)的(?:题|试卷|材料|背景|情境|原稿))","",text)
    return re.sub(r"(?:禁止|不需要|不要|不可|不准|无需|无须|不必|不得|不用|不能|不许|别|不)(?:再|另行|另外|继续|允许|可以|自行|擅自|另外再|给我|进行|去){0,3}(?:重编|重构|重写|大改|提高难度|改编|拔高|变式|"+NEW_ACTION+r")","",text)


def detail_request(t):
    s=re.sub(r"(?:无需|不用|不必|不需要|不要|不附|不含|不写|不提供|不出|不加|不做)(?:提供|附上|附|加上|写)?(?:参考)?(?:答案[及与和、])?逐[个]?项(?:解析|解释|分析|说明)","",t)
    return re.search(r"(?:附上?|含|给出|提供|写出|补齐|补充|给|要)?(?:参考)?(?:答案(?:和|及|与|、))?逐个?项(?:解析|解释|分析|说明)",s)


def read(text, files):
    """仅供无 --intent 的兼容入口及旧脚本。"""
    return _context(text,files)


def _classify(text,t,files,F,target):
    """只供未交任务类型的请求。它没有题型分组、数量、分值的输出。"""
    from nbflow import sources
    # 任务
    if _layout_only(t):
        task="解析"
        F["仅排版"]=True
    elif re.search(r"讲评(?!建议)|考后分析|成绩分析|得分率|小分|作答数据", t): task = "讲评"
    elif re.search(r"只审|仅审|只点评|仅点评|只提(?:出)?(?:修改)?(?:意见|建议)",t): task = "审题"
    elif target is not None: task = "配图"
    elif re.search(r"只改|只动|仅改|仅动|只许改|只允许改",t):
        task = ("组卷" if re.search("组卷|试卷|套卷",t) else "命题") if re.search(NEW_ACTION,positive_actions(t)) else "改题"
    elif re.search(WORKSHEET,t) and not re.search(r"原[题卷稿]|改编|改写|这份|组卷|试卷|专题|只审",t) and not re.search(LIT,t): task="命题"
    elif re.search(r"解析|评分细则|评分标准|参考答案",t) and re.search(r"(?:写出|给出|补全|写一份|补充|补齐|只要|请给|生成).{0,12}(?:解析|参考答案|评分细则|评分标准)|出一下.{0,10}(?:答案|解析|细则)|别改题|不要改题",t) and not re.search(r"(?:出|编|命制|设计|改编|给我|生成|写)一?[道份套]|审|找错|改[成为]",t): task = "解析"
    elif re.search(r"不要改(?:题|动|原)|不修改", t) and not re.search(r"修改第|优化|改写|改成|重写|精简|缩短",t): task = "审题"
    elif re.search(r"修改意见|修改建议|提.{0,4}意见", t): task = "改题" if re.search(r"不(?:是)?(?:很|太)?满意|只改|重[做设写]|改[成为短]", t) else "审题"
    elif re.search(r"审|挑错|勘误|找错|有没有错|有没有问题|把关|校对|(检查|看看|看一下|点评|评价)一?下?.{0,6}(题|卷)", t) and not re.search(r"只改|改[得的成为写]|改简单|改难", t): task = "审题"
    elif revising(t): task = "改题"
    elif re.search(r"组卷|组(?:一|1)?(?:份|套|张)[^，。；,;]{0,16}(?:周练|周测|小测|练习卷)|一份卷|整卷|套卷|一套(?=[^，。；,;]{0,18}(?:卷|试题|练习|测试|作业|测验))|一套(?:题|选择题|填空题|实验题)|试卷|月考卷|期中卷|期末卷|模拟卷|联考卷|细目表", t): task = "组卷"
    elif re.search(r"专题|题组|母题|微专题|整理.{0,12}题|一组题|系列题", t): task = "专题"
    elif re.search(LIT, re.sub(sources.NO_LIT,"",t)): task = "文献改题"
    elif re.search(r"修改|改一下|改改|改成|改为|改写|改[得的]?(简单|容易|难|短|长)|调整.{0,4}难度|润色|改编这道|改这道", t) and not re.search(r"出.{0,4}题", t): task = "改题"
    elif re.search(r"解析|评分细则|评分标准|参考答案", t) and not re.search(r"出|命|编", t) and not re.search(r"来(?:一|几|两|三|[0-9]|个|道|点)", t): task = "解析"
    elif re.search(r"重画.{0,8}图|图.{0,4}重画", t) or not re.search(r"题|卷|单选|多选|填空|作业|学案", t) and re.search(r"画|图|绘", t) and not re.search(NOFIG,t): task = "配图"
    else: task = "命题"
    if task=="改题" and not files and re.search(r"(?:题量|题数|[十百一二三四五六七八九两0-9]+(?:道|个|题))\s*改[成为]",t) and not re.search(r"只改|仅改|限改|原题|改写|改编|[第]\s*\d+\s*题",t):
        task="组卷"
    if task=="改题" and not files and not re.search(r"只改|仅改|限改|原题|原卷|这道题|修改第|改写|改编|第\s*\d+\s*题",t):
        from nbflow.revisions import resolve
        if resolve(t): task="组卷"
    if task in ("命题","改题") and not re.search(r"只改|只动|仅改|仅动|只许改|只允许改|原题|这道题",text):
        if sources.detection(text,files): task="文献改题"
    return task


def _context(text,files):
    """旧客户端没有结构输入时才执行自然语言计数。"""
    return _details(text,files,None,None)


def _structured(text,files,info,task):
    """原始语义输入先行。明确提交的任务直接生效，保护原题、进度与权限边界。"""
    from nbflow.store import Stop
    if not isinstance(info,dict) or not info: raise Stop("理解文件须为非空对象")
    supplied=info.get("任务",task)
    if supplied is not None and (not isinstance(supplied,str) or supplied not in (*TASKS,"仅排版")):
        raise Stop("未知任务类型，请核对任务字段")
    return _details(text,files,info,supplied)


def _details(text,files,structured,supplied):
    from nbflow import sources
    F,note,odd={},[],[]
    t=text.replace("　"," ")
    target=drawing_target(t.replace("蓝图","题位计划")) if supplied in (None,"配图") else None
    if supplied:
        if _layout_only(text): F["仅排版"]=True
        task="解析" if supplied=="仅排版" else supplied
    else:
        task=_classify(text,t,files,F,target)
    given=structured or {}
    # 排除：先取出，再从原话里抹掉，免得被当成范围
    from nbflow.revisions import RETIRED
    soft = r"难|易|简单|长|多|复杂|超纲|偏|怪|计算"
    for m in re.finditer(r"(?:不要|不考|不含|不涉及|别出|别考|避开|去掉|除去|除了|排除)([^，。；,;！!？?\n]{1,24})", t):
        seg = m.group(1)
        if RETIRED.match(t,m.start()): continue  # 撤回旧数量不应进入排除知识点
        if re.match(sources.LIMIT_NET,m[0]) or re.match(sources.NO_LIT,m[0]): continue
        if re.search(soft, seg) and not re.search(r"晶|配|有机|电|平衡|实验|计算题", seg): continue
        if re.match(NEW_ACTION,seg) or re.match(NOFIG,m.group(0)): continue
        if re.match(r"(?:把|给)?(?:教师[版卷]|学生[版卷]|(?:只|仅)给答案|限(?:制)?[^，。]{0,6}(?:页|面)|(?:做成)?(?:课堂)?学案|(?:做成)?(?:课后)?作业|例题讲解|易错提示)",seg): continue
        if re.match(r"再?(?:动|改|变|碰|配?图|画|解析|答案|细则|抄|照|写|重复|拆|问|出现|用(?:教材|原题|真题|文字|字母|名称))", seg): continue      # “其余不要动”“不要图”不是考查范围
        items = [re.sub(r"(的?内容|部分|这块|相关|知识|方面|题目?|的)$", "", x.strip()) for x in re.split(r"和|与|、|及|或|,|，|跟", seg)]
        items = [x for x in items if x]
        F.setdefault("排除", []).extend(items); t = t.replace(m.group(0), " " * len(m.group(0)))
    if "年级" not in given:
        # 年级
        g = re.search(r"高[一二三123]", t)
        if g: F["年级"] = "高" + "一二三"["一二三123".index(g.group()[1]) % 3]
        elif re.search(r"学考|合格考", t): F["年级"] = "学考"
        elif re.search(r"选考|高考|二轮|一轮复习|三轮", t): F["年级"] = "高三"; note.append("由“选考/高考/复习”推断为高三")
        if re.search(r"初[一二三]|初中|中考", t):
            odd.append(("初中", "本 Skill 按高中口径命题，初中题要另换口径")); F.setdefault("年级", "初中（待确认）")
    if re.search(r"还没上|还没学|没学到|没上到|刚学完|才学到|后面.{0,4}没", t):
        note.append("用户说过后面的内容还没学：只用已学内容，题干、选项、解析都不提前用后面的知识")
    studied=progress(t)
    if studied: F["进度"]=studied
    # “选必三还没学”只限制进度，本身不是要考的范围。
    t=re.sub(_NOTLEARNED,lambda m:" "*len(m[0]),t)
    if "范围" not in given:
        # 册与章
        vols, s2 = [], t
        for v, p in SEL:
            for m in re.finditer(p, s2): vols.append((m.start(), v)); s2 = s2[:m.start()] + " " * (m.end() - m.start()) + s2[m.end():]
        for v, p in REQ:
            for m in re.finditer(p, s2): vols.append((m.start(), v))
        chs = [(m.start(), num(m.group(1)), num(m.group(2)) if m.group(2) else None) for m in re.finditer(r"第\s*([一二三四五六七八1-8])\s*章(?:\s*第\s*([一二三四五1-5])\s*节)?", t)]
        for m in re.finditer(r"前\s*([一二两三四五1-5])\s*章", t): chs += [(m.start(), c, None) for c in range(1, num(m.group(1)) + 1)]
        rng = []
        for pos, v in sorted(vols):
            mine = [c for c in chs if c[0] > pos and not any(p2 > pos and p2 < c[0] for p2, _ in vols)]
            if mine:
                for _, c, sec in mine:
                    if c in BOOKS[v]: rng.append(f"{v} 第{'一二三四五六七八'[c - 1]}章 {BOOKS[v][c]}" + (f" 第{'一二三四五'[sec - 1]}节" if sec else ""))
                    else: odd.append(("章号", f"{v} 没有第 {c} 章（本册只有 {len(BOOKS[v])} 章），请确认"))
            else: rng.append(v)
        loose = [c for c in chs if not any(p < c[0] for p, _ in vols)]
        for _, c, sec in loose:
            cand = [v for v in BOOKS if c in BOOKS[v]]
            if len(cand) == 1: rng.append(f"{cand[0]} 第{'一二三四五六七八'[c - 1]}章 {BOOKS[cand[0]][c]}")
            else: F["_哪一册"] = c
        tops = []
        for p, name, v, c in TOPICS:
            target_text=t
            # 晶胞近邻数和配合物的配位数含义不同。两者明确同考时保留两处范围。
            if name=="配合物与超分子" and re.search(r"晶胞|晶体|近邻|最邻近",t):
                target_text=re.sub("配位数","近邻数",t)
            if re.search(p, target_text) and name not in tops: tops.append(name)
        if "晶胞" in tops:
            if re.search("均摊|分摊|分担法",t): tops.append("晶胞均摊")
            if "密度" in t: tops.append("晶胞密度")
            if re.search(r"近邻|最邻近|晶[体胞][^，。；,;]{0,8}配位数",t): tops.append("晶胞配位数")
        rng = list(dict.fromkeys(rng))
        if rng: F["范围"] = "；".join(rng) + (f"（重点：{'、'.join(tops)}）" if tops else "")
        elif tops: F["范围"] = "、".join(tops)
        # 保留老师给出的完整考点。跨主题时不可只提炼成碰巧命中的一个章节。
        for part in re.split(r"[，,。；;！!？?\n]", t):
            focus=re.fullmatch(r"(?:本次|重点|主要)?(?:考查|考察|考点[为是：:]|(?:考查)?范围(?:限定(?:在|为)?|限于|[为是：:]))\s*([^。]{2,50})",part.strip())
            if not focus: continue
            goal=focus[1].strip()
            if re.search(r"出[一两三几0-9]|编[一两三几0-9]|改题|分值|道题|不要|学生|能否|必须|要求|选项|选择题|单选|多选|大题",goal): continue
            if not rng or F.get("进度") and not chs: F["范围"]=goal
            elif goal not in F.get("范围",""): F["范围"]+="（考查"+goal+"）"
            break
    if F.get("排除"):
        where = []
        for x in F["排除"]:
            for p, name, v, c in TOPICS:
                if re.search(p, x) and v: where.append(f"{short(v)}{' 第' + '一二三四五'[c - 1] + '章' if c else ''}"); break
        F["排除"] = "、".join(dict.fromkeys(F["排除"])) + (f"（{'、'.join(dict.fromkeys(where))}）" if where else "")
    if structured is None: odd += conflicts(F)
    # 题型、题量、难度、用途、卷型、教材、时长、交付、配图
    if structured is None:
        test_types=re.sub(r"(?:未|不|没有|不曾)?(?:要求)?(?:只|仅)(?:要|需|给|给出|提供)?简答(?!题)","",t)
        ty = [n for n, p in TYPES if re.search(p, test_types)]
        if ty: F["题型"] = "、".join(ty)
        for q in re.finditer(r"(?<![第这那每0-9一二两三四五六七八九十])([0-9]+|[一二两三四五六七八九十]+)\s*(?:道|小题|个题|题)(?!型)", t):
            if re.search(r"最后|再|还|另|加|其中", t[max(0, q.start() - 3):q.start()]): continue      # “最后来一道”说的是其中一题
            if num(q.group(1)) == 1 and task in ("专题", "组卷"): continue
            if num(q.group(1)): F["题量"] = f"{num(q.group(1))} 题"; break
        if task in ("命题","组卷","专题","文献改题"):
            from nbflow import allocation
            active,revision=allocation.projection(t)
            if not allocation.legacy_spans(active,F) and not allocation.legacy_list(active,F):
                if revision and revision.replaced and revision.closed:
                    from nbflow import intent
                    from nbflow.store import Stop
                    # 已确定分组后不回落到粗略计数，防止明确的总分冲突被掩盖。
                    verified={}
                    check=allocation.clean(active)
                    for field,pattern in (("题量",intent.TOTAL_ITEMS),("总分",intent.TOTAL_POINTS)):
                        fixed=intent.revision(t,{},field)
                        known={fixed} if fixed else intent.explicit(pattern,check)
                        if len(known)>1: raise Stop(field+"有不同要求，请核对生效的原话")
                        if known: verified[field]=next(iter(known))
                        check=re.sub(pattern," ",check)
                    if not allocation.legacy_list(check,F):
                        raise Stop("更正后的题量或分值无法逐组核实，请按现行要求用 --intent 补充分组")
                    intent.reconcile({**verified,"题型分组":F["题型分组"]},t,F,odd,note)
                else: _set_counts(allocation.clean(active),F,note,odd)
    layout=[p.strip() for p in re.split(r"[，,。；;！!？?\n]",text)
            if re.search(r"装订线|(?:多留|留出|预留|空出|加大).{0,14}(?:答题|作答|空白|留白)|(?:答题|作答).{0,6}(?:空间|位置|区域).{0,6}(?:增加|留足|加大)",p)]
    if layout:F["版式要求"]="；".join(dict.fromkeys(layout))
    if re.search("(?:方案|编法|命题思路|具体安排).{0,4}(?:你定|你选|你决定|你看着办|自行决定|自行选择)|由你定|你来定",t): F["选案"]="老师让我定"
    elif re.search("我来选|我选|先看(?:方案|蓝图)|先给我看|先确认(?:方案|蓝图)",t): F["选案"]="老师选定"
    if re.search(r"(?:先|希望|想)(?:给我|让我)?(?:看|确认)(?:一下)?(?:方案|蓝图)|等我(?:确认|选)",t): F["选案"]="老师选定"
    if re.search("选必三为主|选必3为主|以有机.{0,6}为主",t): F["主线"]="有机"
    if structured is None and task in ("命题","组卷","专题","文献改题","改题"):
        from nbflow import fusion
        if re.search("融合|跨模块|综合运用",t): F["融合"]="跨模块"
        fusion.prepare(text,F)
    if "难度" not in given:
        # “压轴那道多留空”是题位指代，不代表全卷拔高。
        level_text=re.sub(r"压轴(?=那(?:一)?(?:道|题)|这(?:一)?(?:道|题)|.{0,14}(?:留白|留空|答题区|作答区|空当|答题空间|答题位置))","",t)
        if re.search(r"简单|基础|容易|不要太难|别太难|不太难|入门|易一点", t): F["难度"] = "基础（难度系数约 0.8）"
        elif re.search(r"中等|中档|适中", t): F["难度"] = "中档（难度系数约 0.65）"
        elif re.search(r"由易到难|梯度", t): F["难度"] = "由易到难，形成梯度"
        elif re.search(r"拔高|培优|较难|有难度|难一点|难题|压轴", level_text): F["难度"] = "拔高（难度系数约 0.45）"
        ref=r"(?:浙江省?)?选考"
        if re.search(r"(?:不(?:要|得|能)?|勿|别)(?:高于|超过|比)"+ref,t):
            F["难度"]="不高于选考"
        elif re.search(r"(?:高于|超过)"+ref+r"|比"+ref+r"(?:更)?难(?:一档|一点)?",t):
            F["难度"]="相对拔高（对照选考，未实测）"
        d = re.search(r"难度(?:系数)?\s*(?:约|在|为)?\s*(0?\.\d+)", t)
        if d: F["难度"] = f"难度系数约 {float(d.group(1)):.2f}"
        if task == "改题":
            if re.search(r"太难|偏难|难了|降低难度|简单些|简单点|简单一点|容易一点|改简单|改容易", t): F["改法"] = "降低难度"
            elif re.search(r"太简单|太容易|偏易|提高难度|加难|难一点", t): F["改法"] = "提高难度"
            elif revising(t): F["改法"] = "按原话改指定的地方，其余一字不动"
        if F.get("难度", "").startswith("基础") and "压轴" in level_text: odd.append(("难度", "既说简单又要压轴题"))
    if "用途" not in given:
        purpose=re.sub(r"(?:不是|不要|不做|不用|无需|别)(?:做成|当作|做)?(?:课后作业|作业|课堂学案|学案)","",t)
        us = [n for n, p in USES if re.search(p, purpose)]
        if us: F["用途"] = "、".join(us)
    if re.search(r"浙江", t): F["卷型"] = "浙江选考卷"
    elif re.search(r"全国[甲乙一二]?卷|新课标|新高考.?卷", t): F["卷型"] = "全国卷"
    elif re.search(r"学考|合格考", t): F["卷型"] = "学考卷"
    elif re.search(PROV, t): F["卷型"] = re.search(PROV, t).group() + "卷"
    b = re.search(r"人教|苏教|鲁科|沪科|北师大", t)
    if b: F["教材"] = b.group() + "版"
    m = re.search(r"(\d+)\s*分钟", t)
    if m: F["时长"] = f"{m.group(1)} 分钟"
    elif re.search(r"一节课|一课时", t): F["时长"] = "一节课 40 分钟"
    elif re.search(r"两节课", t): F["时长"] = "两节课 80 分钟"
    out = []
    if re.search(r"word|docx", t, re.I): out.append("Word")
    if re.search(r"pdf", t, re.I): out.append("PDF")
    if F.get("仅排版"):
        from nbflow import typeset
        edition=typeset.request(t)
        if edition: F["排版版别"]=edition
        out.append(edition or "只排原稿已有内容，原有答案与学生题面分开")
    elif re.search(r"学生[版卷]|教师[版卷]|师生两?[版卷]",t): out.append("学生版、教师版分开")
    if not F.get("仅排版") and detail_request(t): out.append("答案和逐项解析")
    if re.search(r"只要题|只出题|不要解析|不用解析", t): out.append("只要题目和答案")
    if out: F["交付"] = "，".join(out)
    global_fig=re.sub(r"第\s*[\d一二两三四五六七八九十]+\s*题(?:的|，|、|\s)*(?:"+NOFIG+r"|(?:只|需|要|须|必须|要求|学生|依据|通过|根据|用|请|读|看|配|画|有)*图)", "",t)
    if re.search(NOFIG,global_fig): F["配图"] = "不配图"
    elif re.search(r"配图|要图|有图|带图|画图",global_fig): F["配图"] = "要配图"
    if (re.search(ORGANIC, t) or (task=="配图" and re.search("有机|苯|醇|烯烃|烷烃|酯类|结构式", t))) and task not in ("审题", "讲评") and not re.search(NOFIG, t): F["配图"] = "有机物画出真实结构，学生版留空、教师版画全"
    if structured is None and task == "命题" and re.search(ORGANIC, t) and re.search(r"路线|推断|合成设计", t):
        F.setdefault("题型", "有机合成路线设计")
        if "题量" not in F and re.search("一道|一题|一小题", t): F["题量"] = "1 题"
    if task == "改题" and re.search(ORGANIC, t):
        F.setdefault("改法", "核对原料、目标、已知和分值，改变条件的方案另列备选")
    # 用户给的东西
    has = bool(files) or bool(re.search(r"\.(docx?|pdf|md|txt|xlsx?|csv|png|jpe?g)\b|附件|这道题|这篇|这份|这套|这则|这段|上面|下面|如下|以下(?![一二三四五六七八九十两0-9]+个(?:方面|部分|考点))", text)) or len(text) > 300
    if task in ("审题","改题","解析") and not files and not re.search(r"(?m)^\s*(?:\d+[．.、]|[A-D][．.、])",text): has=False
    if has: F["材料"] = "、".join(files) if files else "用户已给出"
    if files and any(re.search(r"\.(xlsx?|csv)$", f, re.I) for f in files) or re.search(r"成绩表|得分表|小分表|xlsx|Excel|excel", text): F["数据"] = "有得分表"
    if re.search(r"10\.\d{4,}/\S+|https?://", text) or (has and task == "文献改题"): F["素材"] = "已给出"
    sources.prepare(text,files,task,F)
    if re.search(r"配合物|配位化合物", t) and re.search(r"顺反|异构|构型|空间结构", t):
        note.append("配合物的空间构型与顺反异构不在教材正文（选择性必修2 第三章第四节只讲配位键），题中要给出构型，或给出异构体数目让学生推理")
    if task == "配图":
        if target or files or (target is None and re.search(r"装置图|结构式|晶胞图|曲线图",text)): F["画什么"] = text.strip()
        F.pop("_哪一册",None)
        # 单图只问画什么。试卷的年级、进度、卷型和教材矛盾不妨碍画图。
        odd = []
        note = []
    return task, F, note, odd


def questions(task, F):
    """各字段的问题：(短标签, 问句, [(选项, 说明, 写入的值)], 推荐项序号或 None)。"""
    g = F.get("年级", "高三")
    Q = {}
    Q["年级"] = ("年级", "学生是哪个年级？", [("高三，选考复习", "按选考要求，全部内容可用", "高三"), ("高二", "按教学进度出，不用没学过的内容", "高二"),
                                       ("高一", "只用必修内容", "高一"), ("学考", "按学考（合格考）要求", "学考")], 0)
    if g == "高一":
        Q["进度"] = ("进度", "学生已经学到哪里？没学过的内容不会出现在题里。", [("必修一前两章", "物质及其变化、钠和氯", "必修第一册 第一、二章"),
                    ("必修一学完", "到物质结构 元素周期律", "必修第一册 学完"), ("必修二前两章", "非金属元素、化学反应与能量", "必修第二册 第五、六章")], None)
    else:
        Q["进度"] = ("进度", "学生已经学到哪里？没学过的内容不会出现在题里。", [("必修学完，选必刚开始", "只用必修两册", "必修两册学完"),
                    ("选必1 学完", "化学反应原理已学完", "选择性必修1 学完"), ("选必1、2 学完", "反应原理和物质结构已学完", "选择性必修1、2 学完")], None)
    if g in ("高一", "学考"):
        Q["范围"] = ("范围", "考哪一块内容？", [("物质及其变化、钠和氯", "必修第一册 第一、二章", "必修第一册 第一、二章"), ("铁、周期律与化学键", "必修第一册 第三、四章", "必修第一册 第三、四章"),
                    ("硫、氮与能量、速率", "必修第二册 第五、六章", "必修第二册 第五、六章"), ("有机与可持续发展", "必修第二册 第七、八章", "必修第二册 第七、八章")], None)
    else:
        Q["范围"] = ("范围", "考哪一块内容？", [("反应原理", "热效应、速率与平衡、水溶液、电化学（选必1）", "反应原理（选择性必修1）"),
                    ("物质结构", "原子、分子、晶体与配合物（选必2）", "物质结构（选择性必修2）"), ("有机", "烃、衍生物、合成与高分子（选必3）", "有机（选择性必修3）"),
                    ("元素化合物与实验", "必修的元素知识、实验与工艺流程", "元素化合物与实验")], None)
    Q["题型"] = ("题型", "要哪种题？", [("选择题", "每题 3 分，四选一", "单选 4 选 1（3 分）"), ("非选择大题", "10–16 分，5–9 空", "非选择大题"),
                ("说理题", "用文字解释原因，配评分细则", "说理题"), ("选择题和大题都要", "按高考比例搭配", "选择题与非选择题搭配")], 1 if task == "文献改题" else 0)
    Q["用途"] = ("用途", "题目用在哪里？", [("课后作业或课堂练习", "题量少，讲评方便", "课后练习"), ("单元测验或月考", "限时，给分值和细目表", "单元测验、月考"),
                ("选考模拟或联考", "按选考卷标准命制和排版", "选考模拟、联考"), ("复习讲义或专题", "母题、变式、梯度", "复习讲义")], 1 if task == "组卷" else 0)
    Q["难度"] = ("难度", "难度定在哪一档？", [("基础", "难度系数约 0.8，大多数学生能做对", "基础（难度系数约 0.8）"), ("中档", "约 0.65，接近选考平均", "中档（难度系数约 0.65）"),
                ("拔高", "约 0.45，用于培优或压轴", "拔高（难度系数约 0.45）"), ("由易到难", "一组题内形成梯度", "由易到难，形成梯度")],
               3 if task == "专题" else 0 if g in ("高一", "高二", "学考") else 1)
    Q["题量"] = ("题量", "要多少题？", [("6–8 题", "一节课讲得完", "6–8 题"), ("10–12 题", "讲练结合", "10–12 题"), ("15 题以上", "作业或讲义", "15 题以上")], 0) if task == "专题" else \
               ("题量", "要几道？", [("1 道", "精做一道大题", "1 题"), ("3–4 道", "一组选择题或两道大题", "3–4 题"), ("8–10 道", "一套小练习", "8–10 题")], 1)
    Q["卷型"] = ("卷型", "按哪种卷型？", [("浙江选考卷", "16 道选择、4 道大题，90 分钟", "浙江选考卷"), ("全国卷", "新课标卷题型", "全国卷"), ("学考卷", "浙江学考（合格考）", "学考卷")], 0)
    Q["素材"] = ("素材", "情境素材从哪里来？", [("你推荐三个", "给三个候选情境，我挑一个", "Agent 推荐三个候选，用户挑"), ("我来提供", "把论文、新闻或 DOI 发过来", "用户提供"),
                ("你来检索", "我定主题，你找可靠来源", "Agent 检索")], 0)
    Q["材料"] = ("材料", "请把要处理的题目或试卷发给我，文件或直接粘贴文字都可以。", [], None)
    Q["数据"] = ("数据", "有学生的作答数据吗？", [("有小题得分表", "Excel 或 CSV，按小题统计", "有小题得分表"), ("只有总分", "只能做总体分析", "只有总分"),
                ("没有数据", "按经验估计难点，并注明是估计", "没有数据")], None)
    Q["改法"] = ("改法", "改到什么程度？", [("只改错误", "其余不动，逐条说明改了什么", "只改错误"), ("调整难度", "保留情境，改设问和数据", "调整难度"),
                ("换情境重写", "保留考点，重新设计情境和设问", "换情境重写")], 0)
    Q["交付"] = ("交付", "要什么形式？", [("聊天里直接给", "适合先看内容", "聊天里给"), ("Word 和 PDF", "学生版、教师版分开，可直接印", "Word 与 PDF，学生版、教师版分开"),
                ("只要题目和答案", "不要解析和命题档案", "只要题目和答案")], 0)
    Q["画什么"] = ("内容", "要画什么？可以直接写仪器、装置或物质名称，也可以发草图。", [], None)
    if F.get("_哪一册"):
        c = F["_哪一册"]; cand = [v for v in BOOKS if c in BOOKS[v]]
        Q["哪一册"] = ("哪一册", f"“第{'一二三四五六七八'[c - 1]}章”是哪一册？", [(short(v), BOOKS[v][c], f"{v} 第{'一二三四五六七八'[c - 1]}章 {BOOKS[v][c]}") for v in cand][:4], None)
    return Q


def defaults(task, F):
    g = F.get("年级", "高三"); D = {}
    D["年级"] = "高三"
    D["进度"] = "以范围为界，不用后面的内容" if F.get("范围") or g!="高三" else "按高三已学内容"
    D["范围"] = ("选考全部内容" if g == "高三" and not F.get("进度") else "已学内容") if task == "组卷" else None
    D["题型"] = {"命题": "单选 4 选 1（3 分）", "专题": "选择题与非选择题搭配", "文献改题": "非选择大题"}.get(task)
    if task == "命题" and "说理" in F.get("题型", ""): D["题量"] = "5–6 题"
    else: D["题量"] = {"命题": "3–4 题（大题 1 道）", "专题": "8–10 题", "组卷": "按卷型满卷", "文献改题": "1 道大题"}.get(task)
    if task == "命题" and re.search("大题|推断|实验|合成|流程|填空", F.get("题型","")): D["题量"] = "1 题"
    D["难度"] = {"专题": "由易到难，形成梯度", "组卷": "全卷难度系数约 0.6–0.7"}.get(task, "基础到中档（难度系数约 0.7–0.8）" if g in ("高一", "高二", "学考") else "中档（难度系数约 0.65）")
    D["用途"] = {"命题": "课后练习", "专题": "复习讲义" if g == "高三" else "课堂练习", "文献改题": "选考模拟"}.get(task)
    D["卷型"] = "学考卷" if g == "学考" else "浙江选考卷题型"
    D["教材"] = "人教版"
    D["时长"] = {"专题": "一节课 40 分钟", "组卷": "按卷型（浙江选考 90 分钟）"}.get(task)
    D["配图"] = "题目需要时配图，用 draw.py 画" if task not in ("讲评", "审题", "解析") else None
    D["改法"] = "只改错误，逐条说明" if task == "改题" else None
    D["数据"] = "没有数据时只作教学分析，不声称实测难度或错因" if task == "讲评" else None
    D["规格"] = "试卷用黑白线条图，宽不超过 8 cm；学生版、教师版需要时一次出两张" if task == "配图" else None
    D["交付"] = {"配图": "PNG，另可出 SVG、PDF；结构式、路线、机理加 --export 出 ChemDraw 文件", "命题": "学生卷与教师卷，含细则和解析", "文献改题": "学生卷与教师卷，含细则和解析",
                "专题": "Word 与 PDF，学生版、教师版分开", "组卷": "Word 与 PDF，试卷与答案分开。沿用已给卷头，缺少关键项与蓝图一起确认",
                "讲评": "讲评稿（Word）", "审题": "问题清单和可替换表述，不改原稿", "改题": "修改稿与改动说明", "解析": "答案、评分细则与解析"}.get(task)
    if task=="组卷" and F.get("题型分组") and not F.get("卷型") and (F.get("阶段") or re.search("周练|周测|小测|随堂|校本|课堂|练习",F.get("用途",""))):
        D["卷型"]="按教师分组安排"
        D.pop("时长",None)
    if F.get("阶段")=="仅计划":
        D["交付"]="本轮只交需求卡与题位计划"
    keep = REL.get(task, list(D))
    return {k: v for k, v in D.items() if v and k in keep}


REL = {"讲评": ["数据", "交付"], "审题": ["卷型", "交付"], "改题": ["改法", "交付"], "解析": ["交付"], "配图": ["规格", "交付"]}


def plan(task, F, auto, n_odd=0, again=False):
    """要问哪些：先必问，再宜问，一轮最多 4 个。第二轮只补必问。"""
    T = TASKS[task]; must = list(T["must"])
    if task in ("命题", "专题", "组卷") and F.get("年级") in ("高一", "高二") and "范围" not in F and "进度" not in F: must.insert(1, "进度")
    if "_哪一册" in F: must = ["哪一册"] + [k for k in must if k not in ("范围", "进度")]     # 册定了，范围也就定了
    if F.get("需要原题") and "材料" not in must: must.insert(0,"材料")
    ask = [k for k in must if k not in F]
    if (ask or (T.get("big") and "选案" not in F)) and not again and not F.get("按语义整理") and not F.get("阶段"):
        ask += [k for k in T["should"] if k not in F and k not in ask and not (k == "范围" and "进度" in ask)]
    return [] if auto else ask[:max(0, 4 - n_odd)]          # 连同要确认的，一轮最多 4 问


def letter(i): return "ABCD"[i]


def ordered(q):
    """推荐项放第一个。返回 [(原序号, 选项)]。"""
    hdr, ask, opts, rec = q
    idx = list(range(len(opts)))
    if rec is not None: idx = [rec] + [i for i in idx if i != rec]
    return [(i, opts[i]) for i in idx]


SAY = {"进度": "已学到{}", "范围": "{}", "排除": "不含{}", "用途": "用于{}", "素材": "素材{}", "改法": "{}"}
BRIEF = ["年级", "题量", "难度", "用途", "卷型", "时长", "数据", "改法", "规格", "交付"]
QUIET = ("材料", "画什么")                                          # 不在发给用户的话里复述          # 发给用户的话里只提这几项默认值，其余写在需求卡里


def say(k, v):
    if v.startswith("由命题人选定"): return f"{k}由我来定"
    return SAY.get(k, "{}").format(short(v) if k == "范围" else re.sub(r"（选必\d.*?）$", "", v) if k == "排除" else v)


def render(task, F, note, odd, ask, Q, D, auto, round2=False):
    known = {k: v for k, v in F.items() if not k.startswith("_")}
    A = [f"任务：{task}" + ("（不能提问的场合，缺项用默认值，不能代替授权）" if auto else "")]
    A.append("已说清：" + ("｜".join(f"{k} {known[k]}" for k in ORDER if k in known) or "（无）"))
    for n in note: A.append("提醒：" + n)
    for k, v in odd: A.append(f"要确认：{v}")
    rest = {k: v for k, v in D.items() if k not in known and k not in ask}
    msg = []
    if ask or odd:
        A.append(f"{'第二轮，' if round2 else ''}要问 {len(ask) + len(odd)} 项。把下面框里的话原样发给用户，然后停下等回答，不要边问边做。")
        head = "开工前确认几件事" if not round2 else "还差几件事"
        if known: msg.append("我记下的是：" + "；".join(say(k, known[k]) for k in ORDER if k in known and k not in QUIET) + "。")
        msg.append(head + "，回编号就行（例如“1A 2C”）；说“你定”就按推荐项来。也可以直接写自己的要求。")
        n = 0
        for k in ask:
            n += 1; q = Q[k]
            msg.append(f"{n}. {q[1]}")
            for j, (i, (lab, desc, val)) in enumerate(ordered(q)):
                msg.append(f"   {letter(j)}. {lab}" + ("（推荐）" if i == q[3] else "") + (f"：{desc}" if desc else ""))
        for k, v in odd:
            n += 1; msg.append(f"{n}. {v}，按哪种处理？")
            for j, s in enumerate(CONFIRM.get(k, ("照你说的出", "改一下（请写明）"))): msg.append(f"   {letter(j)}. {s}" + ("（推荐）" if j == 0 else ""))
        r2 = [k for k in BRIEF if k in rest]
        if r2: msg.append("其余按默认：" + "；".join(f"{k} {rest[k]}" for k in r2) + "。")
    else:
        A.append("可以直接开工。" + ("在教师命题档案或给教师的说明中列出下面的假设。" if auto else "回复开头用一行写明下面的设定，用户要改随时说。") +
                 ("“由我来定”的项，开工时写明选了什么。" if any(str(v).startswith("由命题人选定") for v in known.values()) else ""))
        r2 = [k for k in BRIEF if k in rest]
        ks = "；".join([say(k, known[k]) for k in ORDER if k in known and k not in QUIET] + [v for k, v in known.items() if k.startswith("确认:")])
        msg.append(("按这些设定开工：" + ks + "。" if ks else "") +
                   (("没说的按默认：" if ks else "按默认开工：") + "；".join(f"{k} {rest[k]}" for k in r2) + "。" if r2 else "") + "要改哪一项直接说。")
    return A, msg


CONFIRM = {"题数冲突": ("按题型分项合计", "以原总数为准，按上列比例调整题型"), "超进度": ("作为拓展题，题中给足信息", "学生已经学过，照常出", "改用必修内容"),
           "难度": ("以基础为主，末题改为中档", "保留压轴，整体中档、末题拔高"),
           "初中": ("是高中，按高中出", "是初中，按初中口径（本 Skill 只作参考）"),
           "章号": ("我写错了，改成（请写明）", "不限章节，按整册出")}


def card(task, F, D, src):
    from nbflow import editions
    allf = {**D, **{k: v for k, v in F.items() if not k.startswith("_")}}
    heading="需求卡（仅供核对，等待继续制作的明确指令）" if F.get("阶段")=="仅计划" else "需求卡（照此开工，交付时附在命题档案开头）"
    L = [heading, f"  任务　{'仅排版' if F.get('仅排版') else task}"]
    for k in ORDER:
        if k in allf: L.append(f"  {k}　{allf[k]}" + {"原话": "", "模型整理":"　〔AI 整理〕","回答": "　〔用户回答〕", "默认": "　〔默认〕"}.get(src.get(k, "默认"), ""))
    if F.get("题型分组"):
        parts=[f"{g['数量']} 道{g['题型']}"+(f"每题 {g['每题']} 分" if "每题" in g else "") for g in F["题型分组"]]
        L.append("  分组　"+"，".join(parts))
    for name in ("总分","限改位置","文献方式","版式要求","阶段"):
        if F.get(name): L.append(f"  {name}　{F[name]}")
    L.extend("  "+line for line in editions.descriptions(F))
    for k in [k for k in F if k.startswith("确认:")]: L.append(f"  {k[3:]}　{F[k]}　" + ("〔默认〕" if src.get(k) == "默认" else "〔用户回答〕"))
    L.append("下一步　对照原稿分版排版，保留原题和已有答案" if F.get("仅排版") else f"下一步：{TASKS[task]['next']}")
    return L


def load(text):
    """原话较长时可以给文件路径。"""
    if re.search(r"\.(txt|md)$", text) and len(text) < 260:
        try:
            with open(text, encoding="utf-8-sig") as f: return f.read()
        except OSError: pass
    return text


def analyse(text, files=(), answers=None, sets=(), task=None, auto=False, intent=None):
    """一次分析。返回的字典就是 --json 的内容，另带终端要打印的行（“_分析”“_话”）。"""
    from nbflow import intent as semantic, sources
    from nbflow import allocation
    files=list(files)
    intent=allocation.compact(intent)
    guess,F,note,odd=_structured(text,files,intent,task) if intent is not None else read(text,files)
    if intent is not None:
        task=semantic.apply(text,files,guess,F,note,odd,task,intent)
    elif task and task!=guess:
        semantic.ensure_raw(text,task,guess,F,{})
    task=task or guess
    if task in sources.DESIGN and semantic.hold_requested(text): F["阶段"]=semantic.STAGE
    if task in sources.DESIGN: sources.prepare(text,files,task,F)
    if task in ("命题","组卷","专题","文献改题","改题") and (intent is not None or task!=guess):
        from nbflow import fusion
        if not F.get("融合") and re.search("融合|跨模块|综合运用",text): F["融合"]="跨模块"
        fusion.prepare(text,F,intent)
    semantic.check_answers(sets,F,text,intent is not None)
    if task=="配图" and guess!="配图":
        F.pop("_哪一册",None)
        odd = []
        if files or drawing_target(text) or re.search("装置|冷凝管|结构式|路线图|晶胞",text):
            F["画什么"]=text.strip()
    if task=="配图":
        # 画面限制留在完整原话中核图。不能拿“不要标注”去核查一份不存在的试题。
        F.pop("排除",None)
        if F.get("配图")=="不配图" and F.get("画什么"): F.pop("配图")
    if task in ("命题","组卷","专题","文献改题") and not files:
        from nbflow import needs
        if re.search(needs.LIMIT,text):
            F["需要原题"]=True
            F.pop("材料",None)
    src = {k: "模型整理" if k in (intent or {}) else "原话" for k in F}; Q = questions(task, F); ask = plan(task, F, auto, len(odd))
    if auto:                                                 # 不能问：必问项由命题人选定并写明，冲突按推荐处理
        for k in TASKS[task]["must"]:
            if k not in F and k not in defaults(task, F) and k not in ("材料", "画什么"): F[k] = "由命题人选定，在教师命题档案或给教师的说明中说明"
        # 自动模式不授权越界或变更教学进度。
    round2 = False
    if answers:
        allrec = bool(re.fullmatch(r"(?:都|全|按|就|你来|用)?(?:你定|都行|随便|默认|推荐|看着办|你决定|直接出|推荐项)[吧。！]?",answers.strip()))
        got = {int(i): c.upper() for i, c in re.findall(r"(\d+)\s*[:：.、]?\s*([A-Da-d])", answers)}
        for n, k in enumerate(ask + [("确认", k) for k, _ in odd], 1):
            if isinstance(k, tuple):
                ch = CONFIRM.get(k[1], ("照你说的出", "改一下")); j = "ABCD".index(got[n]) if n in got else None
                if j is not None and j < len(ch): F["确认:" + k[1]] = ch[j]; src["确认:" + k[1]] = "回答"
                continue
            q = Q[k]; opts = ordered(q)
            if n in got and "ABCD".index(got[n]) < len(opts): val = opts["ABCD".index(got[n])][1][2]
            elif allrec and q[3] is not None: val = q[2][q[3]][2]
            elif allrec: val = "由命题人选定（用户说“你定”），开头说明选了什么"
            else: continue
            F["范围" if k == "哪一册" else k] = val; src["范围" if k == "哪一册" else k] = "回答"
        if any(k.startswith("确认:") for k in F): odd = [(k, v) for k, v in odd if "确认:" + k not in F]
        F.pop("_哪一册", None) if "范围" in F else None
    for kv in sets or ():
        if "=" in kv:
            k, v = (x.strip() for x in kv.split("=", 1))
            F[k] = v + " 题" if k == "题量" and v.isdigit() else v; src[k] = "回答"
    if F.get("素材") and "推荐三个" in F["素材"]: F["文献方式"]="先列候选"
    elif F.get("素材") and re.search("自行|自选|直接选|命题人定|你选|你定",F["素材"]): F["文献方式"]="代检索"
    if F.get("_分项"):
        choices=CONFIRM["题数冲突"]
        ans=F.get("确认:题数冲突")
        if ans in choices:
            groups=F["_分项"][choices.index(ans)]
            F["题型分组"]=groups
            F["题型数量"]=_counts(groups)
            F["题量"]=str(sum(F["题型数量"].values()))+" 题"
        else:F.pop("确认:题数冲突",None)
    if task!="配图":
        odd=[(k,v) for k,v in odd if k!="超进度"]+conflicts(F)
        odd=[(k,v) for k,v in odd if "确认:"+k not in F]
    if answers or sets:
        F.pop("_哪一册", None) if "范围" in F else None
        Q = questions(task, F); ask = plan(task, F, auto, len(odd), again=True); round2 = bool(ask or odd)
        if not round2: ask, odd = [], []
    from nbflow import editions
    D = defaults(task, F)
    if task in editions.PAPERS: editions.record(text,F,intent,D)
    A, msg = render(task, F, note, odd, ask, Q, D, auto, round2); done = not ask and not odd
    J = {"任务": task, "已说清": {k: v for k, v in F.items() if not k.startswith("_")}, "提醒": note, "要确认": [v for _, v in odd],
         "可以开工": done, "要问": [], "默认": {k: v for k, v in D.items() if k not in F}, "发给用户": "\n".join(msg), "下一步": TASKS[task]["next"]}
    for n, k in enumerate(ask, 1):
        q = Q[k]
        J["要问"].append({"编号": n, "字段": k, "header": q[0], "question": q[1], "multiSelect": False, "free": not q[2],
                        "options": [{"label": lab + ("（推荐）" if i == q[3] else ""), "description": desc} for i, (lab, desc, val) in ordered(q)]})
    for k, v in odd:
        J["要问"].append({"编号": len(J["要问"]) + 1, "字段": "确认", "header": "确认", "question": v + "，按哪种处理？", "multiSelect": False,
                        "options": [{"label": s + ("（推荐）" if j == 0 else ""), "description": ""} for j, s in enumerate(CONFIRM.get(k, ("照你说的出", "改一下")))]})
    J["_值"] = [(("范围" if k=="哪一册" else k), [val for i,(lab,desc,val) in ordered(Q[k])], Q[k][3] is not None) for k in ask] + [("确认:"+k,list(CONFIRM.get(k,("照你说的出","改一下"))),False) for k,_ in odd]
    if done or intent is not None: J["需求卡"] = "\n".join(card(task, F, D, src))
    if intent is not None: J["需求理解"]=intent
    J["_分析"] = A; J["_话"] = msg; return J


def resolve(rows,answer):
    """绑定本轮题号和选项的实际字段值，早先题号不再参与解释。"""
    got={}
    for n,c in re.findall(r"(\d+)\s*[:：.、]?\s*([A-Da-d])",answer or ""):
        index=int(n)-1
        if not 0<=index<len(rows): raise ValueError(f"本轮没有第 {n} 问")
        if index in got and got[index]!=c.upper(): raise ValueError(f"第 {n} 问有多个选择，请核对")
        got[index]=c.upper()
    choose=bool(re.fullmatch(r"(?:都|全|按|就|你来|用)?(?:你定|都行|随便|默认|推荐|看着办|你决定|直接出|推荐项)[吧。！]?",(answer or "").strip()))
    values=[]
    for i,(field,choices,recommended) in enumerate(rows):
        if i in got:
            j="ABCD".index(got[i])
            if j>=len(choices): raise ValueError(f"第 {i+1} 问没有这个选项，请按本轮问题作答")
            values.append(field+"="+choices[j])
        elif choose and not field.startswith("确认:") and choices:
            values.append(field+"="+(choices[0] if recommended else "由命题人选定（用户说“你定”）"))
    return values


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("text", help="用户的原话；较长时可写文件路径（.txt/.md）")
    ap.add_argument("--file", nargs="*", default=[], help="用户附上的文件名")
    ap.add_argument("--answers", help="用户按编号的回答，如 “1A 2C 3B”，或 “你定”")
    ap.add_argument("--set", nargs="*", default=[], metavar="字段=值", help="用户用自己的话回答的项，如 范围=选必1第三章")
    ap.add_argument("--task", choices=list(TASKS), help="程序认错任务时指定")
    ap.add_argument("--intent",help="会话模型整理的 JSON 文件，教师原话仍须保留")
    ap.add_argument("--json", action="store_true"); ap.add_argument("--auto", action="store_true")
    a = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"): s.reconfigure(encoding="utf-8", errors="replace")
    from nbflow import intent
    from nbflow.store import Stop
    try: J = analyse(load(a.text), a.file, a.answers, a.set, a.task, a.auto, intent.load(a.intent))
    except Stop as e: ap.error(str(e))
    if a.json: print(json.dumps({k: v for k, v in J.items() if not k.startswith("_")}, ensure_ascii=False, indent=1)); return
    print("\n".join(J["_分析"]))
    print(("┌ 写在教师命题档案或给教师的说明中 " if a.auto else "┌ 发给用户 ") + "─" * 30)
    for l in J["_话"]: print("│ " + l)
    print("└" + "─" * 39)
    print(J["需求卡"] if J["可以开工"] else "用户回答后：python scripts/intake.py \"原话\" --answers \"1A 2B …\"（原话保持不变）；自由回答用 --set 字段=值。")


if __name__ == "__main__":
    main()
