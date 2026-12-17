"""第一至三章七本 Notebook 的本地检查；全部用例不访问网络。

- 真实 SDK 的序列化与解析路径：用本地 MockTransport 代替网络，答案取自各章的离线示例，或按问题类型现造；
- 离线执行：每本从头跑一遍，每一份示例都和它的问题对得上；
- 改动输入：报出示例不匹配，而不是借用别的答案；
- 规则分支：用固定答案把阈值的两侧、other 和确定性规则各走一遍；
- 鉴权失败只切换一次，服务端失败原样抛出；
- 正式文件与生成器一致、链接不断、公开文件不含密钥、保存的运行与记录一致。
"""
import contextlib
import importlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx2
import nbformat
import typesafe_sdk
from typesafe_sdk import Choice, Noul, RetryPolicy, Score, TypeSafeAuthenticationError, TypeSafeClient, TypeSafeError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generators"))
import notebook_support  # noqa: E402
from build_foundations_notebooks import CHAPTERS  # noqa: E402
from execute_foundations_notebooks import assert_no_key, structure_report  # noqa: E402
from notebook_support import FILENAMES, FOUNDATIONS_LIVE_STATUS, PENDING_STATUS  # noqa: E402

SLUGS = [slug for slug, _ in CHAPTERS]
OFFICIAL = {slug: ROOT / f"{FILENAMES[slug]}.ipynb" for slug in SLUGS}
OFFLINE_FILES = {slug: ROOT / "offline" / f"{FILENAMES[slug]}.ipynb" for slug in SLUGS}
VALIDATION = ROOT / "validation"
OFFLINE_ENV = {"TYPESAFE_API_KEY": ""}
AUDIT_FIELDS = ("executed_at_utc", "requested_model", "model", "real_calls", "offline_calls", "input_tokens")


def load(slug, variant="offline"):
    path = OFFICIAL[slug] if variant == "online" else OFFLINE_FILES[slug]
    return nbformat.read(path, as_version=4)


def code_cells(nb):
    return [cell for cell in nb.cells if cell.cell_type == "code" and "%pip" not in cell.source]


def audit_of(scope):
    """本次执行记录：Notebook 最后打印的那段 JSON。"""
    return json.loads(scope["stdout"][scope["stdout"].rindex('{\n  "kind"'):])


def recording(original, recorder):
    def call(state, questions, offline_answers, label=None):
        response = original(state, questions, offline_answers, label)
        recorder.append((state, questions, offline_answers, response))
        return response
    return call


def run(slug, inject=None, transport=None, recorder=None, env=OFFLINE_ENV, client_factory=None, variant="offline"):
    """在一个命名空间里按顺序执行一本 Notebook 的代码格（跳过 %pip 那一格），返回命名空间（附 stdout）。

    inject：{标记: 代码}，在包含该标记的格子之前先执行这段代码，用来模拟读者改了输入。
    transport：给一个 httpx2 的 transport 时，客户端改用它发请求（真实 SDK，本地响应）。
    client_factory：替换 typesafe_sdk.TypeSafeClient，用来控制连通性测试与后续请求。
    """
    nb, scope, stdout, hooked = load(slug, variant=variant), {}, io.StringIO(), False
    if transport is not None and client_factory is None:
        def client_factory(**kwargs):
            kwargs["retry"] = RetryPolicy(max_retries=0)
            return TypeSafeClient(transport=transport, **kwargs)
        env = {"TYPESAFE_API_KEY": "contract-test-placeholder"}
    with patch.dict(os.environ, env), contextlib.redirect_stdout(stdout):
        if client_factory is not None:
            with patch.object(typesafe_sdk, "TypeSafeClient", client_factory):
                for cell in code_cells(nb):
                    exec(compile(cell.source, f"{slug}:{cell.id}", "exec"), scope)
        else:
            for cell in code_cells(nb):
                for marker, snippet in (inject or {}).items():
                    if marker in cell.source:
                        exec(compile(snippet, f"{slug}:{cell.id}:inject", "exec"), scope)
                exec(compile(cell.source, f"{slug}:{cell.id}", "exec"), scope)
                if not hooked and "ts" in scope:
                    hooked = True
                    if recorder is not None:
                        scope["ts"].call = recording(scope["ts"].call, recorder)
    scope["stdout"] = stdout.getvalue()
    return scope


