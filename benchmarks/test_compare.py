"""Synthetic reports only. No clocks or platform packages required."""

import copy
import unittest

from compare import compare, summarize
from reporting import PLATFORM_VERSION


class ComparisonTest(unittest.TestCase):
    def setUp(self):
        row = {
            "selection": "default", "workload": "scan", "size": 257, "passes": 2,
            "parity": True, "backend": "portable", "isa": "scalar",
            "affinity_before": [3], "affinity_after": [3],
            "measurement": {
                "config": {"warmups": 1, "repetitions": 3},
                "trials": [{"returncode": None, "units_per_second": n} for n in (8, 10, 80)],
            },
        }
        self.base = {"cpu": {}, "records": [row], "profile": {
            "effective": "portable", "backend": "portable", "compiler": "Clang",
            "target": "Linux/aarch64", "configuration": "Release",
        }}
        self.candidate = copy.deepcopy(self.base)
        self.candidate["profile"].update(effective="runtime-dispatch", backend="highway")
        self.row = self.candidate["records"][0]
        self.row.update(backend="highway", isa="NEON", selection="NEON")

    def test_ratio_uses_median(self):
        self.row["measurement"]["trials"][1]["units_per_second"] = 20
        self.candidate["records"].append({"skipped": "unsupported"})
        result, = compare(self.base, self.candidate)
        self.assertEqual(result["ratio"], 2)

    def test_reject_unmatched_or_invalid_evidence(self):
        for field, value in (("size", 256), ("affinity_after", [1]), ("parity", False)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                candidate = copy.deepcopy(self.candidate)
                candidate["records"][0][field] = value
                list(compare(self.base, candidate))

    def test_reject_invalid_rates_and_trial_counts(self):
        for value in (-1, 0, float("nan"), float("inf"), True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                candidate = copy.deepcopy(self.candidate)
                candidate["records"][0]["measurement"]["trials"][0]["units_per_second"] = value
                list(compare(self.base, candidate))
        self.row["measurement"]["trials"].pop()
        with self.assertRaises(ValueError):
            list(compare(self.base, self.candidate))

    def test_reject_unknown_or_invalid_affinity(self):
        for affinity in (None, [], [-1], [True], [3, 3]):
            with self.subTest(affinity=affinity), self.assertRaises(ValueError):
                candidate = copy.deepcopy(self.candidate)
                candidate["records"][0].update(affinity_before=affinity, affinity_after=affinity)
                list(compare(self.base, candidate))

    def test_reject_duplicate_baseline(self):
        self.base["records"].append(copy.deepcopy(self.base["records"][0]))
        with self.assertRaisesRegex(ValueError, "Duplicate portable baseline"):
            list(compare(self.base, self.candidate))


class SchemaTwoTest(unittest.TestCase):
    def setUp(self):
        config = {"warmups": 1, "repetitions": 1, "units_per_run": 100,
                  "categories": ["process"], "interval_seconds": 0.1}
        self.report = {
            "schema": 2, "schema_version": 2, "forge_platform": PLATFORM_VERSION, "complete": True,
            "workload": "scan", "size": 50, "passes": 2, "processed_items_per_batch": 100,
            "warmups": 1, "repetitions": 3, "max_retries": 1, "retries_used": 1,
            "trial_config": config, "variants": {}, "attempts": [],
        }

        def timing(ns):
            return {"native_elapsed_ns": ns, "round_trip_elapsed_ns": ns + 10,
                    "overhead_ns": 10, "processed_items": 100}

        for name, backend, isa, durations in (
            ("portable", "portable", "scalar", [100, 100, 100]),
            ("runtime-dispatch", "highway", "NEON", [1, 40, 50, 100]),
        ):
            self.report["variants"][name] = {
                "profile": {"effective": name, "backend": backend, "compiler": "GCC 14",
                            "target": "Linux/aarch64", "compiler_target": "",
                            "configuration": "Release", "mathforge": "0.3.0"},
                "backend": backend, "isa": isa, "scan_selection": {"backend": backend, "isa": isa},
            }
            for ns in durations:
                sample = {"elapsed_seconds": 0.5, "units_per_second": 200}
                measurement = {**sample, "kind": "callable", "name": name,
                               "config": copy.deepcopy(config),
                               "trials": [{**sample, "returncode": None}]}
                controller = {"variant": name, "workload": "scan", "unit": "item", "parity": True,
                              "before": {"affinity": [2]}, "after": {"affinity": [3 if ns == 1 else 2]},
                              "measurement": measurement, "reason": "affinity_changed" if ns == 1 else None}
                worker = {"variant": name, "parity": True, "size": 50, "passes": 2, "failure": None,
                          "warmups": [timing(2)], "measured": timing(ns)}
                self.report["attempts"].append({"attempt": len(self.report["attempts"]) + 1,
                                                "controller": controller, "worker": worker})

    def test_native_median_and_dispersion_exclude_warmups_and_rejections(self):
        original = copy.deepcopy(self.report)
        result = summarize(self.report)
        self.assertEqual(original, self.report)
        self.assertEqual(result["variants"]["portable"]["native_speedup"], 1)
        row = result["variants"]["runtime-dispatch"]
        self.assertEqual((row["accepted"], row["rejected"]), (3, 1))
        self.assertEqual((row["backend"], row["isa"]), ("highway", "NEON"))
        self.assertEqual(row["median_native_items_per_second"], 2e9)
        self.assertEqual(row["native_mad_items_per_second"], 5e8)
        self.assertEqual(row["native_speedup"], 2)
        self.assertEqual(row["median_round_trip_items_per_second"], 100e9 / 60)
        self.assertEqual(row["median_overhead_ns"], 10)

    def test_invalid_evidence(self):
        for path, bad in [
            ("forge_platform", "0.4.1"), ("forge_platform", "0.4.3"),
            ("complete", False), ("schema_version", 1), ("repetitions", 4),
            ("passes", 1), ("size", 25), ("retries_used", 0), ("warmups", 2),
            ("variants.portable.profile.effective", "diagnostic"),
            ("variants.runtime-dispatch.profile.compiler", "Clang"),
            ("variants.runtime-dispatch.profile.target", "Linux/x86_64"),
            ("variants.runtime-dispatch.isa", "SVE2"),
            ("attempts.0.controller.workload", "summary"),
            ("attempts.0.controller.before.affinity", []),
            ("attempts.0.controller.after.affinity", [3]),
            ("attempts.0.controller.measurement.config.units_per_run", 50),
            ("attempts.0.controller.measurement.config.interval_seconds", 0.2),
            ("attempts.0.controller.measurement.trials.0.elapsed_seconds", float("inf")),
            ("attempts.0.controller.measurement.units_per_second", 1),
            ("attempts.0.worker.measured", None), ("attempts.0.worker.passes", 1),
            ("attempts.0.worker.size", 100), ("attempts.0.worker.parity", False),
            ("attempts.0.worker.measured.native_elapsed_ns", float("nan")),
            ("attempts.0.worker.measured.native_elapsed_ns", True),
            ("attempts.0.worker.measured.round_trip_elapsed_ns", 10),
            ("attempts.0.worker.measured.overhead_ns", 0),
            ("attempts.0.worker.warmups.0.processed_items", -1),
            ("attempts.3.worker.measured.native_elapsed_ns", 0),
        ]:
            report = copy.deepcopy(self.report)
            target = report
            *keys, field = path.split(".")
            for key in keys:
                target = target[int(key) if key.isdigit() else key]
            target[field] = bad
            with self.subTest(path=path, bad=bad), self.assertRaises(ValueError):
                summarize(report)

    def test_missing_duration(self):
        del self.report["attempts"][1]["worker"]["measured"]["round_trip_elapsed_ns"]
        with self.assertRaises(ValueError):
            summarize(self.report)


if __name__ == "__main__":
    unittest.main()
