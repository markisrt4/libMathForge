"""Private Forge Platform integration for one comparable workload group."""

import argparse
import json
from collections import deque
from contextlib import ExitStack
from dataclasses import asdict
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

if __package__:
    from .deployment import python_identity
    from .reporting import PLATFORM_VERSION, summarize, trial_counts
    from .run import MAX_PASSES, MAX_SIZE, SCANNING, WORKLOADS, build_evidence
    from .worker_client import RequestError, Worker, WorkerError
else:
    from deployment import python_identity
    from reporting import PLATFORM_VERSION, summarize, trial_counts
    from run import MAX_PASSES, MAX_SIZE, SCANNING, WORKLOADS, build_evidence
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

    def __init__(self, worker, variant, workload, passes, config, log):
        self.worker = worker
        self.variant = variant
        self.workload = workload
        self.passes = passes
        self.config = config
        self.log = log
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
            timing = self.worker.batch(self.workload, self.passes)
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
            timeout=30):
    """Collect raw evidence for one size and workload across independently loaded builds."""
    paths = [Path(module).resolve() for module in modules]
    if len(paths) < 2 or len(set(paths)) != len(paths):
        raise ValueError("Supply at least two distinct module paths")
    if workload not in WORKLOADS or type(size) is not int or not 1 <= size <= MAX_SIZE:
        raise ValueError("Invalid workload or size")
    if type(passes) is not int or not 1 <= passes <= MAX_PASSES:
        raise ValueError("Invalid passes")
    if type(warmups) is not int or type(repetitions) is not int:
        raise ValueError("Expected integer warmups and repetitions")
    installed, config_type, adapter_type, compare_workloads = platform_api()
    config = config_type(warmups=warmups, repetitions=1, units_per_run=size * passes,
                         categories=("process",))
    observer = python_identity()
    variants = {}
    adapters = []
    log = deque()
    with ExitStack() as stack:
        for path in paths:
            evidence = build_evidence(path.parent)
            profile = evidence["profile"]
            if not profile.get("effective") or not profile.get("compiler"):
                raise ValueError(f"Missing build identity for {path}")
            variant = str(path)
            worker = stack.enter_context(Worker(path, timeout=timeout))
            worker.prepare(size)
            selected = worker.select()
            variants[variant] = {
                **evidence, "native_identity": worker.info.get("native_identity"),
                "pid": worker.info["pid"], "scan_selection": selected,
                "backend": selected["backend"] if workload in SCANNING else "compiler",
                "isa": selected["isa"] if workload in SCANNING else "compiler-baseline",
                "worker_placement": None,
            }
            invocation = Invocation(worker, variant, workload, passes, config, log)
            adapters.append(adapter_type(workload, variant, "item", config,
                                         invocation.action, invocation.check))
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
    parser.add_argument("--workload", choices=WORKLOADS, required=True)
    parser.add_argument("--size", type=int, required=True)
    parser.add_argument("--passes", type=int, default=8)
    parser.add_argument("--warmups", type=int, default=3)
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--interleaved", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--cooldown-celsius", type=float)
    parser.add_argument("--cooldown-seconds", type=float, default=30)
    parser.add_argument("--max-retries", type=int, default=0)
    parser.add_argument("--timeout", type=float, default=30)
    evidence = compare(**vars(parser.parse_args()))
    print(json.dumps(evidence, allow_nan=False))
    if "qualification_error" in evidence:
        return 2
    return 0 if evidence["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
