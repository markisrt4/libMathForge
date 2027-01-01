"""Exercise independently compiled profiles through the real comparative runner."""

import json
from importlib.util import find_spec
import subprocess
import sys
import tempfile
from pathlib import Path

from comparative import compare
from precision import NORMALIZATIONS, NORMS, SHAPES, variants as precision_variants
from reporting import precision_baseline, summarize
from run import GEOMETRIC, WORKLOADS, build_evidence


def qualify_batches(module):
    """Exercise the released scheduler and replay in both clock and allocation modes."""
    for name, fmt, domain, allocation in (
            ("range_normalize", "fp32", "subnormal", "preallocated"),
            ("range_quaternion", "fp64", "ordinary", "inclusive")):
        report = compare([module], name, batch_format=fmt, domain=domain, allocation=allocation,
                         size=33, seed=123, passes=2, warmups=1, repetitions=2)
        if "qualification_error" in report:
            raise RuntimeError(f"Live batch validation failed: {report['qualification_error']}")
        restored = json.loads(json.dumps(report, allow_nan=False, sort_keys=True))
        pools = restored["variants"]["hybrid_unit"]["batch"]["runtime"]["threadpools"]
        if isinstance(pools, list):
            pools.reverse()
        summary = summarize(restored)
        if summary != report["summary"]:
            raise RuntimeError("Batch replay changed results")
        rows = summary["variants"]
        if rows["robust"]["timer"] != "api" or rows["robust_kernel"]["timer"] != "native":
            raise RuntimeError("Batch clocks conflated")
        if rows["numpy_scaled"]["allocation"] != allocation:
            raise RuntimeError("Wrong output allocation")
        if domain == "subnormal":
            invalid = rows["numpy_norm"]
            if (not invalid["nonfinite"] or invalid["eligible"] or invalid["speedup_vs_robust"] is not None
                    or invalid["speedup_vs_hybrid_unit"] is not None):
                raise RuntimeError("Invalid norm results treated as equivalent")
            if summary["skipped"]["scipy_rotation"]["status"] != "unsupported":
                raise RuntimeError("Rotation accepted vector rows")
        elif rows["robust"]["speedup_vs_robust"] != 1 or rows["hybrid_unit"]["speedup_vs_hybrid_unit"] != 1:
            raise RuntimeError("Incorrect API baseline")
        probe = restored["variants"]["numpy_scaled"]["batch"]
        for mapping, key, bad in ((probe, "fixture_sha256", "changed"),
                                  (probe, "observed", ""), (probe, "timer", "native"),
                                  (probe["metrics"], "unexpected_zero", -1),
                                  (probe, "output_bytes", 0)):
            original = mapping[key]
            mapping[key] = bad
            try:
                summarize(restored)
            except ValueError as error:
                if "numpy_scaled" not in str(error) or key not in str(error):
                    raise RuntimeError(f"Missing diagnostic for numpy_scaled.{key}") from error
            else:
                raise RuntimeError(f"Accepted invalid batch field {key}")
            mapping[key] = original


