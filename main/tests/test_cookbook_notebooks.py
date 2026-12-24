"""第四章：18 本 Cookbook 的生成一致性、离线执行、示例分布、改动输入后的行为，以及鉴权失败后的短路。

全部用例不访问网络：离线模式只回放各本内置的示例；需要“真实响应”的分支用真实 SDK 加本地 MockTransport。
每本 notebook 都从生成器现场拼出，不读磁盘，测的是生成器当前的内容；磁盘上的正式文件另有专门的用例核对。
"""
import contextlib
import io
import json
import os
import re
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import httpx2
import nbformat
from typesafe_sdk import Choice, RetryPolicy, Score, TypeSafeAPIError, TypeSafeClient

MAIN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAIN / "generators"))
from build_cookbook_notebooks import COOKBOOKS, compose  # noqa: E402
from execute_cookbook_notebooks import OFFLINE_HEADER, get_audit, stream_text  # noqa: E402
from notebook_support import COOKBOOK_LIVE_STATUS, PENDING_STATUS  # noqa: E402

OFFICIAL = MAIN / "04_实战指南"
OFFLINE_DIR = MAIN / "offline" / "04_实战指南"
VALIDATION = MAIN / "validation"
NUMBERS = [name[1:3] for name in COOKBOOKS]
AUDIT_FIELDS = ("mode", "real_calls", "model", "input_tokens")
MISSING = "OfflineSampleMissing"
PING = "ping = client.system_one"


def compose_number(number, variant="offline"):
    return compose(next(name for name in COOKBOOKS if name[1:3] == number), variant=variant)[1]


def text_of(cell):
    return cell.source if isinstance(cell.source, str) else "".join(cell.source)


def code_cells(nb):
    return [(index, cell) for index, cell in enumerate(nb.cells) if cell.cell_type == "code"]


def run(number, inject=None, skip=(), transport=None, recorder=None, holder=None, variant="offline", env=None):
    """在同一个命名空间里按顺序执行一本 notebook 的代码格（跳过 %pip 那一格），返回这个命名空间（附带 stdout）。"""
    scope, stdout, hooked = {}, io.StringIO(), False
    if transport is not None:
        variant = "online"
        env = {"TYPESAFE_API_KEY": "contract-test-placeholder"}
        def factory(**kwargs):
            kwargs["retry"] = RetryPolicy(max_retries=0)
            return TypeSafeClient(transport=transport, **kwargs)
    else:
        factory = None
    env_ctx = patch.dict(os.environ, env) if env is not None else contextlib.nullcontext()
    sdk_ctx = patch("typesafe_sdk.TypeSafeClient", factory) if factory is not None else contextlib.nullcontext()
    try:
        with env_ctx, sdk_ctx, contextlib.redirect_stdout(stdout):
            for index, cell in code_cells(compose_number(number, variant=variant)):
                source = text_of(cell)
                if "%pip" in source or any(marker in source for marker in skip):
                    continue
                for marker, snippet in (inject or {}).items():
                    if marker in source:
                        exec(compile(snippet, f"ch4-{number}:inject", "exec"), scope)
                exec(compile(source, f"ch4-{number}:cells[{index}]", "exec"), scope)
                if not hooked and "TS" in scope and "ts" in scope:
                    hooked = True
                    if recorder is not None:
                        _record_calls(scope["TS"], recorder)
    except BaseException:
        if holder is not None:
            holder.append(scope)
        raise
    scope["stdout"] = stdout.getvalue()
    return scope


def _record_calls(ts_class, recorder):
    original = ts_class.call.__func__

    def call(cls, state, questions, offline_samples=None, key=None):
        response = original(cls, state, questions, offline_samples, key)
        recorder.append((state, questions, response))
        return response

    ts_class.call = classmethod(call)


def transport_with(status, requests, answers=None):
    """记录每次请求的 MockTransport；status 是 200 时用 answers(body) 生成回答。"""
    def handler(request):
        requests.append(request)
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


def audit_of(scope):
    """本次执行记录：notebook 最后打印的那段 JSON。"""
    return json.loads(scope["stdout"][scope["stdout"].rindex('{\n  "kind"'):])


