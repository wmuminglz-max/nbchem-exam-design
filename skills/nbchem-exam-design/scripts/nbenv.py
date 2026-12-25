"""库的位置、缺库提示与控制台编码。各脚本开头 import nbenv 即可；本文件只用标准库。"""
import importlib.util, os, sys, sysconfig

HOME = os.environ.get("NBCHEM_HOME") or os.path.join(os.path.expanduser("~"), ".nbchem")
LIBS = os.path.join(HOME, "libs", f"py{sys.version_info[0]}{sys.version_info[1]}-{sysconfig.get_platform()}")      # 装不进当前 Python 时用的专用文件夹
if os.path.isdir(LIBS) and LIBS not in sys.path: sys.path.append(LIBS)

# 模块名 → (安装名, 用途, 是否必需)
PKGS = {"numpy": ("numpy", "所有图", True), "matplotlib": ("matplotlib", "所有图", True), "PIL": ("pillow", "所有图", True),
        "rdkit": ("rdkit", "有机结构式、合成路线、球棍模型", True), "docx": ("python-docx", "生成 Word", True),
        "pymupdf": ("pymupdf", "读 PDF 教材和试卷、检查版面", False), "openpyxl": ("openpyxl", "读 Excel 成绩表", False)}


def console():
    """Windows 中文系统的管道默认 GBK，遇到 ✓、⁻ 会中断。没有指定编码时用 UTF-8；用户指定了就照用，只把写不出的字符换成“?”。"""
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            try: s.reconfigure(errors="replace") if os.environ.get("PYTHONIOENCODING") else s.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError): pass


console()


def _found(m):
    try: return importlib.util.find_spec(m) is not None
    except (ImportError, ValueError): return False


def need(*mods):
    """缺库时停下，并告诉 Agent 该运行哪条命令。"""
    miss = [m for m in mods if not _found(m)]
    if miss:
        s = os.path.join(os.path.dirname(os.path.abspath(__file__)), "setup_env.py")
        sys.exit("还没有装库，缺少：" + "、".join(f"{PKGS[m][0]}（{PKGS[m][1]}）" for m in miss) +
                 f"\n先运行下面这条装库（缺什么装什么，看到“可以开工”就装好了），再重跑刚才的命令：\n  \"{sys.executable}\" \"{s}\"\n装不上时把提示原样告诉用户。不要改用字符画、mermaid 或手写 SVG 代替正式图。")
