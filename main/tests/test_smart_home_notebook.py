"""第五章：问题包、离线归档、代码端的分支选择，以及本地服务在没有密钥时的行为。

全部用例不访问网络：离线模式只回放 smart_home_demo/archived_answers.json，实时分支用关闭的端口和替身响应。
"""
import contextlib
import importlib.util
import io
import json
import socket
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import nbformat

MAIN = Path(__file__).resolve().parents[1]
DEMO = MAIN / "05_智能家居实验" / "smart_home_demo"
NOTEBOOK = MAIN / "05_智能家居实验" / "01_智能家居实验.ipynb"
OFFLINE_NOTEBOOK = MAIN / "offline" / "05_智能家居实验" / "01_智能家居实验.ipynb"
ARCHIVE = json.loads((DEMO / "archived_answers.json").read_text(encoding="utf-8"))
sys.path.insert(0, str(DEMO))
import question_pack as pack  # noqa: E402

QUESTIONS = {"intent", "is_compound", "category", "appliance_action", "light_action", "lock_action"}


def notebook_cell(marker, path=NOTEBOOK):
    nb = nbformat.read(path, as_version=4)
    return next(cell.source for cell in nb.cells if cell.cell_type == "code" and marker in cell.source)


def branch_scope(offline=True):
    """第 3 节那一格的命名空间：`ask` 与 `decide` 都从 notebook 本身取，不另抄一份。"""
    path = OFFLINE_NOTEBOOK if offline else NOTEBOOK
    scope = {"json": json, "DEMO_DIR": DEMO, "BASE": closed_port_url(), "urllib": __import__("urllib.request")}
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(notebook_cell("def decide(", path=path), "ch5:branch", "exec"), scope)
    return scope


def closed_port_url():
    """一个刚刚释放的回环端口：连接它会被拒绝。"""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return f"http://127.0.0.1:{probe.getsockname()[1]}"


class QuestionPackTests(unittest.TestCase):
    def test_payload_carries_every_question_and_the_rubric(self):
        payload = pack.payload_for("把咖啡烧上")
        self.assertEqual(payload["state"]["utterance"], "把咖啡烧上")
        self.assertEqual(payload["state"]["home"], pack.HOME)
        self.assertEqual(set(payload["questions"]), QUESTIONS)
        for name, question in payload["questions"].items():
            self.assertTrue(question["instructions"], name)
        self.assertEqual(set(payload["questions"]["category"]["criteria"]),
                         {"lighting", "appliance", "lock", "fan", "speaker", "not_device_specific"})
        self.assertNotIn("expected", json.dumps(payload), "金标不能进请求")

    def test_archive_covers_exactly_the_example_commands(self):
        self.assertEqual(set(ARCHIVE["answers"]), set(pack.UTTERANCES))
        self.assertIn(ARCHIVE["archived_at"], ARCHIVE["source"])
        for utterance, answers in ARCHIVE["answers"].items():
            self.assertEqual(set(answers), QUESTIONS, utterance)
            for name, answer in answers.items():
                if name == "is_compound":
                    self.assertIsInstance(answer["noul"], float)
                else:
                    self.assertTrue(0.99 < sum(answer["probabilities"].values()) < 1.01, (utterance, name))


