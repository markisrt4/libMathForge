"""Validate persisted comparative evidence without running workers or Forge Platform."""

import math
from pathlib import Path
from statistics import median

if __package__:
    from . import batch_normalization as batches, compiler_study
    from .precision import NORMS, RANGES, routing, variants as precision_variants
    from .precision import EXPONENTS, FORMATS, PERIOD, SHAPES, consistent, errors, exponent, fixture, oracle
    from .deployment import reconcile_group
    from .run import MAX_PASSES, MAX_SIZE, WORKLOADS, execution_labels, scan_request
    from .worker_client import valid_batch
else:
    import batch_normalization as batches
    import compiler_study
    from precision import NORMS, RANGES, routing, variants as precision_variants
    from precision import EXPONENTS, FORMATS, PERIOD, SHAPES, consistent, errors, exponent, fixture, oracle
    from deployment import reconcile_group
    from run import MAX_PASSES, MAX_SIZE, WORKLOADS, execution_labels, scan_request
    from worker_client import valid_batch


PLATFORM_VERSION = (Path(__file__).resolve().parents[1] / "cmake" / "ForgePlatform.version").read_text().strip()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def build_key(profile):
    return profile["compiler"], profile["target"], profile["configuration"]


def portable(profile):
    return profile["effective"] == "portable" and profile["backend"] == "portable"


def count(value, minimum=0):
    require(type(value) is int and value >= minimum, "Invalid count")
    return value


def positive(value):
    require(type(value) in (int, float) and math.isfinite(value) and value > 0,
            "Expected a finite positive measurement")
    return value


def batch(timing, items, request=None, clock="native_elapsed_ns"):
    if request is not None:
        require(timing["actual"] == request, "Unexpected scan execution")
    require(not ("api_elapsed_ns" in timing and "native_elapsed_ns" in timing), "Ambiguous timing")
    native = timing[clock]
    trip = timing["round_trip_elapsed_ns"]
    overhead = timing["overhead_ns"]
    require(valid_batch(native, trip, timing["processed_items"], items)
            and type(overhead) is int and overhead == trip - native, "Invalid worker timing")
    return positive(items * 1e9 / native), positive(items * 1e9 / trip), overhead


def controller_measurement(measurement, variant, config, timing):
    observed = measurement["config"]
    require(count(observed["repetitions"]) == 1 and count(observed["warmups"]) == config["warmups"]
            and positive(observed["units_per_run"]) == config["units_per_run"]
            and positive(observed["interval_seconds"]) == config["interval_seconds"],
            "Invalid measurement configuration")
    require(measurement["name"] == variant and measurement["kind"] == "callable"
            and measurement["config"] == config and len(measurement["trials"]) == 1,
            "Mismatched controller trial")
    trial = measurement["trials"][0]
    seconds = positive(trial["elapsed_seconds"])
    rate = positive(config["units_per_run"] / seconds)
    require(trial["returncode"] is None and positive(measurement["elapsed_seconds"]) == seconds
            and seconds >= timing["round_trip_elapsed_ns"] / 1e9
            and all(math.isclose(positive(row["units_per_second"]), rate, rel_tol=1e-12)
                    for row in (trial, measurement)), "Inconsistent controller timing")


def explicit_scan(variants, workload):
    """Validate one module, one isolated worker per requested implementation."""
    require(workload == "scan" and "scalar" in variants, "Expected an explicit scalar scan baseline")
    baseline = variants["scalar"]
    module = baseline["module"]
    require(isinstance(module, str) and Path(module).is_absolute(), "Missing scan module")
    profile = baseline["profile"]
    require(profile["effective"] == "runtime-dispatch" and profile["backend"] == "highway",
            "Explicit scans require a Highway runtime-dispatch build")
    pids = set()
    for target, variant in variants.items():
        request = scan_request(target)
        require(variant["module"] == module and variant["profile"] == profile
                and variant["commands"] == baseline["commands"], "Different explicit scan builds")
        require(isinstance(variant["available_targets"], list) and target in variant["available_targets"],
                "Unavailable scan candidate")
        require(variant["requested"] == request == variant["scan_selection"],
                "Requested scan differs from observed selection")
        pids.add(count(variant["pid"], 1))
    require(len(pids) == len(variants), "Expected isolated candidate workers")


