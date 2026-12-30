"""看图确认：把成品页面转成图片，每张角上印一个随机码。抄码只表示能读取该页，具体内容仍要逐页记录。任务记录里只存加盐的指纹，不存码。
看不了图的模型运行 look --cannot，这一项记为“待人工”，由老师看，不冒充看过。"""
import hashlib, os, random, re
import nbenv
from .store import Stop, digest, load_json, now, write_json
from . import evidence

ALPH = "ACDEFHJKLMNPRTUVWXY34679"


def pages(task):
    """要看的图：有 PDF 就看成品页面，否则看单张图。→ [(名, 像素来源)]"""
    if task["任务"]=="审题":
        if task.files("原稿.pdf") and nbenv._found("pymupdf"): return [("pdf","原稿.pdf")]
        return [("png",f) for f in task.files("图/原图-*.png","图/原图-*.jpg","图/原图-*.jpeg")]
    P=[f for f in task.get("排版",{}).get("成品",{}) if f.endswith(".pdf") and os.path.isfile(task.path(f))]
    if P and nbenv._found("pymupdf"): return [("pdf", f) for f in P]
    if task["任务"]=="配图":
        from . import figures
        return [("png",f) for f in figures.current(task)]
    return [("png", f) for f in task.files("图/*.png","图/*.jpg","图/*.jpeg") if not re.search(r"\.(待改|旧图|tmp)\.png$", f)]


def _render(task):
    """→ [(名, PIL 图)]"""
    from PIL import Image
    # 逐页渲染，高分辨率预览也不需要把整本试卷存进内存。
    for k, f in pages(task):
        n = os.path.splitext(os.path.basename(f))[0]
        if k == "png":
            with Image.open(task.path(f)) as img: yield n, img.convert("RGB")
            continue
        import pymupdf
        with pymupdf.open(task.path(f)) as d:
            for i, p in enumerate(d):
                x = p.get_pixmap(dpi=180)
                yield f"{n}-第{i + 1}页", Image.frombytes("RGB", (x.width, x.height), x.samples)


def _hash(salt, name, code): return hashlib.sha256(f"{salt}|{name}|{code.upper()}".encode()).hexdigest()[:20]