class BranchSelectionTests(unittest.TestCase):
    def setUp(self):
        self.scope = branch_scope()

    def test_the_four_example_commands_take_four_different_branches(self):
        decide = self.scope["decide"]
        answers = ARCHIVE["answers"]
        coffee = decide(answers["把咖啡烧上"])[0]
        light = decide(answers["打开客厅灯"])[0]
        self.assertEqual(set(coffee), {"appliance_action"})
        self.assertEqual(coffee["appliance_action"], answers["把咖啡烧上"]["appliance_action"]["choice"])
        self.assertEqual(set(light), {"light_action"}, "灯的指令只采纳 light_action，不采纳同样答了的 appliance_action")
        self.assertEqual(decide(answers["客厅灯开着吗"])[0], {}, "状态查询不采纳任何动作")
        self.assertEqual(decide(answers["关厨房灯，然后锁书房门"])[0], {}, "复合指令先拆分，本格不执行")

    def test_query_unknown_category_and_compound_adopt_nothing(self):
        decide = self.scope["decide"]
        template = ARCHIVE["answers"]["把咖啡烧上"]

        def with_values(intent=None, compound=None, category=None):
            answers = json.loads(json.dumps(template))
            answers["intent"]["choice"] = intent or answers["intent"]["choice"]
            answers["is_compound"]["noul"] = template["is_compound"]["noul"] if compound is None else compound
            answers["category"]["choice"] = category or answers["category"]["choice"]
            for name in ("appliance_action", "light_action", "lock_action"):   # 让每个投机答案都显得可采纳
                answers[name]["choice"] = next(label for label in ("turn_on", "lock")
                                               if label in answers[name]["probabilities"])
            return answers

        for intent in ("smart_home_query", "information_request"):
            self.assertEqual(decide(with_values(intent=intent))[0], {}, intent)
        for category in ("fan", "speaker", "not_device_specific"):
            self.assertEqual(decide(with_values(category=category))[0], {}, category)
        self.assertEqual(decide(with_values(compound=0.96))[0], {})
        self.assertEqual(decide(with_values(compound=0.49))[0], {"appliance_action": "turn_on"})

    def test_offline_mode_labels_the_archive_and_refuses_other_commands(self):
        answers, source = self.scope["ask"]("把咖啡烧上")
        self.assertEqual(answers, ARCHIVE["answers"]["把咖啡烧上"])
        self.assertTrue(source.startswith("离线示例"), source)
        self.assertIn(ARCHIVE["archived_at"], source)
        answers, reason = self.scope["ask"]("打开风扇")
        self.assertIsNone(answers)
        self.assertIn("TYPESAFE_API_KEY", reason)

    def test_live_mode_does_not_borrow_the_archive(self):
        live_scope = branch_scope(offline=False)
        live_scope["BASE"] = closed_port_url()
        answers, reason = live_scope["ask"]("把咖啡烧上")
        self.assertIsNone(answers, "实时调用失败时不能悄悄回放归档")
        self.assertTrue(reason.startswith("连不上本地服务"), reason)

    def test_live_mode_reports_what_the_proxy_answered(self):
        live_scope = branch_scope(offline=False)
        body = json.dumps({"ok": False, "status": 0, "error": "未设置 TYPESAFE_API_KEY，服务端以模拟模式运行"}).encode()

        def refuse(request, timeout=0):
            raise urllib.error.HTTPError(request.full_url, 503, "Service Unavailable", None, io.BytesIO(body))

        real_urlopen = urllib.request.urlopen
        urllib.request.urlopen = refuse
        try:
            answers, reason = live_scope["ask"]("把咖啡烧上")
        finally:
            urllib.request.urlopen = real_urlopen
        self.assertIsNone(answers)
        self.assertEqual(reason, "本地服务返回 HTTP 503：未设置 TYPESAFE_API_KEY，服务端以模拟模式运行")