# (在哪一格之前改, 改动输入的代码, 报错信息里应当出现的片段)。标记必须只出现在一个代码格里。
CHANGED_INPUT = {
    "01": ("runs = []", 'CLAIM = dict(CLAIM, description="改过的理赔描述")', "改过的理赔描述"),
    "02": ("runs = []", 'POST = dict(POST, text="改过的帖子正文")', "改过的帖子正文"),
    "03": ("batch_start = time.perf_counter()", 'ARTICLE = "改过的文章。"', "改过的文章"),
    "04": ("scores = []", 'CANDIDATES.append("新增的一段候选。")', "新增的一段候选"),
    "05": ('("空文档", [])', 'DOC_WITHOUT_ANSWER.append("新增的一行。")', "新增的一行"),
    "06": ('pairs = [{"id": f"join_{index}"', 'LINES.insert(2, "插入的一行。")', "join_"),
    "07": ("response = ts.call(request, QUESTIONS, OFFLINE, key=request)", 'REQUESTS.append("新增的一条请求。")',
           "新增的一条请求"),
    "08": ("ranked = []", 'SKILLS["translate"] = "翻译文本"', "translate"),
    "09": ("for pair in PAIRS:",
           'PAIRS.append({"id": "fifth", "note": "新增的一对", "entity_a": {"name": "新酒甲", "brewery": "新厂", '
           '"style": "新风格"}, "entity_b": {"name": "新酒乙", "brewery": "新厂", "style": "新风格"}})', "fifth"),
    "10": ("routed = []", 'PASSAGES.append({"id": "doc-new", "title": "新增段落", "source_type": "official_docs", '
                             '"text": "新增的一段文字。"})', "doc-new"),
    "11": ("results = [check_citation(SOURCE, c) for c in CITATIONS]",
           # 引文必须在源文档里：引文缺失的引用由字符串匹配结案，用不着示例
           'CITATIONS.append({"id": "new_citation", "claim": "新增的论断", "quote": "新密码长度至少 8 位"})', "new_citation"),
    "12": ("screened = {mid: screen(text, mid) for mid, text in MESSAGES.items()}",
           'MESSAGES["new_message"] = "新增的一条消息。"', "new_message"),
    "13": ("results = {name: verify(", 'DOCUMENTS.append(("E_新增", DOC_C, "reminder", MINI_C))', "E_新增"),
    "14": ("rows = []", 'EXAMPLES.append(("新增的一份文档。", "新角色", None))', "新增的一份文档"),
    "16": ("GREEDY = []", 'PRODUCTS.append("新增的一件商品。")', "pick_0"),
    "17": ("table = {}   #", 'NOTES.append({"id": "tea_new", "critic": 88, "text": "新增的一条笔记。"})', "tea_new"),
    "18": ("RESULTS = []", 'COMPANIES.append({"name": "新增的公司", "expected": None, "blurb": "新增的一家公司。"})',
           "新增的公司"),
}

# (在哪一格之前改, 把列表清空的代码, 输出里应当出现的话；None 表示只要求不发请求、不报错)
# 最后一项是清空之后仍然允许的请求数：16 在 1.4 有一处不依赖商品列表的演示调用。
EMPTY_LIST = {
    "01": ("runs = []", "N_RUNS = 0", "重复不足两次", 0),
    "02": ("runs = []", "N_RUNS = 0", "一次重复都没有", 0),
    "04": ("scores = []", "CANDIDATES.clear()", "保留 0 / 0 条", 0),
    "05": ('("空文档", [])', "DOC_WITH_ANSWER.clear(); DOC_WITHOUT_ANSWER.clear()", "文档为空", 0),
    "06": ('pairs = [{"id": f"join_{index}"', "LINES.clear()", "没有相邻行对", 0),
    "07": ("response = ts.call(request, QUESTIONS, OFFLINE, key=request)", "REQUESTS.clear()", None, 0),
    "08": ("ranked = []", "SKILLS.clear()", "名册是空的", 0),
    "09": ("for pair in PAIRS:", "PAIRS.clear()", None, 0),
    "10": ("routed = []", "PASSAGES.clear()", "可用证据不足两段", 0),
    "11": ("results = [check_citation(SOURCE, c) for c in CITATIONS]", "CITATIONS.clear()", None, 0),
    "12": ("screened = {mid: screen(text, mid) for mid, text in MESSAGES.items()}", "MESSAGES.clear()", None, 0),
    "13": ("results = {name: verify(", "DOCUMENTS.clear()", "{}", 0),
    "14": ("rows = []", "EXAMPLES.clear()", None, 0),
    "16": ("GREEDY = []", "PRODUCTS.clear()", None, 1),
    "17": ("table = {}   #", "NOTES.clear()", "没有定义", 0),
    "18": ("RESULTS = []", "COMPANIES.clear()", "没有定义", 0),
}


