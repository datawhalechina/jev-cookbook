"""第六章评测框架的离线回归。

`06_模型评测/benchmark/llm_eval` 与 `06_模型评测/llm_eval/llm_eval` 是同一框架的两份
拷贝，这里用同一组用例分别加载两份代码，任何一份落后于另一份都会在这里暴露。
全部用例不访问网络：真实响应来自 tests/fixtures/jev_recorded_answers.json。
"""
import contextlib
import importlib
import importlib.util
import io
import json
import multiprocessing
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1]
CHAPTER = MAIN / "06_模型评测"
BENCHMARK = CHAPTER / "benchmark"
PACKAGES = {"benchmark": BENCHMARK / "llm_eval", "root": CHAPTER / "llm_eval" / "llm_eval"}
TASKS = BENCHMARK / "tasks"
TIERS = ("easy", "original", "hard")
FIXTURE = json.loads((MAIN / "tests" / "fixtures" / "jev_recorded_answers.json").read_text(encoding="utf-8"))
DATASET_HASH_PREFIX = "2df33ff03b9d4246"


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_package(name, package_dir):
    """Import one llm_eval copy under its own top-level name."""
    spec = importlib.util.spec_from_file_location(
        name, package_dir / "__init__.py", submodule_search_locations=[str(package_dir)])
    package = importlib.util.module_from_spec(spec)
    sys.modules[name] = package
    spec.loader.exec_module(package)
    return package


def part(key, module):
    """A submodule of the `key` copy of llm_eval, e.g. part("benchmark", "metrics")."""
    alias = f"llm_eval_{key}"
    if alias not in sys.modules:
        load_package(alias, PACKAGES[key])
    return importlib.import_module(f"{alias}.{module}")


_TASK_BANK = {}


def task_bank(key):
    """The 231 public tasks, converted the way scripts/prepare_public_tasks.py does."""
    if key not in _TASK_BANK:
        convert = _load_module(f"{key}_convert", BENCHMARK / "scripts" / "convert_jevbench.py").convert
        Task = part(key, "task").Task
        bank = {}
        for tier in TIERS:
            for line in (TASKS / f"{tier}.jsonl").read_text(encoding="utf-8").splitlines():
                if line.strip():
                    task = Task.from_dict(convert(json.loads(line)))
                    task.validate()
                    bank[task.id] = task
        _TASK_BANK[key] = bank
    return _TASK_BANK[key]


def scored_rows(key, adapter, tasks):
    """Run an adapter's answers through the scorer without touching runner or disk."""
    score = part(key, "scorer").score_distribution
    rows = []
    for task in tasks.values():
        response = adapter.call(task)
        rows.append({"task_id": task.id, "status": "ok", "cost_usd": 0.0, "latency_s": 0.01,
                     **score(response["probs"], task)})
    return rows


def _ledger_worker(package_dir, ledger_path, results):
    """Reserve a quarter of a $1 cap from one process; report what happened."""
    try:
        alias = f"llm_eval_worker_{os.getpid()}"
        load_package(alias, Path(package_dir))
        ledger = importlib.import_module(f"{alias}.ledger").Ledger(ledger_path, cap_usd=1.0)
        reservation = ledger.reserve(0.25)
        time.sleep(0.2)  # keep the worker alive so the others arrive while it still holds budget
        ledger.settle(reservation, 0.25)
        results.put("granted")
    except Exception as error:  # reported through the queue; the parent asserts on it
        results.put(f"{type(error).__name__}: {error}")


