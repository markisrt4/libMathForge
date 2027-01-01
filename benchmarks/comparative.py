"""Private Forge Platform integration for one comparable workload group."""

import argparse
import json
from collections import deque
from contextlib import ExitStack
from dataclasses import asdict
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

if __package__:
    from . import batch_normalization as batches, compiler_study
    from .precision import EXPONENTS, NORMS, RANGES, SHAPES, variants as precision_variants
    from .deployment import python_identity
    from .reporting import PLATFORM_VERSION, concise, summarize, trial_counts
    from .run import MAX_PASSES, MAX_SIZE, SCAN_TARGETS, WORKLOADS, build_evidence, execution_labels, scan_request
    from .worker_client import RequestError, Worker, WorkerError
else:
    import batch_normalization as batches
    import compiler_study
    from precision import EXPONENTS, NORMS, RANGES, SHAPES, variants as precision_variants
    from deployment import python_identity
    from reporting import PLATFORM_VERSION, concise, summarize, trial_counts
    from run import MAX_PASSES, MAX_SIZE, SCAN_TARGETS, WORKLOADS, build_evidence, execution_labels, scan_request
    from worker_client import RequestError, Worker, WorkerError


def platform_api():
    """The callback order below is specific to the released comparative API."""
    try:
        installed = version("forge-platform")
    except PackageNotFoundError:
        installed = None
    if installed != PLATFORM_VERSION:
        raise RuntimeError(f"Comparative workers require forge-platform=={PLATFORM_VERSION}, found {installed}")
    from forge_platform.performance.adapters import WorkloadAdapter
    from forge_platform.performance.benchmark import BenchmarkConfig
    from forge_platform.performance.comparative import compare_workloads

    return installed, BenchmarkConfig, WorkloadAdapter, compare_workloads


class Invocation:
    """Bind one adapter to a persistent worker and the shared callback log."""

    def __init__(self, worker, variant, workload, passes, config, log, target=None):
        self.worker = worker
        self.variant = variant
        self.workload = workload
        self.passes = passes
        self.config = config
        self.log = log
        self.target = target
        self.current = None

    def check(self):
        try:
            parity = self.worker.parity()
        except RequestError as error:
            if str(error) != "numerical mismatch":
                raise
            parity = False
        self.current = {"variant": self.variant, "parity": parity, "warmups": [],
                        "size": self.worker.size, "passes": self.passes,
                        "measured": None, "failure": None}
        self.log.append(self.current)
        return parity

    def action(self):
        attempt = self.current
        if (not attempt or self.log[-1] is not attempt or not attempt["parity"]
                or attempt["measured"] is not None or attempt["failure"] is not None):
            raise RuntimeError("Unexpected Forge Platform action sequence")
        warming = len(attempt["warmups"]) < self.config.warmups
        try:
            options = {"scan_target": self.target} if self.target else {}
            timing = self.worker.batch(self.workload, self.passes, **options)
        except (RequestError, WorkerError, OSError) as error:
            attempt["failure"] = {"phase": "warmup" if warming else "measured",
                                  "message": str(error)}
            # measure_adapter retains action OSErrors as execution_failed.
            raise OSError(str(error)) from error
        if timing["processed_items"] != self.config.units_per_run:
            raise RuntimeError("Inconsistent native work units")
        if warming:
            attempt["warmups"].append(timing)
        else:
            attempt["measured"] = timing


def associate(report, log, config, workload):
    """Join observed callback groups to ordered results, never to a predicted schedule."""
    attempts = []
    for number, result in enumerate(report.results, 1):
        if result.workload != workload or result.unit != "item":
            raise RuntimeError("Unexpected comparison identity")
        if result.reason in ("temperature_unavailable", "cooldown_exhausted"):
            if result.parity or result.measurement is not None:
                raise RuntimeError("Unexpected measurement during cooldown rejection")
            native = None
        else:
            if not log:
                raise RuntimeError("Missing worker attempt")
            native = log.popleft()
            if native["variant"] != result.variant or native["parity"] != result.parity:
                raise RuntimeError("Unmatched worker attempt")
            measurement = result.measurement
            if measurement is not None:
                if (measurement.name != result.variant or measurement.config != config
                        or len(measurement.trials) != 1 or native["measured"] is None
                        or len(native["warmups"]) != config.warmups):
                    raise RuntimeError("Ambiguous measured invocation")
            elif result.reason is None or (result.reason != "execution_failed" and
                                          (native["warmups"] or native["measured"] is not None)):
                raise RuntimeError("Unmatched native evidence")
        attempts.append({"attempt": number, "controller": asdict(result), "worker": native})
    if log:
        raise RuntimeError("Unmatched worker callbacks")
    return attempts


