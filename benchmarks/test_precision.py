"""Analytical reference checks independent of the native kernels and scheduler."""

import math
from itertools import product
import unittest
from decimal import Decimal as D

from precision import EXPONENTS, FORMATS, PERIOD, SHAPES, errors, fixture, oracle, reference, reference_rank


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

    def test_range_and_oracle_stability(self):
        for name, (width, _) in SHAPES.items():
            for domain, fmt in product(EXPONENTS, FORMATS.values()):
                with self.subTest(name=name, domain=domain):
                    seed = fixture(width, domain, fmt)
                    self.assertEqual(len(seed), width * PERIOD)
                    a = oracle(name, seed, 257, 100)
                    b = oracle(name, seed, 257, 180)
                    for x, y in zip(a, b, strict=True):
                        self.assertTrue(x.is_finite())
                        self.assertEqual(reference_rank(x, fmt), reference_rank(y, fmt))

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
