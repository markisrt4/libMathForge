"""Untimed preparation, independent decimal references and precision evidence."""

import ctypes as ct
import math
import struct
from array import array
from decimal import Decimal as D, localcontext

# Native operation, input width and output width per item. Statistics emits one pair per pass.
SHAPES = {
    "fp_add": (3, 3), "fp_multiply": (3, 3), "fp_dot": (3, 1),
    "fp_magnitude": (3, 1), "fp_normalize": (3, 3), "fp_matvec": (3, 3),
    "fp_compose": (4, 4), "fp_rotate": (3, 3), "fp_statistics": (1, 2), "fp_array": (1, 1),
    "range_magnitude": (3, 1), "range_normalize": (3, 3), "range_quaternion": (4, 4),
}
EXPONENTS = {"ordinary": 0, "large": 60, "small": -60, "near_overflow": 127, "subnormal": -128,
             "native_near_overflow": 127, "native_subnormal": -128}
FORMATS = {"fp32": "f", "fp64": "d"}
ISAS = ("sse2", "avx", "avx2", "avx512f", "neon_fp", "sve", "sve2")
PERIOD = 32


NORMS = ("range_magnitude", "range_normalize", "range_quaternion")
METHODS = ("robust", "scaled", "guarded")
RANGES = ("mixed", "boundary", "heterogeneous")


NORMALIZATIONS = NORMS[1:]
HYBRIDS = ("hybrid", "hybrid_unit")
ROUTES = ("direct", "scaled", "robust")


def variants(name, *, legacy=False):
    result = {key: (key, "robust" if name in NORMS else None) for key in FORMATS}
    if name in NORMS:
        result.update({f"{key}_{method}": (key, method)
                       for method in METHODS[1:] for key in FORMATS})
    if name in NORMALIZATIONS and not legacy:
        result.update({f"{key}_{method}": (key, method)
                       for method in HYBRIDS for key in FORMATS})
    return result


def operation(name, method):
    if method in HYBRIDS:
        return 19 + len(HYBRIDS) * NORMALIZATIONS.index(name) + HYBRIDS.index(method)
    if name in NORMS:
        return 10 + 3 * NORMS.index(name) + METHODS.index(method)
    return tuple(SHAPES).index(name)


def bounds(fmt):
    return (2.0**-63, 2.0**62) if fmt == "f" else (2.0**-511, 2.0**510)


def range_fixture(width, domain, fmt):
    low, high = bounds(fmt)
    eps = 2.0**(-23 if fmt == "f" else -52)
    tiny = 2.0**(-128 if fmt == "f" else -1024)
    boundary = (low*(1-eps/2), low, low*(1+eps), high*(1-eps/2), high, high*(1+eps))
    rows = []
    for i in range(PERIOD):
        x = (16 + (i*13 % 31)) / 64
        if domain == "boundary":
            row = [boundary[i % len(boundary)], x, -2*x, -x]
        elif domain == "mixed":
            row = [high*4*x, -tiny, x, low/4]
        else:
            # Interleave safe rows, overflow/underflow hazards and mixed scales.
            scale = (1, high*8, 2, low/8, 0.5, tiny, 4, 1)[i % 8]
            row = [scale*x, -scale, scale/2, scale/4]
            if i % 8 == 7:
                row[1] = tiny
        rows.extend(row[:width])
    return rows


