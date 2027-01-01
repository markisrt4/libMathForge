"""Private numerical batch protocol. Replay has no NumPy or SciPy dependency."""

import base64
import hashlib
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
        prototype = semantics(method, self.allocation)
        if (any(info[k] != v for k, v in prototype.items())
                or info["input_dtype"] != DTYPES[self.inputs.typecode]
                or info["input_bytes"] != len(self.inputs)*self.inputs.itemsize
                or info["byteorder"] not in ("little", "big")):
            raise ValueError("Mismatched batch semantics")
        source = self.inputs
        if info["byteorder"] != sys.byteorder:
            source = source[:]
            source.byteswap()
        if digest(source) != info["fixture_sha256"]:
            raise ValueError("Different normalization inputs")
        if info["status"] != "returned" or info["rejected_rows"] != 0:
            raise ValueError("Missing batch results")
        fmt = {"float32": "f", "float64": "d"}[info["output_dtype"]]
        details = info["details"]
        if method == "scipy_blas" and details["routine"] != ("snrm2" if fmt == "f" else "dnrm2"):
            raise ValueError("Unexpected BLAS routine")
        if method in ("numpy_norm", "numpy_scaled", "scipy_blas") and details["norm_dtype"] != DTYPES[fmt]:
            raise ValueError("Unexpected norm dtype")
        if method == "numpy_scaled" and any(details[k] != DTYPES[fmt] for k in ("scale_dtype", "coordinates_dtype")):
            raise ValueError("Unexpected scaling dtype")
        if method != "scipy_rotation" and fmt != self.inputs.typecode:
            raise ValueError("Unexpected output precision")
        output = array(fmt)
        output.frombytes(base64.b64decode(info["observed"], validate=True))
        if digest(output) != info["output_sha256"]:
            raise ValueError("Changed batch output")
        if info["byteorder"] != sys.byteorder:
            output.byteswap()
        if len(output) != len(self.inputs) or info["output_bytes"] != len(output)*output.itemsize:
            raise ValueError("Invalid output buffer")
        metrics = distribution(self.inputs, output, self.expected, self.width)
        # Normalized components have unit scale. Also flag zeros lost below this screen.
        limit = 32 * (2.0**-23 if fmt == "f" else 2.0**-52)
        metrics["invalid_components"] = sum(
            not math.isfinite(x) or abs(x-float(ref)) > limit
            for x, ref in zip(output, self.expected, strict=True))
        metrics["eligible"] = not (metrics["invalid_components"] or metrics["unexpected_zero"])
        return metrics


def validate(report):
    variants = report["variants"]
    skipped = report["skipped"]
    config = report["batch_config"]
    if (set(variants) | set(skipped) != set(METHODS) or set(variants) & set(skipped)
            or not set(skipped) <= {"scipy_blas", "scipy_rotation"}):
        raise ValueError("Invalid batch adapter set")
    baseline = variants["robust"]
    fingerprint = baseline["batch"]["module_sha256"]
    if (len(fingerprint) != 64 or len(bytes.fromhex(fingerprint)) != 32
            or not baseline["commands"]["precision.cpp"] or not baseline["module"]):
        raise ValueError("Missing module evidence")
    group = Qualification(report["workload"], report["input_range"], report["size"], config)
    if "scipy_rotation" in variants and (group.width != 4 or group.allocation != "inclusive"):
        raise ValueError("Unsupported Rotation comparison")
    for key, info in skipped.items():
        rejected = info["status"] == "rejected"
        if (info["status"] not in ("unsupported", "rejected") or not info["reason"]
                or (rejected and key != "scipy_rotation")
                or info["rejected_rows"] != (report["size"] if rejected else 0)
                or info["module_sha256"] != fingerprint
                or info["fixture_sha256"] != baseline["batch"]["fixture_sha256"]):
            raise ValueError("Invalid skipped adapter")
    pids = set()
    common = baseline["batch"]["runtime"]
    for key, variant in variants.items():
        info = variant["batch"]
        runtime = info["runtime"]
        if (any(runtime[field] != common[field] for field in (
                "versions", "module_sha256", "environment", "threadpools"))
                or variant["pid"] in pids or info["module_sha256"] != fingerprint
                or any(variant[k] != baseline[k] for k in ("profile", "commands", "module"))
                or not runtime["versions"]["numpy"] or "threadpools" not in runtime
                or "environment" not in runtime or "native" not in runtime
                or info["metrics"] != group.score(key, info)):
            raise ValueError(f"Inconsistent batch evidence for {key}")
        if key in KERNELS and info["output_sha256"] != variants[key.removesuffix("_kernel")]["batch"]["output_sha256"]:
            raise ValueError("MathForge API and kernel outputs disagree")
        pids.add(variant["pid"])
