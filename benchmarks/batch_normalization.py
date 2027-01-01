"""Private numerical batch protocol. Replay has no NumPy or SciPy dependency."""

import base64
import hashlib
import json
import math
import sys
from array import array
from pathlib import Path

if __package__:
    from .precision import FORMATS, NORMALIZATIONS, SHAPES, operation, precision_kernel
    from .qualify_normalization import DOMAINS, distribution, generate, references
else:
    from precision import FORMATS, NORMALIZATIONS, SHAPES, operation, precision_kernel
    from qualify_normalization import DOMAINS, distribution, generate, references

BASES = ("robust", "hybrid_unit")
KERNELS = tuple(key+"_kernel" for key in BASES)
METHODS = (*BASES, *KERNELS, "numpy_norm", "numpy_scaled", "scipy_blas", "scipy_rotation")
DTYPES = {"f": "float32", "d": "float64"}


def fixture(name, domain, size, config):
    if (name not in NORMALIZATIONS or domain not in DOMAINS or config["format"] not in FORMATS
            or config["allocation"] not in ("inclusive", "preallocated") or type(config["seed"]) is not int):
        raise ValueError("Invalid normalization batch configuration")
    return generate(config["seed"], domain, FORMATS[config["format"]], SHAPES[name][0], size)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def semantics(method, allocation):
    kernel = method in KERNELS
    return {"timer": "native" if kernel else "api",
            "allocation": "preallocated" if kernel else allocation,
            "python_row_loop": method == "scipy_blas"}


class Batch:
    def __init__(self, module, name, domain, size, config, method):
        if method not in METHODS:
            raise ValueError("Invalid batch adapter")
        if __package__:
            from . import external_normalization as adapters
        else:
            import external_normalization as adapters
        np = adapters.np
        self.name = name
        self.op = method
        self.api = method not in KERNELS
        inputs = fixture(name, domain, size, config)
        width = SHAPES[name][0]
        x = np.frombuffer(inputs, dtype=inputs.typecode).reshape(size, width)
        x.flags.writeable = False
        info = semantics(method, config["allocation"])
        info.update(input_dtype=str(x.dtype), input_bytes=x.nbytes, fixture_sha256=digest(inputs),
                    module_sha256=digest(Path(module._name).read_bytes()), byteorder=sys.byteorder)
        out = np.empty_like(x) if info["allocation"] == "preallocated" else None
        if method in (*BASES, *KERNELS):
            invoke = precision_kernel(module)
            opcode = operation(name, method.removesuffix("_kernel"))
            address = x.ctypes.data
            destination = out.ctypes.data if out is not None else None

            def call(passes=1):
                result = np.empty_like(x) if out is None else out
                if not invoke(opcode, inputs.itemsize, address, destination or result.ctypes.data, size, passes):
                    raise ValueError("Normalization kernel failed")
                return result
        else:
            def call():
                return adapters.evaluate(method, x, details, out=out, stacked=True)

        details = {}
        self.call = call
        # Keep IEEE exceptions observable in the outputs, outside any timed error handler.
        np.seterr(all="ignore")
        try:
            if method == "scipy_rotation" and out is not None:
                raise NotImplementedError("Rotation has no output-buffer API")
            result = call()
        except (NotImplementedError, ValueError, FloatingPointError) as exc:
            if method != "scipy_rotation" and not isinstance(exc, NotImplementedError):
                raise
            unsupported = isinstance(exc, NotImplementedError)
            info.update(status="unsupported" if unsupported else "rejected", reason=str(exc),
                        rejected_rows=0 if unsupported else size)
        else:
            if result.shape != x.shape or result.dtype.char not in DTYPES or not result.dtype.isnative:
                raise ValueError("Unexpected batch output")
            self.raw = result.tobytes()
            info.update(status="returned", output_dtype=str(result.dtype), output_bytes=result.nbytes,
                        observed=base64.b64encode(self.raw).decode(), output_sha256=digest(self.raw),
                        rejected_rows=0, details=details.copy())
        details = None
        info["runtime"] = adapters.runtime(module)
        binaries = {}
        for key, loaded in tuple(sys.modules.items()):
            if key.endswith(("._multiarray_umath", "._fblas", "._rotation")):
                path = getattr(loaded, "__file__", None)
                if path:
                    binaries[key] = digest(Path(path).read_bytes())
        info["runtime"]["module_sha256"] = binaries
        self.evidence = info

    def parity(self):
        return hasattr(self, "raw") and self.call().tobytes() == self.raw

    def batch(self, index, passes):
        if index != self.op:
            return False
        if self.api:
            for _ in range(passes):
                self.call()
        else:
            self.call(passes)
        return True