def qualify(source, cmake, compiler, sdk):
    """Build two native modules and qualify every workload without speed thresholds."""
    with tempfile.TemporaryDirectory(prefix="mathforge-native-comparative-") as directory:
        root = Path(directory)
        modules = []
        for profile in ("portable", "auto-vectorized"):
            build = root / profile
            subprocess.run([
                cmake, "-S", source, "-B", str(build),
                "-DCMAKE_BUILD_TYPE=Release",
                "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON",
                "-DCMAKE_CXX_COMPILER=" + compiler,
                "-DForgePlatform_DIR=" + sdk,
                "-DMATHFORGE_PLATFORM=ON",
                "-DMATHFORGE_HIGHWAY=OFF",
                "-DMATHFORGE_BUILD_BENCHMARKS=ON",
                "-DBUILD_TESTING=OFF",
                "-DMATHFORGE_PROFILE=" + profile,
            ], check=True)
            subprocess.run([
                cmake, "--build", str(build), "--target", "mathforge_bench",
                "--parallel", "2",
            ], check=True)
            evidence = build_evidence(build)["profile"]
            if evidence["effective"] != profile or evidence["requested"] != profile:
                raise RuntimeError(f"Unexpected effective profile: {evidence}")
            candidates = list(build.glob("mathforge_bench.*"))
            if len(candidates) != 1:
                raise RuntimeError(f"Expected one benchmark module: {candidates}")
            modules.append(candidates[0])
        if find_spec("numpy") is not None:
            qualify_batches(modules[1])
        for workload in SHAPES:
            domain = "heterogeneous" if workload in NORMS else "ordinary"
            report = compare([modules[1]], workload, domain=domain, size=257, passes=8,
                             warmups=1, repetitions=2)
            restored = json.loads(json.dumps(report, allow_nan=False))
            summary = summarize(restored)
            if summary != restored["summary"] or summary["precision_baseline"] != "fp64":
                raise RuntimeError("Precision comparison failed offline validation")
            if workload == "range_normalize":
                historical = json.loads(json.dumps(restored))
                for variant in historical["variants"].values():
                    probe = variant["precision"]
                    probe["errors"] = {key: probe["errors"][key] for key in (
                        "components", "nonfinite", "max_absolute", "max_absolute_decimal",
                        "max_relative", "max_ulp")}
                historical.pop("summary")
                if summarize(historical) != summary:
                    raise RuntimeError("Historical rounding metrics were not reconstructed")
                fabricated = restored["variants"]["fp32"]["precision"]["errors"]
                fabricated["unexpected_zero"] += 1
                try:
                    summarize(restored)
                except ValueError:
                    pass
                else:
                    raise RuntimeError("Corrupted rounding evidence accepted")
                fabricated["unexpected_zero"] -= 1
            rows = summary["variants"]
            if rows["fp64"]["buffer_bytes"] != 2 * rows["fp32"]["buffer_bytes"]:
                raise RuntimeError("Precision working sets differ in element count")
            if rows["fp64"]["native_speedup"] != 1 or rows["fp32"]["accepted"] != 2:
                raise RuntimeError("Unexpected precision trial statistics")
            if workload in NORMS:
                if set(rows) != set(precision_variants(workload)) or rows["fp32"]["speedup_vs_robust"] != 1:
                    raise RuntimeError("Missing algorithm comparison")
                if workload in NORMALIZATIONS:
                    legacy = {key: restored["variants"][key]
                              for key in precision_variants(workload, legacy=True)}
                    if len(legacy) != 6 or precision_baseline({**restored, "variants": legacy}) != "fp64":
                        raise RuntimeError("Legacy normalization comparison rejected")
                    paths = restored["variants"]["fp32_hybrid_unit"]["precision"]["routing"]
                    paths["scaled"] -= 1
                    paths["robust"] += 1
                else:
                    restored["variants"]["fp32_guarded"]["precision"]["routing"]["direct"] += 1
            else:
                restored["variants"]["fp32"]["precision"]["buffer_bytes"] += 1
            try:
                summarize(restored)
            except ValueError:
                pass
            else:
                raise RuntimeError("Corrupted precision evidence accepted")
        for workload in WORKLOADS:
            report = compare(modules, workload, size=257, passes=8,
                             warmups=1, repetitions=2)
            if not report["complete"] or "qualification_error" in report:
                raise RuntimeError(json.dumps(report, allow_nan=False))
            restored = json.loads(json.dumps(report, allow_nan=False))
            summary = summarize(restored)
            if summary != restored["summary"]:
                raise RuntimeError("Offline summary differs")
            if restored["python_identity"]["state"] not in ("complete", "partial", "unavailable"):
                raise RuntimeError("Invalid observer identity")
            for name, variant in restored["variants"].items():
                native = variant["native_identity"]
                profile = variant["profile"]
                if (native["profile"] != profile["effective"]
                        or native["compiler"] + " " + native["compiler_version"] != profile["compiler"]
                        or native["highway_version"] or summary["variants"][name]["identity_eligible"]):
                    raise RuntimeError("Unexpected SDK benchmark identity")
                if native["state"] not in ("complete", "partial", "unavailable") or (
                        bool(native["fingerprint"]) != (native["state"] == "complete")):
                    raise RuntimeError("Inconsistent native deployment evidence")
            variants = summary["variants"]
            if len(variants) != 2:
                raise RuntimeError("Missing comparative variants")
            if {v["profile"] for v in variants.values()} != {"portable", "auto-vectorized"}:
                raise RuntimeError("Unexpected comparison profiles")
            for variant in variants.values():
                if workload in GEOMETRIC and (variant["backend"], variant["isa"]) != (
                        "compiler", "compiler-baseline"):
                    raise RuntimeError("Geometric workload mislabeled as scan dispatch")
                if variant["accepted"] != 2 or variant["rejected"] != 0:
                    raise RuntimeError("Unexpected trial counts")
            if variants[summary["portable_baseline"]]["native_speedup"] != 1.0:
                raise RuntimeError("Invalid portable baseline")
            print(f"PASS {workload}", flush=True)


if __name__ == "__main__":
    qualify(*sys.argv[1:])