def mock_transport(status, requests, answers=None):
    """记录每次请求的 MockTransport；status 是 200 时用 answers(body) 生成回答。"""
    def handler(request):
        requests.append(json.loads(request.content))
        if status != 200:
            return httpx2.Response(status, json={"detail": "Invalid credentials" if status == 401 else "server error"})
        return httpx2.Response(200, json={"model": "sdk-contract-test", "answers": answers(json.loads(request.content)),
                                          "usage": {"input_tokens": 1, "output_tokens": 1}})
    return httpx2.MockTransport(handler)


def generic_answers(body):
    """对任何问题都给出合法的回答：Choice 各选项均分，Score 各档均分，Noul 取 0.5。"""
    answers = {}
    for name, question in body["questions"].items():
        if question["type"] == "choice":
            labels = list(question["criteria"])
            answers[name] = {"type": "choice", "choice": labels[0], "confidence": 0.0,
                             "probabilities": {label: 1 / len(labels) for label in labels}}
        elif question["type"] == "score":
            count = len(question["criteria"])
            answers[name] = {"type": "score", "score": (count - 1) / 2, "confidence": 0.0,
                             "legend": {str(level): f"第 {level} 档" for level in range(count)},
                             "probabilities": {str(level): 1 / count for level in range(count)}}
        else:
            answers[name] = {"type": "noul", "noul": 0.5}
    return answers


def example_answers(offline_answers):
    """把一次调用的离线示例变成服务端的回答格式（Score 的级别键在 JSON 里是字符串）。"""
    def answers(_):
        return {name: dict(answer.__dict__) for name, answer in offline_answers.items()}
    return answers


def choice_confidence(probabilities):
    n = len(probabilities)
    return (max(probabilities.values()) - 1 / n) / (1 - 1 / n)


def score_confidence(probabilities):
    levels = sorted(probabilities)
    peak = max(levels, key=probabilities.get)
    spread = sum(p * abs(level - peak) for level, p in probabilities.items())
    even = sum(abs(level - (len(levels) - 1) / 2) for level in levels) / len(levels)
    return max(0.0, 1 - spread / even)


def check_examples(test, slug, calls):
    """每一份回答都和它的问题对得上：键齐全、和为 1、标签、置信度公式、期望分。"""
    for state, questions, _, response in calls:
        test.assertEqual(set(response.answers), set(questions), (slug, "答案 ID"))
        for name, question in questions.items():
            answer = response.answers[name]
            if isinstance(question, Noul):
                test.assertTrue(0 <= answer.noul <= 1, (slug, name))
                continue
            probabilities = answer.probabilities
            expected_keys = set(question.criteria) if isinstance(question, Choice) else set(range(len(question.criteria)))
            test.assertEqual(set(probabilities), expected_keys, (slug, name))
            test.assertAlmostEqual(sum(probabilities.values()), 1.0, places=6, msg=(slug, name))
            top = max(probabilities, key=probabilities.get)
            if isinstance(question, Choice):
                test.assertEqual(answer.choice, top, (slug, name))
                test.assertAlmostEqual(answer.confidence, choice_confidence(probabilities), places=2, msg=(slug, name))
            else:
                test.assertAlmostEqual(answer.score, sum(k * p for k, p in probabilities.items()), places=2, msg=(slug, name))
                test.assertAlmostEqual(answer.confidence, score_confidence(probabilities), places=2, msg=(slug, name))
                test.assertEqual(set(answer.legend), expected_keys, (slug, name))