class Qualification:
    """Reconstruct the shared oracle once per group, both live and offline."""

    def __init__(self, name, domain, size, config):
        self.inputs = fixture(name, domain, size, config)
        self.width = SHAPES[name][0]
        self.allocation = config["allocation"]
        self.expected = references(name, self.inputs, external=True)

    def score(self, method, info):
        path = method + ".batch"
        prototype = semantics(method, self.allocation)
        prototype.update(input_dtype=DTYPES[self.inputs.typecode],
                         input_bytes=len(self.inputs)*self.inputs.itemsize,
                         status="returned", rejected_rows=0)
        for field, value in prototype.items():
            check_field(f"{path}.{field}", info.get(field), value)
        if info["byteorder"] not in ("little", "big"):
            raise ValueError(f"{path}.byteorder invalid {info['byteorder']!r}")
        source = self.inputs
        if info["byteorder"] != sys.byteorder:
            source = source[:]
            source.byteswap()
        check_field(path+".fixture_sha256", info["fixture_sha256"], digest(source))
        if method != "scipy_rotation":
            check_field(path+".output_dtype", info["output_dtype"], prototype["input_dtype"])
        if info["output_dtype"] not in DTYPES.values():
            raise ValueError(f"{path}.output_dtype invalid {info['output_dtype']!r}")
        fmt = {"float32": "f", "float64": "d"}[info["output_dtype"]]
        details = info["details"]
        if method == "scipy_blas":
            check_field(path+".details.routine", details["routine"], "snrm2" if fmt == "f" else "dnrm2")
        if method in ("numpy_norm", "numpy_scaled", "scipy_blas"):
            check_field(path+".details.norm_dtype", details["norm_dtype"], DTYPES[fmt])
        if method == "numpy_scaled":
            for field in ("scale_dtype", "coordinates_dtype"):
                check_field(f"{path}.details.{field}", details[field], DTYPES[fmt])
        output = array(fmt)
        try:
            output.frombytes(base64.b64decode(info["observed"], validate=True))
        except (ValueError, TypeError) as error:
            raise ValueError(f"{path}.observed invalid buffer: {error}") from error
        check_field(path+".observed.components", len(output), len(self.inputs))
        check_field(path+".output_bytes", info["output_bytes"], len(output)*output.itemsize)
        check_field(path+".output_sha256", info["output_sha256"], digest(output))
        if info["byteorder"] != sys.byteorder:
            output.byteswap()
        metrics = distribution(self.inputs, output, self.expected, self.width)
        # Normalized components have unit scale. Also flag zeros lost below this screen.
        limit = 32 * (2.0**-23 if fmt == "f" else 2.0**-52)
        metrics["invalid_components"] = sum(
            not math.isfinite(x) or abs(x-float(ref)) > limit
            for x, ref in zip(output, self.expected, strict=True))
        metrics["eligible"] = not (metrics["invalid_components"] or metrics["unexpected_zero"])
        return metrics


def check_field(path, actual, expected):
    """Identify the first differing JSON field, including type and missing keys."""
    if type(actual) is type(expected):
        if isinstance(expected, dict):
            for key in sorted(actual.keys() | expected.keys()):
                if key not in actual:
                    raise ValueError(f"{path}.{key} missing")
                if key not in expected:
                    raise ValueError(f"{path}.{key} unexpected")
                check_field(f"{path}.{key}", actual[key], expected[key])
            return
        if isinstance(expected, list):
            check_field(path + ".length", len(actual), len(expected))
            for i, (value, target) in enumerate(zip(actual, expected, strict=True)):
                check_field(f"{path}[{i}]", value, target)
            return
        if actual == expected:
            return
    raise ValueError(f"{path} expected {repr(expected)[:160]}, got {repr(actual)[:160]}")