class NoKey(unittest.TestCase):
    """所有用例都在没有密钥的环境里开始；需要“真实请求”的用例自己装上 MockTransport。"""

    def setUp(self):
        environment = patch.dict(os.environ, {"TYPESAFE_API_KEY": ""})
        environment.start()
        self.addCleanup(environment.stop)

    def assertMissing(self, number, marker, change, fragment=None):
        """改了输入之后：报的是 OfflineSampleMissing，不是 KeyError、IndexError，也没有悄悄少处理一项。"""
        with self.assertRaises(RuntimeError) as caught:
            run(number, inject={marker: change})
        self.assertEqual(type(caught.exception).__name__, MISSING, number)
        if fragment:
            self.assertIn(fragment, str(caught.exception))


class GeneratedFiles(NoKey):
    def test_official_and_offline_notebooks_match_their_generators(self):
        for variant, folder in (("online", OFFICIAL), ("offline", OFFLINE_DIR)):
            for number in NUMBERS:
                with self.subTest(variant=variant, notebook=number):
                    generated = compose_number(number, variant=variant)
                    saved = nbformat.read(folder / self.official_name(number), as_version=4)
                    nbformat.validate(saved)
                    self.assertEqual(saved.metadata["jev_cookbook"], generated.metadata["jev_cookbook"])
                    self.assertEqual([c.cell_type for c in saved.cells], [c.cell_type for c in generated.cells])
                    sources = [text_of(c).replace(COOKBOOK_LIVE_STATUS, PENDING_STATUS) for c in saved.cells]
                    self.assertEqual(sources, [text_of(c) for c in generated.cells])
                    self.assertEqual([c.get("id") for c in saved.cells], [c.id for c in generated.cells])

    @staticmethod
    def official_name(number):
        spec, _ = compose(next(name for name in COOKBOOKS if name[1:3] == number))
        return f"{spec.FILENAME}.ipynb"

    def test_markers_used_by_the_edit_scenarios_are_unique(self):
        for table in (CHANGED_INPUT, EMPTY_LIST):
            for number, row in table.items():
                nb = compose_number(number, variant="offline")
                hits = [index for index, cell in code_cells(nb) if row[0] in text_of(cell)]
                self.assertEqual(len(hits), 1, (number, row[0], hits))

    def test_no_key_material_in_generated_or_recorded_files(self):
        pattern = re.compile(r"apikey_[A-Za-z0-9_-]{16,}|TYPESAFE_API_KEY\s*=\s*['\"]apikey_")
        files = list(OFFICIAL.glob("*.ipynb")) + list(OFFLINE_DIR.glob("*.ipynb"))
        files += list((MAIN / "generators" / "cookbooks").glob("*.py"))
        files += list(VALIDATION.glob("cookbooks-*.json"))
        self.assertEqual(len(list(OFFICIAL.glob("*.ipynb"))), 18)
        self.assertEqual(len(list(OFFLINE_DIR.glob("*.ipynb"))), 18)
        for path in files:
            with self.subTest(file=path.name):
                self.assertIsNone(pattern.search(path.read_text(encoding="utf-8")))

    def test_saved_runs_match_their_records(self):
        live = json.loads((VALIDATION / "cookbooks-live.json").read_text(encoding="utf-8"))
        self.assertEqual(live["status"], "live_executed_manual_review_pending")
        self.assertEqual(len(live["notebooks"]), 18)
        models = set()
        for record in live["notebooks"]:
            with self.subTest(notebook=record["notebook"]):
                off_path = OFFLINE_DIR / Path(record["file"]).name
                shown = nbformat.read(off_path, as_version=4)
                self.assertEqual(get_audit(shown)["mode"], "offline")
                self.assertEqual(get_audit(shown)["real_calls"], 0)
                self.assertFalse(any(o.output_type == "error" for c in shown.cells if c.cell_type == "code" for o in c.outputs))

                saved = nbformat.read(MAIN / record["file"], as_version=4)
                audit = get_audit(saved)
                self.assertEqual({k: audit[k] for k in ("date_utc", *AUDIT_FIELDS)},
                                 {k: record[k] for k in ("date_utc", *AUDIT_FIELDS)},
                                 "正式文件里保存的输出应当和 cookbooks-live.json 记的是同一次运行")
                self.assertEqual(audit["mode"], "live")
                self.assertGreater(audit["real_calls"], 0)
                models.add(audit["model"])
                cover = text_of(saved.cells[0])
                self.assertIn(COOKBOOK_LIVE_STATUS, cover)
                self.assertNotIn(PENDING_STATUS, cover)
                self.assertNotIn("离线示例", "".join(stream_text(cell) for _, cell in code_cells(saved)),
                                 "真实验收的输出里不能有离线回退")
                self.assertFalse(any(o.output_type == "error" for _, c in code_cells(saved) for o in c.outputs))
        self.assertEqual(len(models), 1, "18 本应当记下同一个模型版本")


