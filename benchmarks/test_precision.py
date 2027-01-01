"""Analytical reference checks independent of the native kernels and scheduler."""

import math
from itertools import product
import unittest
from decimal import Decimal as D, localcontext

from precision import (EXPONENTS, FORMATS, NORMS, PERIOD, RANGES, SHAPES, errors, fixture,
                       oracle, reference, reference_rank, routing)


class PrecisionTest(unittest.TestCase):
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
