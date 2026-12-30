"""任务文件夹与任务记录。记录里只存事实：原话、约束、每项检查的结果和当时各文件的指纹。"""
import datetime, hashlib, json, os, re

NAME = "任务.json"


class Stop(Exception):
    """需要停下来说明情况；第二个参数是退出码。"""
    def __init__(self, msg, code=2): super().__init__(msg); self.code = code


def now(): return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def digest(path):
    if not os.path.isfile(path): return ""
    with open(path, "rb") as f: return hashlib.sha256(f.read()).hexdigest()[:16]


def load_json(path, what=""):
    """读模型写的 JSON，把语法错误翻成能照着改的话。"""
    if not os.path.exists(path): raise Stop(f"还没有 {what or os.path.basename(path)}：{path}")
    with open(path, encoding="utf-8-sig") as f: t = f.read()
    try: return json.loads(t)
    except json.JSONDecodeError as e:
        L = t.split("\n"); near = L[e.lineno - 1].strip()[:50] if e.lineno <= len(L) else ""
        raise Stop(f"{os.path.basename(path)} 不是合法的 JSON：第 {e.lineno} 行“{near}”附近。检查有没有少写或多写逗号、用了中文引号、引号里又套了没有转义的引号。") from e


class Task(dict):
    def __init__(self, folder, data=None): super().__init__(data or {}); self.dir = os.path.abspath(folder)
    def path(self, *p):
        """任务内部的文件只能落在本目录，禁止从图、附件名或旧记录跨到外面。"""
        result = os.path.abspath(os.path.join(self.dir, *p))
        base = os.path.realpath(self.dir)
        try: inside = os.path.commonpath([base, os.path.realpath(result)]) == base
        except ValueError: inside = False
        if not inside: raise Stop("任务文件路径超出目录。请把所用图片复制到任务的 图 文件夹，再写相对路径。")
        return result

    def save(self):
        self["更新"] = now(); f = self.path(NAME); t = f + ".tmp"
        with open(t, "w", encoding="utf-8") as h: json.dump(self, h, ensure_ascii=False, indent=1)
        os.replace(t, f)

    def files(self, *globs):
        """任务文件夹里存在的文件（相对路径）。"""
        out = []
        for g in globs:
            d, _, pat = g.rpartition("/"); full = self.path(d) if d else self.dir
            if os.path.isdir(full):
                rx = re.compile("^" + re.escape(pat).replace(r"\*", ".*") + "$")
                out += [(d + "/" if d else "") + f for f in sorted(os.listdir(full)) if rx.match(f) and not f.startswith((".", "~$")) and os.path.isfile(self.path(d, f))]
        return out

    def prints(self, names): return {n: digest(self.path(n)) for n in names}


def write_json(path, data):
    """先写临时文件，校验、提交失败时保留上一次可用结果。"""
    tmp = str(path) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as h: json.dump(data, h, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def key(*values):
    return hashlib.sha256(json.dumps(values, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:24]


def instructions(task):
    """只取决定题目内容的要求。补引文、记录人工核查理由不改变任务本身。"""
    return [{k:v for k,v in c.items() if k not in ("引文","说明")} for c in task.get("约束",[])]


def create(folder, data):
    os.makedirs(folder, exist_ok=True)
    if os.path.exists(os.path.join(folder, NAME)): raise Stop(f"{folder} 里已经有一个任务。继续做就运行 next；要另开一个，用 --dir 换一个文件夹。")
    if any(not name.startswith(".") for name in os.listdir(folder)):
        raise Stop("这个目录已有其他文件。请用 --dir 指定一个空的任务目录，原稿用 --file 传入。")
    for d in ("图", "成品"): os.makedirs(os.path.join(folder, d), exist_ok=True)
    from . import VERSION
    t = Task(folder, data)
    # 调用库可只建输入容器。进入正式流程前不启动命题短测或盲做的前置检查。
    if "版本" not in t: t["创建版本"]=VERSION
    t.save()
    return t


def find(folder=None):
    """指定的文件夹 → 当前文件夹 → 上级 → 下一级里唯一的一个。"""
    if folder:
        if not os.path.exists(os.path.join(folder, NAME)): raise Stop(f"{folder} 里没有 {NAME}。先运行 start。")
        return read(folder)
    d = os.getcwd()
    for x in (d, os.path.dirname(d)):
        if os.path.exists(os.path.join(x, NAME)): return read(x)
    sub = [os.path.join(d, x) for x in os.listdir(d) if os.path.exists(os.path.join(d, x, NAME))]
    if not sub: raise Stop("这里没有正在做的任务。先运行：nb.py start \"老师的原话\"")
    if len(sub) > 1: raise Stop("找到多个任务。加 --dir 指定本次文件夹，以免修改错题。")
    return read(sub[0])


def read(folder):
    try:
        with open(os.path.join(folder, NAME), encoding="utf-8") as f: return Task(folder, json.load(f))
    except ValueError: raise Stop(f"{os.path.join(folder, NAME)} 损坏了。不要手改任务记录；另开一个文件夹重新 start，把 试题.md、图 文件夹拷过去即可。")


def slug(text): return re.sub(r"[^\w\u4e00-\u9fff]+", "", text)[:12] or "命题"