def compare(modules, workload, *, size, passes=8, warmups=3, repetitions=5,
            interleaved=True, cooldown_celsius=None, cooldown_seconds=30, max_retries=0,
            timeout=30, targets=None, domain=None, batch_format=None, allocation=None, seed=None,
            study=False, study_variant=None):
    """Collect one workload across builds or isolated selections of one dispatch build."""
    paths = [Path(module).resolve() for module in modules]
    research = workload in SHAPES
    if domain is not None and not research:
        raise ValueError("Input ranges apply only to precision workloads")
    batch_config = None
    skipped = {}
    if batch_format is None and (allocation is not None or seed is not None):
        raise ValueError("Batch options require --batch-format")
    if study_variant is not None and not study:
        raise ValueError("--study-variant requires --compiler-study")
    if study:
        if (batch_format is not None or targets is not None or len(set(paths)) != len(paths)
                or len(paths) < 2 or workload not in (*WORKLOADS, *SHAPES)):
            raise ValueError("Compiler comparison requires independent modules and no batch or scan selection")
        if research:
            domain = domain or "ordinary"
            if (study_variant not in precision_variants(workload) or
                    not (domain in EXPONENTS or (workload in NORMS and domain in RANGES))):
                raise ValueError("Expected a fixed valid --study-variant and input range")
        elif study_variant is not None:
            raise ValueError("Native workloads do not select a precision variant")
        jobs = [(path, None, study_variant) for path in paths]
    elif batch_format is not None:
        if len(paths) != 1 or targets is not None or workload not in batches.NORMALIZATIONS:
            raise ValueError("Batch normalization requires one module and a normalization workload")
        domain = "ordinary" if domain is None else domain
        batch_config = {"format": batch_format, "seed": 811 if seed is None else seed,
                        "allocation": allocation or "inclusive"}
        jobs = [(paths[0], None, method) for method in batches.METHODS]
    elif research:
        domain = "ordinary" if domain is None else domain
        valid = domain in EXPONENTS or (workload in NORMS and domain in RANGES)
        if len(paths) != 1 or targets is not None or not valid:
            raise ValueError("Precision comparison requires one module, a valid range and no scan targets")
        jobs = [(paths[0], None, fmt) for fmt in precision_variants(workload)]
    elif targets is None:
        if len(paths) < 2 or len(set(paths)) != len(paths):
            raise ValueError("Supply at least two distinct module paths")
        jobs = [(path, None, None) for path in paths]
    else:
        if (len(paths) != 1 or workload != "scan" or "scalar" not in targets
                or len(targets) < 2 or len(set(targets)) != len(targets)):
            raise ValueError("Explicit scans require one module, scalar and distinct SIMD targets")
        jobs = [(paths[0], target, None) for target in targets]
        for target in targets:
            scan_request(target)
    if workload not in (*WORKLOADS, *SHAPES) or type(size) is not int or not 1 <= size <= MAX_SIZE:
        raise ValueError("Invalid workload or size")
    if type(passes) is not int or not 1 <= passes <= MAX_PASSES:
        raise ValueError("Invalid passes")
    if type(warmups) is not int or type(repetitions) is not int:
        raise ValueError("Expected integer warmups and repetitions")
    if batch_config:
        qualification = batches.Qualification(workload, domain, size, batch_config)
    installed, config_type, adapter_type, compare_workloads = platform_api()
    config = config_type(warmups=warmups, repetitions=1, units_per_run=size * passes,
                         categories=("process",))
    observer = python_identity()
    variants = {}
    adapters = []
    log = deque()
    with ExitStack() as stack:
        shared = build_evidence(paths[0].parent) if targets is not None else None
        if research and not study:
            directory = paths[0].parent
            shared = build_evidence(directory, precision=True)
            log_file = directory / "compiler.log"
            shared["vectorization_remarks"] = None
            if log_file.is_file():
                shared["vectorization_remarks"] = [
                    line for line in log_file.read_text(errors="replace").splitlines()
                    if "precision.cpp:" in line and "vector" in line.lower()]
        for path, target, fmt in jobs:
            if study:
                evidence = compiler_study.collect(path)
            else:
                evidence = shared if shared is not None else build_evidence(path.parent)
            profile = evidence["profile"]
            if not profile.get("effective") or not profile.get("compiler"):
                raise ValueError(f"Missing build identity for {path}")
            if target and (profile["effective"] != "runtime-dispatch" or profile.get("backend") != "highway"):
                raise ValueError("Explicit scans require a Highway runtime-dispatch build")
            variant = fmt or target or str(path)
            if study:
                variant = evidence["study"]["level"] + "-" + evidence["study"]["inline"]
                if variant in variants:
                    raise ValueError(f"Duplicate compiler variant {variant}")
            worker = stack.enter_context(Worker(path, timeout=timeout))
            selection = {}
            if batch_config:
                probe = worker.prepare_adapter(size, workload, domain, fmt, batch_config)
                if probe["status"] != "returned":
                    skipped[fmt] = probe
                    continue
                probe["metrics"] = qualification.score(fmt, probe)
                selection = {"module": str(path), "batch": probe}
                selected = None
            elif fmt:
                probe = worker.prepare_precision(size, workload, domain, fmt)
                selection = {"module": str(path), "precision": probe}
                selected = None
            else:
                worker.prepare(size)
            if target:
                if worker.info.get("scan_provenance") is not True:
                    raise ValueError("Rebuild the benchmark module with scan execution provenance")
                available = worker.info["targets"]
                if target not in available:
                    raise ValueError(f"Unavailable scan candidate: {target}")
                requested = scan_request(target)
                selected = worker.select(target)
                if selected != requested:
                    raise ValueError(f"Requested {requested}, observed {selected}")
                selection = {"module": str(path), "requested": requested, "available_targets": available}
            elif not fmt:
                selected = worker.select()
            backend, isa = execution_labels(workload, selected)
            if batch_config and fmt not in (*batches.BASES, *batches.KERNELS):
                backend, isa = fmt.split("_")[0], "unobserved"
            variants[variant] = {
                **evidence, **selection, "native_identity": worker.info.get("native_identity"),
                "pid": worker.info["pid"], "scan_selection": selected,
                "backend": backend, "isa": isa,
                "worker_placement": None,
            }
            invocation = Invocation(worker, variant, workload, passes, config, log, target)
            adapters.append(adapter_type(workload, variant, "item", config,
                                         invocation.action, invocation.check))
        if study:
            compiler_study.validate(variants)
            if workload not in NORMS and len({v["study"]["inline"] for v in variants.values()}) > 1:
                raise ValueError("Inlining comparisons require a specialized norm workload")
        if batch_config:
            del qualification
        report = compare_workloads(tuple(adapters), repetitions=repetitions,
                                   interleaved=interleaved, cooldown_celsius=cooldown_celsius,
                                   cooldown_seconds=cooldown_seconds, max_retries=max_retries)
        attempts = associate(report, log, config, workload)
    evidence = {"schema": 2, "schema_version": report.schema_version,
            "python_identity": observer, "forge_platform": installed,
            "workload": workload, "size": size, "passes": passes,
            "trial_config": asdict(config), "interleaved": interleaved,
            "cooldown_celsius": cooldown_celsius, "cooldown_seconds": cooldown_seconds,
            "processed_items_per_batch": size * passes, "warmups": warmups,
            "repetitions": report.repetitions, "complete": report.complete,
            "max_retries": report.max_retries, "retries_used": report.retries_used,
            "resource_scope": "controller process only", "affinity_scope": "observer only",
            "variants": variants, "attempts": attempts}

    if research:
        evidence["input_range"] = domain
    if batch_config:
        evidence.update(batch_config=batch_config, skipped=skipped)
    if study:
        evidence["compiler_study"] = {"variant": study_variant}
    evidence["trial_counts"] = trial_counts(evidence)
    evidence["summary"] = None
    if evidence["complete"]:
        try:
            evidence["summary"] = summarize(evidence)
        except ValueError as error:
            evidence["qualification_error"] = str(error)
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modules", nargs="+", type=Path)
    parser.add_argument("--targets", choices=tuple(SCAN_TARGETS), nargs="+",
                        help="one runtime-dispatch module: scalar plus guarded SIMD scan candidates")
    parser.add_argument("--workload", choices=(*WORKLOADS, *SHAPES), required=True)
    parser.add_argument("--input-range", dest="domain", choices=tuple(dict.fromkeys((*EXPONENTS, *RANGES, *batches.DOMAINS))))
    parser.add_argument("--compiler-study", dest="study", action="store_true")
    parser.add_argument("--study-variant", help="one precision label held fixed across compiler builds")
    parser.add_argument("--batch-format", choices=("fp32", "fp64"))
    parser.add_argument("--allocation", choices=("inclusive", "preallocated"))
    parser.add_argument("--seed", type=int)
    parser.add_argument("--size", type=int, required=True)
    parser.add_argument("--passes", type=int, default=8)
    parser.add_argument("--warmups", type=int, default=3)
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--interleaved", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--cooldown-celsius", type=float)
    parser.add_argument("--cooldown-seconds", type=float, default=30)
    parser.add_argument("--max-retries", type=int, default=0)
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--summary-only", action="store_true", help="print concise comparison JSON")
    parser.add_argument("--output", type=Path, help="save complete evidence to a new file")
    options = vars(parser.parse_args())
    output = options.pop("output")
    brief = options.pop("summary_only")
    if output and output.exists():
        parser.error(f"Evidence file already exists: {output}")
    try:
        evidence = compare(**options)
    except (ValueError, RequestError, OSError) as error:
        parser.error(str(error))
    if output:
        with output.open("x") as stream:
            json.dump(evidence, stream, allow_nan=False)
            stream.write("\n")
    if brief:
        print(json.dumps(concise(evidence, evidence["summary"]), allow_nan=False, indent=2))
    elif not output:
        print(json.dumps(evidence, allow_nan=False))
    if "qualification_error" in evidence:
        return 2
    return 0 if evidence["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