def routing(seed, width, fmt, size, method="guarded"):
    if method != "guarded" and method not in HYBRIDS:
        return None
    low, high = bounds(fmt)
    counts = dict.fromkeys(ROUTES, 0)
    cycles, tail = divmod(size, len(seed) // width)
    for i in range(0, len(seed), width):
        values = [abs(x) for x in seed[i:i+width] if x]
        if values and all(low <= x <= high for x in values):
            route = "direct"
        elif values and all(map(math.isfinite, values)):
            route = "scaled"
        else:
            route = "robust"
        counts[route] += cycles + (i // width < tail)
    direct = counts["direct"]
    if method == "guarded":
        return {"direct": direct, "fallback": size-direct, "direct_fraction": direct/size}
    return {**counts, **{key+"_fraction": value/size for key, value in counts.items()}}


def hybrid_counts(module, inputs, width):
    counter = module.mf_hybrid_counts
    counter.argtypes = [ct.c_size_t, ct.c_size_t, ct.c_void_p, ct.c_size_t, ct.POINTER(ct.c_size_t)]
    counter.restype = None
    counts = (ct.c_size_t * len(ROUTES))()
    counter(inputs.itemsize, width, inputs.buffer_info()[0], len(inputs)//width, counts)
    return dict(zip(ROUTES, counts, strict=True))


def exponent(domain, fmt):
    if domain in RANGES:
        return None
    if fmt == "d" and domain.startswith("native_"):
        return 1023 if domain == "native_near_overflow" else -1024
    return EXPONENTS[domain]


def fixture(width, domain, fmt):
    """Exactly representable binary fractions in both formats, including gradual underflow."""
    if domain in RANGES:
        return range_fixture(width, domain, fmt)
    return [math.ldexp((-1 if i % 5 in (1, 4) else 1) * (16 + (13 * i % 31)),
                      exponent(domain, fmt) - 6) for i in range(width * PERIOD)]


def reference(name, v):
    if name in NORMS:
        norm = sum(t*t for t in v).sqrt()
        return [norm] if name == "range_magnitude" else [t/norm for t in v]
    if name == "fp_array":
        return [v[0] * D("0.75") + D("0.125")]
    if name == "fp_compose":
        w, x, y, z = v
        # Product matrix for right multiplication by (1,1,1,1)/2.
        norm = sum(t*t for t in v).sqrt()
        return [sum(t*s for t, s in zip(v, signs)) / (2 * norm)
                for signs in ((1,-1,-1,-1), (1,1,1,-1), (1,-1,1,1), (1,1,-1,1))]
    x, y, z = v
    if name == "fp_rotate":
        return [(7*x - 24*y)/25, (24*x + 7*y)/25, z]
    if name == "fp_add":
        return [x+y, y+z, z+x]
    if name in ("fp_multiply", "fp_dot", "fp_matvec"):
        products = [[a*b/10 for a, b in zip(row, (7, -3, 9))]
                    for row in (v, [y,z,x], [z,x,y])]
        if name == "fp_multiply":
            return products[0]
        return [sum(row) for row in products[:1 if name == "fp_dot" else 3]]
    norm = sum(t*t for t in v).sqrt()
    return [norm] if name == "fp_magnitude" else [t/norm for t in v]


def oracle(name, seed, n, digits):
    with localcontext() as ctx:
        # Preserve exact dyadic inputs through cancellation even at binary64 extremes.
        ctx.prec = digits + (800 if any(x and (abs(x) < 1e-100 or abs(x) > 1e100) for x in seed) else 0)
        data = list(map(D.from_float, seed))
        if name == "fp_statistics":
            cycles, tail = divmod(n, PERIOD)
            return [(sum(data)*cycles + sum(data[:tail]))/n, max(map(abs, data[:n]))]
        width = SHAPES[name][0]
        return [value for i in range(0, min(n, PERIOD)*width, width)
                for value in reference(name, data[i:i+width])]


def rank(value, fmt):
    """Signed representable steps from zero, collapsing the two signed zeros."""
    bits = int.from_bytes(struct.pack(">" + fmt, abs(value)), "big")
    return -bits if value < 0 else bits


def reference_rank(value, fmt):
    """Round decimal directly to binary with integer ties-to-even, including subnormals."""
    if not value:
        return 0
    fraction, bias = (23, 127) if fmt == "f" else (52, 1023)
    num, den = value.copy_abs().as_integer_ratio()
    exponent = num.bit_length() - den.bit_length()
    if (num << max(-exponent, 0)) < (den << max(exponent, 0)):
        exponent -= 1
    exponent = max(exponent, 1 - bias)
    shift = fraction - exponent
    den <<= max(-shift, 0)
    rounded, remainder = divmod(num << max(shift, 0), den)
    if 2*remainder > den or (2*remainder == den and rounded % 2):
        rounded += 1
    steps = ((exponent + bias - 1) << fraction) + rounded
    return -steps if value < 0 else steps


def rounded_decimal(steps, fmt):
    """Decode the already rounded rank without a Decimal-to-double rounding step."""
    bits = abs(steps).to_bytes(struct.calcsize(fmt), "big")
    value = struct.unpack(">" + fmt, bits)[0]
    return D.from_float(-value if steps < 0 else value)


def errors(values, expected, fmt, *, distances=None):
    absolute, relative, ulps = [], [], []
    adjusted_absolute, adjusted_relative = [], []
    correct = rounds_to_zero = unexpected_zero = 0
    for actual, ref in zip(values, expected, strict=True):
        target = reference_rank(ref, fmt)
        rounds_to_zero += int(ref != 0 and target == 0)
        if not math.isfinite(actual):
            if distances is not None:
                distances.append(None)
            continue
        observed = D.from_float(actual)
        delta = abs(observed - ref)
        absolute.append(delta)
        if ref:
            relative.append(float(delta / abs(ref)))
        distance = abs(rank(actual, fmt) - target)
        ulps.append(distance)
        if distances is not None:
            distances.append(distance)
        correct += int(distance == 0)
        unexpected_zero += int(actual == 0 and target != 0)
        rounded = rounded_decimal(target, fmt)
        difference = abs(observed - rounded)
        adjusted_absolute.append(float(difference))
        if rounded:
            adjusted_relative.append(float(difference / rounded.copy_abs()))
    total = len(expected)
    return {"components": total, "nonfinite": total - len(absolute),
            "max_absolute": float(max(absolute)) if absolute else None,
            "max_absolute_decimal": str(max(absolute)) if absolute else None,
            "max_relative": max(relative, default=None), "max_ulp": max(ulps, default=None),
            "correctly_rounded_count": correct,
            "correctly_rounded_fraction": correct / total if total else None,
            "nonzero_rounded_to_zero": rounds_to_zero, "unexpected_zero": unexpected_zero,
            "max_rounding_adjusted_absolute": max(adjusted_absolute, default=None),
            "max_rounding_adjusted_relative": max(adjusted_relative, default=None)}


def consistent(name, domain, fmt, size, metrics, values, expected):
    """Gross-error screen for the research fixture, independent of timing."""
    if metrics["nonfinite"] or metrics["max_absolute"] is None:
        return False
    epsilon, quantum = (2.0**-23, 2.0**-149) if fmt == "f" else (2.0**-52, 2.0**-1074)
    if name in NORMS:
        # Per-row limits keep large rows from masking a broken tiny result.
        width, count = SHAPES[name]
        seed = fixture(width, domain, fmt)
        for i, (value, ref) in enumerate(zip(values, expected, strict=True)):
            start = i // count * width
            scale = max(map(abs, seed[start:start+width]))
            unit = scale if count == 1 else 1
            if abs(value - float(ref)) > unit * (32 * (epsilon + quantum/scale)):
                return False
        return True
    scale = 2.0**exponent(domain, fmt)
    # Include input quantization in gradual underflow and sequential reduction growth.
    output = 1 if name in ("fp_normalize", "fp_compose") else scale
    if name == "fp_array":
        output = max(output, 1)
    bound = (32 + (size if name == "fp_statistics" else 0)) * (epsilon + quantum/scale)
    return metrics["max_absolute"] <= output * bound


def environment(module):
    limits = (ct.c_int * 5)()
    module.mf_precision_limits.restype = None
    module.mf_precision_limits(limits)
    raw = (ct.c_int * (1 + 2 * len(ISAS)))()
    module.mf_precision_cpu.restype = ct.c_bool
    cpu = None
    if module.mf_precision_cpu(raw):
        cpu = {"sve_bytes": raw[0], "features": {
            isa: {"supported": bool(raw[1+2*i]), "eligible": bool(raw[2+2*i])}
            for i, isa in enumerate(ISAS)}}
    return {"long_double": dict(zip(("bytes", "digits", "min_exponent", "max_exponent", "radix"), limits)),
            "simd": cpu}


def precision_kernel(module):
    invoke = module.mf_precision
    invoke.argtypes = [ct.c_size_t, ct.c_size_t, ct.c_void_p, ct.c_void_p, ct.c_size_t, ct.c_size_t]
    invoke.restype = ct.c_bool
    return invoke


class Experiment:
    def __init__(self, module, name, domain, precision, size):
        self.name = name
        precision, method = variants(name)[precision]
        self.op = operation(name, method)
        self.fmt = FORMATS[precision]
        width, components = SHAPES[name]
        seed = fixture(width, domain, self.fmt)
        source = array(self.fmt, seed)
        self.inputs = source * (size // PERIOD) + source[:width*(size % PERIOD)]
        self.outputs = array(self.fmt, [0]) * (components if name == "fp_statistics" else size*components)
        self.reference = oracle(name, seed, size, 100)
        check = oracle(name, seed, size, 180)
        if any(abs(a-b) > abs(b)*D("1e-90") for a, b in zip(self.reference, check, strict=True)):
            raise ValueError("Unstable decimal reference")
        self.invoke = precision_kernel(module)
        self.args = (self.op, source.itemsize, self.inputs.buffer_info()[0], self.outputs.buffer_info()[0], size)
        self.evidence = {**environment(module), "format": precision, "range": domain,
                         "buffer_bytes": (len(self.inputs)+len(self.outputs))*source.itemsize,
                         "fixture_period": PERIOD, "scale_exponent": exponent(domain, self.fmt)}
        if method:
            self.evidence["method"] = method
        paths = routing(seed, width, self.fmt, size, method)
        if method in HYBRIDS:
            native = hybrid_counts(module, self.inputs, width)
            if any(native[key] != paths[key] for key in ROUTES):
                raise ValueError("Native hybrid routing differs from fixture prediction")
            self.evidence["routing"] = paths
        elif method == "guarded":
            counter = module.mf_direct_count
            counter.argtypes = [ct.c_size_t, ct.c_size_t, ct.c_void_p, ct.c_size_t]
            counter.restype = ct.c_size_t
            direct = counter(source.itemsize, width, self.inputs.buffer_info()[0], size)
            if direct != paths["direct"]:
                raise ValueError("Native range guard differs from fixture prediction")
            self.evidence["routing"] = paths
        if not self.batch(self.op, 1):
            raise ValueError("Precision probe failed")
        self.observed = self.outputs[:len(check)]
        self.evidence["errors"] = errors(self.observed, check, self.fmt)
        self.accurate = consistent(name, domain, self.fmt, size, self.evidence["errors"],
                                   self.observed, check)
        self.evidence["observed"] = [x if math.isfinite(x) else None for x in self.observed]

    def batch(self, index, passes):
        return index == self.op and self.invoke(*self.args, passes)

    def parity(self):
        return (self.batch(self.op, 1) and self.accurate
                and self.outputs[:len(self.observed)] == self.observed)
