"""使用时检查 NBchem 正式版。只读公开版本信息，不下载或执行安装包，也不读任务文件。"""
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from . import VERSION
import nbenv

PROJECT = "wmuminglz-max/nbchem-exam-design"
GH = "https://github.com/" + PROJECT + "/releases"
CN = "https://cdn.jsdmirror.com/gh/" + PROJECT
FILE = "nbchem-exam-design.zip"
DAY = 86400
RETRY = 3600
# 只接受项目使用的三段正式版号，不能把远端文本、地址或参数原样传给模型。
VER = re.compile(r"v?((?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2})")


def version(value):
    m = VER.fullmatch(value) if isinstance(value, str) else None
    return m[1] if m else None


def number(v):
    """本地两段版号的补丁位按零比较，显示名和外部标签各自保留原格式。"""
    parts=tuple(map(int,v.split(".")))
    return parts+(0,) if len(parts)==2 else parts


def public(host, path, seconds, method="GET", size=1024):
    """HTTPS 固定地址，不跟重定向，不发送密钥、Cookie、题目或本机版本号。"""
    from http.client import HTTPSConnection
    conn = HTTPSConnection(host, timeout=seconds)
    try:
        conn.request(method, path, headers={"User-Agent": "NBchem-Update"})
        r = conn.getresponse()
        if method == "HEAD":
            if r.status in (301, 302, 303, 307, 308):
                return r.getheader("Location", "")
        elif r.status == 200:
            body = r.read(size + 1)
            if len(body) <= size:
                return body
    finally:
        conn.close()


def request(source, seconds):
    if source == "github":
        target = public("github.com", f"/{PROJECT}/releases/latest", seconds, method="HEAD")
        prefix = GH + "/tag/v"
        if target and target.startswith(prefix):
            tag = target[len(prefix):]
            return version(tag) if tag[:1].isdigit() else None
    elif source == "api":
        body = public("api.github.com", f"/repos/{PROJECT}/releases/latest", seconds, size=131072)
        if body:
            data = json.loads(body)
            if (isinstance(data, dict) and data.get("draft") is False
                    and data.get("prerelease") is False and str(data.get("tag_name")).startswith("v")):
                return version(data["tag_name"])
    elif source == "mirror":
        # @latest 可能落后。主分支只提供线索，必须再与定版标签下的 ZIP 校验清单核对。
        deadline = time.monotonic() + seconds
        host = "cdn.jsdmirror.com"
        index = public(host, f"/gh/{PROJECT}@main/dist/version.json", seconds)
        data = json.loads(index) if index else None
        if not isinstance(data, dict) or data.get("name") != "nbchem-exam-design":
            return None
        tag, digest = version(data.get("version")), data.get("sha256")
        left = deadline - time.monotonic()
        if not tag or not isinstance(digest, str) or not re.fullmatch("[a-f0-9]{64}", digest) or left <= 0:
            return None
        manifest = public(host, f"/gh/{PROJECT}@v{tag}/dist/SHA256SUMS", left)
        if manifest and f"{digest}  {FILE}".encode("ascii") in manifest.splitlines():
            return tag


def latest(limit):
    """共用一个总时限，包括解析域名。主站慢时再请求备用源，正式发布记录优先。"""
    from queue import Empty, Queue
    from threading import Thread
    answers = Queue()
    deadline = time.monotonic() + limit

    def probe(key):
        value = None
        try:
            left = deadline - time.monotonic()
            if left > 0:
                value = version(request(key, left))
        except Exception:  # 网络、SSL、格式异常不影响命题
            pass
        answers.put((key, value))

    # 大多数情况下只需一次不带正文的 HEAD 请求。
    Thread(target=probe, args=("github",), daemon=True).start()
    try:
        _, found = answers.get(timeout=limit * .55)
        if found:
            return found, "github"
        waiting = 0
    except Empty:
        waiting = 1
    for key in ("api", "mirror"):
        Thread(target=probe, args=(key,), daemon=True).start()
    mirror = None
    for _ in range(2 + waiting):
        try:
            key, found = answers.get(timeout=max(0, deadline - time.monotonic()))
        except Empty:
            break
        if found and key != "mirror":
            return found, "github"
        if key == "mirror":
            mirror = found
    return (mirror, "mirror") if mirror else (None, None)


def folder():
    return Path(nbenv.HOME) / "updates"


def offline():
    return (os.getenv("NBCHEM_UPDATE_CHECK", "").strip().lower() in ("0","off","false","no")
            or os.getenv("NBCHEM_OFFLINE", "").strip().lower() in ("1","on","true","yes"))