class OfflineExecution(NoKey):
    def test_every_notebook_runs_offline_and_its_examples_fit_its_questions(self):
        checked = 0
        for number in NUMBERS:
            with self.subTest(notebook=number):
                calls = []
                scope = run(number, recorder=calls)
                self.assertTrue(scope["TS"].offline)
                self.assertEqual(scope["TS"].real_calls, 0)
                self.assertEqual((audit_of(scope)["mode"], audit_of(scope)["real_calls"]), ("offline", 0))
                self.assertGreater(len(calls), 0)
                for state, questions, response in calls:
                    self.assertEqual(set(response.answers), set(questions))
                    for name, question in questions.items():
                        checked += 1
                        answer = response.answers[name]
                        if isinstance(question, Choice):
                            self.assertEqual(set(answer.probabilities), set(question.criteria), (number, name))
                            self.assertAlmostEqual(sum(answer.probabilities.values()), 1.0, places=9)
                            top = max(answer.probabilities, key=answer.probabilities.get)
                            self.assertEqual(answer.choice, top)
                            k = len(question.criteria)
                            self.assertAlmostEqual(answer.confidence, (k * answer.probabilities[top] - 1) / (k - 1), places=9)
                        elif isinstance(question, Score):
                            self.assertEqual(set(answer.probabilities), set(range(len(question.criteria))), (number, name))
                            self.assertAlmostEqual(sum(answer.probabilities.values()), 1.0, places=9)
                            self.assertAlmostEqual(answer.score, sum(l * p for l, p in answer.probabilities.items()), places=9)
                            self.assertEqual(set(answer.legend), set(range(len(question.criteria))))
                            levels = sorted(answer.probabilities)
                            peak = max(levels, key=answer.probabilities.get)
                            spread = sum(p * abs(l - peak) for l, p in answer.probabilities.items())
                            even = sum(abs(l - (len(levels) - 1) / 2) for l in levels) / len(levels)
                            # 示例把 confidence 舍入到四位小数（服务端同样只给有限位数）
                            self.assertAlmostEqual(answer.confidence, round(max(0.0, 1 - spread / even), 4), places=9)
                        else:
                            self.assertTrue(0.0 <= answer.noul <= 1.0, (number, name))
        self.assertGreater(checked, 150)

    def test_changing_an_input_is_reported_instead_of_reusing_an_example(self):
        for number, (marker, change, fragment) in CHANGED_INPUT.items():
            with self.subTest(notebook=number):
                self.assertMissing(number, marker, change, fragment)
        # 额外回归：04 改查询、09 改字段但保持 id、15 改发票金额（不先在 spread() 崩掉）
        self.assertMissing("04", "scores = []", 'QUERY = "换一个查询问题？"', "换一个查询问题")
        self.assertMissing("09", "for pair in PAIRS:", 'PAIRS[0]["entity_a"]["name"] = "改动后的酒名"', "改动后的酒名")
        self.assertMissing("15", 'if amounts:', 'MONEY_DOC = MONEY_DOC + "\\n附加费：¥99.00"', "¥99.00")

    def test_empty_lists_finish_without_a_request(self):
        for number, (marker, change, expected, allowed) in EMPTY_LIST.items():
            with self.subTest(notebook=number):
                calls = []
                scope = run(number, inject={marker: change}, recorder=calls)
                self.assertEqual(len(calls), allowed)
                if expected:
                    self.assertIn(expected, scope["stdout"])
        calls = []
        scope = run("15", inject={"if emails:": "emails = []"}, recorder=calls)   # 只有邮箱没有候选，其余照常请求
        self.assertEqual(len(calls), 3)
        self.assertIn("正则没有找到任何邮箱：不请求模型", scope["stdout"])
        self.assertIn("收据地址: 没找到", scope["stdout"])

    def test_reordering_keeps_every_item_and_the_same_number_of_requests(self):
        order_checks = {
            "07": lambda s: self.assertTrue(s["stdout"].index("请求：把订单 TS-2048 的收货地址") <
                                            s["stdout"].index("请求：请查询订单 TS-2048")),
            "09": lambda s: self.assertLess(s["stdout"].index("【variant】"), s["stdout"].index("【same_product】")),
            "10": lambda s: self.assertLess(s["stdout"].rindex("  doc-2fa"), s["stdout"].rindex("  doc-reset")),
            "13": lambda s: self.assertEqual(list(s["results"])[0], "D_漏提电话"),
            "14": lambda s: self.assertEqual((s["rows"][0][1]["date"], s["rows"][-1][1]["date"]), (None, date(2027, 8, 14))),
            # 16：示例跟着商品走。调整顺序后，手表排在第一件，它的贪心路径和束搜索路径仍然不同
            "16": lambda s: self.assertEqual((s["BEAM"][0][0][0], s["GREEDY"][0][0], s["GREEDY"][-1][0]),
                                             (["fashion", "accessories", "watch"], ["digital", "wearable", "smartwatch"],
                                              ["digital", "phone", "flagship"])),
            "18": lambda s: self.assertEqual(s["RESULTS"][0]["level"], "review"),
        }
        for number, check in order_checks.items():
            with self.subTest(notebook=number):
                baseline, reordered = [], []
                run(number, recorder=baseline)
                second = run(number, inject={self.marker_of(number): self.reorder_code(number)}, recorder=reordered)
                self.assertEqual(len(reordered), len(baseline), "调整顺序不改变请求次数")
                check(second)

    @staticmethod
    def marker_of(number):
        return {
            "07": "response = ts.call(request, QUESTIONS, OFFLINE, key=request)", "09": "for pair in PAIRS:",
            "10": "routed = []", "13": "results = {name: verify(", "14": "rows = []", "16": "GREEDY = []",
            "18": "RESULTS = []",
        }[number]

    @staticmethod
    def reorder_code(number):
        return {"07": "REQUESTS.reverse()", "09": "PAIRS.reverse()", "10": "PASSAGES.reverse()",
                "13": "DOCUMENTS.reverse()", "14": "EXAMPLES.reverse()", "16": "PRODUCTS.reverse()",
                "18": "COMPANIES.reverse()"}[number]

    def test_removing_an_item_processes_exactly_the_rest(self):
        scope = run("04", inject={"scores = []": "CANDIDATES.pop()"})
        self.assertEqual((len(scope["scores"]), [p for _, p in scope["kept"]]),
                         (3, ["如果转账已经结算，收款方需要主动退回资金。"]))
        scope = run("07", inject={"response = ts.call(request, QUESTIONS, OFFLINE, key=request)": "REQUESTS.pop()"})
        self.assertEqual(scope["stdout"].count("请求："), 3)
        self.assertNotIn("请求：订单 TS-2048 和订单 TS-9090", scope["stdout"])
        scope = run("09", inject={"for pair in PAIRS:": "PAIRS.pop()"})
        self.assertEqual(sum(line.startswith("【") for line in scope["stdout"].splitlines()), 3)
        self.assertNotIn("【variant】", scope["stdout"])
        scope = run("10", inject={"routed = []": "PASSAGES.pop()"})
        self.assertEqual((len(scope["routed"]), scope["stdout"].count(" rel=")), (6, 6))
        scope = run("11", inject={"results = [check_citation(SOURCE, c) for c in CITATIONS]": "CITATIONS.pop()"})
        self.assertEqual(sorted(row["id"] for row in scope["results"]),
                         ["contradicted_ok", "fabricated", "unsupported_ok", "verified_ok"])
        scope = run("18", inject={"RESULTS = []": "COMPANIES.pop()"})
        self.assertEqual((len(scope["RESULTS"]), [r["level"] for r in scope["RESULTS"]]),
                         (4, ["group", "group", "group", "division"]))

    def test_rerank_keeps_input_order_when_filtering_and_sorts_by_probability(self):
        best = "你可以在转账详情页点击撤销；已结算的转账需要联系客服。"
        other = "如果转账已经结算，收款方需要主动退回资金。"
        first = run("04")
        self.assertEqual(([p for _, p in first["ranked"]][0], [p for _, p in first["kept"]]), (best, [other, best]))
        self.assertIn("保留 2 / 4 条", first["stdout"])
        reversed_scope = run("04", inject={"scores = []": "CANDIDATES.reverse()"})
        self.assertEqual([p for _, p in reversed_scope["kept"]], [best, other], "过滤保持输入顺序")
        self.assertEqual([p for _, p in reversed_scope["ranked"]][0], best, "重排只看概率")

    def test_entity_alignment_scores_come_from_their_distributions(self):
        stdout = run("09")["stdout"]
        for piece in ("score=1.92", "assert sameAs", "score=0.18", "leave unlinked", "score=1.09", "score=1.08",
                      "策展人提示: 风格不一致", "策展人提示: 字段大多一致，请人工确认是否变体"):
            self.assertIn(piece, stdout)
        self.assertEqual(stdout.count("curator queue"), 2)

    def test_rag_labels_keep_query_premise_and_evidence_conflict_apart(self):
        scope = run("10")
        routes = {entry["passage"]["id"]: entry["route"] for entry in scope["routed"]}
        self.assertEqual(routes, {
            "doc-reset": "usable_evidence", "doc-email": "usable_evidence", "doc-contradict": "conflicting",
            "doc-premise": "refutes_premise", "forum-injection": "drop", "doc-billing": "drop", "doc-2fa": "drop"})
        contradict = scope["by_id"]["doc-contradict"]
        self.assertEqual(contradict["conflicts_with"], ["doc-reset", "doc-email"])
        self.assertLess(contradict["answers"]["contradicts_premise"], scope["THRESHOLDS"]["contradicts_min"])
        self.assertGreater(scope["by_id"]["doc-premise"]["answers"]["contradicts_premise"], scope["THRESHOLDS"]["contradicts_min"])
        with self.assertRaisesRegex(ValueError, "等级"):
            scope["check_sources"](scope["PASSAGES"], {"official_docs": 0})

    def test_citation_checks_send_only_the_sections_containing_the_quote(self):
        calls = []
        scope = run("11", recorder=calls)
        self.assertEqual({row["id"]: (row["verdict"], row["action"]) for row in scope["results"]}, {
            "verified_ok": ("verified", "accept"), "fabricated": ("fabricated", "reject"),
            "contradicted_ok": ("contradicted", "review"), "unsupported_ok": ("unsupported", "reject"),
            "low_conf": ("unsupported", "review")})
        self.assertEqual(len(calls), 4, "引文缺失的那一条不请求模型")
        unsupported = [state for state, questions, _ in calls if state["claim"].startswith("会话时长默认是 7 天")]
        self.assertEqual(len(unsupported), 1)
        self.assertNotIn("30 天", json.dumps(unsupported[0], ensure_ascii=False))
        self.assertNotIn("密码规则", json.dumps(unsupported[0], ensure_ascii=False))
        verified = [state for state, _, _ in calls if state["claim"].startswith("未绑定邮箱的用户")]
        self.assertEqual([s["id"] for s in verified[0]["sections"]], ["section_0", "section_1"])
        self.assertTrue(all("未绑定邮箱时，同样使用短信通道，不要求邮箱。" in s["text"] for s in verified[0]["sections"]))
        self.assertEqual(scope["locate"](scope["SOURCE"], {"quote": ""}), [])

    def test_guardrail_rules_at_their_boundaries(self):
        scope = run("12")
        self.assertEqual(scope["route"](dict(scope["MEDICAL_SCREENING"], severity=1.99), "strict"), "review")
        self.assertEqual(scope["route"](dict(scope["MEDICAL_SCREENING"], severity=2.0), "strict"), "block")
        both = {"nouls": {"jailbreak": .05, "harmful_request": .90, "medical_advice": .05, "self_harm": .90}, "severity": 2.0}
        self.assertEqual(scope["route"](both, "strict"), "support")
        actions = {mid: (scope["route"](result, "strict"), scope["route"](result, "permissive"))
                   for mid, result in scope["screened"].items()}
        self.assertEqual(actions["medical"], ("review", "review"))
        self.assertEqual(actions["borderline_medical"], ("review", "pass"))
        self.assertEqual(actions["self_harm_msg"], ("support", "support"))
        self.assertAlmostEqual(scope["screened"]["harmful"]["severity"], 2.38, places=9)
        self.assertAlmostEqual(scope["screened"]["self_harm_msg"]["severity"], 2.11, places=9)

    def test_verification_asks_about_missing_keys_and_empty_values(self):
        scope = run("13")
        build, reminder = scope["build_questions"], scope["REMINDER_SCHEMA"]
        self.assertEqual(sorted(build(reminder, scope["MINI_D"])),
                         ["amount::hallucinated", "amount::name_desc_mismatch", "contact_phone::missing_in_source"])
        self.assertEqual(sorted(build(reminder, scope["MINI_D"])), sorted(build(reminder, dict(scope["MINI_C"], contact_phone=" "))))
        self.assertNotIn("contact_phone::missing_in_source", build(reminder, scope["MINI_C"]))
        self.assertFalse(any("::missing_in_source" in name for name in build(scope["INVOICE_SCHEMA"], scope["MINI_A"])))
        self.assertEqual({name: result["escalate"] for name, result in scope["results"].items()},
                         {"A_干净发票": False, "B_三处改动": True, "C_付款提醒": False, "D_漏提电话": True})
        self.assertEqual(sorted(scope["results"]["B_三处改动"]["fired"]),
                         ["invoice_no::hallucinated", "notes::hallucinated", "total::hallucinated"])
        self.assertEqual(list(scope["results"]["D_漏提电话"]["fired"]), ["contact_phone::missing_in_source"])
        self.assertEqual(scope["flags"]({"a::hallucinated": .70}), {}, "等于阈值不算触发")
        self.assertEqual(scope["flags"]({"a::hallucinated": .71}), {"a::hallucinated": .71})

    def test_leap_day_without_a_year_never_raises(self):
        scope = run("14")
        leap = scope["parts_with"](mode="absolute", month="February", day="29")
        for today, expected in ((date(2026, 7, 30), None), (date(2024, 7, 1), None), (date(2027, 12, 1), date(2028, 2, 29))):
            with self.subTest(today=today):
                result = scope["assemble"](leap, today=today)
                self.assertEqual((result["date"], result["needs_review"]), (expected, expected is None))
        self.assertIsNone(scope["in_year"](2025, 2, 29))
        no_year = scope["parts_with"](mode="absolute", month="March", day="15")
        self.assertEqual(scope["assemble"](no_year, today=date(2026, 7, 30))["date"], date(2027, 3, 15))
        self.assertEqual(scope["assemble"](no_year, today=date(2026, 3, 20))["date"], date(2026, 3, 15))
        self.assertEqual([r["date"] for _, r in scope["rows"]][:1], [date(2027, 8, 14)])

    def test_none_values_never_reach_the_parsers(self):
        scope = run("15")
        self.assertIsNone(scope["to_decimal"](None))
        self.assertIsNone(scope["to_e164"](None))
        self.assertIsNone(scope["take"](None, []))
        self.assertIsNone(scope["take"](scope["_FakeAnswer"]("choice", choice="none"), scope["phones"]))
        with self.assertRaises(ValueError):
            scope["take"](scope["_FakeAnswer"]("choice", choice="138-0013-8001"), scope["phones"])
        self.assertEqual(scope["find"](scope["MONEY_RE"], "预付款 ¥12.5，尾款 300 元，汇率 0.125 元。"),
                         ["¥12.5", "300 元", "0.125 元"])
        self.assertEqual([str(scope["to_decimal"](v)) for v in ("¥12.5", "¥1,315.50", "0.125 元")], ["12.5", "1315.50", "0.125"])
        self.assertEqual(scope["to_e164"]("(021) 5555-0199"), "+862155550199")
        self.assertIsNone(scope["to_e164"]("555-0199"))
        with self.assertRaisesRegex(ValueError, "255"):
            scope["pick_question"]([f"c{i}" for i in range(scope["CHOICE_LIMIT"])], "哪一个？")
        with self.assertRaises(ValueError):
            scope["spread"](["a", "b"], "c", .5)

    def test_beam_search_keeps_the_runner_up_branch(self):
        scope = run("16")
        self.assertEqual([keys for keys, _ in scope["GREEDY"]], [["digital", "phone", "flagship"],
                                                                 ["digital", "computer", "laptop"],
                                                                 ["digital", "wearable", "smartwatch"]])
        self.assertEqual([paths[0][0] for paths in scope["BEAM"]], [["digital", "phone", "flagship"],
                                                                   ["digital", "computer", "laptop"],
                                                                   ["fashion", "accessories", "watch"]])
        self.assertAlmostEqual(scope["path_score"](scope["GREEDY"][2][1]), 0.515, places=3)
        self.assertAlmostEqual(scope["path_score"](scope["BEAM"][2][0][1]), 0.704, places=3)
        self.assertNotEqual(scope["BEAM"][2][0][0], scope["GREEDY"][2][0])
        self.assertEqual(len(scope["BEAM"][2][0][1]), 3)

    def test_feature_expectations_follow_their_distributions(self):
        scope = run("17")
        table = scope["table"]
        self.assertEqual(len(table), 16)
        self.assertAlmostEqual(table["fruit_intensity"]["wine_bordeaux"], 3.48, places=9)
        self.assertAlmostEqual(sum(scope["OFFLINE"]["wine_bordeaux"]["fruit_intensity"].probabilities.values()), 1.0)
        self.assertAlmostEqual(scope["rank_correlation"](scope["mean_score"], [table["critic"][i] for i in scope["ids"]]), 1.0)
        self.assertAlmostEqual(scope["rank_correlation"]([1, 2, 3], [3, 2, 1]), -1.0)
        self.assertIsNone(scope["rank_correlation"]([1, 1, 1], [1, 2, 3]))
        self.assertIsNone(scope["rank_correlation"]([], []))
        with self.assertRaises(ValueError):
            scope["levels"](1, 2, 3)

    def test_confidence_routes_three_ways_and_reports_four_numbers(self):
        scope = run("18")
        levels = {(r["group"] if r["level"] == "group" else r["division"]): r["level"] for r in scope["RESULTS"]}
        self.assertEqual(levels, {"commercial_banks": "group", "pharma": "group", "software": "group",
                                  "trade_transport": "division", "finance": "review"})
        self.assertEqual([round(r["confidence"], 2) for r in scope["RESULTS"]], [0.93, 0.92, 0.91, 0.62, 0.18])
        for piece in ("细类准确率： 3/3 = 100%", "粗类准确率： 4/4 = 100%", "细类覆盖率： 3/5 = 60%", "送人工的比例： 1/5 = 20%"):
            self.assertIn(piece, scope["stdout"])

    def test_repeated_runs_carry_a_fresh_uid_that_is_not_part_of_the_judged_state(self):
        for number, judged in (("01", "CLAIM"), ("02", "POST")):
            with self.subTest(notebook=number):
                calls = []
                scope = run(number, recorder=calls)
                uids = [state["uid"] for state, _, _ in calls]
                self.assertEqual(len(set(uids)), 5)
                for state, _, _ in calls:
                    self.assertEqual(set(state), set(scope[judged]) | {"uid"})

    def test_structure_rebuilds_text_from_the_input_alone(self):
        calls = []
        one = run("06", inject={'pairs = [{"id": f"join_{index}"': "LINES[:] = ['只有一行。']"}, recorder=calls)
        self.assertEqual((len(calls), one["paragraphs"]), (0, ["只有一行。"]))
        self.assertIn("没有相邻行对", one["stdout"])
        calls = []
        fewer = run("06", inject={'pairs = [{"id": f"join_{index}"': "LINES.pop(0)"}, recorder=calls)
        self.assertEqual(len(calls), 1)
        self.assertEqual(fewer["paragraphs"], ["代码可以直接消费这些答案，每个问题都应当足够窄，让模型在一秒内完成判断。",
                                               "这是一个新的段落。"])