LEGACY_ERRORS = {"components", "nonfinite", "max_absolute", "max_absolute_decimal",
                 "max_relative", "max_ulp"}


def precision_baseline(report, replay=None):
    variants = report["variants"]
    name, domain, n = report["workload"], report["input_range"], report["size"]
    study = report.get("compiler_study")
    legacy = precision_variants(name, legacy=True)
    plan = legacy if set(variants) == set(legacy) else precision_variants(name)
    if study:
        selected = precision_variants(name)[study["variant"]]
        plan = dict.fromkeys(variants, selected)
    require(set(variants) == set(plan) and (domain in EXPONENTS or (name in NORMS and domain in RANGES)),
            "Invalid precision comparison")
    baseline = next(iter(variants.values())) if study else variants["fp64"]
    historical = not study and set(baseline["precision"]["errors"]) == LEGACY_ERRORS
    width, components = SHAPES[name]
    pids = set()
    for label, variant in variants.items():
        fmt, method = plan[label]
        pids.add(count(variant["pid"], 1))
        require((study or all(variant[k] == baseline[k] for k in ("profile", "module", "commands")))
                and variant["commands"]["precision.cpp"] and variant["module"]
                and variant["scan_selection"] is None and "requested" not in variant
                and (variant["backend"], variant["isa"]) == execution_labels(name, None),
                "Mismatched precision build or selection")
        probe = variant["precision"]
        elements = width*n + components*(1 if name == "fp_statistics" else n)
        require(probe["format"] == fmt and probe["range"] == domain and probe["fixture_period"] == PERIOD
                and probe["buffer_bytes"] == elements * (4 if fmt == "fp32" else 8),
                "Mismatched precision fixture")
        require(probe["scale_exponent"] == exponent(domain, FORMATS[fmt]), "Invalid input scale")
        seed = fixture(width, domain, FORMATS[fmt])
        paths = routing(seed, width, FORMATS[fmt], n, method)
        require(probe.get("method") == method and probe.get("routing") == paths,
                "Invalid algorithm or range utilization")
        expected = oracle(name, seed, n, 180)
        values = probe["observed"]
        require(len(values) == len(expected) and all(type(v) is float and math.isfinite(v) for v in values),
                "Missing finite precision observations")
        metrics = errors(values, expected, FORMATS[fmt])
        recorded = probe["errors"]
        fields = LEGACY_ERRORS if historical else metrics.keys()
        require(isinstance(recorded, dict) and recorded.keys() == fields
                and all(type(recorded[k]) is type(metrics[k]) and recorded[k] == metrics[k] for k in fields)
                and consistent(name, domain, FORMATS[fmt], n, metrics, values, expected),
                "Invalid precision errors")
        if replay is not None:
            replay[label] = metrics
    require(len(pids) == len(plan), "Expected separate precision workers")
    return "fp64"


def identity(variants, workload):
    require(len(variants) >= 2, "Expected at least two variants")
    explicit = any("requested" in variant for variant in variants.values())
    if explicit:
        explicit_scan(variants, workload)
    builds = set()
    baselines = []
    for name, variant in variants.items():
        profile = variant["profile"]
        key = build_key(profile)
        require(all(isinstance(value, str) and value.strip() for value in
                    (*key, profile["effective"], profile["backend"], variant["backend"], variant["isa"])),
                "Missing build or backend identity")
        builds.add((*key, profile["compiler_target"], profile["mathforge"]))
        scan = variant["scan_selection"]
        actual = execution_labels(workload, scan)
        require(actual == (variant["backend"], variant["isa"]), "Inconsistent backend or ISA")
        if portable(profile) or (explicit and name == "scalar"):
            require(scan == {"backend": "portable", "isa": "scalar"}, "Invalid portable selection")
            baselines.append(name)
    require(len(builds) == 1, "Different compiler, target, configuration or library version")
    require(len(baselines) == 1, "Expected one portable baseline")
    return baselines[0]


