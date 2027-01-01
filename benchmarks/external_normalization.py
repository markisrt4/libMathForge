"""Research-only adapters. Imported only for an explicit external campaign."""

import io
import os
from array import array
from contextlib import redirect_stdout
from importlib import metadata

import numpy as np

if __package__:
    from .precision import environment
else:
    from precision import environment

try:
    from scipy.linalg import blas
except (ImportError, OSError) as exc:
    blas = None
    BLAS_ERROR = str(exc)

try:
    from scipy.spatial.transform import Rotation
except (ImportError, OSError) as exc:
    Rotation = None
    ROTATION_ERROR = str(exc)


def runtime(module):
    versions = {}
    for package in ("numpy", "scipy", "mpmath", "threadpoolctl", "forge-platform"):
        try:
            versions[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            versions[package] = None
    try:
        from threadpoolctl import threadpool_info
        pools = threadpool_info()
    except (ImportError, OSError) as exc:
        pools = {"unavailable": str(exc)}
    stream = io.StringIO()
    if hasattr(np, "show_runtime"):
        with redirect_stdout(stream):
            np.show_runtime()
    controls = ("OMP_NUM_THREADS", "OMP_DYNAMIC", "OPENBLAS_NUM_THREADS", "GOTO_NUM_THREADS",
                "MKL_NUM_THREADS", "MKL_DYNAMIC", "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
                "NPY_DISABLE_CPU_FEATURES")
    return {"versions": versions, "threadpools": pools, "numpy_runtime": stream.getvalue() or None,
            "environment": {key: os.getenv(key) for key in controls}, "native": environment(module)}


def rotation_storage(rotation):
    """Inspect exposed quaternion storage without inferring the arithmetic dtype."""
    try:
        state = getattr(rotation, "__getstate__", lambda: None)()
    except (TypeError, NotImplementedError):
        return None
    if isinstance(state, tuple) and state:
        state = state[0]
    if isinstance(state, dict):
        state = state.get("_quat", state.get("quat"))
    if isinstance(state, np.ndarray) and state.shape in ((4,), (1, 4)):
        return str(state.dtype)
    return None


def rotation_rows(x, info):
    # SciPy can reject one quaternion and abort an entire stacked conversion.
    # Preserve the original indices of all returned and rejected rows.
    accepted, rejected = [], []
    state_dtype = None
    for i, row in enumerate(x):
        try:
            rotation = Rotation.from_quat(row, scalar_first=True)
            output = rotation.as_quat(canonical=False, scalar_first=True)
        except TypeError as exc:
            if "scalar_first" in str(exc) or "canonical" in str(exc):
                raise NotImplementedError(str(exc)) from exc
            raise
        except (ValueError, FloatingPointError) as exc:
            rejected.append({"row": i, "reason": str(exc)})
            continue
        if not accepted:
            state_dtype = rotation_storage(rotation)
        elif output.dtype != accepted[0].dtype:
            raise ValueError(f"Rotation output dtype changed at row {i}")
        accepted.append(output)
    info.update(order="WXYZ", internal_storage_dtype=state_dtype, internal_arithmetic_dtype=None,
                rejected=rejected)
    return np.stack(accepted) if accepted else None


def evaluate(method, x, info, *, out=None, stacked=False):
    if method == "scipy_rotation":
        if x.shape[1] != 4:
            raise NotImplementedError("Rotation requires four components")
        if Rotation is None:
            raise NotImplementedError(ROTATION_ERROR)
        if stacked:
            try:
                return Rotation.from_quat(x, scalar_first=True).as_quat(canonical=False, scalar_first=True)
            except TypeError as exc:
                raise NotImplementedError(str(exc)) from exc
        return rotation_rows(x, info)
    if method == "scipy_blas":
        routine = "snrm2" if x.dtype == np.float32 else "dnrm2"
        if info is not None:
            info["routine"] = routine
        if blas is None or not hasattr(blas, routine):
            raise NotImplementedError(BLAS_ERROR if blas is None else routine)
        norm = getattr(blas, routine)
        # f2py boxes the BLAS real return. Restore its declared width for division.
        returned = [norm(row) for row in x]
        if info is not None:
            info["wrapper_return_type"] = type(returned[0]).__name__
        lengths = np.array(returned, dtype=x.dtype)[:, None]
    else:
        if method == "numpy_scaled":
            scale = np.max(np.abs(x), axis=1, keepdims=True)
            x = x / scale
            if info is not None:
                info.update(scale_dtype=str(scale.dtype), coordinates_dtype=str(x.dtype))
        lengths = np.linalg.norm(x, axis=1, keepdims=True)
    if info is not None:
        info["norm_dtype"] = str(lengths.dtype)
    return np.divide(x, lengths, out=out)


def compare(inputs, expected, width, distribution, row_bits):
    x = np.frombuffer(inputs, dtype=inputs.typecode).reshape(-1, width)
    x.flags.writeable = False
    results = {}
    for method in ("numpy_norm", "numpy_scaled", "scipy_blas", "scipy_rotation"):
        info = {"input_dtype": str(x.dtype), "output_dtype": None, "rows": len(x)}
        results[method] = info
        try:
            # Preserve IEEE results, including NaNs and infinities, for the shared scorer.
            with np.errstate(all="ignore"):
                output = evaluate(method, x, info)
        except NotImplementedError as exc:
            info.update(status="unsupported", reason=str(exc))
            continue
        rejected = {case["row"] for case in info.get("rejected", ())}
        info["returned_rows"] = len(x) - len(rejected)
        if rejected:
            first = info["rejected"][0]
            first["input_bits"] = row_bits(inputs, first["row"]*width, width)
        if output is None:
            info["status"] = "rejected"
            continue
        info["output_dtype"] = str(output.dtype)
        if output.shape != (info["returned_rows"], width) or output.dtype.char not in ("f", "d"):
            raise ValueError(f"Unexpected {method} output shape or dtype")
        outputs = array(output.dtype.char)
        outputs.frombytes(output.tobytes())
        source, refs = inputs, expected
        if rejected:
            kept = [i for i in range(len(x)) if i not in rejected]
            source = array(inputs.typecode)
            source.frombytes(x[kept].tobytes())
            refs = [expected[i*width+k] for i in kept for k in range(width)]
        metrics = distribution(source, outputs, refs, width)
        if rejected:
            for case in (metrics["worst"], metrics["first_nonfinite"]):
                if case:
                    case["row"] = kept[case["row"]]
        info.update(status="partial" if rejected else "complete", metrics=metrics)
    return results