def opted_in(directory):
    """本地试用包只在明确启用时自动查询。无偏好时不联网、不创建缓存。"""
    return (os.getenv("NBCHEM_UPDATE_CHECK","").strip().lower() in ("1","true","yes","on") or
            (directory/"local-enabled").is_file())


def recent(f, now):
    try:
        with f.open("rb") as stream:
            raw = stream.read(2049)
            if len(raw) > 2048:
                return False
            data = json.loads(raw)
        age = now - data["time"]
        good = data["ok"] is True and version(data["version"])
        return 0 <= age < (DAY if good else RETRY)
    except (OSError, KeyError, ValueError, TypeError, RecursionError, OverflowError):
        return False


def remember(f, result):
    tmp = None
    try:
        f.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=f.parent, delete=False, mode="w", encoding="ascii") as stream:
            tmp = Path(stream.name)
            json.dump({"time":int(time.time()), "version":result.get("latest"),
                       "ok":result["status"] in ("new", "current")}, stream)
        os.replace(tmp, f)
    except OSError:
        if tmp:
            try: tmp.unlink(missing_ok=True)
            except OSError: pass


def check(manual=False):
    """自动提示每个本地版本三端共用。手动检查跳过缓存，离线开关仍然有效。"""
    local = {"current": VERSION}
    directory = folder()
    if offline() or (not manual and ((directory / "disabled").exists() or not opted_in(directory))):
        return dict(local, status="off")
    cache = directory / (VERSION + ".json")
    if not manual and recent(cache, time.time()):
        return dict(local, status="recent")
    try:
        value, source = latest(7 if manual else 3.5)
    except (OSError, RuntimeError):
        value, source = None, None
    if not value:
        result = dict(local, status="unknown")
    elif number(value) > number(VERSION):
        result = dict(local, status="new", latest=value, source=source,
                      github=f"{GH}/download/v{value}/{FILE}", domestic=f"{CN}@v{value}/dist/{FILE}",
                      notes=f"{GH}/tag/v{value}")
    elif source == "github" and number(value)==number(VERSION):
        result = dict(local, status="current", latest=value, source=source)
    else:
        # 镜像可能滞后，本地也可能是尚未发布的版本。两种情况都不推荐降级。
        result = dict(local, status="unconfirmed", observed=value, source=source)
    remember(cache, result)
    return result


def message(result):
    status = result["status"]
    if status == "new":
        return (f"【NBchem 更新】当前 {VERSION}，发现新版 {result['latest']}。"
                f"仅提醒，未安装。国内 ZIP {result['domestic']}  GitHub {result['github']}")
    if status == "current":
        return f"NBchem {VERSION} 已是 GitHub 最新正式版。"
    if status == "unconfirmed":
        source = "国内镜像" if result["source"] == "mirror" else "GitHub"
        return f"当前 NBchem {VERSION}，{source}返回 {result['observed']}。未确认有新版，请保留当前版本。"
    if status == "off":
        return f"当前 NBchem {VERSION}，环境设置已停用版本查询。"
    return f"当前 NBchem {VERSION}，暂时无法确认最新版本。可继续使用，稍后再查。"


def automatic():
    """短时互斥只保护自动检查。缓存只读、并发或网络异常时静默跳过。"""
    try:
        d = folder()
        if offline() or (d / "disabled").exists() or not opted_in(d):
            return
        if recent(d / (VERSION + ".json"), time.time()):
            return
        d.mkdir(mode=0o700, parents=True, exist_ok=True)
        lock = d / (VERSION + ".lock")
        if lock.exists() and abs(time.time()-lock.stat().st_mtime) > 60:
            lock.unlink()
        lock.touch(exist_ok=False)
        try:
            result = check()
            if result["status"] == "new" and not (d / "disabled").exists():
                print(message(result), file=sys.stderr, flush=True)
        finally:
            lock.unlink(missing_ok=True)
    except Exception:
        return


def command(args):
    if args.off or args.on:
        marker = folder() / "disabled"
        if args.off:
            marker.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            marker.touch()
            (marker.parent/"local-enabled").unlink(missing_ok=True)
        else:
            marker.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            (marker.parent/"local-enabled").touch()
            marker.unlink(missing_ok=True)
        enabled = not args.off and not offline()
        result = {"current":VERSION, "automatic":enabled}
        text = "已开启 NBchem 自动检查。" if enabled else "已关闭 NBchem 自动检查。"
        if args.on and offline():
            text = "已恢复自动检查偏好。当前环境仍禁止版本查询。"
    else:
        result = check(manual=True)
        text = message(result)
    print(json.dumps(result, ensure_ascii=False) if args.json else text)
    return 2 if result.get("status") in ("unknown", "off") else 0