def prepare(task, everything=False):
    """画出要看的页面，返回这次新要看的 [(名, 路径)]。内容没有变、已经看过的页面不重看。"""
    nbenv.need("PIL", "matplotlib"); from PIL import Image, ImageDraw, ImageFont; import matplotlib
    font = ImageFont.truetype(os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans-Bold.ttf"), 30); d = task.path("看图"); os.makedirs(d, exist_ok=True)
    V = task.setdefault("看图", {}); salt = task.setdefault("盐", hashlib.sha256(os.urandom(16)).hexdigest()[:12]); R = _render(task); rng = random.SystemRandom(); new = []; keep = {}
    old_form={}
    if not everything and os.path.isfile(task.path("看图.json")):
        old_form=load_json(task.path("看图.json"))
        if not isinstance(old_form,dict): raise Stop("看图.json 应按页面名称填写对象。")
    keep_form={}
    for n, im in R:
        h = hashlib.sha256(str(im.size).encode() + im.tobytes()).hexdigest()[:16]; old = V.get(n)
        if (old and old["页"] == h and old.get("看过") and not everything
                and old.get("图文件") == digest(task.path("看图",n+".png"))
                and matches(task,n,old,old_form.get(n))):
            keep[n] = old
            keep_form[n]=old_form[n]
            continue
        if old and not old.get("看过") and old["页"]==h and not everything and old.get("图文件") and old["图文件"]==digest(task.path("看图",n+".png")):
            keep[n]=old; new.append((n,task.path("看图",n+".png"))); keep_form[n]=old_form.get(n,{}); continue
        code = "".join(rng.choice(ALPH) for _ in range(4)); w, hh = im.size; B = Image.new("RGB", (max(w, 420), hh + 46), "white"); B.paste(im, (0, 46)); g = ImageDraw.Draw(B); g.rectangle([0, 0, B.size[0], 44], fill="#e8e8e8"); x = rng.randrange(10, max(11, B.size[0] - 250)); g.text((x, 4), f"[{code}]", fill="black", font=font)
        p = os.path.join(d, n + ".png"); B.save(p); keep[n] = {"页": h, "码": _hash(salt, n, code), "图文件":digest(p), "看过": ""}; new.append((n, p))
    if not keep: raise Stop("没有可看的图。先运行 make")
    task["看图"] = keep; task.pop("看不了图", None)
    write_json(task.path("看图.json"),{n:keep_form.get(n) or {"码":"","看到":"","问题":""} for n in keep})
    task["看图文件"]=live(task)


    return new


def matches(task,n,v,entry):
    if not isinstance(entry,dict): return False
    code=re.sub(r"[^A-Za-z0-9]","",str(entry.get("码","")))
    return bool(code and _hash(task["盐"],n,code)==v.get("码")
                and str(entry.get("看到",""))[:200]==v.get("看到")
                and str(entry.get("问题","")).strip()==v.get("问题"))


def submit(task):
    d = load_json(task.path("看图.json"), "看图记录 看图.json"); V = task.get("看图", {}); bad, fix = [], []
    if not V or live(task)!=task.get("看图文件"): raise Stop("页面已改变，先运行 next 更新页面。")
    if not isinstance(d,dict) or not all(isinstance(x,dict) for x in d.values()): raise Stop("看图.json 每个页面下应有码、看到和问题。")
    seen={re.sub(r"\s","",x["看到"]) for x in V.values() if x.get("看过") and x.get("看到")}
    for n, v in V.items():
        if v.get("看过"):
            if not matches(task,n,v,d.get(n)): bad.append(f"{n} 已核内容有变化，请核对原记录，或用 look --redo 重看")
            continue
        x = d.get(n) or {}; c = re.sub(r"[^A-Za-z0-9]", "", str(x.get("码", "")))
        if v.get("图文件")!=digest(task.path("看图",n+".png")): bad.append(f"{n} 的预览被改动，请用 look --redo 重新生成"); continue
        if not c: bad.append(f"{n} 没有写码"); continue
        if _hash(task["盐"], n, c) != v["码"]: v["错"] = v.get("错", 0) + 1; bad.append(f"{n} 的码不对。重新打开这张图，看灰条上方括号里的四个字符" + ("。连续读错，多半是当前模型看不了图，改用 look --cannot" if v["错"] >= 2 else "")); continue
        if not evidence.valid(x.get("看到",""),10): bad.append(f"{n} 没有写看到了什么。写出图、结构、上下标、分页各有没有毛病"); continue
        observation=re.sub(r"\s","",x["看到"])
        if observation in seen: bad.append(f"{n} 的观察与另一页完全重复，请说明本页特有的图或题号。"); continue
        if not str(x.get("问题","")).strip(): bad.append(f"{n} 的问题栏没有填，没有问题请写无。"); continue
        seen.add(observation)
        if issue(x["问题"]): fix.append(f"{n}：{x['问题']}")
        v["看过"] = now(); v["看到"] = str(x["看到"])[:200]; v["问题"] = str(x.get("问题", "")).strip()
    return bad, fix


def issue(x):
    return str(x).strip().strip("。.!！ ") not in ("无","没有","无问题","没有问题","未发现问题","未见异常","未发现异常","无异常","未见问题")


def live(task):
    """现在的页面和看过的是不是同一批（比文件指纹，不重新渲染）。"""
    return task.prints([f for _, f in pages(task)])


def gate(task):
    if task.get("看不了图"):
        if task.get("看图文件") != live(task): return "已失效","图或页面有变化，请重新确认读图能力",[]
        return "待人工", str(task["看不了图"])+"。请核对图、结构和分页", []
    if task["任务"]=="审题" and not pages(task) and task.files("原稿.md","原稿.txt"):
        return "不适用","审题原稿为无插图的纯文字",[]
    V = task.get("看图") or {}
    if not V: return "未执行", "还没有看成品页面", []
    if task.get("看图文件") != live(task): return "已失效", "看过以后成品又变了，重新运行 look（没有变的页面不用重看）", []
    left = [n for n, v in V.items() if not v.get("看过")]
    if left: return "未执行", f"还有 {len(left)} 张没有看：{'、'.join(left[:6])}", []
    if not os.path.isfile(task.path("看图.json")): return "已失效","缺少看图记录，重新打开页面核对",[]
    form=load_json(task.path("看图.json"))
    if not isinstance(form,dict) or set(form)!=set(V): return "已失效","看图记录与实际页数不符",[]
    for n,v in V.items():
        if not matches(task,n,v,form.get(n)) or v.get("图文件") != digest(task.path("看图",n+".png")):
            return "已失效",n+" 的预览或观察记录发生变化，请重新确认",[]
    bad = [f"{n}：{v['问题']}" for n, v in V.items() if issue(v.get("问题", ""))]
    if bad and task["任务"]=="审题": return "待人工", "原稿有图面问题，请在审题单中说明。" + "，".join(bad), []
    if bad: return "未通过", "看图时发现问题，还没有改", bad
    if task["任务"]=="审题" and not any(k=="pdf" for k,f in pages(task)):
        return "待人工", "已核对原稿抽出的图，未查原稿分页", []
    if task["任务"] not in ("审题","配图") and not any(k=="pdf" for k,f in pages(task)):
        return "待人工", "已看单图，未核对完整成品页，请再检查 Word 分页", []
    if task.get("识图存疑") and (task.files("图/*.png","图/*.jpg","图/*.jpeg","图/*.json") or task.get("原图")):
        return "待人工","读码记录完整，但结构读图尚未证实。请独立核实化学图或在读图权限确实改变后复测",[]
    return "通过", f"看过 {len(V)} 张，码全部读对", []


def cannot(task, why):
    if any(issue(x["问题"]) for x in task.get("看图",{}).values() if x.get("问题")) and task.get("看图文件")==live(task):
        raise Stop("已有记录指出图面问题，请先修正后再重新看图。")
    task["看不了图"] = why or "当前模型不能查看图片"
    task["看图文件"] = live(task)
    task["看图"] = {}