class BenchmarkContractTests(unittest.TestCase):
    """Run against both package copies."""

    maxDiff = None  # a worker process reports its failure through the queue; show all of it

    def test_shared_modules_are_identical_in_both_copies(self):
        for module in ("metrics.py", "scorer.py", "summarize.py", "runner.py", "ledger.py",
                       "compare.py", "task.py", "multi_runner.py", "multi_config.py", "cli.py",
                       os.path.join("adapters", "typesafe.py"), os.path.join("adapters", "base.py"),
                       os.path.join("adapters", "mock.py"), os.path.join("adapters", "openai_compat.py")):
            with self.subTest(module=module):
                first = (PACKAGES["benchmark"] / module).read_bytes()
                second = (PACKAGES["root"] / module).read_bytes()
                self.assertEqual(first, second, f"{module} 的两份拷贝不一致，需同步后再改")

    def test_reference_baselines_do_not_depend_on_the_model(self):
        for key in PACKAGES:
            with self.subTest(package=key):
                bank = task_bank(key)
                metrics = part(key, "metrics")
                mock = part(key, "adapters.mock")
                perfect = metrics.aggregate(scored_rows(key, mock.MockAdapter(latency_s=0), bank), bank)
                uniform = metrics.aggregate(
                    scored_rows(key, mock.MockAdapter(uniform=True, latency_s=0), bank), bank)
                # 换模型只改变模型一侧的数字。
                self.assertEqual((perfect["n_correct"], uniform["n_correct"]), (231, 74))
                self.assertEqual(perfect["accuracy"], 1.0)
                self.assertNotEqual(perfect["accuracy"], uniform["accuracy"])
                # 参照基线与题集之外的东西无关。
                self.assertEqual(perfect["reference_baselines"], uniform["reference_baselines"])
                self.assertEqual(perfect["majority_class_accuracy"], uniform["majority_class_accuracy"])
                self.assertAlmostEqual(perfect["majority_class_accuracy"], 62 / 231)
                baselines = perfect["reference_baselines"]
                self.assertEqual(baselines["n_tasks_with_expected"], 231)
                # 12 个 family 混有多套标签集：100 题的选项里没有该 family 的众数，
                # 所以这个频率不是可执行基线，也不是准确率下限。
                self.assertEqual(baselines["majority_mode_not_selectable"], 100)
                expected_random = sum(1 / len(t.labels) for t in bank.values()) / 231
                self.assertAlmostEqual(baselines["uniform_random_accuracy"], expected_random)
                # 缺答、未尝试都不改变参照：只保留前 30 行。
                partial = metrics.aggregate(scored_rows(key, mock.MockAdapter(latency_s=0), bank)[:30], bank)
                self.assertEqual(partial["reference_baselines"], baselines)
                self.assertEqual(partial["majority_class_accuracy"], perfect["majority_class_accuracy"])

    def test_constant_baseline_is_fitted_on_one_split_and_scored_on_another(self):
        for key in PACKAGES:
            with self.subTest(package=key):
                Task = part(key, "task").Task
                metrics = part(key, "metrics")
                tasks = {
                    t.id: t for t in [
                        # 校准集：同一 (family, 标签集) 组里 x 出现两次、y 一次 → 常量预测 x
                        Task("c1", "f", "choice", "", labels=["x", "y"], expected="x", split="calibration"),
                        Task("c2", "f", "choice", "", labels=["x", "y"], expected="x", split="calibration"),
                        Task("c3", "f", "choice", "", labels=["x", "y"], expected="y", split="calibration"),
                        # 校准集里的平票 → 取字典序最小的标签 x
                        Task("c4", "h", "choice", "", labels=["y", "x"], expected="y", split="calibration"),
                        Task("c5", "h", "choice", "", labels=["y", "x"], expected="x", split="calibration"),
                        # 测试集：f 组的常量在这里答错；g 组从未出现，没有预测；h 组答对
                        Task("t1", "f", "choice", "", labels=["x", "y"], expected="y", split="test"),
                        Task("t2", "g", "choice", "", labels=["p", "q"], expected="p", split="test"),
                        Task("t3", "h", "choice", "", labels=["y", "x"], expected="x", split="test"),
                    ]
                }
                held_out = metrics.constant_baseline(tasks, fit_splits={"calibration"}, eval_splits={"test"})
                self.assertEqual(held_out["fit"], ["calibration"])
                self.assertEqual(held_out["n_groups"], 2)
                self.assertEqual((held_out["n"], held_out["n_covered"]), (3, 2))
                self.assertEqual(held_out["coverage"], 2 / 3)
                self.assertEqual((held_out["correct"], held_out["accuracy_covered"]), (1, 0.5))
                self.assertAlmostEqual(held_out["accuracy_all"], 1 / 3)
                in_sample = metrics.constant_baseline(tasks)
                self.assertEqual(in_sample["fit"], "in_sample")
                self.assertEqual(in_sample["coverage"], 1.0)

    def test_axis_scores_and_composite_with_a_missing_axis(self):
        for key in PACKAGES:
            with self.subTest(package=key):
                metrics = part(key, "metrics")
                # 100 - 20·log10(秒 / 0.1)：10 秒是 60，不是 0。
                self.assertEqual([metrics.speed_score(s) for s in (0.1, 1, 10, 100)], [100.0, 80.0, 60.0, 40.0])
                # 已知零价得满分；未知价格没有分数。
                self.assertIsNone(metrics.cost_score(None))
                self.assertEqual(metrics.cost_score(0.0), 100.0)
                self.assertEqual([metrics.cost_score(c) for c in (0.001, 0.01, 0.1, 1)], [100.0, 70.0, 40.0, 10.0])
                self.assertAlmostEqual(metrics.geometric_mean([100, 80, 60, 100]), 83.236, places=2)
                self.assertIsNone(metrics.geometric_mean([100, 100, 100, None]))
                self.assertEqual(metrics.geometric_mean([100, 100, 100, 0]), 0.0)
                base = dict(accuracy=0.9, n_scorable=231, label_set_size_max=5, ece=0.05, p50_s=0.5,
                            n_tasks=231)
                priced = metrics.jevbench_score(cost_usd_total=0.0, **base)
                self.assertEqual(priced["axes"]["cost"], 100.0)
                self.assertIsNotNone(priced["score"])
                self.assertEqual(priced["axes_missing"], [])
                unpriced = metrics.jevbench_score(cost_usd_total=None, **base)
                self.assertIsNone(unpriced["score"], "缺轴时不合成，避免把未知当成免费或零分")
                self.assertEqual(unpriced["axes_missing"], ["cost"])
                self.assertIsNotNone(unpriced["axes"]["intelligence"], "可得的轴仍保留供诊断")
                self.assertEqual(unpriced["basis"], "teaching_simplification_reference_v1.3.0")

    def test_coverage_separates_scored_valid_and_planned(self):
        for key in PACKAGES:
            with self.subTest(package=key):
                Task = part(key, "task").Task
                metrics = part(key, "metrics")
                score = part(key, "scorer").score_distribution
                export = part(key, "summarize").public_export
                tasks = [
                    Task("t1", "f", "choice", "", labels=["a", "b"], expected="a", topic="T"),
                    Task("t2", "f", "choice", "", labels=["a", "b"], expected="b", topic="T"),
                    Task("t3", "f", "choice", "", labels=["a", "b"], expected="a", topic="T"),
                    Task("t4", "f", "choice", "", labels=["a", "b"], expected="b", topic="U"),
                    Task("t5", "f", "choice", "", labels=["a", "b"], expected=None, topic="T"),
                ]
                by_id = {t.id: t for t in tasks}
                rows = [
                    {"task_id": "t1", "status": "ok", "valid": True, **score({"a": 0.9, "b": 0.1}, tasks[0])},
                    {"task_id": "t2", "status": "ok", "valid": True, **score({"a": 0.2, "b": 0.8}, tasks[1])},
                    {"task_id": "t3", "status": "invalid", "valid": False, **score({}, tasks[2])},
                    {"task_id": "t4", "status": "unattempted"},
                    {"task_id": "t5", "status": "ok", "valid": True, **score({"a": 0.5, "b": 0.5}, tasks[4])},
                ]
                summary = metrics.aggregate(rows, by_id)
                # 条件准确率只看可评分的回答。
                self.assertEqual((summary["n_scorable"], summary["n_correct"], summary["accuracy"]), (2, 2, 1.0))
                # 全题正确产出以冻结题集里有金标的 4 题为分母。
                self.assertEqual(summary["all_task_accuracy"], 0.5)
                self.assertEqual(summary["n_scorable_planned"], 4)
                self.assertEqual((summary["n_valid"], summary["n_tasks"], summary["valid_coverage"]), (3, 5, 0.6))
                self.assertEqual(summary["n_unattempted"], 1)
                self.assertEqual(summary["n_unscorable_expected_none"], 1)
                self.assertEqual(summary["per_family"]["f"]["all_task_accuracy"], 0.5)
                public = export(rows, tasks)
                topic = public["per_topic"]["T"]
                self.assertEqual((topic["n"], topic["correct"], topic["n_tasks"]), (2, 2, 3))
                self.assertEqual(topic["accuracy"], 1.0)
                self.assertAlmostEqual(topic["all_task_accuracy"], 2 / 3)

    def test_cost_distinguishes_unknown_from_known_zero(self):
        for key in PACKAGES:
            with self.subTest(package=key):
                metrics = part(key, "metrics")
                Task = part(key, "task").Task
                tasks = {f"t{i}": Task(f"t{i}", "f", "choice", "", labels=["a", "b"], expected="a")
                         for i in range(3)}
                row = {"task_id": "t0", "status": "ok", "valid": True, "correct_value": True}
                free = metrics.aggregate([{**row, "task_id": f"t{i}", "cost_usd": 0.0} for i in range(3)], tasks)
                self.assertEqual(free["cost_usd_total"], 0.0)
                self.assertTrue(free["cost_usd_complete"])
                self.assertEqual(free["cost_unknown_rows"], 0)
                unpriced = metrics.aggregate([{**row, "task_id": f"t{i}", "cost_usd": None} for i in range(3)], tasks)
                self.assertIsNone(unpriced["cost_usd_total"])
                self.assertFalse(unpriced["cost_usd_complete"])
                self.assertEqual(unpriced["cost_unknown_rows"], 3)
                mixed = metrics.aggregate(
                    [{**row, "cost_usd": 0.5}, {**row, "task_id": "t1"}, {**row, "task_id": "t2", "status": "unattempted"}],
                    tasks)
                self.assertEqual((mixed["cost_usd_total"], mixed["cost_unknown_rows"]), (0.5, 1))
                self.assertFalse(mixed["cost_usd_complete"])
                # 总额漏了行，就不能当 Cost 轴用：轴记为未知，综合分不合成。
                export = part(key, "summarize").public_export(
                    [{**row, "cost_usd": 0.5, "latency_s": 0.5}, {**row, "task_id": "t1", "latency_s": 0.5}],
                    list(tasks.values()))
                self.assertEqual(export["cost_usd_total"], 0.5)
                self.assertEqual(export["jevbench_score"]["axes"]["cost"], None)
                self.assertIn("cost", export["jevbench_score"]["axes_missing"])
                self.assertIsNone(export["jevbench_score"]["score"])

    def test_latency_ignores_failed_requests(self):
        for key in PACKAGES:
            with self.subTest(package=key):
                metrics = part(key, "metrics")
                Task = part(key, "task").Task
                tasks = {"t1": Task("t1", "f", "choice", "", labels=["a", "b"], expected="a"),
                         "t2": Task("t2", "f", "choice", "", labels=["a", "b"], expected="a")}
                answered = {"task_id": "t1", "status": "ok", "valid": True, "latency_s": 0.8,
                            "correct_value": True}
                refused = {"task_id": "t2", "status": "error", "latency_s": 0.0003}
                summary = metrics.aggregate([answered, refused], tasks)
                self.assertEqual((summary["p50_s"], summary["p95_s"]), (0.8, 0.8))
                only_errors = metrics.aggregate([refused], tasks)
                self.assertIsNone(only_errors["p50_s"], "连接被拒的耗时不是模型延迟")

    def test_runner_error_rows_carry_the_settled_cost(self):
        for key in PACKAGES:
            with self.subTest(package=key):
                runner = part(key, "runner")

                class Refusing:
                    def call(self, task, _error=part(key, "adapters.base").AdapterError):
                        raise _error("refused", code=500)

                tasks = list(task_bank(key).values())[:2]
                with tempfile.TemporaryDirectory() as workdir, contextlib.redirect_stdout(io.StringIO()):
                    rows = runner.run(tasks=tasks, adapter=Refusing(), ledger_path=os.path.join(workdir, "a.jsonl"),
                                      cap_usd=1.0, out_path=os.path.join(workdir, "a.results.jsonl"), raw_dir=None,
                                      price_in_per_m=1.0, price_out_per_m=0.0)
                    unpriced = runner.run(tasks=tasks, adapter=Refusing(), ledger_path=os.path.join(workdir, "b.jsonl"),
                                          cap_usd=1.0, out_path=os.path.join(workdir, "b.results.jsonl"), raw_dir=None,
                                          price_in_per_m=None, price_out_per_m=None)
                # 账本把失败的请求按 $0 结算，记录与它一致；没有价格的路由仍然是未知。
                self.assertEqual([r["cost_usd"] for r in rows], [0.0, 0.0])
                self.assertEqual([r["cost_usd"] for r in unpriced], [None, None])
                self.assertTrue(all(r["status"] == "error" for r in rows + unpriced))

    def test_runner_records_unknown_cost_only_for_unpriced_routes(self):
        for key in PACKAGES:
            with self.subTest(package=key):
                runner = part(key, "runner")
                mock = part(key, "adapters.mock")
                tasks = list(task_bank(key).values())[:4]
                with tempfile.TemporaryDirectory() as workdir:
                    def run(price_in, price_out, tag):
                        rows = runner.run(
                            tasks=tasks, adapter=mock.MockAdapter(latency_s=0),
                            ledger_path=os.path.join(workdir, f"{tag}.ledger.jsonl"), cap_usd=1.0,
                            out_path=os.path.join(workdir, f"{tag}.results.jsonl"), raw_dir=None,
                            price_in_per_m=price_in, price_out_per_m=price_out)
                        return [r["cost_usd"] for r in rows], runner.Ledger(
                            os.path.join(workdir, f"{tag}.ledger.jsonl")).charged
                    with contextlib.redirect_stdout(io.StringIO()):
                        unpriced, unpriced_charge = run(None, None, "unpriced")
                        self_hosted, self_hosted_charge = run(0.0, 0.0, "self_hosted")
                        metered, metered_charge = run(1.0, 0.0, "metered")
                self.assertEqual(unpriced, [None] * 4, "没有公开价格时成本未知，不是 0")
                self.assertEqual(unpriced_charge, 0.0)
                self.assertEqual(self_hosted, [0.0] * 4, "自托管是已知的零价")
                self.assertEqual(self_hosted_charge, 0.0)
                self.assertEqual(metered, [0.0001] * 4)
                self.assertAlmostEqual(metered_charge, 0.0004)

    def test_reservation_follows_the_request_size(self):
        """固定按 2000 token 预留时，第一道长条款题（计费 4303 token）就让账本停机。"""
        for key in PACKAGES:
            with self.subTest(package=key):
                runner = part(key, "runner")
                bank = task_bank(key)
                tasks = list(bank.values())[:3]

                class Metered:
                    """每次请求按 `billed` 计费；只有给了 `bound` 才说得出自己请求的上界。"""

                    def __init__(self, billed, bound=None):
                        self.billed, self.bound = billed, bound

                    def worst_case_tokens(self, task):
                        return self.bound, None

                    def call(self, task):
                        return {"probs": {str(lab): 1.0 / len(task.labels) for lab in task.labels},
                                "source": "native", "model": "metered",
                                "usage": {"prompt_tokens": self.billed, "completion_tokens": 0}}

                def run(adapter):
                    with tempfile.TemporaryDirectory() as workdir:
                        with contextlib.redirect_stdout(io.StringIO()):
                            rows = runner.run(
                                tasks=tasks, adapter=adapter, ledger_path=os.path.join(workdir, "ledger.jsonl"),
                                cap_usd=1.0, out_path=os.path.join(workdir, "results.jsonl"), raw_dir=None,
                                price_in_per_m=1.0, price_out_per_m=0.0)
                        return rows, runner.Ledger(os.path.join(workdir, "ledger.jsonl")).charged

                sized, sized_charge = run(Metered(4303, bound=9000))
                guessed, _ = run(Metered(4303))
                self.assertEqual([r["status"] for r in sized], ["ok"] * 3, "预留额覆盖计费时不应停机")
                self.assertAlmostEqual(sized_charge, 3 * 0.004303)
                self.assertEqual([r["status"] for r in guessed][0], "ok")
                self.assertEqual({r["status"] for r in guessed[1:]}, {"unattempted"})
                self.assertEqual({r["stop_reason"] for r in guessed[1:]}, {"settlement_exceeded_reservation"})

                # 两个适配器都按将要发出的请求给出上界；配置的上限只是下限。
                typesafe = part(key, "adapters.typesafe").TypesafeAdapter(key="recorded")
                compat = part(key, "adapters.openai_compat").OpenAICompatAdapter(base_url="http://x", model="m")
                by_size = sorted(bank.values(), key=lambda task: len(json.dumps(task.state)))
                short, long = by_size[0], by_size[-1]
                for adapter in (typesafe, compat):
                    self.assertGreater(adapter.worst_case_tokens(long)[0], adapter.worst_case_tokens(short)[0])
                self.assertEqual(compat.worst_case_tokens(short)[1], 256, "请求自带的 max_tokens")
                self.assertEqual(runner._worst_case_tokens(compat, short, 2000, 200)[1], 256)
                # 归档的 6 次计费都落在上界之内。
                for task_id, answer in FIXTURE["answers"].items():
                    self.assertLessEqual(answer["input_tokens"], typesafe.worst_case_tokens(bank[task_id])[0],
                                         task_id)

    def test_stopped_run_resumes_with_the_unattempted_tasks(self):
        """停止后留下的「未尝试」行是占位，不是结果：重跑时只补发这些题。"""
        for key in PACKAGES:
            with self.subTest(package=key):
                runner = part(key, "runner")
                multi = part(key, "multi_runner")
                error_type = part(key, "adapters.base").AdapterError
                tasks = list(task_bank(key).values())[:6]
                sent = []

                def answer(task, model):
                    return {"probs": {str(lab): 1.0 / len(task.labels) for lab in task.labels},
                            "source": "native", "model": model, "usage": {}}

                class FakeAdapter:
                    def __init__(self, model_name, fail_at=None):
                        self.model = model_name
                        self.fail_at = fail_at

                    def call(self, task):
                        sent.append(task.id)
                        if self.fail_at is not None and len(sent) == self.fail_at:
                            raise error_type("unauthorized", fatal=True, code=401)
                        return answer(task, self.model)

                with tempfile.TemporaryDirectory() as workdir:
                    def run(adapter, task_list=tasks):
                        with contextlib.redirect_stdout(io.StringIO()):
                            return runner.run(
                                tasks=task_list, adapter=adapter, ledger_path=os.path.join(workdir, "ledger.jsonl"),
                                cap_usd=1.0, out_path=os.path.join(workdir, "results.jsonl"), raw_dir=None,
                                price_in_per_m=None, price_out_per_m=None)

                    first = run(FakeAdapter("same-model", fail_at=3))
                    self.assertEqual([r["status"] for r in first],
                                     ["ok", "ok", "error", "unattempted", "unattempted", "unattempted"])
                    self.assertFalse(multi._already_done(workdir, {t.id for t in tasks}))
                    sent.clear()
                    second = run(FakeAdapter("same-model"))
                    self.assertTrue(multi._already_done(workdir, {t.id for t in tasks}))
                    # 更改模型名或题集指纹时必须拒绝静默续跑或跳过。
                    with self.assertRaisesRegex(ValueError, "model"):
                        run(FakeAdapter("different-model"))
                    self.assertFalse(multi._already_done(
                        workdir, {t.id for t in tasks}, expected_meta={"model": "different-model"}
                    ))
                    other_tasks = list(task_bank(key).values())[:5]
                    with self.assertRaisesRegex(ValueError, "dataset_hash"):
                        run(FakeAdapter("same-model"), task_list=other_tasks)
                    self.assertFalse(multi._already_done(
                        workdir, {t.id for t in other_tasks},
                        expected_meta={"dataset_hash": part(key, "task").dataset_hash(other_tasks)},
                    ))
                self.assertEqual(sent, [t.id for t in tasks[3:]], "只补发未尝试的题，已完成的题不重发")
                self.assertEqual([r["status"] for r in second], ["ok", "ok", "error", "ok", "ok", "ok"])
                self.assertEqual(len({r["task_id"] for r in second}), 6, "每题只留一行")

    def test_jev_pricing_resolver_handles_model_date_and_regional_endpoint(self):
        from datetime import datetime, timezone
        for key in PACKAGES:
            with self.subTest(package=key):
                ts = part(key, "adapters.typesafe")
                before = datetime(2026, 12, 25, 0, 0, tzinfo=timezone.utc)
                after = datetime(2027, 1, 1, 0, 0, tzinfo=timezone.utc)
                self.assertEqual(ts.resolve_jev_price_in_per_m("jev-1.14.0", at_utc=before), 0.042)
                self.assertEqual(ts.resolve_jev_price_in_per_m("jev-1.16.0", at_utc=before), 0.021)
                self.assertEqual(ts.resolve_jev_price_in_per_m("jev-1.16.0", at_utc=after), 0.042)
                self.assertEqual(
                    ts.resolve_jev_price_in_per_m("jev-1.16.0", "https://api.us.typesafe.ai", at_utc=before),
                    0.0231,
                )

    def test_adapter_sends_the_rubric_the_task_was_authored_with(self):
        for key in PACKAGES:
            with self.subTest(package=key):
                adapter = part(key, "adapters.typesafe")
                Task = part(key, "task").Task
                for task in task_bank(key).values():
                    question = adapter._build_request(task, "jev-latest")["questions"]["q"]
                    self.assertEqual(question["instructions"], task.instructions)
                    if task.question_type == "score":
                        self.assertEqual(question["criteria"], list(task.criteria), task.id)
                    elif task.question_type == "noul":
                        self.assertEqual(question["criteria"], {"true": task.criteria["true"],
                                                                "false": task.criteria["false"]}, task.id)
                    else:
                        self.assertEqual(set(question["criteria"]), set(map(str, task.labels)), task.id)
                rubric = ["low", "high"]
                with self.assertRaises(adapter.AdapterError):
                    adapter._build_request(
                        Task("s", "f", "score", "", labels=["0", "1", "2"], expected="1", criteria=rubric),
                        "jev-latest")
                bare = adapter._build_request(
                    Task("s", "f", "score", "", labels=["0", "1"], expected="1", criteria=None), "jev-latest")
                self.assertEqual(bare["questions"]["q"]["criteria"], ["0", "1"])

    def test_recorded_answers_are_passed_through_unchanged(self):
        for key in PACKAGES:
            with self.subTest(package=key):
                adapter = part(key, "adapters.typesafe")
                scorer = part(key, "scorer")
                bank = task_bank(key)
                for task_id, record in FIXTURE["answers"].items():
                    task = bank[task_id]
                    labels = [str(x) for x in task.labels]
                    probs = adapter._answer_to_probs(record["raw_answer"], labels)
                    if record["raw_answer"]["type"] == "noul":
                        self.assertAlmostEqual(probs["yes"], record["raw_answer"]["noul"])
                    else:
                        self.assertEqual(probs, {str(k): float(v) for k, v in
                                                 record["raw_answer"]["probabilities"].items()}, task_id)
                    self.assertTrue(scorer.score_distribution(probs, task)["valid"], task_id)
                # 这两题的金标不在服务端分布的最大项上。旧适配器围绕 score 重建三角形分布，
                # 把它们判对并让正确数从 201 变成 203；原生分布必须原样进入判分。
                verdicts = {tid: scorer.score_distribution(
                    adapter._answer_to_probs(FIXTURE["answers"][tid]["raw_answer"],
                                             [str(x) for x in bank[tid].labels]), bank[tid])["correct_value"]
                    for tid in ("hard-opus-a-temporal_numeric-12", "hard-opus-b-multi_hop-05")}
                self.assertEqual(verdicts, {"hard-opus-a-temporal_numeric-12": False,
                                            "hard-opus-b-multi_hop-05": False})

    def test_missing_distribution_is_recorded_as_invalid_not_synthesized(self):
        for key in PACKAGES:
            with self.subTest(package=key):
                adapter = part(key, "adapters.typesafe")
                scorer = part(key, "scorer")
                Task = part(key, "task").Task
                for answer in ({"type": "choice", "choice": "a"}, {"type": "score", "score": 1.4},
                               {"type": "choice", "choice": "a", "probabilities": {"a": 0.6}},
                               {"type": "choice", "choice": "a", "probabilities": {"a": 0.6, "b": 0.4, "c": 0.0}},
                               {"type": "noul"}):
                    self.assertEqual(adapter._answer_to_probs(answer, ["a", "b"]), {})
                task = Task("t", "f", "choice", "", labels=["a", "b"], expected="a")
                client = adapter.TypesafeAdapter(key="local-test-placeholder")
                client._post = lambda url, body: (200, {"model": "jev-test", "answers": {"q": {"type": "choice", "choice": "a"}},
                                                       "usage": {"input_tokens": 10, "output_tokens": 0}}, 0.1)
                response = client.call(task)
                self.assertEqual(response["probs"], {})
                self.assertIn("nothing synthesized", response["adapter_note"])
                self.assertFalse(scorer.score_distribution(response["probs"], task)["valid"])

    def test_ledger_lock_holds_across_processes(self):
        for key, folder in PACKAGES.items():
            with self.subTest(package=key):
                with tempfile.TemporaryDirectory() as workdir:
                    ledger_path = os.path.join(workdir, "ledger.jsonl")
                    context = multiprocessing.get_context("spawn")
                    queue = context.Queue()
                    workers = [context.Process(target=_ledger_worker, args=(str(folder), ledger_path, queue))
                               for _ in range(6)]
                    for worker in workers:
                        worker.start()
                    outcomes = sorted(queue.get(timeout=120) for _ in workers)
                    for worker in workers:
                        worker.join(timeout=60)
                    # 上限 $1、每次预留 $0.25：锁生效时恰好 4 个进程拿到额度，其余被预算拒绝。
                    self.assertEqual(outcomes.count("granted"), 4, outcomes)
                    self.assertEqual(len(outcomes), 6)
                    self.assertTrue(all(o.startswith("BudgetExceeded: shared budget exhausted") for o in outcomes
                                        if o != "granted"), outcomes)
                    rows = [json.loads(line) for line in Path(ledger_path).read_text(encoding="utf-8").splitlines()
                            if line.strip()]
                    reserves = [r for r in rows if r["event"] == "reserve"]
                    self.assertEqual(len(reserves), 4)
                    self.assertEqual(len({r["reservation_id"] for r in reserves}), 4)
                    self.assertEqual(sum(r["event"] == "cap" for r in rows), 1, "cap 只应写入一次")

    def test_task_bank_prepares_231_unique_tasks(self):
        prepare = _load_module("prepare_public_tasks_test", BENCHMARK / "scripts" / "prepare_public_tasks.py")
        with tempfile.TemporaryDirectory() as workdir:
            for tier in TIERS:
                (Path(workdir) / f"{tier}.jsonl").write_bytes((TASKS / f"{tier}.jsonl").read_bytes())
            merged = Path(workdir) / "public_all.jsonl"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(prepare.main(["--tasks-dir", workdir]), 0)
                self.assertEqual(prepare.main(["--tasks-dir", workdir, "--check"]), 0)
            tasks = prepare.load_tasks(str(merged))
            ids = [t.id for t in tasks]
            self.assertEqual((len(tasks), len(set(ids))), (231, 231))
            self.assertTrue(prepare.dataset_hash(tasks).startswith(DATASET_HASH_PREFIX))
            merged.write_text(merged.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(prepare.main(["--tasks-dir", workdir, "--check"]), 1)


if __name__ == "__main__":
    unittest.main()
