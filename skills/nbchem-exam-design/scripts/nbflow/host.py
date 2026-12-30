"""识别运行环境：WorkBuddy、Claude Code、Codex 或其他。只影响提问方式、看图办法、交付写法和用哪个 Python，不影响检查标准。
依据是程序自己所在的位置和公开的环境标志；认不出时按“通用”处理，也可用 NBCHEM_HOST 或 --host 指定。"""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
WAY = {
    "WorkBuddy": dict(ask="把下面这段话原样发给老师，然后停下等回答", look="用能查看图片的工具打开下列图片；当前模型看不了图，就运行 look --cannot", give="把成品文件的完整路径写给老师，并附上验收单里的一行结论"),
    "Claude Code": dict(ask="用 AskUserQuestion 把“要问”逐项交给老师（运行 ask 可取得 JSON）；没有这个工具就把下面这段话原样发出，然后停下", look="用 Read 工具打开下列图片", give="用 Markdown 链接给出成品文件，并附上验收单里的一行结论"),
    "Codex": dict(ask="把缺少的信息合并向老师询问", look="用可查看本地图片的工具看下列页面，无法读取则运行 look --cannot", give="用文件链接给出成品与验收单，写明尚未确认的项目"),
    "通用": dict(ask="把下面这段话原样发给老师，然后停下等回答", look="打开下列图片；看不了图，就运行 look --cannot", give="给出成品文件路径，并附上验收单里的一行结论"),
}


def name(env=None, where=None, exe=None):
    env = os.environ if env is None else env; where = (where or HERE).replace("\\", "/").lower(); exe = (exe or sys.executable or "").replace("\\", "/").lower()
    want = env.get("NBCHEM_HOST", "").strip().lower()
    for k in WAY:
        if want and want.replace(" ", "") == k.lower().replace(" ", ""): return k
    # 最近的专用安装目录优先，项目可能又位于别的平台目录下。
    tokens = {"/.workbuddy/":"WorkBuddy","/workbuddy/skills/":"WorkBuddy","/.codebuddy/skills/":"WorkBuddy",
              "/.claude/":"Claude Code","/.claude-local/":"Claude Code","/.codex/":"Codex"}
    idx,selected=max((where.rfind(tag),value) for tag,value in tokens.items())
    if idx>=0: return selected
    # .agents/skills 可被多个宿主共用，优先采用明确的运行标志。
    if env.get("CLAUDECODE") not in (None,"","0","false","False"): return "Claude Code"
    if env.get("WORKBUDDY_SESSION_ID") or env.get("CODEBUDDY_SESSION_ID"): return "WorkBuddy"
    if env.get("CODEX_THREAD_ID") or "/.agents/skills/" in where: return "Codex"
    if "/.workbuddy/" in exe or "/.codebuddy/" in exe: return "WorkBuddy"
    return "通用"


def way(h): return WAY.get(h, WAY["通用"])


LIBS = ("numpy", "matplotlib", "PIL", "rdkit", "docx")


def complete(py, required=LIBS):
    """这个解释器五个必需的库是否齐全（含 ~/.nbchem/libs）。只查有没有，不导入，几十毫秒。"""
    code = f"import sys;sys.path.insert(0,{os.path.dirname(HERE)!r});import nbenv;sys.exit(any(not nbenv._found(m) for m in {required!r}))"
    try: return subprocess.run([py, "-B", "-c", code], capture_output=True, timeout=20).returncode == 0
    except (OSError, subprocess.SubprocessError): return False


def candidates():
    """本机已有的 Python：NBCHEM_PYTHON、当前解释器、conda 登记过的环境。不扫描硬盘。"""
    yield os.environ.get("NBCHEM_PYTHON") or sys.executable
    yield sys.executable
    f = os.path.join(os.path.expanduser("~"), ".conda", "environments.txt")
    if os.path.isfile(f):
        try: h = open(f, encoding="utf-8", errors="replace")
        except OSError: return
        with h:
            for d in h.read().split("\n"):
                d = d.strip(); p = os.path.join(d, "python.exe" if os.name == "nt" else "bin/python")
                if d and os.path.exists(p): yield p


def python(required=LIBS):
    """→ (解释器, 库是否齐全)。当前的齐全就用当前的，否则找一个已经装好库的；都没有就返回当前的。"""
    seen = set()
    for p in candidates():
        if p in seen: continue
        seen.add(p)
        if complete(p, required): return p, True
    return sys.executable, False