# (在哪一格之前改, 改动输入的代码, 报错信息里应当出现的片段)。标记必须只出现在一个代码格里。
CHANGED_INPUT = {
    "introduction": ('resp_a = ts.call(EXP_STATE, EXP_QUESTIONS', 'EXP_STATE = EXP_STATE + "（改过的消息）"', "改过的消息"),
    "system_one": ("refund_response = ts.call(", 'REFUND_STATE = dict(REFUND_STATE, message="改过的消息")', "改过的消息"),
    "state": ("format_responses = {", 'STATE_VARIANTS["字符串"] = STATE_VARIANTS["字符串"] + "（改过）"', "改过"),
    "primitives": ("shape_resp = ts.call(SUPPORT_TICKET", 'SUPPORT_TICKET = SUPPORT_TICKET + "（改过）"', "改过"),
    "confidence": ("ticket_answers = [", 'TICKETS[0] = (TICKETS[0][0], TICKETS[0][1] + "（改过）")', "改过"),
    # 改的是客户资料，不是工单本身：状态由两者共同构成
    "build_with_typesafe": ("workflow_results = {", 'CUSTOMER["plan"] = "企业版"', "企业版"),
    "patterns": ("ticket_resp = ts.call(TICKET", 'TICKET = TICKET + "（改过）"', "改过"),
}


def compose(slug, variant="online"):
    """从生成器现场生成一本 Notebook（写到临时目录，不碰正式文件）。"""
    module = importlib.import_module(f"build_{slug}_notebook")
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        with patch.object(notebook_support, "ROOT", tmp_path), \
                patch.object(notebook_support, "OFFLINE_ROOT", tmp_path / "offline"):
            return nbformat.read(module.build(variant=variant), as_version=4)


def sources_of(nb):
    return [(cell.cell_type, cell.source) for cell in nb.cells]


class SdkContract(unittest.TestCase):
    def test_every_chapter_runs_through_the_real_sdk(self):
        total = 0
        for slug in SLUGS:
            with self.subTest(chapter=slug):
                requests = []
                scope = run(slug, transport=mock_transport(200, requests, lambda body: generic_answers(body)),
                            variant="online")
                self.assertGreater(len(requests), 1)
                self.assertEqual(scope["AUDIT"]["real_calls"], len(requests) - 1)   # 不含连通性 ping
                self.assertEqual(scope["AUDIT"]["offline_calls"], 0)
                for request in requests:
                    self.assertIn(request["model"], ("sdk-contract-test", "jev-1.14.0", "jev-latest"))
                    self.assertTrue(all(case["source"] == "live" for case in scope["CALL_LOG"]))
                total += len(requests) - 1
        self.assertGreaterEqual(total, 90)   # 七章合计 91 次业务请求

    def test_offline_examples_parse_back_through_the_sdk(self):
        for slug in SLUGS:
            with self.subTest(chapter=slug):
                calls = []
                scope = run(slug, recorder=calls, variant="offline")
                self.assertEqual(scope["AUDIT"]["real_calls"], 0)
                self.assertGreater(len(calls), 0)
                check_examples(self, slug, calls)
                # 同一批示例走一遍真实 SDK 的序列化与解析
                seen = []
                for state, questions, offline_answers, response in calls:
                    transport = mock_transport(200, seen, example_answers(offline_answers))
                    with TypeSafeClient(api_key="contract-test-placeholder", model="jev-1.14.0",
                                        transport=transport, retry=RetryPolicy(max_retries=0)) as local:
                        parsed = local.system_one(state, questions)
                    scope["validate_response"](parsed, questions)
                    for name, question in questions.items():
                        if isinstance(question, Score):
                            self.assertEqual(set(parsed.answers[name].legend), set(range(len(question.criteria))))
                        elif isinstance(question, Choice):
                            self.assertEqual(parsed.answers[name].choice, response.answers[name].choice)
                self.assertEqual(len(seen), len(calls))

    def test_online_without_key_points_to_offline_folder(self):
        for slug in SLUGS:
            with self.subTest(chapter=slug):
                with self.assertRaisesRegex(RuntimeError, "main/offline/"):
                    run(slug, env={"TYPESAFE_API_KEY": ""}, variant="online")

    def test_server_failures_are_not_replaced_by_examples(self):
        for status, exc_type in ((401, TypeSafeAuthenticationError), (429, TypeSafeError), (500, TypeSafeError)):
            with self.subTest(status=status):
                requests = []
                with self.assertRaises(exc_type):
                    run("introduction", transport=mock_transport(status, requests), variant="online")
                self.assertEqual(len(requests), 1)   # 不自动重试也不回退