def trial(row, report):
    controller = row["controller"]
    worker = row["worker"]
    config = report["trial_config"]
    reason = controller["reason"]
    require(controller["workload"] == report["workload"] and controller["unit"] == "item",
            "Different workload or unit")
    measurement = controller["measurement"]
    if worker is None:
        require(reason in ("temperature_unavailable", "cooldown_exhausted")
                and measurement is None and controller["parity"] is False, "Missing worker evidence")
        return None
    require(worker["variant"] == controller["variant"] and worker["parity"] is controller["parity"]
            and count(worker["size"], 1) == report["size"] and count(worker["passes"], 1) == report["passes"],
            "Mismatched worker attempt")
    candidate = report["variants"][controller["variant"]]
    request = candidate.get("requested")
    clock = "native_elapsed_ns"
    if "batch_config" in report and candidate["batch"]["timer"] == "api":
        clock = "api_elapsed_ns"
    for warmup in worker["warmups"]:
        batch(warmup, config["units_per_run"], request, clock)
    timing = worker["measured"]
    sample = batch(timing, config["units_per_run"], request, clock) if timing is not None else None
    if measurement is not None:
        require(sample is not None and len(worker["warmups"]) == config["warmups"]
                and worker["parity"] is True and worker["failure"] is None, "Invalid measured attempt")
        controller_measurement(measurement, controller["variant"], config, timing)
    if reason is not None:
        require(isinstance(reason, str) and reason and worker["parity"] is True
                and worker["failure"] is None and (measurement is not None or
                (timing is None and not worker["warmups"])), "Inconsistent rejected attempt")
        return None
    require(measurement is not None, "Missing controller trial")
    affinity = tuple(controller["before"]["affinity"])
    after = tuple(controller["after"]["affinity"])
    require(affinity and affinity == after and len(set(affinity)) == len(affinity)
            and all(type(cpu) is int and cpu >= 0 for cpu in affinity + after),
            "Unstable observer affinity")
    return affinity, sample


def trial_counts(report):
    """Count controller outcomes even when the comparison is incomplete."""
    counts = {name: {"accepted": 0, "rejected": 0} for name in report["variants"]}
    for row in report["attempts"]:
        result = row["controller"]
        outcome = "accepted" if result["reason"] is None else "rejected"
        counts[result["variant"]][outcome] += 1
    return counts


