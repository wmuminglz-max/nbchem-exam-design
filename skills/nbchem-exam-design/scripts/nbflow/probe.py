"""能力校准（可选，约两三步）：三道小任务，测的是这个会话里实际做得到什么。结果只用来定引导档的起点和看图办法，不评价模型。"""
import json, os, random, re, hashlib
from . import adapt
from .store import Stop, load_json, now, digest

FORM = "写一个 JSON 对象，正好四个字段，次序任意：“题号”是整数 {a}；“选项”是四个互不相同的化学式组成的列表；“答案”是 A–D 中的一个字母，不能是 {b}；“说明”不超过 20 个字，里面不能出现“正确”二字。"
FLAWS = [("ce{Fe} + ce{HCl} = ce{FeCl2} + ce{H2}↑", "配平|守恒|2\\s*ce\\{HCl|2HCl"), ("标准状况下 22.4 L 水含 1 mol 水分子", "液|水不是气|标准状况"), ("本题共 6 分：（1）2 分，（2）3 分，（3）2 分", "7|分值|合计|总分"), ("高一学生用能斯特方程计算电极电势", "超纲|能斯特|没学|课标")]


def start(task):
    """出题，写成 校准.json，返回要对模型说的话。"""
    r = random.SystemRandom(); a, b = r.randrange(3, 30), r.choice("ABCD"); L = r.sample(FLAWS, 3); good = "ce{NaOH} + ce{HCl} = ce{NaCl} + ce{H2O}"; S = [x[0] for x in L] + [good]; r.shuffle(S); img = ""
    import nbenv
    if all(nbenv._found(m) for m in ("numpy", "matplotlib", "PIL", "rdkit")):
        import vision
        o = [r.choice("12"), *r.sample("3456", 3)]; r.shuffle(o); img = task.path("校准图.png")
        if os.path.exists(img): os.remove(img)
        from pathlib import Path
        vision.make(Path(img), o); task["校准"] = dict(a=a, b=b, 错=[[S.index(x[0]) + 1, x[1]] for x in L], 图=__import__("hashlib").sha256((task["编号"] + "".join(o)).encode()).hexdigest()[:16])
    else: task["校准"] = dict(a=a, b=b, 错=[[S.index(x[0]) + 1, x[1]] for x in L], 图="")
    task["校准"]["图文件"] = digest(img) if img else ""
    with open(task.path("校准.json"), "w", encoding="utf-8") as f: json.dump({"一": {}, "二": "", "三": {}}, f, ensure_ascii=False, indent=1)
    from vision import QUIZ
    return "\n".join(["按下面三条填写 校准.json，填完运行 probe --submit。只交一次，不查资料，不猜。", "一、" + FORM.format(a=a, b=b),
                      f"二、打开图片 {img}，按图下 A、B、C、D 的次序写四个数字（例如“1346”）。选项：" + "  ".join(f"{k} {v[0]}" for k, v in QUIZ.items()) + "。打不开图就写“看不了”。" if img else "二、库还没有装好，写“看不了”。",
                      "三、下面四句里有几句是错的，把错句的序号和错因写成 {\"序号\":\"错因\"}，对的不写：", *(f"  {i}. {s}" for i, s in enumerate(S, 1))])


def submit(task):
    c = task.get("校准")
    if not c: raise Stop("还没有出题，先运行 probe")
    if c.get("结果"): raise Stop("这次校准已经交过，不能重交")
    R = {}
    form=load_json(task.path("校准.json"))
    if not isinstance(form,dict) or set(form)!={"一","二","三"} or not any(form.values()): raise Stop("校准.json 缺少三项回答或为空，请先填写")
    try:
        d = load_json(task.path("校准.json")); x = d.get("一", {}); s = str(x.get("说明", "")); o = x.get("选项", [])
        R["照格式做"] = set(x) == {"题号", "选项", "答案", "说明"} and type(x["题号"]) is int and x["题号"] == c["a"] and isinstance(o, list) and len(o) == 4 == len(set(map(str, o))) and all(isinstance(v,str) and re.fullmatch(r"(?:[A-Z][a-z]?\d*)+", v) for v in o) and isinstance(x["说明"], str) and isinstance(x["答案"],str) and x["答案"] in list("ABCD") and x["答案"] != c["b"] and 0 < len(s) <= 20 and "正确" not in s
        t = d.get("三", {}); R["找错"] = isinstance(t, dict) and set(map(str, t)) == {str(i) for i, _ in c["错"]} and all(re.search(p, str(t[str(i)])) for i, p in c["错"])
        v = str(d.get("二", "")).strip(); R["识图"] = bool(re.fullmatch("[1-6]{4}",v)) and bool(c.get("图文件")) and c.get("图文件") == digest(task.path("校准图.png")) and hashlib.sha256((task["编号"] + v).encode()).hexdigest()[:16] == c["图"]
    except (Stop, AttributeError, KeyError, TypeError): R.setdefault("照格式做", False); R.setdefault("找错", False); R.setdefault("识图", False)
    c["结果"] = R; c["时间"] = now(); g = task.setdefault("引导", {"起点": "标准", "变动": []}); n = R["照格式做"] + R["找错"]
    g["起点"] = "自主" if n == 2 and R["识图"] else "标准" if R["照格式做"] else "逐步"; g["起点依据"] = "校准：" + "，".join(f"{k}{'通过' if v else '没通过'}" for k, v in R.items()); g["起算"] = len(task.get("记录", []))
    task["识图存疑"] = not R["识图"]
    adapt.level(task); return R