def ordered_pools(pools):
    # threadpoolctl 3.8 Linux discovery iterates a set of /proc/self/maps paths.
    # Compare complete records as a multiset, preserving duplicates and raw evidence.
    if not isinstance(pools, list):
        return pools  # An unavailable-runtime diagnostic is still compared exactly.
    return sorted(pools, key=lambda pool: json.dumps(pool, sort_keys=True, allow_nan=False))


def check_runtime(key, runtime, common):
    for field in ("versions", "module_sha256", "environment", "threadpools"):
        path = f"{key}.batch.runtime.{field}"
        if field not in runtime:
            raise ValueError(f"{path} missing")
        actual, expected = runtime[field], common[field]
        if field == "threadpools":
            actual, expected = ordered_pools(actual), ordered_pools(expected)
        check_field(path, actual, expected)
    if not runtime["versions"].get("numpy"):
        raise ValueError(f"{key}.batch.runtime.versions.numpy missing")
    if "native" not in runtime:
        raise ValueError(f"{key}.batch.runtime.native missing")


def validate(report):
    variants = report["variants"]
    skipped = report["skipped"]
    config = report["batch_config"]
    check_field("batch.adapters", sorted(set(variants) | set(skipped)), sorted(METHODS))
    check_field("batch.duplicate_adapters", sorted(set(variants) & set(skipped)), [])
    check_field("batch.invalid_skips", sorted(set(skipped) - {"scipy_blas", "scipy_rotation"}), [])
    baseline = variants["robust"]
    fingerprint = baseline["batch"]["module_sha256"]
    if not isinstance(fingerprint, str) or len(fingerprint) != 64 or any(
            char not in "0123456789abcdefABCDEF" for char in fingerprint):
        raise ValueError("robust.batch.module_sha256 expected 64 hexadecimal characters")
    if not baseline["commands"].get("precision.cpp"):
        raise ValueError("robust.commands.precision.cpp missing")
    if not baseline["module"]:
        raise ValueError("robust.module missing")
    group = Qualification(report["workload"], report["input_range"], report["size"], config)
    if "scipy_rotation" in variants:
        check_field("scipy_rotation.width", group.width, 4)
        check_field("scipy_rotation.allocation", group.allocation, "inclusive")
    for key, info in skipped.items():
        rejected = info["status"] == "rejected"
        if info["status"] != "unsupported" and not (rejected and key == "scipy_rotation"):
            raise ValueError(f"skipped.{key}.status invalid {info['status']!r}")
        if not info["reason"]:
            raise ValueError(f"skipped.{key}.reason missing")
        check_field(f"skipped.{key}.rejected_rows", info["rejected_rows"], report["size"] if rejected else 0)
        for field in ("module_sha256", "fixture_sha256"):
            check_field(f"skipped.{key}.{field}", info[field], baseline["batch"][field])
    pids = {}
    common = baseline["batch"]["runtime"]
    for key, variant in variants.items():
        info = variant["batch"]
        check_runtime(key, info["runtime"], common)
        pid = variant["pid"]
        if pid in pids:
            raise ValueError(f"{key}.pid {pid} already used by {pids[pid]}")
        pids[pid] = key
        check_field(f"{key}.batch.module_sha256", info["module_sha256"], fingerprint)
        for field in ("profile", "commands", "module"):
            check_field(f"{key}.{field}", variant[field], baseline[field])
        check_field(f"{key}.batch.metrics", info["metrics"], group.score(key, info))
        if key in KERNELS:
            api = variants[key.removesuffix("_kernel")]["batch"]
            check_field(f"{key}.batch.output_sha256", info["output_sha256"], api["output_sha256"])