def _summarize(report):
    require(count(report["schema"]) == count(report["schema_version"]) == 2 and report["forge_platform"] == PLATFORM_VERSION,
            f"Expected a Forge Platform {PLATFORM_VERSION} schema 2 comparison")
    require(report["complete"] is True, "Incomplete comparison cannot qualify speedups")
    workload = report["workload"]
    require(workload in (*WORKLOADS, *SHAPES) and count(report["size"], 1) <= MAX_SIZE
            and count(report["passes"], 1) <= MAX_PASSES, "Invalid workload dimensions")
    items = report["size"] * report["passes"]
    repetitions = count(report["repetitions"], 1)
    retries = count(report["retries_used"])
    config = report["trial_config"]
    require(count(report["processed_items_per_batch"]) == items
            and positive(config["units_per_run"]) == items
            and count(config["warmups"]) == count(report["warmups"])
            and count(config["repetitions"]) == 1 and tuple(config["categories"]) == ("process",)
            and positive(config["interval_seconds"]) and retries <= count(report["max_retries"]),
            "Invalid trial configuration")
    variants = report["variants"]
    research = workload in SHAPES
    replay = {}
    study = "compiler_study" in report
    require(study == any("study" in v for v in variants.values()), "Missing compiler study identity")
    if study:
        require("batch_config" not in report and set(report["compiler_study"]) == {"variant"},
                "Invalid study selection")
        baseline = compiler_study.validate(variants, workload)
        if len({v["study"]["inline"] for v in variants.values()}) > 1:
            require(workload in NORMS, "Inlining comparisons require a specialized norm workload")
        if research:
            precision_baseline(report, replay)
            observed = variants[baseline]["precision"]["observed"]
            require(all(v["precision"]["observed"] == observed for v in variants.values()),
                    "Compiler variants disagree on precision outputs")
        else:
            require(report["compiler_study"]["variant"] is None and all(
                v["scan_selection"] == {"backend": "portable", "isa": "scalar"} and
                (v["backend"], v["isa"]) == execution_labels(workload, v["scan_selection"])
                for v in variants.values()), "Different native study selections")
    elif "batch_config" in report:
        batches.validate(report)
    else:
        baseline = precision_baseline(report, replay) if research else identity(variants, workload)
    samples = {name: [] for name in variants}
    counts = trial_counts(report)
    affinities = set()
    for index, row in enumerate(report["attempts"], 1):
        require(count(row["attempt"]) == index, "Invalid attempt sequence")
        name = row["controller"]["variant"]
        result = trial(row, report)
        if result is not None:
            affinity, sample = result
            affinities.add(affinity)
            samples[name].append(sample)
    require(len(affinities) == 1 and len(report["attempts"]) == len(variants) * repetitions + retries
            and all(len(rows) == repetitions for rows in samples.values()),
            "Inconsistent affinity, accepted trial count or retry count")
    if "batch_config" in report:
        return batch_summary(report, samples, counts)
    reference = median(sample[0] for sample in samples[baseline])
    summary = {}
    associations = ([{} for _ in variants] if research and not study else
                    reconcile_group((report.get("python_identity"), v) for v in variants.values()))
    for (name, rows), deployment in zip(samples.items(), associations, strict=True):
        native, trip, overhead = zip(*rows)
        center = median(native)
        variant = variants[name]
        summary[name] = {
            **deployment,
            **({"requested": variant["requested"]} if "requested" in variant else {}),
            "profile": variant["profile"]["effective"], "backend": variant["backend"],
            "isa": variant["isa"], **counts[name],
            "median_native_items_per_second": center,
            "native_mad_items_per_second": median(abs(rate - center) for rate in native),
            "native_speedup": positive(center / reference),
            "median_round_trip_items_per_second": median(trip),
            "median_overhead_ns": median(overhead),
        }
        if study:
            meta = variant["study"]
            require(deployment["identity_status"] not in ("deployment_mismatch", "build_mismatch"),
                    "Compiler deployment mismatch")
            if "algorithm_controls" in meta:
                summary[name]["algorithm_controls"] = compiler_study.algorithm_evidence.compare_controls(
                    meta, variants[baseline]["study"])
            elif "algorithm" in meta:
                assessment = compiler_study.algorithm_evidence.assessment
                outcome = assessment(meta)
                original = assessment(variants[baseline]["study"])["observed"]
                outcome["changed_from_default"] = (
                    original != outcome["observed"]
                    if {original, outcome["observed"]} <= {"call", "inlined"} else None)
                summary[name]["algorithm_inlining"] = outcome
            if "lto" in meta:
                summary[name].update(compiler_study.cost_summary(meta))
            summary[name].update(level=meta["level"], inline=meta["inline"], module_bytes=meta["module_bytes"])
        if research:
            probe = variant["precision"]
            summary[name].update({k: probe[k] for k in ("format", "range", "scale_exponent", "buffer_bytes")})
            summary[name]["errors"] = replay[name]
            if workload in NORMS:
                summary[name].update(method=probe["method"], routing=probe.get("routing"))
                if not study:
                    robust = median(sample[0] for sample in samples[probe["format"]])
                    summary[name]["speedup_vs_robust"] = positive(center / robust)
            summary[name]["relative_mad"] = summary[name]["native_mad_items_per_second"] / center
    if study:
        result = {"compiler_baseline": baseline, "variants": summary}
        if "algorithm_controls" in variants[baseline]["study"]:
            # The same module evidence accompanies every workload. Parity and
            # timing identify the executed workload, never individual edges.
            result["inlining_evidence"] = {
                "scope": "static_forward_ecef_chain",
                "measured_workload": workload,
                "comparison": "primary" if workload == "geodetic_to_ecef" else "collateral",
                "edge_execution": "unmeasured",
            }
        return result
    return {("precision_baseline" if research else "portable_baseline"): baseline, "variants": summary}


