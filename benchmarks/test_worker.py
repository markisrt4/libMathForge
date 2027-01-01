"""Protocol tests with a stand-in ABI and lifecycle tests with the built module."""

import json
import math
import os
import signal
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import qualify_normalization as campaign
import worker
import worker_client
from precision import (EXPONENTS, FORMATS, HYBRIDS, NORMALIZATIONS, NORMS, RANGES, SHAPES,
                       Experiment, hybrid_counts, variants)
from run import GEOMETRIC, MAX_PASSES, MAX_SIZE, WORKLOADS, load_module
from worker_client import Worker, WorkerError

MODULE = None


class ProtocolTest(unittest.TestCase):
    def setUp(self):
        self.session = worker.Session()
        self.native = Mock()
        self.native.mf_identity.return_value = b""
        self.native.mf_targets.return_value = b"NEON SVE2"
        self.native.mf_isa.return_value = b"NEON"
        self.native.mf_backend.return_value = b"highway"
        self.loader = patch.object(worker, "load_module", return_value=self.native)
        self.loader.start()
        self.addCleanup(self.loader.stop)

    def send(self, op, **args):
        request = {"version": 1, "id": 17, "op": op, "args": args}
        response = worker.reply(self.session, json.dumps(request).encode())
        self.assertEqual((response["version"], response["id"]), (1, 17))
        return response

    def ready(self):
        self.assertIn("result", self.send("initialize", module="test.so"))
        self.assertIn("result", self.send("prepare", size=17))
        self.assertIn("result", self.send("parity"))

    def rejected_batch(self):
        self.assertIn("error", self.send("batch", workload="scan", passes=1))
        self.native.mf_batch.assert_not_called()

    def test_workload_indices_and_units(self):
        names = ("scan", "summary", "rotation", "covariance", "mercator", "quaternion_compose",
                 "slerp_general", "slerp_near_parallel", "covariance_rotation", "frame_transform",
                 "segment_distance", "geodetic_to_ecef", "ecef_to_geodetic")
        self.assertEqual(WORKLOADS, names)
        self.ready()
        for index, name in enumerate(names):
            with self.subTest(workload=name):
                reply = self.send("batch", workload=name, passes=3)
                self.native.mf_batch.assert_called_with(index, 3)
                self.assertEqual(reply["result"]["processed_items"], 51)

    def test_initialization_reads_loaded_identity(self):
        fields = {"state": "complete", "fingerprint": "worker", "compiler": "Clang",
                  "compiler_version": "21", "profile": "runtime-dispatch", "highway_version": "1.4"}
        self.native.mf_identity.side_effect = lambda field: fields[field.decode()].encode()
        reply = self.send("initialize", module="test.so")
        self.assertEqual(reply["result"]["native_identity"], fields)

    def test_legacy_module_remains_usable(self):
        del self.native.mf_identity
        reply = self.send("initialize", module="test.so")
        self.assertEqual(reply["result"]["native_identity"]["state"], "unavailable")

    def test_large_identity_preserves_protocol(self):
        fields = {b"fingerprint": b"x" * worker.LIMIT, b"compiler": b"GNU"}
        self.native.mf_identity.side_effect = lambda field: fields.get(field, b"")
        reply = self.send("initialize", module="test.so")
        self.assertEqual(reply["result"]["native_identity"]["state"], "unavailable")
        self.assertEqual(reply["result"]["native_identity"]["compiler"], "GNU")

    def test_invalid_frames_and_version(self):
        for line in (b"{", b"[]", b"\xff", b'{"version":2,"id":1,"op":"reset","args":{}}',
                     b'{"version":true,"id":1,"op":"initialize","args":{"module":"x"}}',
                     b'{"version":1,"id":true,"op":"reset","args":{}}'):
            self.assertIn("error", worker.reply(self.session, line))
        self.assertIsNone(self.session.module)
        self.assertIn("error", self.send("prepare", size=7))
        self.ready()
        self.assertIn("error", self.send("initialize", module="other.so"))
        self.assertIn("error", self.send("unknown"))
        self.assertIn("error", self.send("shutdown", extra=True))
        self.assertIn("result", self.send("shutdown"))
        self.rejected_batch()

    def test_failure_invalidates_parity(self):
        self.ready()
        self.native.mf_parity.return_value = False
        self.assertIn("error", self.send("parity"))
        self.rejected_batch()
        self.native.mf_parity.return_value = True
        self.send("parity")
        self.native.mf_prepare.return_value = False
        self.assertIn("error", self.send("prepare", size=8))
        self.assertIn("error", self.send("parity"))
        self.rejected_batch()

    def test_target_change_and_mismatch(self):
        self.ready()
        selected = self.send("select", target="NEON")
        self.assertEqual(selected["result"]["isa"], "NEON")
        self.rejected_batch()
        self.send("parity")
        self.assertIn("error", self.send("select", target="SVE2"))
        self.rejected_batch()
        self.native.mf_select.assert_called_with(b"")

    def test_explicit_batch_observes_execution_after_selection(self):
        self.ready()
        self.native.mf_isa.return_value = b"AVX2"
        self.send("select", target="AVX2")
        self.send("parity")
        args = {"workload": "scan", "passes": 1, "scan_target": "AVX2"}
        self.assertIn("error", self.send("batch", **{**args, "scan_target": "scalar"}))
        self.assertIn("error", self.send("batch", **{**args, "workload": "summary"}))
        self.native.mf_batch.assert_not_called()
        self.native.mf_last_backend.return_value = b"portable"
        self.native.mf_last_isa.return_value = b"scalar"
        self.assertEqual(self.send("batch", **args)["error"], "unexpected scan fallback")
        self.native.mf_batch.reset_mock()
        self.rejected_batch()

    def test_invocation_and_round_trip_boundaries(self):
        events = []

        def exchange(line):
            events.append("request")
            response = worker.reply(self.session, line)
            events.append("reply")
            return json.loads(json.dumps(response))

        def tick():
            events.append("clock")
            return len(events) * 10

        self.native.mf_batch.side_effect = lambda *_: events.append("invoke") or True
        process = Mock(pid=os.getpid(), returncode=0)
        with (patch.object(worker_client.subprocess, "Popen", return_value=process),
              patch.object(Worker, "_exchange", side_effect=exchange),
              patch.object(worker, "monotonic_ns", side_effect=tick),
              patch.object(worker_client, "monotonic_ns", side_effect=tick),
              Worker("fake.so") as client):
            client.prepare(17)
            client.select("NEON")
            client.parity()
            self.assertNotIn("clock", events)
            events.clear()
            evidence = client.batch("scan", 3)
            self.assertEqual(events, ["clock", "request", "clock", "invoke", "clock",
                                      "reply", "clock"])
            self.assertEqual(evidence, {"native_elapsed_ns": 20, "round_trip_elapsed_ns": 60,
                                        "overhead_ns": 40, "processed_items": 51})
            client.prepare(7)
            client.parity()
            with (patch.object(worker, "monotonic_ns", side_effect=[50, 60]),
                  patch.object(worker_client, "monotonic_ns", side_effect=[100, 110])):
                equal = client.batch("summary", 2)
            self.assertEqual(equal["processed_items"], 14)
            self.assertEqual(equal["overhead_ns"], 0)

    def test_invalid_elapsed_requires_new_parity(self):
        self.ready()
        for end in (10, 9):
            with self.subTest(end=end), patch.object(worker, "monotonic_ns", side_effect=[10, end]):
                response = self.send("batch", workload="scan", passes=1)
                self.assertEqual(response["error"], "invalid native duration")
                self.native.mf_batch.reset_mock()
                self.rejected_batch()
                self.send("parity")

    def test_invalid_timing_replies_retire_worker(self):
        good = {"native_elapsed_ns": 10, "processed_items": 34}
        for payload, duration in [
            ({}, 10), (good, 0), (good, -1), (good, 9),
            *[({**good, "native_elapsed_ns": value}, 10)
              for value in (0, -1, True, 1.5, "1", None, float("nan"), float("inf"))],
            *[({**good, "processed_items": value}, 10)
              for value in (0, -1, True, 34.0, 33, None)],
        ]:
            replies = [
                {"version": 1, "id": 1, "result": {"pid": os.getpid()}},
                {"version": 1, "id": 2, "result": {"size": 17}},
                {"version": 1, "id": 3, "result": {"parity": True}},
                {"version": 1, "id": 4, "result": payload},
            ]
            process = Mock(pid=os.getpid(), returncode=0)
            with (self.subTest(payload=payload, duration=duration),
                  patch.object(worker_client.subprocess, "Popen", return_value=process),
                  patch.object(Worker, "_exchange", side_effect=replies),
                  patch.object(worker_client, "monotonic_ns", side_effect=[0, duration]),
                  Worker("fake.so") as client):
                client.prepare(17)
                client.parity()
                with self.assertRaisesRegex(WorkerError, "timing evidence"):
                    client.batch("scan", 2)
                self.assertEqual(client.channel.fileno(), -1)

    def test_ranges_and_native_batch_failure(self):
        self.ready()
        for passes in (False, 0, 1.5, MAX_PASSES + 1):
            self.assertIn("error", self.send("batch", workload="scan", passes=passes))
        self.assertIn("error", self.send("batch", workload="missing", passes=1))
        self.native.mf_batch.assert_not_called()
        self.native.mf_batch.return_value = False
        self.assertIn("error", self.send("batch", workload="scan", passes=1))
        self.native.mf_batch.assert_called_once_with(WORKLOADS.index("scan"), 1)
        self.native.mf_batch.reset_mock()
        self.rejected_batch()
        for size in (True, 0, -1, MAX_SIZE + 1):
            self.assertIn("error", self.send("prepare", size=size))
        self.native.mf_prepare.assert_called_once_with(17)