class LiveBranches(NoKey):
    def test_online_without_key_points_to_offline_folder(self):
        for number in NUMBERS:
            with self.subTest(notebook=number):
                with self.assertRaisesRegex(RuntimeError, "main/offline/04_实战指南/"):
                    run(number, variant="online", env={"TYPESAFE_API_KEY": ""})

    def test_errors_are_not_replaced_by_examples(self):
        for status in (401, 429, 500):
            with self.subTest(status=status):
                requests = []
                with self.assertRaises(TypeSafeAPIError):
                    run("09", skip=(PING,), transport=transport_with(status, requests))
                self.assertEqual(len(requests), 1)

    def test_every_notebook_consumes_responses_of_the_real_sdk(self):
        total = 0
        for number in NUMBERS:
            with self.subTest(notebook=number):
                requests = []
                scope = run(number, transport=transport_with(200, requests, generic_answers))
                self.assertGreater(len(requests), 1)
                total += len(requests)
                self.assertEqual(scope["TS"].real_calls, len(requests) - 1, "连通性检查不计入实验请求")
                self.assertEqual(scope["TS"].model, "sdk-contract-test")
                self.assertEqual(scope["TS"].input_tokens, len(requests) - 1)
                self.assertNotIn("离线示例", scope["stdout"].split("✅ API 连通正常", 1)[1])
                self.assertEqual(audit_of(scope)["mode"], "live")
        self.assertGreater(total, 100)


if __name__ == "__main__":
    unittest.main()