def batch_summary(report, samples, counts):
    rates = {key: median(row[0] for row in rows) for key, rows in samples.items()}
    variants = report["variants"]
    summary = {}
    for key, rows in samples.items():
        info = variants[key]["batch"]
        metrics = info["metrics"]
        latency = [report["size"] * 1e9 / rate for rate, _, _ in rows]
        center = median(latency)
        result = {**counts[key], **{k: info[k] for k in (
            "timer", "allocation", "python_row_loop", "input_dtype", "output_dtype",
            "input_bytes", "output_bytes", "rejected_rows")},
            **{k: metrics[k] for k in ("eligible", "invalid_components", "nonfinite",
                                       "unexpected_zero", "max_ulp", "correctly_rounded_fraction")},
            "median_items_per_second": rates[key],
            "mad_items_per_second": median(abs(rate-rates[key]) for rate, _, _ in rows),
            "median_latency_ns": center, "mad_latency_ns": median(abs(t-center) for t in latency),
            "median_round_trip_ns": median(report["processed_items_per_batch"]*1e9/t for _, t, _ in rows),
            "median_overhead_ns": median(t for _, _, t in rows)}
        for base in batches.BASES:
            label = base if info["timer"] == "api" else base+"_kernel"
            valid = result["eligible"] and variants[label]["batch"]["metrics"]["eligible"]
            result["speedup_vs_"+base] = rates[key]/rates[label] if valid else None
        summary[key] = result
    skipped = {key: {k: info[k] for k in ("status", "reason", "rejected_rows")}
               for key, info in report["skipped"].items()}
    return {"batch_config": report["batch_config"], "input_range": report["input_range"],
            "skipped": skipped, "variants": summary}


def summarize(report):
    """Return qualified statistics or raise without dropping any trial."""
    try:
        return _summarize(report)
    except (KeyError, TypeError, IndexError, OverflowError) as error:
        raise ValueError(f"Malformed comparative evidence: {error}") from error


def concise(report, summary):
    """Keep measurements and eligibility visible without raw trials or deployment keys."""
    result = {key: report[key] for key in ("workload", "size", "passes", "complete", "retries_used")}
    if summary is None:
        result["trial_counts"] = report["trial_counts"]
        result["error"] = report.get("qualification_error", "Incomplete comparison")
        return result
    if "batch_config" in report or "compiler_study" in report:
        return {**result, **summary}
    fields = ("requested", "backend", "isa", "accepted", "rejected", "median_native_items_per_second",
              "native_speedup", "identity_status", "identity_eligible")
    baseline = "precision_baseline" if report["workload"] in SHAPES else "portable_baseline"
    result[baseline] = summary[baseline]
    if baseline == "precision_baseline":
        fields += ("range", "scale_exponent", "buffer_bytes", "errors", "relative_mad",
                   "method", "routing", "speedup_vs_robust")
    result["variants"] = {name: {key: row[key] for key in fields if key in row}
                          for name, row in summary["variants"].items()}
    return result
