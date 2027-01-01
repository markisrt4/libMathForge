"""Seeded numerical qualification of the private normalization kernels, without timing."""

import argparse
import hashlib
import json
import random
import sys
from array import array
from decimal import Decimal
from pathlib import Path

if __package__:
    from .precision import (FORMATS, NORMALIZATIONS, PERIOD, SHAPES, bounds, errors, operation,
                           oracle, precision_kernel, rank, reference_rank, variants)
    from .run import load_module
else:
    from precision import (FORMATS, NORMALIZATIONS, PERIOD, SHAPES, bounds, errors, operation,
                           oracle, precision_kernel, rank, reference_rank, variants)
    from run import load_module

DOMAINS = ("ordinary", "broad", "subnormal", "near_overflow", "mixed", "boundary")


def generate(seed, domain, fmt, width, samples):
    """Construct IEEE fields directly. Each domain has a prefix-stable independent stream."""
    rng = random.Random(f"normalization-v1/{seed}/{domain}/{fmt}/{width}")
    fraction, bias = (23, 127) if fmt == "f" else (52, 1023)
    low, high = (rank(x, fmt) for x in bounds(fmt))
    values = array(fmt)
    sign_shift = values.itemsize * 8 - 1

    def normal(exponent):
        return (exponent << fraction) | rng.getrandbits(fraction)

    def subnormal():
        return rng.randrange(1, 1 << fraction)

    for index in range(samples):
        row = [normal(rng.randint(bias-2, bias+1)) for _ in range(width)]
        if domain == "broad":
            row = [normal(rng.randint(1, 2*bias)) for _ in row]
        elif domain == "subnormal":
            row = [subnormal() for _ in row]
        elif domain == "near_overflow":
            # Include both representable and overflowing lengths.
            row[0] = normal(2*bias)
            if index % 2:
                row[1] = normal(2*bias)
        elif domain == "mixed":
            row[:2] = [normal(rng.randint(bias + bias//2, 2*bias)), subnormal()]
        elif domain == "boundary":
            row[0] = (low, high)[index % 2] + (index // 2) % 3 - 1
        elif domain != "ordinary":
            raise ValueError(domain)
        rng.shuffle(row)
        for bits in row:
            signed = bits | (rng.getrandbits(1) << sign_shift)
            values.frombytes(signed.to_bytes(values.itemsize, sys.byteorder))
    return values


def references(name, inputs, *, external=False):
    """Tile the periodic oracle so every independent row receives two evaluations."""
    width = SHAPES[name][0]
    formats = FORMATS.values() if external else (inputs.typecode,)
    expected = []
    for start in range(0, len(inputs), PERIOD*width):
        tile = inputs[start:start+PERIOD*width]
        first, second = (oracle(name, tile, len(tile)//width, digits) for digits in (100, 180))
        for offset, (a, b) in enumerate(zip(first, second, strict=True)):
            if (abs(a-b) > abs(b)*Decimal("1e-90")
                    or any(reference_rank(a, fmt) != reference_rank(b, fmt) for fmt in formats)):
                raise ValueError(f"Oracle disagreement at component {start+offset} of {name}")
        expected.extend(second)
    return expected


def row_bits(values, start, width):
    size = values.itemsize
    raw = values[start:start+width].tobytes()
    return [f"0x{int.from_bytes(raw[i:i+size], sys.byteorder):0{2*size}x}"
            for i in range(0, len(raw), size)]


def distribution(inputs, outputs, expected, width):
    distances = []
    metrics = errors(outputs, expected, outputs.typecode, distances=distances)
    finite = sorted(d for d in distances if d is not None)
    metrics["ulp_percentiles"] = {
        f"p{p}": finite[(p*len(finite)+99)//100-1] if finite else None for p in (50, 90, 95, 99)}

    def example(distance):
        index = distances.index(distance)
        row, component = divmod(index, width)
        start = row*width
        return {"row": row, "component": component, "ulp": distance,
                "input_bits": row_bits(inputs, start, width),
                "output_bits": row_bits(outputs, start, width),
                "reference": [str(x) for x in expected[start:start+width]]}

    metrics["worst"] = example(finite[-1]) if finite else None
    metrics["first_nonfinite"] = example(None) if metrics["nonfinite"] else None
    return metrics


def qualify(module, seed, samples, *, external=False):
    if samples < 1:
        raise ValueError("Expected positive samples per domain")
    if external:
        import external_normalization as adapters
    invoke = precision_kernel(module)
    results = []
    for name in NORMALIZATIONS:
        width = SHAPES[name][0]
        for key, fmt in FORMATS.items():
            for domain in DOMAINS:
                inputs = generate(seed, domain, fmt, width, samples)
                expected = references(name, inputs, external=external)
                methods = {}
                for precision, method in variants(name).values():
                    if precision != key:
                        continue
                    outputs = array(fmt, [0]) * len(inputs)
                    if not invoke(operation(name, method), inputs.itemsize, inputs.buffer_info()[0],
                                  outputs.buffer_info()[0], samples, 1):
                        raise RuntimeError(f"Kernel rejected {name}/{key}/{method}")
                    methods[method] = distribution(inputs, outputs, expected, width)
                results.append({"workload": name, "format": key, "domain": domain, "methods": methods})
                if external:
                    results[-1]["external"] = adapters.compare(inputs, expected, width, distribution, row_bits)
    report = {"campaign": "normalization-v1", "seed": seed, "samples_per_domain": samples,
              "python": sys.version, "results": results}
    if external:
        report["external_runtime"] = adapters.runtime(module)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module", type=Path)
    parser.add_argument("--seed", type=int, default=811)
    parser.add_argument("--samples", type=int, default=1024, help="rows per domain, width and format")
    parser.add_argument("--external", action="store_true", help="include NumPy and optional SciPy adapters")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("--samples must be positive")
    try:
        report = qualify(load_module(args.module), args.seed, args.samples, external=args.external)
    except ImportError as exc:
        parser.error(str(exc))
    report["module_sha256"] = hashlib.sha256(args.module.read_bytes()).hexdigest()
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
