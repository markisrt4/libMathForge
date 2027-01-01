"""Private numerical batch protocol. Replay has no NumPy or SciPy dependency."""

import base64
import hashlib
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
            self.inputs = inputs

            def call(passes=1):
                result = np.empty_like(x) if out is None else out
                if not invoke(opcode, inputs.itemsize, address, result.ctypes.data, size, passes):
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
                        observed=base64.b64encode(self.raw).decode(), rejected_rows=0, details=details.copy())
        info["runtime"] = adapters.runtime(module)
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
