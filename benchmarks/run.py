"""Measure one MathForge build in an isolated process using Forge Platform."""

import argparse
import ctypes
import json
from dataclasses import asdict
from pathlib import Path

if __package__:
    from .deployment import association, native_identity, python_identity, reconcile
else:
    from deployment import association, native_identity, python_identity, reconcile

SCAN_TARGETS = {"scalar": "portable", "AVX2": "highway", "NEON_WITHOUT_AES": "highway"}


def scan_request(target):
    """The explicit scan contract shared by collection and offline validation."""
    if not isinstance(target, str) or target not in SCAN_TARGETS:
        raise ValueError(f"Unsupported scan candidate: {target}")
    return {"backend": SCAN_TARGETS[target], "isa": target}


SCANNING = ("scan", "summary")
GEOMETRIC = ("quaternion_compose", "slerp_general", "slerp_near_parallel",
             "covariance_rotation", "frame_transform", "segment_distance", "geodetic_to_ecef", "ecef_to_geodetic")
WORKLOADS = (*SCANNING, "rotation", "covariance", "mercator", *GEOMETRIC)
MAX_SIZE = 1048576
MAX_PASSES = 65536


def execution_labels(workload, selection):
    """Only scan-related workloads inherit the scan selector's backend and ISA."""
    if workload in SCANNING:
        return selection["backend"], selection["isa"]
    return "compiler", "compiler-baseline"


def load_module(path):
    """Describe the private native ABI without importing the Python bindings."""
    module = ctypes.CDLL(str(path.resolve()))
    for name in ("batch", "prepare", "select", "parity", "backend", "isa", "targets"):
        function = getattr(module, "mf_" + name)
        function.argtypes = []
        function.restype = ctypes.c_char_p if name in ("backend", "isa", "targets") else ctypes.c_bool
    for name in ("mf_last_backend", "mf_last_isa"):
        function = getattr(module, name, None)
        if function is not None:
            function.argtypes = []
            function.restype = ctypes.c_char_p
    module.mf_batch.argtypes = [ctypes.c_size_t, ctypes.c_size_t]
    module.mf_prepare.argtypes = [ctypes.c_size_t]
    module.mf_select.argtypes = [ctypes.c_char_p]
    return module


STUDY_UNITS = {"version.cpp", "angles.cpp", "interpolation.cpp", "quaternion.cpp",
               "spherical.cpp", "reference_frames.cpp", "bounds.cpp", "mercator.cpp", "segment.cpp",
               "angular_motion.cpp", "covariance3.cpp", "uncertainty.cpp", "descriptive.cpp",
               "finite_scan.cpp", "precision.cpp", "native.cpp"}


def build_evidence(directory, *, precision=False, study=False):
    """Keep the actual commands for the measured translation units."""
    (profile,) = directory.glob("mathforge-profile-*.txt")
    metadata = dict(line.split("=", 1) for line in profile.read_text().splitlines())
    commands = json.loads((directory / "compile_commands.json").read_text())
    files = {"native.cpp", "finite_scan.cpp", "descriptive.cpp", "quaternion.cpp",
             "covariance3.cpp", "mercator.cpp", "reference_frames.cpp", "segment.cpp", "spherical.cpp"}
    if precision:
        files.add("precision.cpp")
    if study:
        files = STUDY_UNITS
    flags = {Path(row["file"]).name: row["command"] for row in commands
             if Path(row["file"]).name in files}
    if flags.keys() != files:
        raise ValueError("Incomplete compile_commands.json, use a fresh non-unity build")
    return {"profile": metadata, "commands": flags}


def measure(module, name, size, args):
    """Time a batch through the shared callable sampler, with setup outside the clock."""
    from forge_platform import cpu
    from forge_platform.performance import BenchmarkConfig, benchmark

    index = WORKLOADS.index(name)

    def batch():
        if not module.mf_batch(index, args.passes):
            raise RuntimeError(f"{name} failed")

    config = BenchmarkConfig(warmups=args.warmups, repetitions=args.repetitions,
                             units_per_run=size * args.passes)
    affinity = cpu.observer_affinity()
    report = benchmark(batch, config, name=name)
    return {"affinity_before": affinity, "affinity_after": cpu.observer_affinity(),
            "measurement": asdict(report)}


def collect(module, args):
    """Only benchmark explicit candidates advertised by the guarded native module."""
    targets = module.mf_targets().decode().split()
    records = []
    for size in args.sizes:
        if not module.mf_prepare(size):
            raise RuntimeError("Native allocation failed")
        for requested in ["", *(targets if args.all_targets else [])]:
            if not module.mf_select(requested.encode()):
                raise RuntimeError("Highway target became unavailable")
            backend = module.mf_backend().decode()
            isa = module.mf_isa().decode()
            if requested and requested != isa:
                records.append({"size": size, "requested": requested, "actual": isa,
                                "skipped": "target unavailable for double scan"})
                continue
            if not module.mf_parity():
                raise RuntimeError(f"Parity failed for {size} samples on {isa}")
            for name in SCANNING if requested else WORKLOADS:
                labels = execution_labels(name, {"backend": backend, "isa": isa})
                row = {"workload": name, "size": size, "passes": args.passes, "parity": True,
                       "selection": requested or "default",
                       "backend": labels[0], "isa": labels[1]}
                if args.check:
                    if not module.mf_batch(WORKLOADS.index(name), 2):
                        raise RuntimeError(f"{name} batch failed")
                else:
                    row.update(measure(module, name, size, args))
                records.append(row)
            if requested:
                module.mf_select(b"")
    return {"supported_generated": targets, "records": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module", type=Path)
    parser.add_argument("--sizes", nargs="+", type=int, default=[4097, 65536])
    parser.add_argument("--warmups", type=int, default=3)
    parser.add_argument("--repetitions", type=int, default=7)
    parser.add_argument("--passes", type=int, default=8)
    parser.add_argument("--all-targets", action="store_true")
    parser.add_argument("--check", action="store_true", help="untimed parity only")
    args = parser.parse_args()
    if not all(1 <= size <= MAX_SIZE for size in args.sizes):
        parser.error("sizes must be in 1..1048576")
    if args.warmups < 0 or args.repetitions < 1 or not 1 <= args.passes <= MAX_PASSES:
        parser.error("expected nonnegative warmups and 1..65536 passes and positive repetitions")
    evidence = {"schema": 1, "check_only": args.check}
    if not args.check:
        from forge_platform import cpu

        evidence.update(build_evidence(args.module.resolve().parent))
        evidence["cpu"] = asdict(cpu.detect())
    module = load_module(args.module)
    try:
        if not args.check:
            evidence.update(python_identity=python_identity(), native_identity=native_identity(module))
            evidence.update(association(*reconcile(evidence["python_identity"], evidence)))
        evidence.update(collect(module, args))
    finally:
        module.mf_select(b"")
    print(json.dumps(evidence, allow_nan=False))


if __name__ == "__main__":
    main()