class NotebookBehaviour(unittest.TestCase):
    def test_changing_an_input_is_reported_instead_of_reusing_an_example(self):
        for slug, (marker, snippet, fragment) in CHANGED_INPUT.items():
            with self.subTest(chapter=slug):
                nb = load(slug)
                self.assertEqual(sum(marker in cell.source for cell in code_cells(nb)), 1, "标记必须只出现在一格")
                with self.assertRaisesRegex(KeyError, "离线示例里没有这段输入的答案"):
                    run(slug, inject={marker: snippet})
                self.assertIn(fragment, snippet)

    def test_command_desk_rules_do_not_depend_on_model_probabilities(self):
        s = run("introduction")
        fixed, dispatch = s["fixed"], s["dispatch"]
        medical_low = dispatch(fixed("medical_help", 3.0, 1.0, 0.10))
        self.assertTrue(medical_low["route"].endswith("（转人工）"))      # 医疗类一律转人工
        self.assertEqual(medical_low["timing"], "必须立即")
        self.assertTrue(dispatch(fixed("supplies", 1.1, 0.7, 0.70))["route"].endswith("（转人工）"))
        self.assertFalse(dispatch(fixed("supplies", 1.1, 0.7, 0.69))["route"].endswith("（转人工）"))
        torn = dispatch(fixed("supplies", 1.0, 0.0, 0.20))
        self.assertEqual((torn["priority_score"], torn["timing"]), (1.0, "档位含糊，时限由人工确认"))
        self.assertEqual(dispatch(fixed("event_info", 0.2, 0.8, 0.04))["timing"], "可赛后处理")
        self.assertEqual([dispatch(s["_FakeResponse"](s["sample_for"](s["OFFLINE"], s["state_key"](i["state"]))))["route"]
                          for i in s["INCIDENTS"]], ["医疗组（转人工）", "补给组", "赛事 FAQ"])

    def test_refund_recommendation_checks_both_sides_of_the_threshold(self):
        s = run("system_one")
        state = s["REFUND_STATE"]
        self.assertEqual(s["refund_recommendation"](state, s["fixed"](0.98))["route"], "refund_review")
        self.assertEqual(s["refund_recommendation"](state, s["fixed"](0.80))["route"], "refund_review")
        self.assertEqual(s["refund_recommendation"](state, s["fixed"](0.79))["route"], "review")
        self.assertFalse(s["basic_record_check"](dict(state, order={"charges": [{"id": "C-1", "amount_usd": 49, "status": "captured"}]})))
        self.assertEqual(list(s["renamed_response"].answers), ["q1"])

    def test_request_switches_are_opt_in(self):
        s = run("state")
        self.assertEqual(s["request_headers"](), {})
        self.assertEqual(s["request_headers"](images=True), {"TypeSafe-Danger-Zone-Images": "true"})
        self.assertEqual(s["request_headers"](long_context=True), {"TypeSafe-Danger-Zone-Long-Context": "true"})
        self.assertEqual(len(s["request_headers"](True, True)), 2)
        self.assertEqual(s["make_state"]({"message": "m", "order_id": "A", "expected_label": "x", "split": "holdout"}),
                         {"message": "m", "order_id": "A"})

    def test_triage_consumes_only_the_answers_of_its_branch(self):
        s = run("primitives")
        self.assertEqual(s["triage"](s["triage_resp"]),
                         {"team": "returns", "issue": "wrong_size", "copy": ["billing"], "resolution": "先问客户想怎么处理"})
        unsure = dict(s["OFFLINE"][s["COMPLEX_TICKET"]], department=s["fake_choice"]({"returns": 0.5, "shipping": 0.2, "billing": 0.3}))
        self.assertEqual(s["triage"](s["_FakeResponse"](unsure)), {"team": None, "action": "人工分诊"})
        angry = dict(s["OFFLINE"][s["COMPLEX_TICKET"]], tone=s["fake_choice"]({"calm": 0.0, "frustrated": 0.0, "angry": 1.0}))
        self.assertEqual(s["triage"](s["_FakeResponse"](angry))["flag"], "资深坐席")
        self.assertEqual([s["route_by_noul"](p) for p in (0.19, 0.2, 0.5, 0.8, 0.81)],
                         ["机器人路径", "人工审核（中间值）", "人工审核（中间值）", "人工审核（中间值）", "升级人工"])
        self.assertAlmostEqual(s["triage_resp"].answers["requested_resolution"].confidence, 0.2, places=2)

    def test_examples_reproduce_the_published_values_and_the_weighting(self):
        s = run("primitives")
        self.assertEqual([round(a.score, 2) for a in s["severity"]], s["DOC_PUBLISHED"]["score"])
        for answer, published in zip(s["severity"], s["DOC_PUBLISHED"]["confidence"]):
            self.assertAlmostEqual(answer.confidence, published, delta=0.011)
        self.assertEqual([round(n, 2) for n in s["escalation"]], s["DOC_PUBLISHED_NOUL"])
        parts = {key: s["WEIGHTS"][key] * s["normalized"](s["pri_resp"].answers, key) for key in s["WEIGHTS"]}
        self.assertAlmostEqual(sum(parts.values()), 0.664, places=3)   # 官方页面用同一组分布算出的优先级
        self.assertAlmostEqual(s["split_ends"].score, s["sure_middle"].score)   # 同一个期望分
        self.assertAlmostEqual(s["split_ends"].confidence, 0.0)        # 两端各一半：置信度 0
        self.assertAlmostEqual(s["sure_middle"].confidence, 1.0)
        self.assertEqual([d for d, _ in s["branches_to_explore"](s["ans"])], ["运动户外", "家居厨房"])
        self.assertEqual(s["branches_to_explore"](s["ans"], above=0.5), [("运动户外", 0.62)])

    def test_routing_thresholds_cover_both_sides_and_other(self):
        s = run("confidence")
        self.assertAlmostEqual(s["choice_confidence"](s["SINGLE_PEAK"]), s["choice_confidence"](s["DOUBLE_PEAK"]))
        self.assertGreater(s["entropy"](s["SINGLE_PEAK"]), s["entropy"](s["DOUBLE_PEAK"]))
        self.assertEqual([s["route_ticket"](s["at"](*case))["action"] for case in [
            ("billing", 0.95), ("billing", 0.91), ("billing", 0.59), ("other", 0.99)]],
            ["自动分派给 billing", "分派给 billing，标记待审核", "转人工", "请用户澄清"])
        self.assertEqual([s["handle_bank_command"](s["bank"](*case))[0] for case in [
            ("check_balance", 0.66), ("check_balance", 0.67), ("approve_transfer", 0.67),
            ("approve_transfer", 0.93), ("approve_transfer", 0.94), ("other", 0.99)]],
            ["转人工", "直接播报余额", "先向用户核实意图", "先向用户核实意图", "确认后执行转账", "转人工"])
        levels = [s["classify_with_fallback"](s["spread"](s["FINE_LABELS"], *case))["level"] for case in [
            ("refund", 0.92), ("refund", 0.91), ("other", 0.99)]]
        self.assertEqual(levels, ["细类", "粗类", "澄清"])
        self.assertEqual(sorted(s["THRESHOLDS"]), ["approve_transfer", "check_balance", "floor"])

    def test_threshold_table_is_fully_used_and_levels_are_counted(self):
        nb = load("confidence")
        table_cell = next(cell for cell in code_cells(nb) if "THRESHOLDS = {" in cell.source)
        route_cell = next(cell for cell in code_cells(nb) if "def handle_bank_command" in cell.source)
        for key in re.findall(r'"(\w+)":\s*0\.\d+', table_cell.source):
            self.assertTrue(f'THRESHOLDS["{key}"]' in route_cell.source or f"THRESHOLDS['{key}']" in route_cell.source,
                            f"阈值表里的 {key} 没有被用到")
        s = run("confidence")
        self.assertEqual(set(s["FINE_LABELS"]), set(s["COARSE_OF"]) | {"other"})
        self.assertEqual(sum(r["level"] == "澄清" for r in s["fallback"]), 5)
        self.assertEqual([r["level"] for r in s["fallback"][:4]], ["细类"] * 4)

    def test_weighting_reorders_candidates_without_new_requests(self):
        s = run("patterns")
        before = len(s["CALL_LOG"])
        self.assertEqual(s["ranking"](s["ROLE_WEIGHTS"]["资深 IC"])[0], "张伟（资深 IC 型）")
        self.assertEqual(s["ranking"](s["ROLE_WEIGHTS"]["工程经理"])[0], "李强（管理者型）")
        self.assertEqual(s["ranking"](s["w_architect"])[0], "李强（管理者型）")
        self.assertEqual(len(s["CALL_LOG"]), before)
        self.assertEqual(before, 18)
        self.assertAlmostEqual(s["raw_scores"]["张伟（资深 IC 型）"]["python_depth"], 4.0)

    def test_pattern_gates_cover_each_tier(self):
        s = run("patterns")
        self.assertEqual([s["triage"](s["fixed"](*case))["route"] for case in [
            ("bug_report", 0.99), ("billing", 0.99), ("feature_request", 0.99), ("account", 0.99), ("billing", 0.49)]],
            ["工程组·高优先级", "账单组·标记可能需退款", "需求池", "账号支持", "人工分诊"])
        self.assertAlmostEqual(s["ticket_resp"].answers["bug_severity"].score, 0.26 + 2 * 0.69, places=6)
        self.assertEqual([s["handle_bank_command"](s["bank"](*case))[0] for case in [
            ("check_balance", 0.72), ("check_balance", 0.74), ("approve_transfer", 0.74),
            ("approve_transfer", 0.90), ("approve_transfer", 0.91), ("other", 0.99)]],
            ["转人工", "直接播报余额", "请用户确认", "请用户确认", "自动批准转账", "转人工"])
        self.assertEqual([s["route"]("测试", s["router"](*case))[0] for case in [
            ("order_status", 0.99, None), ("order_status", 0.47, None), ("complaint", 0.99, None, {1: 1.0}),
            ("complaint", 0.99, None, {1: 0.18, 2: 0.82}), ("complaint", 0.99, None, {0: 0.5, 2: 0.5})]],
            ["[确定性代码] 查订单库", "[人工客服]", "[投诉处理 专家 LLM]", "[人工客服]", "[人工客服]"])

    def test_every_route_is_reachable_and_tool_choice_is_separate_from_units(self):
        s = run("build_with_typesafe")
        self.assertEqual(s["COVERAGE"]["missing"], [])
        self.assertNotIn("不符合预期", s["stdout"])
        self.assertEqual(s["stdout"].count(" OK"), 8)
        self.assertNotIn("closed", [case["case"] for case in s["CALL_LOG"]])
        for key in ("geocode_tool_is_relevant", "weather_tool_is_relevant"):
            self.assertIn("只看工具选择，不看参数值", s["TRACE_PROMPTS"][key])
        wrong, right = s["trace_responses"]["celsius"], s["trace_responses"]["fahrenheit"]
        self.assertEqual(wrong.nouls["weather_tool_is_relevant"].noul, right.nouls["weather_tool_is_relevant"].noul)
        self.assertLess(wrong.nouls["weather_unit_matches"].noul, 0.1)
        self.assertGreater(right.nouls["weather_unit_matches"].noul, 0.9)
        self.assertEqual((s["unit_matches"](s["trace_state"]("celsius")), s["unit_matches"](s["trace_state"]("fahrenheit"))),
                         (False, True))


