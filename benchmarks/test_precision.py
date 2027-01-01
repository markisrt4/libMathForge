"""Analytical reference checks independent of the native kernels and scheduler."""

import json
import math
import batch_normalization as batches
from array import array
from unittest.mock import patch

import qualify_normalization as campaign
from itertools import product
import unittest
from decimal import Decimal as D, localcontext

from precision import (EXPONENTS, FORMATS, NORMS, PERIOD, RANGES, SHAPES, errors, fixture,
                       oracle, reference, reference_rank, routing)


class PrecisionTest(unittest.TestCase):
    def test_worker_pool_identity_after_json_replay(self):
        numpy_pool = {"filepath": "/numpy/blas.so", "internal_api": "openblas",
                      "version": "0.3.30", "num_threads": 2, "threading_layer": "pthreads"}
        scipy_pool = {**numpy_pool, "filepath": "/scipy/blas.so"}
        common = {"versions": {"numpy": "2.6.0"}, "module_sha256": {},
                  "environment": {}, "native": {}, "threadpools": [numpy_pool, scipy_pool]}
        peer = json.loads(json.dumps(common, sort_keys=True))
        peer["threadpools"].reverse()
        batches.check_runtime("hybrid_unit", peer, common)
        self.assertEqual(peer["threadpools"], [scipy_pool, numpy_pool])

        for field, value in (("num_threads", 4), ("version", "changed"),
                             ("threading_layer", "openmp"), ("filepath", "/other/blas.so")):
            with self.subTest(field=field):
                changed = {**peer, "threadpools": [{**scipy_pool, field: value}, numpy_pool]}
                with self.assertRaisesRegex(ValueError, rf"hybrid_unit\.batch\.runtime\.threadpools.*{field}"):
                    batches.check_runtime("hybrid_unit", changed, common)
        peer["threadpools"].append(numpy_pool)
        with self.assertRaisesRegex(ValueError, r"threadpools\.length"):
            batches.check_runtime("hybrid_unit", peer, common)

    def test_campaign_inputs(self):
        for domain, fmt, width in product(campaign.DOMAINS, FORMATS.values(), (3, 4)):
            data = campaign.generate(811, domain, fmt, width, 6)
            self.assertEqual(data.typecode, fmt)
            self.assertEqual(data, campaign.generate(811, domain, fmt, width, 7)[:-width])
            self.assertNotEqual(data, campaign.generate(812, domain, fmt, width, 6))
            self.assertTrue(all(math.isfinite(x) and x != 0 for x in data))
            if domain == "subnormal":
                self.assertLess(max(map(abs, data)), 2.0**(-126 if fmt == "f" else -1022))
            if domain == "boundary":
                self.assertEqual(routing(data, width, fmt, 6)["direct"], 4)

    def test_campaign_oracle_tiles_and_disagreement(self):
        data = campaign.generate(811, "ordinary", "f", 3, PERIOD+1)
        refs = campaign.references("range_normalize", data)
        self.assertEqual(len(refs), len(data))
        self.assertEqual(refs[-3:], oracle("range_normalize", data[-3:], 1, 180))
        with patch.object(campaign, "oracle", side_effect=[[D(1)], [D(2)]]):
            with self.assertRaisesRegex(ValueError, "Oracle disagreement"):
                campaign.references("range_normalize", data[:3])

    def test_campaign_distribution_and_bits(self):
        for fmt, step, minus_zero in (("f", 2.0**-23, "0x80000000"),
                                      ("d", 2.0**-52, "0x8000000000000000")):
            inputs = array(fmt, [-0.0, 1, 2, 3, 4, 5])
            outputs = array(fmt, [1, 1+step, math.nan, 1+7*step, 1, 1+2*step])
            result = campaign.distribution(inputs, outputs, [D(1)]*6, 3)
            self.assertEqual(result["ulp_percentiles"], {"p50": 1, "p90": 7, "p95": 7, "p99": 7})
            self.assertEqual(result["correctly_rounded_fraction"], 2/6)
            self.assertEqual(result["nonfinite"], 1)
            self.assertEqual(result["first_nonfinite"]["input_bits"][0], minus_zero)
            self.assertEqual(result["worst"]["row"], 1)
            self.assertEqual(result["worst"]["component"], 0)
            self.assertEqual(result["worst"]["ulp"], 7)
            self.assertEqual(result["worst"]["output_bits"], campaign.row_bits(outputs, 3, 3))
            invalid = campaign.distribution(inputs, array(fmt, [math.nan]*6), [D(1)]*6, 3)
            self.assertIsNone(invalid["worst"])
            self.assertIsNone(invalid["ulp_percentiles"]["p99"])

    def test_rotation_rejection_and_promoted_output(self):
        try:
            import external_normalization as adapters
        except ModuleNotFoundError as exc:
            if exc.name != "numpy":
                raise
            self.skipTest("External qualification requires NumPy")
        np = adapters.np

        class FakeRotation:
            @staticmethod
            def from_quat(row, *, scalar_first):
                if row[0] == 0:
                    raise ValueError("rejected fixture")
                return FakeRotation()

            def __getstate__(self):
                return {"_quat": np.zeros(4, dtype=np.float32)}

            def as_quat(self, *, canonical, scalar_first):
                return np.array([1 + 2.0**-52, 0, 0, 0], dtype=np.float64)

        inputs = array("f", [0, 1, 0, 0, 1, 0, 0, 0])
        with patch.object(adapters, "Rotation", FakeRotation):
            result = adapters.compare(inputs, campaign.references("range_quaternion", inputs),
                                      4, campaign.distribution, campaign.row_bits)["scipy_rotation"]
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["rejected"][0]["row"], 0)
        self.assertEqual(result["internal_storage_dtype"], "float32")
        self.assertIsNone(result["internal_arithmetic_dtype"])
        self.assertEqual(result["output_dtype"], "float64")
        worst = result["metrics"]["worst"]
        self.assertEqual(worst["row"], 1)
        self.assertEqual(worst["ulp"], 1)
        self.assertEqual(worst["input_bits"][0], "0x3f800000")
        self.assertEqual(worst["output_bits"][0], "0x3ff0000000000001")

        with patch.object(FakeRotation, "__getstate__", return_value=(np.zeros((1, 4)), True)):
            self.assertEqual(adapters.rotation_storage(FakeRotation()), "float64")
        with patch.object(FakeRotation, "__getstate__", side_effect=NotImplementedError):
            self.assertIsNone(adapters.rotation_storage(FakeRotation()))

        rows = np.ones((2, 4), dtype=np.float32)
        with patch.object(adapters, "Rotation", FakeRotation), patch.object(
                FakeRotation, "as_quat", side_effect=[rows[0], rows[1].astype(np.float64)]):
            with self.assertRaisesRegex(ValueError, "dtype changed at row 1"):
                adapters.rotation_rows(rows, {})

    def test_known_results(self):
        v = list(map(D, (3, 4, 0)))
        self.assertEqual(reference("fp_add", v), [7, 4, 3])
        self.assertEqual(reference("fp_multiply", v), [D("2.1"), D("-1.2"), 0])
        self.assertEqual(reference("fp_dot", v), [D("0.9")])
        self.assertEqual(reference("fp_matvec", v), [D("0.9"), D("5.5"), D("2.7")])
        self.assertEqual(reference("fp_magnitude", v), [5])
        self.assertEqual(reference("fp_normalize", v), [D("0.6"), D("0.8"), 0])
        self.assertEqual(reference("fp_rotate", v), [-3, 4, 0])
        self.assertEqual(reference("fp_compose", [D(1), D(0), D(0), D(0)]), [D("0.5")]*4)
        self.assertEqual(reference("fp_array", [D(2)]), [D("1.625")])
        self.assertEqual(oracle("fp_statistics", [1., -1.] * 16, 64, 100), [0, 1])

    def test_norm_references_and_guard_boundaries(self):
        v = list(map(D, (3, 4, 0)))
        self.assertEqual(reference("range_magnitude", v), [5])
        self.assertEqual(reference("range_normalize", v), [D("0.6"), D("0.8"), 0])
        self.assertEqual(reference("range_quaternion", [D(1)]*4), [D("0.5")]*4)
        for width, fmt in product((3, 4), FORMATS.values()):
            seed = fixture(width, "boundary", fmt)
            counts = [routing(seed, width, fmt, n)["direct"] for n in range(1, 7)]
            self.assertEqual(counts, [0, 1, 2, 3, 4, 4])

    def test_range_and_oracle_stability(self):
        for name, (width, _) in SHAPES.items():
            domains = (*EXPONENTS, *RANGES) if name in NORMS else EXPONENTS
            for domain, fmt in product(domains, FORMATS.values()):
                with self.subTest(name=name, domain=domain):
                    seed = fixture(width, domain, fmt)
                    self.assertEqual(len(seed), width * PERIOD)
                    a = oracle(name, seed, 257, 100)
                    b = oracle(name, seed, 257, 180)
                    for x, y in zip(a, b, strict=True):
                        self.assertTrue(x.is_finite())
                        self.assertEqual(reference_rank(x, fmt), reference_rank(y, fmt))

    def test_subnormal_rounding_and_signed_zero(self):
        for fmt, minimum in (("f", 2.0**-149), ("d", 2.0**-1074)):
            with self.subTest(fmt=fmt), localcontext() as ctx:
                ctx.prec = 1100
                q = D.from_float(minimum)
                # Half a step ties to zero, one and a half ties to two.
                result = errors([-0.0, 0.0, -0.0, 0.0, 2*minimum],
                                [q/2, -q/2, D(0), D("-0"), 3*q/2], fmt)
                self.assertEqual(result["nonzero_rounded_to_zero"], 2)
                self.assertEqual(result["unexpected_zero"], 0)
                self.assertEqual(result["correctly_rounded_count"], 5)
                self.assertEqual(result["correctly_rounded_fraction"], 1)
                self.assertEqual(result["max_ulp"], 0)
                self.assertEqual(result["max_relative"], 1)
                self.assertEqual(result["max_rounding_adjusted_absolute"], 0)
                self.assertEqual(result["max_rounding_adjusted_relative"], 0)
                self.assertIsNone(errors([minimum], [q/2], fmt)["max_rounding_adjusted_relative"])

                missed = errors([-0.0, minimum], [-3*q/4, q], fmt)
                self.assertEqual(missed["unexpected_zero"], 1)
                self.assertEqual(missed["nonzero_rounded_to_zero"], 0)
                self.assertEqual(missed["correctly_rounded_fraction"], 0.5)
                self.assertEqual(missed["max_rounding_adjusted_absolute"], minimum)
                self.assertEqual(missed["max_rounding_adjusted_relative"], 1)
                self.assertEqual(missed["max_ulp"], 1)

    def test_mixed_normalization_rounding(self):
        for fmt, z in (("f", 2.0**-64), ("d", 2.0**-512)):
            seed = fixture(3, "mixed", fmt)
            expected = oracle("range_normalize", seed, 1, 180)
            result = errors([1.0, -0.0, z], expected, fmt)
            self.assertEqual(result["nonzero_rounded_to_zero"], 1)
            self.assertEqual(result["unexpected_zero"], 0)
            self.assertEqual(result["max_relative"], 1)
            self.assertEqual(result["correctly_rounded_count"], 3)
            self.assertEqual(result["max_rounding_adjusted_relative"], 0)
            wrong = errors([1.0, -0.0, 0.0], expected, fmt)
            self.assertEqual(wrong["unexpected_zero"], 1)
            self.assertEqual(wrong["max_rounding_adjusted_absolute"], z)

    def test_ulp_and_zero(self):
        for fmt, step, minimum in (("f", 2.0**-23, 2.0**-149), ("d", 2.0**-52, 2.0**-1074)):
            for sign in (-1, 1):
                result = errors([sign*(1+step)], [D(sign)], fmt)
                self.assertEqual(result["max_ulp"], 1)
                self.assertEqual(result["max_absolute"], step)
                self.assertEqual(result["max_relative"], step)
            self.assertEqual(reference_rank(D.from_float(minimum), fmt), 1)
            self.assertIsNone(errors([-0.0], [D(0)], fmt)["max_relative"])
            self.assertEqual(errors([math.inf], [D(1)], fmt)["nonfinite"], 1)


if __name__ == "__main__":
    unittest.main()
