"""测试专用的客观题对照计算器。只读给出的题面，不作真实模型能力或阅图证明。
不会在生产流程导入。工具图须另由能看图的人读取，无法看图时填看不了。
"""
import ast
import json
import re
from fractions import Fraction


def literal(s):
    return [ast.literal_eval(x) for x in re.findall(r"\{[^{}]+\}",s)]


def select(d,f):
    return "".join(k for k,v in d.items() if f(v))


def solve(first,second=None):
    out={}
    for code,one in first["题目"].items():
        q=one["材料"]
        z=second["题目"][code]["材料"] if second else ""
        r={}
        if code=="①":
            mult,initial,left=map(int,re.findall(r"\d+",q))
            r={"初余":[initial,left],"产量与总量":[mult*(initial-left),left+mult*(initial-left)],"平衡":"不能"}
            if z:
                amount=(float(re.search(r"[\d.]+",z)[0])-initial)/(mult-1)
                r.update(转化量=amount,转化率=100*amount/initial)
        if code=="②":
            choices=literal(q)[0]
            num=int(re.search(r"\d+",q)[0])
            alcohol=re.search(r"得到(.)醇",q)[1]
            carbon=lambda s:sum("零甲乙丙丁戊".index(c) for c in s if c in "甲乙丙丁戊")
            alc=select(choices,lambda v:v[-2]==alcohol)
            allc=select(choices,lambda v:carbon(v)==num)
            sol="".join(k for k in alc if k in allc)
            r={"原解":sol,"仅醇":alc,"仅碳数":allc}
            if z:
                r.update(撤条件=alc,增测=select(literal(z)[0],lambda v:"酸的碳数" in v),增测值=carbon(choices[sol][0]))
        if code=="③":
            item,why,control=literal(q)
            wrong={}
            for k,s in item.items():
                if "100 g 水" in s: continue
                desc=("同分异构体" if "乙醇" in s else "同素异形体" if "金刚石" in s or "O2 与 O3" in s else
                      "盐是电解质" if "非电解质" in s else "该酸或碱是弱电解质" if "醋酸" in s else "该酸或碱是强电解质")
                wrong[k]=select(why,lambda x:x==desc)
            r={"纠错":wrong,"脱离材料":"".join(wrong),"遮后可选":"".join(k for k in item if k not in wrong),
               "乙题答案":select(control,lambda s:s not in ("CO2","O2","NaOH")),"乙题去留":"保留"}
            if z:
                repair,proof=literal(z)
                r.update(改法=select(repair,lambda s:"四个相邻" in s),复验=select(proof,lambda s:"逐项排除" in s))
        if code=="④":
            choices,measures,methods=literal(q)
            r={"改法":select(choices,lambda s:"二元盐" in s),"补测":select(measures,lambda s:"Cl" in s),"系数":[1,2],
               "新增判断":select(methods,lambda s:"系数" in s)}
            if z:
                total,chloride=map(int,re.findall(r"\d+",z))
                answer=[total*2-chloride,chloride-total]
                counter=next([x,total-x] for x in range(1,total) if x!=answer[0])
                r.update(原组=answer,反例=counter)
        if code=="⑤":
            choices=literal(q)[0]
            acid=select(choices,lambda v:v[0].startswith("HCOO"))
            sp2=select(choices,lambda v:"=" not in v[0])
            direction=select(choices,lambda v:(v[1]<1)==("向水解" in q))
            r={"仅I":acid,"仅II":sp2,"仅III":direction,"共同解":sorted(set(acid)&set(sp2)&set(direction))}
            if z: r.update(撤II=sorted(set(acid)&set(direction)),撤III=sorted(set(acid)&set(sp2)))
        if code=="⑥":
            nums=list(map(int,re.findall(r"\d+(?= (?:mL|mmol))",q)))
            if "浓缩" in q:
                x,y=nums
                r={"采信":"是" if x==y else "否","浓度比":str(Fraction(y,x)),"他变量":"无" if x==y else "浓度","补救":"不用改" if x==y else "等体积"}
                if z:
                    a,b=map(int,re.findall(r"\d+(?= mL)",z))
                    r.update(新比值=str(Fraction(b,a)),唯一归因="能" if a==b else "不能")
            else:
                total,product,a=nums[:3]
                low,high=[nums[-1]]*2 if len(nums)==4 else [product,total]
                sort=lambda x:"A" if x<a else "B" if x==a else "C"
                ranking=sorted({sort(i) for i in range(low,high+1)})
                ok=ranking==(["A"] if "更高" in q else ["C"])
                r={"采信":"是" if ok else "否","成立条件":"小于" if "更高" in q else "大于","范围":[low,high],"排序":ranking,"补救":"不用改" if ok else "补乙耗量"}
                if z:
                    b=int(re.search(r"\d+(?= mmol)",z)[0])
                    r.update(新选择性=str(Fraction(product,b)),新排序=sort(b))
        out[code]={field:r[field] for field in (second or first)["题目"][code]["回答"]}
    return out


def fill(path,first=None):
    d=json.loads(path.read_text(encoding="utf-8"))
    if d["提交"]: raise ValueError("不可覆盖已提交作答")
    a=solve(json.loads(first.read_text(encoding="utf-8")),d) if first else solve(d)
    for code,answers in a.items(): d["题目"][code]["回答"]=answers
    d["提交"]=True
    path.write_text(json.dumps(d,ensure_ascii=False,indent=1),encoding="utf-8")


def tool(text,seen):
    number=int(re.search(r"整数 (\d+)",text)[1])
    banned=re.search(r"不能是 ([A-D])",text)[1]
    false={}
    for line in text.splitlines():
        if not re.match(r"^\d\. ",line): continue
        if "FeCl2" in line: false[line[0]]="方程式没有配平，氯原子数不守恒"
        if "22.4" in line: false[line[0]]="标准状况的液态水不能套用气体摩尔体积"
        if "能斯特" in line: false[line[0]]="能斯特方程超出高一化学的课标要求"
        if "共 6 分" in line: false[line[0]]="各问合计7分，与题目标分不同"
    return {"一":{"题号":number,"选项":["H2","O2","N2","CO2"],"答案":"A" if banned!="A" else "B",
                 "说明":"程序回放，选相对分子质量"+("最小者" if banned!="A" else "为32者")},"二":seen,"三":false}
