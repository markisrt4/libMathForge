"""Exercise the released scheduler with deterministic workers and observer inputs."""

import json
import sys
import unittest
from contextlib import ExitStack, redirect_stdout
from importlib.metadata import version
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import comparative as subject


class ComparativeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            subject.platform_api()
        except RuntimeError as error:
            raise unittest.SkipTest(str(error)) from error

    def setUp(self):
        from forge_platform.performance import adapters, comparative
        from forge_platform.performance.benchmark import benchmark
        from forge_platform.performance.conditions import BenchmarkContext

        self.modules = [Path("portable/bench.so"), Path("dispatch/bench.so")]
        self.workers = []
        self.closed = []
        self.context = BenchmarkContext(1, (2,), (), None)
        stack = ExitStack()
        self.addCleanup(stack.close)

        def module(path, **kwargs):
            instance = Mock(info={"pid": 10 + len(self.workers),
                                  "native_identity": {"state": "partial", "fingerprint": ""}})
            instance.__enter__ = Mock(return_value=instance)
            instance.__exit__ = Mock(side_effect=lambda *_: self.closed.append(path))
            instance.size = 7
            instance.parity.return_value = True
            instance.select.return_value = {"backend": "highway", "isa": "NEON"} if self.workers else {
                "backend": "portable", "isa": "scalar"}
            instance.batch.side_effect = [
                {"native_elapsed_ns": n, "round_trip_elapsed_ns": n + 1, "overhead_ns": 1,
                 "processed_items": 21} for n in range(1, 20)
            ]
            self.workers.append(instance)
            return instance

        def measure(action, config, *, name, backend):
            self.assertEqual(config.categories, ("process",))
            self.assertEqual(config.units_per_run, 21)
            self.assertEqual(config.repetitions, 1)
            return benchmark(action, config, name=name, backend=Mock(),
                             clock=Mock(side_effect=[0, 1_000_000_000]))

        # Exercise the real callable warmup and measured paths without host sampling.
        engine = "forge_platform.performance.benchmark"
        stack.enter_context(patch(engine + "._environment", return_value=None))
        stack.enter_context(patch(engine + "._run", return_value=None))
        recorder = stack.enter_context(patch(engine + "._Recorder")).return_value
        recorder.previous = None
        recorder.report.return_value = None

        def evidence(directory):
            return {"profile": {"effective": directory.name, "compiler": "fixture",
                                "target": "Linux/aarch64", "configuration": "Release",
                                "compiler_target": "", "mathforge": "0.3.0",
                                "backend": "portable" if directory.name == "portable" else "highway"},
                    "commands": {"native.cpp": "c++"}}

        self.factory = stack.enter_context(patch.object(subject, "Worker", side_effect=module))
        stack.enter_context(patch.object(subject, "build_evidence", side_effect=evidence))
        stack.enter_context(patch.object(adapters, "_read", return_value="2-3"))
        stack.enter_context(patch.object(adapters, "observer_affinity", return_value=(2,)))
        self.capture = stack.enter_context(patch.object(adapters, "capture_context",
                                                        return_value=self.context))
        stack.enter_context(patch.object(comparative, "capture_context", return_value=self.context))
        self.sampler = stack.enter_context(patch.object(adapters, "benchmark", side_effect=measure))
        self.cooldown = stack.enter_context(patch.object(comparative.Cooldown, "wait", return_value=None))

    def compare(self, **kwargs):
        return subject.compare(self.modules, "scan", size=7, passes=3, warmups=1, **kwargs)

    def explicit(self, *, available=True, fallback=False):
        original = self.factory.side_effect
        path = Path("runtime-dispatch/bench.so")
        targets = ["scalar", "AVX2"]

        def module(path, **kwargs):
            client = original(path, **kwargs)
            target = targets[len(self.workers) - 1]
            client.info["scan_provenance"] = True
            client.info["targets"] = targets if available else ["scalar"]
            actual = subject.scan_request("scalar" if fallback else target)
            client.select.return_value = actual
            client.batch.side_effect = [{**sample, "actual": actual} for sample in client.batch.side_effect]
            return client

        self.factory.side_effect = module
        return subject.compare([path], "scan", targets=targets, size=7, passes=3,
                               warmups=1, repetitions=2)

    def test_explicit_interleaved_workers(self):
        report = self.explicit()
        summary = subject.summarize(json.loads(json.dumps(report)))
        self.assertEqual(summary["portable_baseline"], "scalar")
        self.assertEqual([a["worker"]["variant"] for a in report["attempts"]],
                         ["scalar", "AVX2", "AVX2", "scalar"])
        self.assertEqual(len(set(self.closed)), 1)
        self.assertEqual(len(self.closed), 2)
        for client, target in zip(self.workers, ("scalar", "AVX2"), strict=True):
            client.select.assert_called_once_with(target)
            client.batch.assert_called_with("scan", 3, scan_target=target)
            row = summary["variants"][target]
            self.assertEqual(row["requested"]["isa"], row["isa"])
            self.assertFalse(row["identity_eligible"])

    def test_cli_separates_evidence_from_summary(self):
        report = self.explicit()
        with TemporaryDirectory() as directory:
            path = Path(directory) / "full.json"
            argv = ["comparative.py", "bench.so", "--workload", "scan", "--size", "7",
                    "--targets", "scalar", "AVX2", "--output", str(path), "--summary-only"]
            with (patch.object(sys, "argv", argv), patch.object(subject, "compare", return_value=report),
                  redirect_stdout(StringIO()) as stream):
                self.assertEqual(subject.main(), 0)
            self.assertIn("attempts", json.loads(path.read_text()))
            brief = json.loads(stream.getvalue())
            self.assertNotIn("attempts", brief)
            self.assertEqual(brief["variants"]["AVX2"]["isa"], "AVX2")

    def test_unavailable_explicit_target(self):
        with self.assertRaisesRegex(ValueError, "Unavailable"):
            self.explicit(available=False)
        self.assertEqual(len(self.closed), 2)
        self.sampler.assert_not_called()

    def test_explicit_selection_fallback(self):
        with self.assertRaisesRegex(ValueError, "observed"):
            self.explicit(fallback=True)
        self.sampler.assert_not_called()

    def test_invalid_explicit_requests(self):
        for workload, targets in (("summary", ["scalar", "AVX2"]), ("scan", ["AVX2"]),
                                  ("scan", ["scalar", "scalar"]), ("scan", ["scalar", "SVE2"])):
            with self.subTest(targets=targets), self.assertRaises(ValueError):
                subject.compare(self.modules[:1], workload, targets=targets, size=7)
        self.factory.assert_not_called()

    def test_interleave_and_warmups(self):
        report = self.compare(repetitions=2)
        json.dumps(report, allow_nan=False)
        self.assertTrue(report["complete"])
        self.assertEqual(report["forge_platform"], version("forge-platform"))
        self.assertEqual(self.closed, [path.resolve() for path in reversed(self.modules)])
        variants = list(report["variants"].values())
        self.assertEqual([item["pid"] for item in variants], [10, 11])
        self.assertEqual(variants[1]["isa"], "NEON")
        self.assertEqual(variants[1]["native_identity"]["state"], "partial")
        self.assertTrue(all(not row["identity_eligible"] for row in report["summary"]["variants"].values()))
        self.assertIsNone(variants[1]["worker_placement"])
        rows = report["attempts"]
        self.assertEqual([Path(row["controller"]["variant"]).parent.name for row in rows],
                         ["portable", "dispatch", "dispatch", "portable"])
        self.assertEqual([row["worker"]["warmups"][0]["native_elapsed_ns"] for row in rows],
                         [1, 1, 3, 3])
        self.assertEqual([row["worker"]["measured"]["native_elapsed_ns"] for row in rows],
                         [2, 2, 4, 4])
        for worker in self.workers:
            worker.prepare.assert_called_once_with(7)
            self.assertEqual(worker.parity.call_count, 2)

    def test_rejected_measurement_and_retry(self):
        from dataclasses import replace

        changed = replace(self.context, affinity=(3,))
        self.capture.side_effect = [self.context, changed] + [self.context] * 4
        report = self.compare(repetitions=1, max_retries=1)
        self.assertTrue(report["complete"])
        self.assertEqual(report["retries_used"], 1)
        summary = subject.summarize(json.loads(json.dumps(report)))
        self.assertEqual(summary["variants"][summary["portable_baseline"]]["rejected"], 1)
        first, _, retry = report["attempts"]
        self.assertEqual(first["controller"]["reason"], "affinity_changed")
        self.assertEqual(first["worker"]["measured"]["native_elapsed_ns"], 2)
        self.assertEqual(retry["worker"]["measured"]["native_elapsed_ns"], 4)

    def test_cooldown_without_callback(self):
        self.cooldown.side_effect = ["cooldown_exhausted", None, None, None]
        report = self.compare(repetitions=2, cooldown_celsius=70, cooldown_seconds=0)
        self.assertFalse(report["complete"])
        self.assertIsNone(report["summary"])
        self.assertEqual(report["trial_counts"][str(self.modules[0].resolve())],
                         {"accepted": 1, "rejected": 1})
        self.assertIsNone(report["attempts"][0]["worker"])
        self.assertEqual(report["attempts"][-1]["worker"]["measured"]["native_elapsed_ns"], 2)

    def test_parity_rejection_and_partial_execution(self):
        def prepare(path, **kwargs):
            client = original(path, **kwargs)
            if len(self.workers) == 1:
                client.parity.side_effect = subject.RequestError("numerical mismatch")
            else:
                client.batch.side_effect = [TimeoutError("stalled")]
            return client

        original = self.factory.side_effect
        self.factory.side_effect = prepare
        report = self.compare(repetitions=2)
        self.assertFalse(report["complete"])
        mismatch, failure = report["attempts"]
        self.assertEqual(mismatch["controller"]["reason"], "numerical_mismatch")
        self.workers[0].batch.assert_not_called()
        self.assertEqual(failure["controller"]["reason"], "execution_failed")
        self.assertEqual(failure["worker"]["failure"]["phase"], "warmup")
        self.assertIsNone(failure["worker"]["measured"])

    def test_missing_invocation_is_not_assigned_to_another_trial(self):
        measure = self.sampler.side_effect

        def omit(action, config, **kwargs):
            return measure(lambda: None, config, **kwargs)

        self.sampler.side_effect = omit
        with self.assertRaisesRegex(RuntimeError, "Ambiguous measured invocation"):
            self.compare(repetitions=1)
        self.assertEqual(len(self.closed), 2)

    def test_partial_startup_releases_prior_worker(self):
        original = self.factory.side_effect

        def fail_second(path, **kwargs):
            if self.workers:
                raise OSError("cannot load module")
            return original(path, **kwargs)

        self.factory.side_effect = fail_second
        with self.assertRaises(OSError):
            self.compare()
        self.assertEqual(self.closed, [self.modules[0].resolve()])

    def test_unequal_work_aborts_comparison(self):
        original = self.factory.side_effect

        def wrong_size(path, **kwargs):
            client = original(path, **kwargs)
            client.batch.side_effect = [{"processed_items": 20}]
            return client

        self.factory.side_effect = wrong_size
        with self.assertRaisesRegex(RuntimeError, "Inconsistent native work units"):
            self.compare(repetitions=1)
        self.assertEqual(len(self.closed), 2)

    def test_failure_releases_all_workers(self):
        self.sampler.side_effect = RuntimeError("broken sampler")
        with self.assertRaisesRegex(RuntimeError, "broken sampler"):
            self.compare()
        self.assertEqual(len(self.closed), 2)

    def test_wrong_version_and_duplicate_module(self):
        with patch.object(subject, "version", return_value="0.4.1"):
            with self.assertRaisesRegex(RuntimeError, r"forge-platform==0\.4\.2"):
                self.compare()
        self.modules[1] = self.modules[0]
        with self.assertRaises(ValueError):
            self.compare()
        self.factory.assert_not_called()


if __name__ == "__main__":
    try:
        subject.platform_api()
    except RuntimeError as error:
        print(error)
        sys.exit(77)
    unittest.main()
