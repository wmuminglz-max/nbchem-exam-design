#!/usr/bin/env python3
"""开工第一步：检查并安装本 Skill 要用的库，再试画一个结构式和一个晶胞。只用标准库，可重复运行。
  python scripts/setup_env.py            # 缺什么装什么；都齐了只检查，几秒结束
  python scripts/setup_env.py --check    # 只检查，不安装
  python scripts/setup_env.py --private  # 直接装进专用文件夹 ~/.nbchem/libs，不动当前 Python
  python scripts/setup_env.py --no-uv    # 装有 uv 时默认用 uv（更快，Python 没有 pip 也能装）；加这一项改用 pip
国内外镜像自动测速，选最快的；当前 Python 不让装时，自动改装到专用文件夹。只装现成的安装包，不在本机编译。
另一种用法：装有 uv 的电脑可以不预先装库，直接 uv run scripts/draw.py …，依赖写在各脚本开头，uv 会自动准备。"""
import argparse, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.request
import nbenv

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = {"PyPI 官方": "https://pypi.org/simple", "清华镜像": "https://pypi.tuna.tsinghua.edu.cn/simple",
         "阿里云镜像": "https://mirrors.aliyun.com/pypi/simple", "腾讯云镜像": "https://mirrors.cloud.tencent.com/pypi/simple"}
PROXY = ("http_proxy", "https_proxy", "all_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")


def check():
    """在新进程里真正导入一遍。返回 {模块: 版本 或 None}。"""
    code = ("import sys; sys.path.insert(0, %r)\nimport nbenv, importlib\n"
            "for m in nbenv.PKGS:\n"
            "    try: x = importlib.import_module(m); print('@', m, getattr(x, '__version__', '') or '已装')\n"
            "    except Exception as e: print('@', m, '-')") % HERE
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", errors="replace")
    got = dict(l.split(" ", 2)[1:] for l in r.stdout.splitlines() if l.startswith("@ "))
    return {m: None if got.get(m, "-") == "-" else got[m] for m in nbenv.PKGS}


def probe(direct):
    """同时访问各镜像的 rdkit 页面，按用时排序。"""
    op = urllib.request.build_opener(*([urllib.request.ProxyHandler({})] if direct else [])); T = {}
    def go(n, u):
        t = time.time()
        try:
            with op.open(urllib.request.Request(u + "/rdkit/", headers={"User-Agent": "pip"}), timeout=8) as r: r.read()
            T[n] = time.time() - t
        except Exception: pass
    th = [threading.Thread(target=go, args=x, daemon=True) for x in INDEX.items()]
    for x in th: x.start()
    for x in th: x.join(9)
    return sorted(dict(T).items(), key=lambda x: x[1])


UV = None                                                   # uv 的路径；main() 里决定用不用


def pip(pk, url, target, env):
    if UV:
        cmd = [UV, "pip", "install", "--python", sys.executable, "--only-binary", ":all:", "--index-url", url]
        if target: os.makedirs(target, exist_ok=True); cmd += ["--target", target]
        env = dict(env, UV_HTTP_TIMEOUT="60")
    else:
        cmd = [sys.executable, "-m", "pip", "install", "--only-binary=:all:", "--disable-pip-version-check", "--no-input", "--timeout", "30", "--retries", "2", "-i", url]
        if target: os.makedirs(target, exist_ok=True); cmd += ["--target", target, "--upgrade"]
    r = subprocess.run(cmd + pk, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env)
    return r.returncode == 0, r.stdout


def why(t):
    for k, p in (("系统不让装", r"externally-managed|externally managed|break-system-packages|Permission denied|PermissionError|EPERM|EACCES|not permitted|not writeable|WinError 5"), ("磁盘空间不够", r"No space left|Errno 28|WinError 112"),
                 ("没有适合这个 Python 版本的安装包", r"No matching distribution|Could not find a version"), ("网络不通", r"timed out|Connection|Temporary failure|ProxyError|SSLError|HTTPError|Max retries|50[234]")):
        if re.search(p, t, re.I): return k
    return "其他原因"