class LocalServerTests(unittest.TestCase):
    """serve_smart_home.py 的三个代理端点与页面入口。"""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("serve_smart_home", DEMO / "serve_smart_home.py")
        cls.server_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.server_module)
        cls.server_module.jev_key = ""
        cls.server_module.stepfun_key = ""
        cls.quiet_log = cls.server_module.Handler.log_message
        cls.server_module.Handler.log_message = lambda *args: None   # 请求日志不进测试输出
        cls.server = cls.server_module.ThreadingHTTPServer(("127.0.0.1", 0), cls.server_module.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.server_module.Handler.log_message = cls.quiet_log

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=5) as response:
            return response.status, response.read()

    def post(self, path, payload, opener=urllib.request.urlopen):
        """替身装在 urllib.request.urlopen 上时，客户端要用替换前的原函数发请求。"""
        request = urllib.request.Request(self.base + path, data=json.dumps(payload).encode(),
                                         headers={"Content-Type": "application/json"})
        try:
            with opener(request, timeout=5) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def test_without_keys_health_reports_it_and_every_proxy_explains(self):
        status, raw = self.get("/api/health")
        health = json.loads(raw)
        self.assertEqual(status, 200)
        self.assertEqual(health["pid"], self.server_module.os.getpid())
        self.assertEqual((health["jev"], health["asr"], health["chat"]), (False, False, False))
        for path, payload, field in (("/api/jev", {}, "error"), ("/api/asr", {"audio_b64": "x"}, "error"),
                                     ("/api/chat", {"messages": [{"role": "user", "content": "hi"}]}, "error")):
            with self.subTest(path=path):
                status, body = self.post(path, payload)
                self.assertEqual(status, 503)
                self.assertIn("TYPESAFE_API_KEY" if path == "/api/jev" else "STEPFUN_API_KEY", body[field])

    def test_jev_proxy_forwards_the_payload_and_returns_the_shared_shape(self):
        seen = {}
        answer = {"type": "noul", "noul": 0.25}

        class Response(io.BytesIO):
            status = 200

        def upstream(request, timeout=0):
            seen["url"] = request.full_url
            seen["authorization"] = request.get_header("Authorization")
            seen["body"] = json.loads(request.data)
            payload = json.dumps({"model": "jev-test", "answers": {"q": answer},
                                  "usage": {"input_tokens": 12, "output_tokens": 3}}).encode()
            return Response(payload)

        self.server_module.jev_key = "test-key-not-a-real-one"
        real_urlopen = urllib.request.urlopen
        urllib.request.urlopen = upstream
        try:
            status, wire = self.post("/api/jev", pack.payload_for("把咖啡烧上"), opener=real_urlopen)
        finally:
            urllib.request.urlopen = real_urlopen
            self.server_module.jev_key = ""
        self.assertEqual(status, 200)
        self.assertTrue(wire["ok"])
        self.assertEqual(wire["body"]["answers"], {"q": answer})
        self.assertIsInstance(wire["upstream_ms"], int)
        self.assertEqual(seen["url"], "https://api.typesafe.ai/v1/systemone")
        self.assertEqual(seen["authorization"], "Bearer test-key-not-a-real-one")
        self.assertEqual(seen["body"]["questions"], pack.QUESTIONS, "判据与问题原样转发")

    def test_page_has_a_notice_for_failed_external_resources(self):
        status, html = self.get("/")
        text = html.decode("utf-8")
        self.assertEqual(status, 200)
        self.assertEqual(text.count('<script src="https://'), 3, "页面依赖的外部脚本增减时，提示的检查逻辑要跟着改")
        self.assertIn('id="cdnNotice"', text)
        self.assertIn("3D 场景与指令面板没有启动", text)

    def test_local_simulator_handles_chinese_all_lights_and_queries(self):
        import shutil
        import subprocess
        html = (DEMO / "smart_home_playground.html").read_text(encoding="utf-8")
        self.assertIn("simulateQueryRequest", html)
        self.assertIn("text.includes('所有')", html)
        self.assertIn("text.includes('全部')", html)
        self.assertIn("text.includes('全屋')", html)
        node = shutil.which("node")
        if node is None:
            return
        start = html.index("const ROOMS =")
        end = html.index("async function runEngine")
        js_chunk = html[start:end]
        # 只保留纯 JS 常量与描述/模拟器部分，避免引入浏览器 DOM。
        desc_start = html.index("function describeDeviceState(")
        sim_end = html.index("async function runEngine")
        script = "\n".join([
            "const state = { devices: { light_living: true, light_kitchen: false, light_office: false, light_bedroom: false, light_entrance: false, coffee: false, lock_office: true, lock_main: false, fan_living: false, speaker_living: false } };",
            html[start:html.index("function homeContext(")],
            html[desc_start:sim_end],
            "(async () => {",
            "  const q = await LocalSimulator.evaluate('客厅灯开着吗');",
            "  const off = await LocalSimulator.evaluate('关掉所有灯');",
            "  const on = await LocalSimulator.evaluate('打开全屋的灯');",
            "  console.log(JSON.stringify({ q, off, on }));",
            "})();",
        ])
        proc = subprocess.run([node, "-e", script], capture_output=True, text=True, encoding="utf-8", check=True)
        out = json.loads(proc.stdout)
        self.assertEqual(out["q"]["type"], "smart_home_query")
        self.assertEqual(out["q"]["resolution"]["dispatchedActions"], {})
        self.assertIn("开启", out["q"]["resolution"]["answer"])
        self.assertEqual(out["off"]["resolution"]["target"], "全屋灯光")
        self.assertEqual(list(out["off"]["resolution"]["dispatchedActions"].values()), [False] * 5)
        self.assertEqual(list(out["on"]["resolution"]["dispatchedActions"].values()), [True] * 5)

    def test_online_demo_dir_finds_folder_from_repo_root(self):
        import os
        src = notebook_cell("def demo_dir(", path=NOTEBOOK)
        func_src = src[:src.index("\nSERVER =")]
        scope = {"Path": Path}
        exec(compile(func_src, "ch5:demo_dir", "exec"), scope)
        old_cwd = Path.cwd()
        os.chdir(MAIN.parent)
        try:
            self.assertEqual(scope["demo_dir"]().resolve(), DEMO.resolve())
        finally:
            os.chdir(old_cwd)


if __name__ == "__main__":
    unittest.main()