class LifecycleTest(unittest.TestCase):
    def setUp(self):
        if MODULE is None:
            self.skipTest("pass the built mathforge_bench module for lifecycle tests")

    def test_explicit_portable_execution(self):
        with Worker(MODULE) as client:
            client.prepare(17)
            expected = {"backend": "portable", "isa": "scalar"}
            self.assertIn("scalar", client.info["targets"])
            self.assertEqual(client.select("scalar"), expected)
            self.assertTrue(client.parity())
            self.assertEqual(client.batch("scan", 2, scan_target="scalar")["actual"], expected)

    def test_normalization_campaign(self):
        module = load_module(MODULE)
        with self.assertRaises(ValueError):
            campaign.qualify(module, 811, 0)
        report = campaign.qualify(module, 811, 6)
        self.assertEqual(report, json.loads(json.dumps(report, allow_nan=False)))
        self.assertEqual(len(report["results"]), 2*2*len(campaign.DOMAINS))
        for row in report["results"]:
            width = SHAPES[row["workload"]][0]
            fmt = FORMATS[row["format"]]
            inputs = campaign.generate(report["seed"], row["domain"], fmt, width, 6)
            self.assertEqual(set(row["methods"]), {"robust", "scaled", "guarded", *HYBRIDS})
            for metrics in row["methods"].values():
                self.assertEqual(metrics["components"], 6*width)
                if row["domain"] == "ordinary":
                    self.assertEqual(metrics["nonfinite"], 0)
                worst = metrics["worst"]
                if worst is not None:
                    self.assertEqual(worst["ulp"], metrics["max_ulp"])
                    self.assertEqual(worst["input_bits"],
                                     campaign.row_bits(inputs, width*worst["row"], width))

    def test_batch_clocks_and_chunked_evidence(self):
        from importlib.util import find_spec
        if find_spec("numpy") is None:
            self.skipTest("Batch adapters require NumPy")
        import batch_normalization as batches

        config = {"format": "fp64", "allocation": "preallocated", "seed": 42}
        name = "range_quaternion"
        size = 513
        group = batches.Qualification(name, "boundary", size, config)
        with Worker(MODULE) as client:
            for method in ("hybrid_unit_kernel", "hybrid_unit", "numpy_scaled", "scipy_blas"):
                probe = client.prepare_adapter(size, name, "boundary", method, config)
                if probe["status"] == "unsupported":
                    self.assertEqual(method, "scipy_blas")
                    continue
                self.assertEqual(probe["python_row_loop"], method == "scipy_blas")
                self.assertGreater(len(probe["observed"]), worker.LIMIT)
                self.assertEqual(group.score(method, probe)["components"], size*4)
                with self.assertRaises(worker.RequestError):
                    client.batch(name, 2)
                self.assertTrue(client.parity())
                timing = client.batch(name, 2)
                key = "native_elapsed_ns" if method.endswith("_kernel") else "api_elapsed_ns"
                self.assertEqual(timing[key] + timing["overhead_ns"], timing["round_trip_elapsed_ns"])
                self.assertEqual(timing["processed_items"], 2*size)

    def test_optional_external_campaign(self):
        try:
            import external_normalization as adapters
        except ModuleNotFoundError as exc:
            if exc.name != "numpy":
                raise
            self.skipTest("External qualification requires NumPy")
        report = campaign.qualify(load_module(MODULE), 811, 6, external=True)
        self.assertEqual(report, json.loads(json.dumps(report, allow_nan=False)))
        runtime = report["external_runtime"]
        self.assertIn("threadpools", runtime)
        self.assertIn("numpy_runtime", runtime)
        self.assertTrue(runtime["versions"]["numpy"])
        for row in report["results"]:
            width = SHAPES[row["workload"]][0]
            dtype = "float32" if row["format"] == "fp32" else "float64"
            external = row["external"]
            for method in ("numpy_norm", "numpy_scaled", "scipy_blas", "scipy_rotation"):
                entry = external[method]
                self.assertEqual(entry["input_dtype"], dtype)
                if entry["status"] == "unsupported":
                    self.assertTrue(entry["reason"])
                    self.assertTrue(method.startswith("scipy_"))
                    continue
                self.assertEqual(entry["returned_rows"] + len(entry.get("rejected", [])), 6)
                if entry["status"] == "rejected":
                    self.assertEqual(method, "scipy_rotation")
                    continue
                self.assertEqual(entry["metrics"]["components"], width*entry["returned_rows"])
                if method == "scipy_rotation":
                    self.assertEqual(width, 4)
                    self.assertIn("internal_storage_dtype", entry)
                    self.assertIn(entry["output_dtype"], ("float32", "float64"))
                else:
                    self.assertEqual(entry["output_dtype"], dtype)
                    self.assertEqual(entry["norm_dtype"], dtype)
            if width == 3:
                self.assertEqual(external["scipy_rotation"]["status"], "unsupported")
            if adapters.blas is not None:
                self.assertEqual(external["scipy_blas"]["routine"], "snrm2" if dtype == "float32" else "dnrm2")
            if row["domain"] == "subnormal":
                self.assertEqual(external["numpy_norm"]["metrics"]["nonfinite"], width*6)
                self.assertEqual(external["numpy_scaled"]["metrics"]["nonfinite"], 0)

    def test_norm_edge_cases(self):
        module = load_module(MODULE)
        for name in NORMS:
            width = SHAPES[name][0]
            for label, (fmt, method) in variants(name).items():
                with self.subTest(workload=name, variant=label):
                    experiment = Experiment(module, name, "ordinary", label, 1)
                    large, small = (80, -90) if fmt == "fp32" else (600, -600)
                    for value in (0.0, math.inf, -math.inf, math.nan, 2.0**large, 2.0**small):
                        for k in range(width):
                            experiment.inputs[k] = value if k == 0 else 0
                        self.assertTrue(experiment.batch(experiment.op, 1))
                        if method == "guarded":
                            self.assertEqual(module.mf_direct_count(
                                experiment.inputs.itemsize, width, experiment.inputs.buffer_info()[0], 1), 0)
                        if method in HYBRIDS:
                            scaled = int(math.isfinite(value) and value != 0)
                            self.assertEqual(hybrid_counts(module, experiment.inputs, width),
                                             {"direct": 0, "scaled": scaled, "robust": 1-scaled})
                        result = list(experiment.outputs)
                        if name == "range_magnitude":
                            if math.isfinite(value):
                                self.assertEqual(result, [value])
                            else:
                                self.assertFalse(math.isfinite(result[0]))
                        elif value == 0 or not math.isfinite(value):
                            self.assertTrue(all(math.isnan(x) for x in result))
                        else:
                            self.assertEqual(result, [1.0] + [0.0]*(width-1))

    def test_hybrid_scaled_coordinates(self):
        module = load_module(MODULE)
        for name in NORMALIZATIONS:
            width = SHAPES[name][0]
            for fmt, maximum, tiny, tol in (
                    ("fp32", float.fromhex("0x1.fffffep127"), 2.0**-149, 2e-7),
                    ("fp64", sys.float_info.max, 2.0**-1074, 4e-16)):
                for method in HYBRIDS:
                    exp = Experiment(module, name, "ordinary", fmt+"_"+method, 1)
                    for value in (maximum, tiny):
                        with self.subTest(name=name, fmt=fmt, method=method, value=value):
                            exp.inputs[0], exp.inputs[1] = value, -value
                            for k in range(2, width):
                                exp.inputs[k] = 0
                            self.assertEqual(hybrid_counts(module, exp.inputs, width)["scaled"], 1)
                            self.assertTrue(exp.batch(exp.op, 1))
                            if method == "hybrid_unit":
                                self.assertAlmostEqual(exp.outputs[0], math.sqrt(0.5), delta=tol)
                                self.assertEqual(exp.outputs[1], -exp.outputs[0])
                                self.assertTrue(all(x == 0 for x in exp.outputs[2:]))
                            elif value == maximum:
                                self.assertTrue(all(math.isnan(x) for x in exp.outputs))
                            else:
                                self.assertEqual(list(exp.outputs[:2]), [1, -1])

    def test_norm_worker_ranges(self):
        with Worker(MODULE) as client:
            for name in NORMS:
                for domain in RANGES:
                    for label in variants(name):
                        with self.subTest(workload=name, domain=domain, variant=label):
                            probe = client.prepare_precision(33, name, domain, label)
                            if probe["method"] in ("guarded", *HYBRIDS):
                                expected = {"mixed": 0, "boundary": 21, "heterogeneous": 17}
                                self.assertEqual(probe["routing"]["direct"], expected[domain])
                            if probe["method"] in HYBRIDS:
                                self.assertEqual(probe["routing"]["scaled"], 33-expected[domain])
                                self.assertEqual(probe["routing"]["robust"], 0)
                            self.assertTrue(client.parity())
                            self.assertEqual(client.batch(name, 2)["processed_items"], 66)

    def test_precision_worker(self):
        with Worker(MODULE) as client:
            for name in SHAPES:
                for fmt in FORMATS:
                    with self.subTest(workload=name, precision=fmt):
                        probe = client.prepare_precision(33, name, "ordinary", fmt)
                        self.assertEqual(probe["format"], fmt)
                        self.assertGreaterEqual(probe["long_double"]["digits"], 53)
                        self.assertEqual(probe["errors"]["nonfinite"], 0)
                        with self.assertRaises(worker.RequestError):
                            client.batch(name, 1)
                        self.assertTrue(client.parity())
                        with self.assertRaises(worker.RequestError):
                            client.batch("scan", 1)
                        self.assertEqual(client.batch(name, 2)["processed_items"], 66)
            for domain in EXPONENTS:
                probe = client.prepare_precision(32, "fp_add", domain, "fp64")
                self.assertEqual(probe["errors"]["max_ulp"], 0)
                self.assertTrue(client.parity())
            client.prepare(7)
            self.assertTrue(client.parity())
            self.assertEqual(client.batch("scan", 1)["processed_items"], 7)

    def test_geometric_fixture_wrap_and_reprepare(self):
        with Worker(MODULE) as client:
            for size in (1025, 1, 1024, 15, 16, 17):
                client.prepare(size)
                self.assertTrue(client.parity())
                for name in GEOMETRIC:
                    self.assertEqual(client.batch(name, 2)["processed_items"], size * 2)

    def test_independent_persistent_workers(self):
        with Worker(MODULE) as first, Worker(MODULE) as second:
            self.assertNotEqual(first.info["pid"], second.info["pid"])
            self.assertNotEqual(first.info["pid"], os.getpid())
            self.assertEqual(first.info["workloads"], list(WORKLOADS))
            first.prepare(257)
            self.assertTrue(first.parity())
            with self.assertRaises(worker.RequestError):
                second.parity()
            second.prepare(7)
            with self.assertRaises(worker.RequestError):
                second.batch("scan", 1)
            self.assertTrue(second.parity())
            for name in WORKLOADS:
                evidence = first.batch(name, 1)
                self.assertEqual(evidence["processed_items"], 257)
                self.assertEqual(evidence["native_elapsed_ns"] + evidence["overhead_ns"],
                                 evidence["round_trip_elapsed_ns"])
            first.prepare(33)
            with self.assertRaises(worker.RequestError):
                first.batch("scan", 1)
            first.parity()
            first.select()
            with self.assertRaises(worker.RequestError):
                first.batch("scan", 1)
            first.parity()
            first.reset()
            with self.assertRaises(worker.RequestError):
                first.parity()
            second.batch("summary", 2)
            self.assertIsNone(first.process.poll())
        for client in (first, second):
            client.close()
            self.assertEqual(client.process.returncode, 0)
            self.assertEqual(client.channel.fileno(), -1)
            with self.assertRaises(WorkerError):
                client.prepare(1)

    def test_uncorrelated_reply_retires_worker(self):
        with Worker(MODULE) as client:
            stale = {"version": 1, "id": 1, "result": {}}
            with patch.object(client, "_exchange", return_value=stale):
                with self.assertRaises(WorkerError):
                    client.prepare(2)
            self.assertIsNotNone(client.process.returncode)

    def test_abrupt_exit(self):
        with Worker(MODULE) as client:
            client.process.kill()
            client.process.wait(timeout=5)
            with self.assertRaises(WorkerError):
                client.prepare(3)
            self.assertEqual(client.channel.fileno(), -1)

    def test_stopped_worker_times_out(self):
        with Worker(MODULE) as client:
            client.process.send_signal(signal.SIGSTOP)
            _, status = os.waitpid(client.process.pid, os.WUNTRACED)
            self.assertTrue(os.WIFSTOPPED(status))
            client.timeout = 0.25
            with self.assertRaises(TimeoutError):
                client.prepare(17)
            self.assertIsNotNone(client.process.returncode)
            self.assertEqual(client.channel.fileno(), -1)

    def test_early_exit_and_load_failure(self):
        with self.assertRaisesRegex(ValueError, "early exit"):
            with Worker(MODULE) as client:
                raise ValueError("early exit")
        self.assertIsNotNone(client.process.returncode)
        with self.assertRaises(worker.RequestError):
            Worker(MODULE / "missing.so")


if __name__ == "__main__":
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        MODULE = Path(sys.argv.pop(1))
    unittest.main()