def install(miss, private):
    if UV: print(f"用 uv 安装：{UV}")
    elif subprocess.run([sys.executable, "-m", "pip", "--version"], capture_output=True).returncode and subprocess.run([sys.executable, "-m", "ensurepip", "--upgrade"], capture_output=True).returncode:
        print("✗ 这个 Python 没有 pip，也补不上。请换一个 Python（3.10 至 3.13）再运行。"); return
    env = dict(os.environ, PYTHONIOENCODING="utf-8"); src = probe(False)
    if not src:                                             # 代理坏了时常见 502，绕开再试
        src = probe(True)
        if src: print("系统代理不通，改为直接连接。"); [env.pop(k, None) for k in PROXY]
    if not src: print("✗ 四个下载源都连不上。检查网络，或请管理员放行 pypi.org 与 pypi.tuna.tsinghua.edu.cn。"); return
    print("下载源（由快到慢）：" + "、".join(f"{n} {t:.1f} 秒" for n, t in src), flush=True)
    for target in ([nbenv.LIBS] if private else [None, nbenv.LIBS]):
        print("安装到：" + (target or "当前 Python") + "　" + "、".join(nbenv.PKGS[m][0] for m in miss) + "（约 100 MB，通常不到两分钟）", flush=True)
        for n, _ in src:
            ok, t = pip([nbenv.PKGS[m][0] for m in miss], INDEX[n], target, env)
            if ok: break
            k = why(t); print(f"  {n}没有装成：{k}", flush=True)
            if k == "没有适合这个 Python 版本的安装包":      # 逐个装，不让一个拖住全部
                for m in miss:
                    if not pip([nbenv.PKGS[m][0]], INDEX[n], target, env)[0]: print(f"  {nbenv.PKGS[m][0]} 装不上")
                break
            if k == "磁盘空间不够":                          # 有的环境临时目录只有十几 MB
                d = os.path.join(nbenv.HOME, "tmp"); os.makedirs(d, exist_ok=True); env.update(TMPDIR=d, TEMP=d, TMP=d); ok, t = pip([nbenv.PKGS[m][0] for m in miss], INDEX[n], target, env); shutil.rmtree(d, ignore_errors=True)
                if ok: break
            if k == "系统不让装": break
            if k == "其他原因": print("    " + "\n    ".join(t.strip().splitlines()[-4:]))
        have = check(); miss = [m for m in miss if not have[m]]
        if not [m for m in miss if nbenv.PKGS[m][2]]: return


def trial():
    """试画结构式和晶胞，确认真的能用。"""
    ok = True; ex = os.path.join(HERE, "..", "assets", "draw-examples")
    with tempfile.TemporaryDirectory() as d:
        for n, f in (("有机结构式", "structure-1.json"), ("晶胞", "crystal-1.json")):
            o = os.path.join(d, "a.png"); r = subprocess.run([sys.executable, os.path.join(HERE, "draw.py"), os.path.join(ex, f), "-o", o], capture_output=True, text=True, encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
            good = r.returncode == 0 and os.path.exists(o) and os.path.getsize(o) > 5000; ok &= good
            print(("✓ 试画" if good else "✗ 试画失败：") + n + ("" if good else "\n" + (r.stdout + r.stderr)[-600:]))
            if good and "没有找到中文字体" in r.stderr: print("  ⚠ 没有中文字体，图中汉字会缺。Linux 安装 fonts-noto-cjk 后重试。"); ok = False
            if os.path.exists(o): os.remove(o)
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true"); ap.add_argument("--private", action="store_true"); ap.add_argument("--no-uv", action="store_true"); a = ap.parse_args()
    global UV
    UV = None if a.no_uv else shutil.which("uv")
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"): s.reconfigure(encoding="utf-8", errors="replace")
    v = sys.version_info; print(f"Python {v[0]}.{v[1]}.{v[2]}　{sys.executable}")
    if v < (3, 9): sys.exit("✗ Python 版本太旧，请换 3.10 至 3.13。")
    if not a.check:
        from nbflow import updates
        updates.automatic()
    have = check(); miss = [m for m in have if not have[m]]
    offline=os.getenv("NBCHEM_OFFLINE","").strip().lower() in ("1","yes","true","on")
    if miss and not a.check and not offline: install(miss, a.private); have = check()
    for m, x in have.items(): print(("✓ " + nbenv.PKGS[m][0] + " " + x) if x else ("✗ 缺少 " if nbenv.PKGS[m][2] else "－ 未装（不影响画图和排版）") + nbenv.PKGS[m][0] + "：" + nbenv.PKGS[m][1])
    lack = [m for m in have if not have[m] and nbenv.PKGS[m][2]]
    if lack:
        if offline: sys.exit("当前处于离线模式，未尝试联网安装。请使用本机已具备所需库的 Python。")
        if a.check: sys.exit("运行 python scripts/setup_env.py 安装。")
        sys.exit("没有装齐。把上面的提示原样告诉用户，不要用别的办法代替画图。" + ("RDKit 只影响结构式、合成路线和球棍模型，晶胞和其他图照常能画。" if lack == ["rdkit"] else ""))
    sys.exit(0 if trial() and not print("可以开工。") else 1)


if __name__ == "__main__": main()
