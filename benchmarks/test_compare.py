"""Synthetic reports only. No clocks or platform packages required."""

import copy
import unittest

from compare import compare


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


if __name__ == "__main__":
    unittest.main()