class GeneratedFiles(unittest.TestCase):
    def test_official_and_offline_notebooks_match_their_generators(self):
        for variant in ("online", "offline"):
            for slug in SLUGS:
                with self.subTest(variant=variant, chapter=slug):
                    saved, generated = load(slug, variant=variant), compose(slug, variant=variant)
                    nbformat.validate(saved)
                    strip = lambda meta: {k: v for k, v in meta.items() if k != "live_validation"}
                    self.assertEqual(strip(saved.metadata["jev_cookbook"]), strip(generated.metadata["jev_cookbook"]))
                    sources = [(kind, text.replace(FOUNDATIONS_LIVE_STATUS, PENDING_STATUS)) for kind, text in sources_of(saved)]
                    self.assertEqual(sources, sources_of(generated))
                    self.assertEqual([c.get("id") for c in saved.cells], [c.id for c in generated.cells])
                    self.assertLessEqual(structure_report(saved)["max_code_lines"], 30)

    def test_text_has_no_stale_paths_claims_or_dead_links(self):
        stale = ("只接受文本", "尚不支持", "暂不支持", "AGENT.md", "notebooks/", "typesafe-sdk==0.7.0", "(/primitives/",
                 "06_原语", "07_架构模式", "10_架构模式", "04_原语", "置信度未公开", "公式未公开")
        for slug in SLUGS:
            with self.subTest(chapter=slug):
                nb = load(slug, variant="online")
                for cell in nb.cells:
                    for fragment in stale:
                        self.assertNotIn(fragment, cell.source, (slug, fragment))
                    if cell.cell_type == "markdown":
                        for target in re.findall(r"\]\(([^)\s]+\.ipynb)\)", cell.source):
                            self.assertFalse(target.startswith("/"), (slug, target))
                            self.assertTrue((OFFICIAL[slug].parent / target).resolve().exists(), (slug, target))
                self.assertTrue(PENDING_STATUS in nb.cells[0].source or FOUNDATIONS_LIVE_STATUS in nb.cells[0].source)

    def test_no_key_material_in_generated_or_recorded_files(self):
        pattern = re.compile(r"apikey_[A-Za-z0-9_-]{16,}|TYPESAFE_API_KEY\s*=\s*['\"]apikey_")
        files = list(OFFICIAL.values()) + list(OFFLINE_FILES.values())
        files += [ROOT / "generators" / f"build_{slug}_notebook.py" for slug in SLUGS]
        files += list(VALIDATION.glob("foundations-*.json"))
        for path in files:
            with self.subTest(file=path.name):
                self.assertIsNone(pattern.search(path.read_text(encoding="utf-8")))
        with self.assertRaises(ValueError):
            assert_no_key("prefix-local-secret-suffix", "local-secret")
        assert_no_key("不含密钥的输出", "local-secret")

    def test_offline_and_live_notebooks_have_clean_outputs(self):
        for slug in SLUGS:
            with self.subTest(offline=slug):
                off = load(slug, variant="offline")
                audit_cells = [c for c in off.cells if "execution-audit" in c.metadata.get("tags", [])]
                audit = json.loads("".join(o["text"] for c in audit_cells for o in c.outputs if o["output_type"] == "stream"))
                self.assertEqual(audit["real_calls"], 0)
                self.assertGreater(audit["offline_calls"], 0)
                self.assertFalse(any(o.output_type == "error" for c in off.cells if c.cell_type == "code" for o in c.outputs))
        live_path = VALIDATION / "foundations-live.json"
        if not live_path.exists():
            self.skipTest("还没有真实执行记录")
        live = json.loads(live_path.read_text(encoding="utf-8"))
        self.assertEqual(live["status"], "live_executed_manual_review_pending")
        self.assertEqual([row["chapter"] for row in live["chapters"]], SLUGS)
        for row in live["chapters"]:
            with self.subTest(live=row["chapter"]):
                saved = nbformat.read(OFFICIAL[row["chapter"]], as_version=4)
                audit_cells = [c for c in saved.cells if "execution-audit" in c.metadata.get("tags", [])]
                audit = json.loads("".join(output["text"] for c in audit_cells for output in c.outputs if output["output_type"] == "stream"))
                self.assertEqual({k: audit[k] for k in AUDIT_FIELDS}, {k: row[k] for k in AUDIT_FIELDS})
                self.assertEqual(audit["validation_status"], "live_executed_requires_review")
                self.assertGreater(audit["real_calls"], 0)
                self.assertEqual(audit["offline_calls"], 0)
                self.assertIn(FOUNDATIONS_LIVE_STATUS, saved.cells[0].source)
                self.assertNotIn(PENDING_STATUS, saved.cells[0].source)
                self.assertNotIn("离线替身", "".join(str(c.outputs) for c in saved.cells if c.cell_type == "code"))
                self.assertFalse(any(o.output_type == "error" for c in saved.cells if c.cell_type == "code" for o in c.outputs))


if __name__ == "__main__":
    unittest.main()
