"""完全离线的检查更新测试。用固定应答代替外部连接，缓存隔离到测试目录。"""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from threading import Event, Thread
import time
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"scripts"))
import nb
import setup_env
from nbflow import updates as u


class Update(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "中文目录"
        self.cache = self.home / "updates" / "2.1.9.json"
        for ctx in (patch.dict(os.environ, {"NBCHEM_UPDATE_CHECK":"1", "NBCHEM_OFFLINE":"0"}),
                    patch.object(u.nbenv, "HOME", str(self.home)), patch.object(u, "VERSION", "2.1.9")):
            ctx.start()
            self.addCleanup(ctx.stop)
        request = patch.object(u, "request", return_value="2.1.10")
        self.fetch = request.start()
        self.addCleanup(request.stop)

    def output(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = nb.main(["update", *args])
        self.assertEqual(err.getvalue(), "")
        return code, out.getvalue()

    def automatic(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            u.automatic()
        self.assertFalse(out.getvalue())
        return err.getvalue()

    def test_numeric_order(self):
        self.assertGreater(u.number("2.1.10"), u.number("2.1.9"))
        self.assertGreater(u.number("3.0.0"), u.number("2.20.20"))
        self.assertGreater(u.number("2.10.0"), u.number("2.9.99"))
        self.assertEqual(u.version("v2.1.10"), "2.1.10")

    def test_only_release_tags(self):
        for x in [None, 10, ["2.3.4"], "2.01.3", "beta", "main", "2.3", "v2.1.6-rc1",
                  "v1.2.3+dev", "v2.3.4\n", "2.3.4/abc", "v2.3.4 https://example.invalid"]:
            self.assertIsNone(u.version(x), x)

    def test_new_once(self):
        notice = self.automatic()
        self.assertIn("当前 2.1.9", notice)
        self.assertIn("新版 2.1.10", notice)
        self.assertIn("/download/v2.1.10/", notice)
        self.assertIn("@v2.1.10/dist/", notice)
        for _ in range(3):
            self.assertEqual(self.automatic(), "")
        self.fetch.assert_called_once()
        self.assertEqual(set(json.loads(self.cache.read_bytes())), {"time","version","ok"})

    def test_no_downgrade(self):
        self.fetch.return_value = "2.1.7"
        self.assertFalse(self.automatic())
        data = json.loads(self.output("--json")[1])
        self.assertEqual(data["status"], "unconfirmed")
        self.assertNotIn("github",data)
        self.assertNotIn("已是", self.output()[1])

    def test_equal_silent(self):
        self.fetch.return_value = "2.1.9"
        self.assertFalse(self.automatic())
        self.assertIn("最新正式版", self.output("--check")[1])

    def test_clock_rolls_back_and_expires(self):
        self.automatic()
        start = json.loads(self.cache.read_bytes())["time"]
        for seconds in [0, 30, u.DAY-1]:
            self.assertTrue(u.recent(self.cache,start+seconds))
        for seconds in [-30,u.DAY,u.DAY*2]:
            self.assertFalse(u.recent(self.cache,start+seconds))

    def test_corrupt_record_is_replaced(self):
        self.cache.parent.mkdir(parents=True)
        for b in (b"{", b"null", b"\xff", b'{"time":"bad","ok":true}', b"[]"*4000):
            self.cache.write_bytes(b)
            self.assertIn("新版", self.automatic())
            self.assertTrue(json.loads(self.cache.read_bytes())["ok"])

    def test_no_network_when_disabled(self):
        for env in ({"NBCHEM_UPDATE_CHECK":"OFF"},{"NBCHEM_OFFLINE":"1"}):
            with patch.dict(os.environ, env):
                self.assertFalse(self.automatic())
                code, text = self.output()
                self.assertEqual(code,2)
                self.assertIn("停用",text)
        self.assertFalse(self.home.exists())
        self.fetch.assert_not_called()

    def test_switch_persists_in_all_hosts(self):
        self.assertIn("已关闭",self.output("--off")[1])
        for host in ["WorkBuddy","Claude Code","Codex"]:
            with patch.dict(os.environ, {"NBCHEM_HOST":host}):
                self.assertFalse(self.automatic())
        self.fetch.assert_not_called()
        self.assertIn("开启", self.output("--on")[1])
        self.assertIn("新版", self.automatic())

    def test_manual_bypasses_off_and_cache(self):
        self.output("--off")
        for _ in range(2):
            code, data = self.output("--check","--json")
            self.assertEqual(code,0)
            self.assertEqual(json.loads(data)["latest"],"2.1.10")
        self.assertEqual(self.fetch.call_count,2)
        self.assertTrue((self.cache.parent/"disabled").is_file())

    def test_offline_backoff(self):
        self.fetch.side_effect = OSError("offline")
        self.assertFalse(self.automatic())
        calls = self.fetch.call_count
        self.assertFalse(self.automatic())
        self.assertEqual(calls, self.fetch.call_count)
        start = json.loads(self.cache.read_bytes())["time"]
        self.assertTrue(u.recent(self.cache,start+u.RETRY-1))
        self.assertFalse(u.recent(self.cache,start+u.RETRY))
        self.assertEqual(self.output()[0],2)
        self.assertIn("无法确认", self.output()[1])

    def test_timeout_includes_resolution(self):
        stop = Event()
        def blocked(*args):
            stop.wait(3)
        self.fetch.side_effect = blocked
        try:
            start = time.monotonic()
            self.assertEqual(u.latest(.06),(None,None))
            self.assertLess(time.monotonic()-start,1)
        finally:
            stop.set()

    def test_mirror_cannot_mask_release(self):
        self.fetch.side_effect = lambda k,s: {"github":None, "api":"v2.1.10", "mirror":"2.1.1"}[k]
        self.assertEqual(u.latest(1), ("2.1.10","github"))

    def test_older_mirror_is_inconclusive(self):
        self.fetch.side_effect = lambda k,s: "2.1.7" if k=="mirror" else None
        self.assertFalse(self.automatic())
        self.assertIn("国内镜像", self.output()[1])
        self.assertNotIn("已是",self.output()[1])

    def test_mirror_offers_versioned_link(self):
        self.fetch.side_effect = lambda k,s: "2.2.0" if k=="mirror" else None
        self.assertIn("@v2.2.0/dist/",self.automatic())

    def test_corrupt_version_cannot_form_link(self):
        self.fetch.return_value = "v3.0.0/zip\nextra"
        self.assertFalse(self.automatic())
        self.assertNotIn("extra", self.output()[1])

    def test_readonly_cache_skips_automatic(self):
        self.home.write_text("已有一个同名文件",encoding="utf8")
        self.assertFalse(self.automatic())
        self.fetch.assert_not_called()
        self.assertIn("新版", self.output()[1])

    def test_simultaneous_start(self):
        started, release = Event(), Event()
        def hold(*args):
            started.set()
            release.wait(2)
            return "2.1.10"
        self.fetch.side_effect = hold
        out = io.StringIO()
        with redirect_stderr(out):
            first = Thread(target=u.automatic)
            first.start()
            try:
                self.assertTrue(started.wait(1))
                u.automatic()
            finally:
                release.set()
                first.join(3)
        self.fetch.assert_called_once()
        self.assertEqual(out.getvalue().count("【NBchem 更新】"),1)
        self.assertFalse(list(self.cache.parent.glob("*.lock")))

    def test_stale_lock_recovery(self):
        self.cache.parent.mkdir(parents=True)
        lock = self.cache.with_suffix(".lock")
        lock.touch()
        os.utime(lock, (1,1))
        self.assertIn("新版",self.automatic())

    def test_setup_and_start_shared(self):
        with patch.object(setup_env, "check", return_value={}), patch.object(setup_env,"trial",return_value=True), \
                patch.object(sys,"argv",["setup_env.py"]), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            with self.assertRaises(SystemExit) as done:
                setup_env.main()
            self.assertEqual(done.exception.code,0)
            self.assertIn("新版",err.getvalue())
            with patch.object(sys,"argv",["nb.py","start","高三化学出题","--dir",str(self.home/"题目")]), patch.object(nb,"start"):
                self.assertEqual(nb.main(),0)
            self.assertEqual(err.getvalue().count("【NBchem 更新】"),1)
        self.fetch.assert_called_once()

    def test_cli_hooks(self):
        with patch.object(u,"automatic") as called, patch.object(nb,"start"), patch.object(nb.store,"find", side_effect=nb.Stop("无任务")), redirect_stderr(io.StringIO()):
            for cmd in ["start","next","audit","status","ask","check"]:
                with patch.object(sys,"argv",["nb.py",cmd]+(["出试题"] if cmd=="start" else [])):
                    nb.main()
        self.assertEqual(called.call_count,2)

    def test_setup_check_only(self):
        with patch.object(setup_env,"check",return_value={}),patch.object(setup_env,"trial",return_value=True), \
             patch.object(sys,"argv",["setup_env.py","--check"]), redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit):
                setup_env.main()
        self.fetch.assert_not_called()


class PublicMetadata(unittest.TestCase):
    def read(self,source,status=200,headers=None,data=b""):
        response = MagicMock(status=status)
        response.getheader.side_effect = (headers or {}).get
        response.read.side_effect = lambda n:data[:n]
        with patch("http.client.HTTPSConnection") as connection:
            client = connection.return_value
            client.getresponse.return_value = response
            result = u.request(source,1)
            client.close.assert_called_once()
            self.assertEqual(client.request.call_args.kwargs["headers"],{"User-Agent":"NBchem-Update"})
            self.assertEqual(client.request.call_count,1)
            self.assertNotIn("?", client.request.call_args.args[1])
        return result

    def test_github_redirect(self):
        self.assertEqual(self.read("github",302,{"Location":u.GH+"/tag/v2.32.4"}),"2.32.4")
        for url in [u.GH+"/tag/v2.3.0-rc1",u.GH+"/tag/vv4.1.1","https://example.invalid/tag/v2.3.4","/login"]:
            self.assertIsNone(self.read("github",302,{"Location":url}))

    def test_api_stable_only(self):
        for draft, preview in [(False,False),(True,False),(False,True)]:
            raw=json.dumps(dict(tag_name="v2.1.6",draft=draft,prerelease=preview,body="无关的发布说明")).encode()
            self.assertEqual(self.read("api",data=raw),None if draft or preview else "2.1.6")
        self.assertIsNone(self.read("api",data=b'{"tag_name":"v9.9.9"}'))
        self.assertIsNone(self.read("api",data=b" "*131073))
        self.assertIsNone(self.read("api",status=403))

    def test_release_mirror(self):
        index=json.dumps({"name":"nbchem-exam-design","version":"2.3.8","sha256":"9"*64}).encode()
        sums=b"9"*64+b"  nbchem-exam-design.zip\n"
        for manifest, expected in [(sums,"2.3.8"), (None,None), (b"0"*64+sums[64:],None), (sums[:-4],None)]:
            with patch.object(u,"public",side_effect=[index,manifest]) as read:
                self.assertEqual(u.request("mirror",1),expected)
                self.assertIn("@main/dist/version.json",read.call_args_list[0].args[1])
                self.assertIn("@v2.3.8/dist/SHA256SUMS",read.call_args_list[1].args[1])

    def test_version_path_never_follows_remote_link(self):
        for version in ("main","../v3.0.1","v1.2.3-rc1","v3.0.0/other",None):
            index=dict(name="nbchem-exam-design",version=version,sha256="9"*64,url="https://invalid.example")
            with patch.object(u,"public",return_value=json.dumps(index)) as read:
                self.assertIsNone(u.request("mirror",1))
                self.assertEqual(read.call_count,1)

    def test_mirror_limits(self):
        self.assertIsNone(self.read("mirror",data=b"{}"+b" "*1030))
        self.assertIsNone(self.read("mirror",data=b'{"name":"another","version":"2.2.1"}'))
        self.assertIsNone(self.read("mirror",status=404))
