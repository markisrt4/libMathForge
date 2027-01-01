"""Synthetic reports only. No clocks or platform packages required."""

import copy
import json
import algorithm_evidence
import compiler_study
import precision
import unittest
from unittest.mock import patch

from compare import compare, summarize
from linker_banner import linker_banner, selected_linker
from reporting import PLATFORM_VERSION, concise
from run import GEOMETRIC


class ComparisonTest(unittest.TestCase):
    def setUp(self):
        row = {
            "selection": "default", "workload": "scan", "size": 257, "passes": 2,
            "parity": True, "backend": "portable", "isa": "scalar",
            "affinity_before": [3], "affinity_after": [3],
            "measurement": {
                "config": {"warmups": 1, "repetitions": 3},
                "trials": [{"returncode": None, "units_per_second": n} for n in (8, 10, 80)],
            },
        }
        self.base = {"cpu": {}, "records": [row], "profile": {
            "effective": "portable", "backend": "portable", "compiler": "Clang",
            "target": "Linux/aarch64", "configuration": "Release",
        }}
        self.candidate = copy.deepcopy(self.base)
        self.candidate["profile"].update(effective="runtime-dispatch", backend="highway")
        self.row = self.candidate["records"][0]
        self.row.update(backend="highway", isa="NEON", selection="NEON")

    def test_ratio_uses_median(self):
        self.row["measurement"]["trials"][1]["units_per_second"] = 20
        self.candidate["records"].append({"skipped": "unsupported"})
        result, = compare(self.base, self.candidate)
        self.assertEqual(result["ratio"], 2)

    def test_independent_observers_disagree(self):
        for item, fingerprint in ((self.base, "A"), (self.candidate, "B")):
            profile = item["profile"]
            highway = "" if item is self.base else "1.4"
            profile.update(compiler="Clang 21", highway=highway or "disabled")
            item["python_identity"] = {"state": "complete", "fingerprint": fingerprint}
            item["native_identity"] = {**item["python_identity"], "compiler": "Clang",
                                       "compiler_version": "21", "profile": profile["effective"],
                                       "highway_version": highway}
        result, = compare(self.base, self.candidate)
        self.assertEqual(result["identity_status"], "deployment_mismatch")
        self.assertFalse(result["identity_eligible"])

    def test_reject_unmatched_or_invalid_evidence(self):
        for field, value in (("size", 256), ("affinity_after", [1]), ("parity", False)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                candidate = copy.deepcopy(self.candidate)
                candidate["records"][0][field] = value
                list(compare(self.base, candidate))

    def test_reject_invalid_rates_and_trial_counts(self):
        for value in (-1, 0, float("nan"), float("inf"), True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                candidate = copy.deepcopy(self.candidate)
                candidate["records"][0]["measurement"]["trials"][0]["units_per_second"] = value
                list(compare(self.base, candidate))
        self.row["measurement"]["trials"].pop()
        with self.assertRaises(ValueError):
            list(compare(self.base, self.candidate))

    def test_reject_unknown_or_invalid_affinity(self):
        for affinity in (None, [], [-1], [True], [3, 3]):
            with self.subTest(affinity=affinity), self.assertRaises(ValueError):
                candidate = copy.deepcopy(self.candidate)
                candidate["records"][0].update(affinity_before=affinity, affinity_after=affinity)
                list(compare(self.base, candidate))

    def test_reject_duplicate_baseline(self):
        self.base["records"].append(copy.deepcopy(self.base["records"][0]))
        with self.assertRaisesRegex(ValueError, "Duplicate portable baseline"):
            list(compare(self.base, self.candidate))


class SchemaTwoTest(unittest.TestCase):
    def setUp(self):
        config = {"warmups": 1, "repetitions": 1, "units_per_run": 100,
                  "categories": ["process"], "interval_seconds": 0.1}
        self.report = {
            "schema": 2, "schema_version": 2, "forge_platform": PLATFORM_VERSION, "complete": True,
            "workload": "scan", "size": 50, "passes": 2, "processed_items_per_batch": 100,
            "warmups": 1, "repetitions": 3, "max_retries": 1, "retries_used": 1,
            "trial_config": config, "variants": {}, "attempts": [],
        }

        def timing(ns):
            return {"native_elapsed_ns": ns, "round_trip_elapsed_ns": ns + 10,
                    "overhead_ns": 10, "processed_items": 100}

        for name, backend, isa, durations in (
            ("portable", "portable", "scalar", [100, 100, 100]),
            ("runtime-dispatch", "highway", "NEON", [1, 40, 50, 100]),
        ):
            self.report["variants"][name] = {
                "profile": {"effective": name, "backend": backend, "compiler": "GCC 14",
                            "target": "Linux/aarch64", "compiler_target": "",
                            "configuration": "Release", "mathforge": "0.3.0"},
                "backend": backend, "isa": isa, "scan_selection": {"backend": backend, "isa": isa},
            }
            for ns in durations:
                sample = {"elapsed_seconds": 0.5, "units_per_second": 200}
                measurement = {**sample, "kind": "callable", "name": name,
                               "config": copy.deepcopy(config),
                               "trials": [{**sample, "returncode": None}]}
                controller = {"variant": name, "workload": "scan", "unit": "item", "parity": True,
                              "before": {"affinity": [2]}, "after": {"affinity": [3 if ns == 1 else 2]},
                              "measurement": measurement, "reason": "affinity_changed" if ns == 1 else None}
                worker = {"variant": name, "parity": True, "size": 50, "passes": 2, "failure": None,
                          "warmups": [timing(2)], "measured": timing(ns)}
                self.report["attempts"].append({"attempt": len(self.report["attempts"]) + 1,
                                                "controller": controller, "worker": worker})

    def compiler_report(self, modes=("default", "default"), levels=("O2", "O3"), ltos=None):
        report = self.report
        report["compiler_study"] = {"variant": None}
        report["workload"] = "quaternion_compose"
        self.add_identity()
        builds = report["variants"]
        report["variants"] = {}
        for pid, (old, level, mode) in enumerate(zip(builds, levels, modes, strict=True), 1):
            label = level+"-"+mode
            if ltos:
                label += "-"+ltos[pid-1]
            row = builds[old]
            profile = "portable" if level == "O2" else "auto-vectorized"
            row["profile"].update(requested=profile, effective=profile, host="Linux/aarch64",
                                  backend="portable", provider="ForgePlatform-0.4.2", highway="disabled")
            row["native_identity"].update(profile=profile, highway_version="")
            row.update(module=label+".so", pid=pid, backend="compiler", isa="compiler-baseline",
                       scan_selection={"backend": "portable", "isa": "scalar"})
            row["study"] = dict.fromkeys(("compiler_sha256", "sources_sha256", "module_sha256",
                                          "assembly_sha256", "log_sha256"), "a"*64)
            row["study"].update(level=level, inline=mode, compiler_path="cc", cmake="3.30",
                                generator="Ninja", module_bytes=500, assembly_bytes=800)
            command = f"cc -O3 -fno-fast-math -ffp-contract=off -fno-lto -{level}"
            row["commands"] = dict.fromkeys(compiler_study.STUDY_UNITS, command)
            row["commands"]["precision.cpp"] += f" -DMF_STUDY_{mode.upper()}=1 -Rpass=inline"
            report["variants"][label] = row
            for attempt in report["attempts"]:
                controller = attempt["controller"]
                if controller["variant"] == old:
                    controller.update(variant=label, workload=report["workload"])
                    controller["measurement"]["name"] = label
                    attempt["worker"]["variant"] = label
        return json.loads(json.dumps(report, allow_nan=False))

    def lto_report(self, mode="thin", level="O2"):
        report = self.compiler_report(levels=(level, level), ltos=("disabled", mode))
        for key, row in report["variants"].items():
            meta = row["study"]
            row["native_identity"]["compiler"] = "Clang"
            row["profile"]["compiler"] = "Clang 14"
            meta["lto"] = key.split("-")[-1]
            enabled = meta["lto"] != "disabled"
            flag = "-flto="+mode if enabled else "-fno-lto"
            link = ["cc", "-"+level, "-fno-fast-math", "-ffp-contract=off", "-fuse-ld=lld", flag, "-Wl,-v"]
            remarks = {}
            if enabled:
                link += ["-Wl,--lto-"+level, "-Wl,--lto-CG"+level,
                         "-Wl,--opt-remarks-filename,compiler-lto.yaml", "-Wl,--opt-remarks-format,yaml"]
                remarks["compiler-lto.yaml"+(".thin.1.yaml" if mode == "thin" else "")] = "c"*64
            units = {}
            for unit, command in row["commands"].items():
                argv = command.split() + ([flag] if enabled else []) + ["-c", unit, "-o", unit+".o"]
                row["commands"][unit] = " ".join(argv)
                units[unit] = {"argv": argv, "elapsed_ns": 2, "peak_rss_kib": 16}
                link.append(unit+".o")
            meta["cost"] = {
                "build_argv": ["cmake", "--build", ".", "--target", "mathforge_bench",
                               "--parallel", "1", "--verbose"],
                "build_elapsed_ns": 100, "compile": units, "log_sha256": meta["log_sha256"],
                "remarks": remarks, "link": {"argv": link, "module_sha256": meta["module_sha256"],
                    "elapsed_ns": 10, "peak_rss_kib": 32, "linker_version": "LLD 14"}}
        return json.loads(json.dumps(report))

    def test_algorithm_edge_observations(self):
        for target, caller in algorithm_evidence.CALLERS.items():
            caller = ("mathforge::bench::" if caller == "forward" else "mathforge::") + caller + "()"
            callee = "mathforge::"+target+"()"
            assembly = (f"0001 <{caller}>:\n  12: e8 00 callq 0x42 <{callee}@plt>\n"
                        f"0002 <unrelated()>:\n  20: bl 42 <{callee}>\n")
            missed = f"remark: {callee} not inlined into {caller}"
            edges = algorithm_evidence.collect(target, [missed], assembly, None, {})
            meta = {"algorithm": target, "algorithm_inline": "noinline", "edges": edges}
            result = algorithm_evidence.assessment(meta)
            self.assertTrue(result["request_verified"])
            self.assertEqual(result["direct_calls"], 1)
            meta["algorithm_inline"] = "forced"
            self.assertFalse(algorithm_evidence.assessment(meta)["request_verified"])
            edges["inlined"].append(f"remark: {callee} inlined into {caller}")
            self.assertEqual(algorithm_evidence.assessment(meta)["observed"], "mixed")
            edges["calls"].clear()
            self.assertTrue(algorithm_evidence.assessment(meta)["request_verified"])
            edges["inlined"].clear()
            self.assertIsNone(algorithm_evidence.assessment(meta)["request_verified"])

    def test_link_time_edge(self):
        record = ("--- !Passed\nPass: inline\nName: Inlined\n"
                  "Function: _ZN9mathforge19normalized_geodeticENS_13GeodeticPointE\n"
                  "Args:\n  - Callee: _ZN9mathforge11wrap_signedEd\n...\n")
        self.assertTrue(algorithm_evidence.inline_remark(record, "wrap_signed"))
        self.assertFalse(algorithm_evidence.inline_remark(record.replace("!Passed", "!Missed"), "wrap_signed"))
        self.assertFalse(algorithm_evidence.inline_remark(record.replace("normalized_geodetic", "other"),
                                                          "wrap_signed"))

    def algorithm_report(self, combined=False, baseline="default"):
        report = self.lto_report()
        report["workload"] = "geodetic_to_ecef"
        old = report.pop("variants")
        report["variants"] = {}
        labels = {}
        for index, (key, control) in enumerate(zip(old, (baseline, "forced"), strict=True)):
            row = copy.deepcopy(old["O2-default-thin"])
            meta = row["study"]
            edges = {"inlined": [], "calls": []}
            if index:
                edges["inlined"].append("remark: mathforge::wrap_signed(double) inlined into "
                                        "mathforge::normalized_geodetic(mathforge::GeodeticPoint)")
            else:
                edges["calls"].append(["mathforge::normalized_geodetic(mathforge::GeodeticPoint)",
                                       "  10: bl 0x123 <mathforge::wrap_signed(double)>"])
            if combined:
                controls = dict(geodetic_to_ecef=control,
                                normalized_geodetic="noinline" if index else "default", wrap_signed="default")
                observations = {key: {"inlined": [], "calls": []} for key in controls}
                observations["wrap_signed"] = edges
                if index:
                    observations["geodetic_to_ecef"]["frame"] = {
                        "pc": "0x12", "stack": ["mathforge::geodetic_to_ecef()", "mathforge::bench::forward()"]}
                meta.update(algorithm_controls=controls, edges=observations)
                flags = ["-g"] + [f"-DMF_ALGORITHM_{k}={v}" for k, v in controls.items()]
            else:
                meta.update(algorithm="wrap_signed", algorithm_inline=control, edges=edges)
                flags = ["-DMF_ALGORITHM_TARGET_wrap_signed=1", "-DMF_ALGORITHM_"+control.upper()+"=1"]
            for unit, command in meta["cost"]["compile"].items():
                if unit != "precision.cpp":
                    command["argv"].extend(flags + ["-include", "algorithm_inline.hpp", "-Rpass=inline"])
                    row["commands"][unit] = " ".join(command["argv"])
            label = labels[key] = compiler_study.label(meta)
            row.update(pid=index+1, module=label+".so")
            report["variants"][label] = row
        for attempt in report["attempts"]:
            controller = attempt["controller"]
            label = labels[controller["variant"]]
            controller.update(variant=label, workload=report["workload"])
            controller["measurement"]["name"] = attempt["worker"]["variant"] = label
        return report, labels["O2-default-thin"]

    @patch("algorithm_evidence.shutil.which", return_value="addr2line")
    @patch("algorithm_evidence.subprocess.run")
    def test_linked_inline_chain(self, run, which):
        run.return_value.stdout = ("0x0012\n_ZN9mathforge19normalized_geodeticEfv\nx.cpp:1\n"
                                   "_ZN9mathforge16geodetic_to_ecefEfv\nx.cpp:2\n"
                                   "_ZN9mathforge5bench7forwardEfv\ny.cpp:3\n")
        listing = "0001 <mathforge::bench::forward()>:\n  12: bl 42 <mathforge::wrap_signed(double)>"
        edges = algorithm_evidence.collect_edges(algorithm_evidence.CALLERS, [], listing, None, {}, "module.so")
        for name in ("normalized_geodetic", "geodetic_to_ecef"):
            self.assertEqual(edges[name]["frame"]["pc"], "0x12")
        self.assertEqual(len(edges["wrap_signed"]["calls"]), 1)
        which.return_value = None
        missing = algorithm_evidence.collect_edges(algorithm_evidence.CALLERS, [], listing, None, {}, "module.so")
        self.assertNotIn("frame", missing["geodetic_to_ecef"])

    def test_combined_replay(self):
        report, forced = self.algorithm_report(True)
        summary = summarize(json.loads(json.dumps(report, sort_keys=True)))
        self.assertEqual(summary["compiler_baseline"], "O2-default-thin-ecef-default-default-default")
        outcomes = summary["variants"][forced]["algorithm_controls"]
        self.assertTrue(outcomes["geodetic_to_ecef"]["request_verified"])
        self.assertIsNone(outcomes["normalized_geodetic"]["request_verified"])
        self.assertEqual(outcomes["wrap_signed"]["requested"], "default")
        self.assertTrue(outcomes["wrap_signed"]["changed_from_default"])
        meta = report["variants"][forced]["study"]
        meta["edges"]["geodetic_to_ecef"]["frame"]["stack"].reverse()
        with self.assertRaisesRegex(ValueError, "Unrelated inline frame"):
            summarize(report)
        report, forced = self.algorithm_report(True, "noinline")
        with self.assertRaisesRegex(ValueError, "matched algorithm default"):
            summarize(report)
        report, forced = self.algorithm_report(True)
        report["variants"][forced]["study"]["lto"] = "full"
        with self.assertRaisesRegex(ValueError, "fixed optimization"):
            summarize(report)

    def test_combined_geometry_replay(self):
        report, forced = self.algorithm_report(True)
        original = summarize(report)
        self.assertEqual(original["inlining_evidence"]["comparison"], "primary")
        report["summary"] = original  # Replay must derive scope from validated trials.
        for workload in GEOMETRIC:
            if workload == "geodetic_to_ecef":
                continue
            with self.subTest(workload=workload):
                report["workload"] = workload
                for attempt in report["attempts"]:
                    attempt["controller"]["workload"] = workload
                replay = json.loads(json.dumps(report))
                summary = concise(replay, summarize(replay))
                self.assertEqual(summary["compiler_baseline"], original["compiler_baseline"])
                self.assertEqual(summary["inlining_evidence"], {
                    "scope": "static_forward_ecef_chain", "measured_workload": workload,
                    "comparison": "collateral", "edge_execution": "unmeasured"})
                self.assertEqual(summary["variants"][forced]["algorithm_controls"],
                                 original["variants"][forced]["algorithm_controls"])

    def test_collateral_guards(self):
        report, forced = self.algorithm_report(True)
        variants = report["variants"]
        with self.assertRaisesRegex(ValueError, "geometric workload"):
            compiler_study.validate(variants, "scan")
        candidate = variants[forced]["study"]
        mode = candidate.pop("lto")
        with self.assertRaisesRegex(ValueError, "explicit LTO"):
            compiler_study.validate(variants, "frame_transform")
        candidate["lto"] = mode
        digest = candidate["sources_sha256"]
        candidate["sources_sha256"] = "b"*64
        with self.assertRaisesRegex(ValueError, "differing compiler"):
            compiler_study.validate(variants, "segment_distance")
        candidate["sources_sha256"] = digest
        report["workload"] = "ecef_to_geodetic"
        with self.assertRaisesRegex(ValueError, "Different workload"):
            summarize(report)
        for attempt in report["attempts"]:
            attempt["controller"]["workload"] = report["workload"]
            attempt["controller"]["parity"] = attempt["worker"]["parity"] = False
        with self.assertRaisesRegex(ValueError, "Invalid measured attempt"):
            summarize(report)

    def test_single_function_still_requires_forward(self):
        report, _ = self.algorithm_report()
        with self.assertRaisesRegex(ValueError, "forward ECEF"):
            compiler_study.validate(report["variants"], "frame_transform")

    def test_algorithm_study_replay(self):
        report, forced = self.algorithm_report()
        summary = summarize(json.loads(json.dumps(report)))
        result = summary["variants"][forced]["algorithm_inlining"]
        self.assertTrue(result["request_verified"])
        self.assertTrue(result["changed_from_default"])
        candidate = report["variants"][forced]
        candidate["study"]["edges"]["inlined"][0] = "remark: unrelated inlined into caller"
        with self.assertRaisesRegex(ValueError, "Unrelated inline"):
            summarize(report)
        candidate["study"]["edges"]["inlined"].clear()
        candidate["study"]["level"] = "O3"
        with self.assertRaisesRegex(ValueError, "Change only"):
            summarize(report)

    def test_distribution_linker_banners(self):
        debian = "Debian LLD 19.1.7 (compatible with GNU linkers)"
        for driver, banner in (("lld", debian), ("lld", "LLD 19.1.7"),
                               ("bfd", "Debian GNU ld (GNU Binutils for Debian) 2.44"),
                               ("bfd", "GNU ld (GNU Binutils) 2.42")):
            with self.subTest(banner=banner):
                family = selected_linker(["cc", "-fuse-ld="+driver, "-Wl,-v"])
                text = f"remark: inlining\n{banner}\r\nother diagnostics\n"
                self.assertEqual(linker_banner(text, family), banner)
        report = self.lto_report()
        for variant in report["variants"].values():
            variant["study"]["cost"]["link"]["linker_version"] = debian
        summary = summarize(json.loads(json.dumps(report)))
        self.assertEqual(summary["variants"]["O2-default-thin"]["linker_version"], debian)
        link = report["variants"]["O2-default-thin"]["study"]["cost"]["link"]
        for invalid in (debian.removeprefix("Debian "), "Debian GNU ld 2.44",
                        "Debian LLD", "warning: LLD 19.1.7", debian+"\nextra",
                        debian+"\nLLD 18.0.0"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                link["linker_version"] = invalid
                summarize(report)

    def test_lto_cost_and_throughput(self):
        for level in ("O2", "O3"):
            for mode in ("full", "thin"):
                summary = summarize(self.lto_report(mode, level))
                self.assertEqual(summary["compiler_baseline"], level+"-default-disabled")
                candidate = summary["variants"][level+"-default-"+mode]
                self.assertEqual(candidate["native_speedup"], 2)
                self.assertEqual(candidate["compile_elapsed_ns"], 2*len(compiler_study.STUDY_UNITS))
                self.assertEqual(candidate["link_peak_rss_kib"], 32)

    def test_lto_rejects_inconsistent_evidence(self):
        for field in ("late_disable", "contract", "missing_remarks", "object", "peak", "time", "linker", "digest"):
            report = self.lto_report()
            row = report["variants"]["O2-default-thin"]
            cost = row["study"]["cost"]
            link = cost["link"]
            if field == "late_disable":
                cost["compile"]["native.cpp"]["argv"].append("-fno-lto")
                row["commands"]["native.cpp"] += " -fno-lto"
            elif field == "contract":
                link["argv"].append("-ffp-contract=fast")
            elif field == "missing_remarks":
                cost["remarks"].clear()
            elif field == "object":
                link["argv"].remove("precision.cpp.o")
            elif field == "peak":
                link["peak_rss_kib"] = 0
            elif field == "time":
                cost["build_elapsed_ns"] = 9
            elif field == "linker":
                link["linker_version"] = "GNU ld 2"
            else:
                link["module_sha256"] = "0"*64
            with self.subTest(field=field), self.assertRaises(ValueError):
                summarize(report)

    def test_gcc_full_only(self):
        flags = ["-fno-lto", "-flto", "-flto-partition=none"]
        self.assertEqual(compiler_study.lto_options("unit", flags, {"lto": "full"}, "GNU"), [])
        with self.assertRaisesRegex(ValueError, "ThinLTO"):
            compiler_study.lto_options("unit", flags, {"lto": "thin"}, "GNU")

    def test_level_replay(self):
        report = self.compiler_report()
        result = summarize(report)
        self.assertEqual(result["compiler_baseline"], "O2-default")
        self.assertEqual(result["variants"]["O3-default"]["native_speedup"], 2)
        for option in ("-Ofast", "-ffast-math", "-ffp-contract=fast", "-freciprocal-math",
                       "-O2", "-march=native"):
            changed = copy.deepcopy(report)
            changed["variants"]["O3-default"]["commands"]["precision.cpp"] += " "+option
            with self.subTest(option=option), self.assertRaises(ValueError):
                summarize(changed)

    def test_inline_axis(self):
        report = self.compiler_report(("default", "forced"), ("O3", "O3"))
        self.assertEqual(compiler_study.validate(report["variants"]), "O3-default")
        with self.assertRaisesRegex(ValueError, "norm workload"):
            summarize(report)

    def test_fixed_precision_inline_replay(self):
        report = self.compiler_report(("default", "noinline"), ("O2", "O2"))
        name = "range_magnitude"
        report.update(workload=name, input_range="ordinary", compiler_study={"variant": "fp64"})
        for attempt in report["attempts"]:
            attempt["controller"]["workload"] = name
        seed = precision.fixture(3, "ordinary", "d")
        refs = precision.oracle(name, seed, report["size"], 180)
        observed = list(map(float, refs))
        for row in report["variants"].values():
            row.update(scan_selection=None, precision={
                "format": "fp64", "method": "robust", "range": "ordinary",
                "fixture_period": precision.PERIOD, "buffer_bytes": report["size"]*4*8,
                "scale_exponent": 0, "observed": observed,
                "errors": precision.errors(observed, refs, "d")})
        result = summarize(report)
        self.assertEqual(result["compiler_baseline"], "O2-default")
        self.assertEqual(result["variants"]["O2-noinline"]["errors"]["max_ulp"], 0)
        report["variants"]["O2-noinline"]["precision"]["method"] = "scaled"
        with self.assertRaisesRegex(ValueError, "algorithm"):
            summarize(report)

    def test_mixed_compiler_axes(self):
        with self.assertRaisesRegex(ValueError, "one compiler variable"):
            summarize(self.compiler_report(("default", "noinline")))

    def test_conversion_directions_cannot_be_mixed(self):
        for variant in self.report["variants"].values():
            variant.update(backend="compiler", isa="compiler-baseline")
        for name in ("geodetic_to_ecef", "ecef_to_geodetic"):
            self.report["workload"] = name
            for attempt in self.report["attempts"]:
                attempt["controller"]["workload"] = name
            result = summarize(self.report)
            self.assertEqual(result["variants"]["portable"]["accepted"], 3)
        self.report["attempts"][0]["controller"]["workload"] = "geodetic_to_ecef"
        with self.assertRaisesRegex(ValueError, "Different workload"):
            summarize(self.report)

    def add_identity(self):
        observer = {"state": "complete", "fingerprint": "deployment-A"}
        self.report["python_identity"] = observer
        for name, variant in self.report["variants"].items():
            highway = "" if name == "portable" else "1.4.0"
            variant["profile"]["highway"] = highway or "disabled"
            variant["native_identity"] = {
                **observer, "compiler": "GCC", "compiler_version": "14",
                "profile": name, "highway_version": highway,
            }

    def explicit_report(self):
        self.add_identity()
        variants = self.report["variants"]
        dispatch = variants["runtime-dispatch"]
        labels = {"portable": "scalar", "runtime-dispatch": "NEON_WITHOUT_AES"}
        self.report["variants"] = {}
        for pid, (name, target) in enumerate(labels.items(), 1):
            actual = {"backend": variants[name]["backend"], "isa": target}
            self.report["variants"][target] = {
                **copy.deepcopy(dispatch), **actual, "pid": pid, "module": "/test/bench.so",
                "commands": {"native.cpp": "c++"}, "available_targets": list(labels.values()),
                "requested": actual.copy(), "scan_selection": actual.copy(),
            }
        for attempt in self.report["attempts"]:
            worker = attempt["worker"]
            controller = attempt["controller"]
            target = labels[worker["variant"]]
            worker["variant"] = controller["variant"] = controller["measurement"]["name"] = target
            for timing in (*worker["warmups"], worker["measured"]):
                timing["actual"] = self.report["variants"][target]["scan_selection"].copy()

    def test_same_build_scalar_baseline(self):
        self.explicit_report()
        result = summarize(self.report)
        self.assertEqual(result["portable_baseline"], "scalar")
        row = result["variants"]["NEON_WITHOUT_AES"]
        self.assertTrue(row["identity_eligible"])
        self.assertEqual(row["native_speedup"], 2)
        self.assertEqual(row["policy_identity"]["profile"], "runtime-dispatch")

    def test_concise_summary(self):
        self.explicit_report()
        output = concise(self.report, summarize(self.report))
        self.assertNotIn("attempts", output)
        row = output["variants"]["NEON_WITHOUT_AES"]
        self.assertEqual(row["native_speedup"], 2)
        self.assertEqual(row["requested"]["isa"], row["isa"])
        self.assertEqual(row["rejected"], 1)
        self.assertNotIn("policy_identity", row)
        self.report.update(complete=False, trial_counts={"scalar": {"accepted": 1}})
        incomplete = concise(self.report, None)
        self.assertNotIn("variants", incomplete)
        self.assertEqual(incomplete["trial_counts"], self.report["trial_counts"])

    def test_explicit_provenance_required(self):
        self.explicit_report()
        for field, value in (("pid", 1), ("module", "/other.so"), ("available_targets", ["scalar"]),
                             ("requested", {"backend": "portable", "isa": "scalar"}),
                             ("scan_selection", {"backend": "highway", "isa": "NEON"})):
            report = copy.deepcopy(self.report)
            report["variants"]["NEON_WITHOUT_AES"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                summarize(report)
        for phase in ("warmups", "measured"):
            report = copy.deepcopy(self.report)
            worker = report["attempts"][-1]["worker"]
            timing = worker["warmups"][0] if phase == "warmups" else worker["measured"]
            timing["actual"] = {"backend": "portable", "isa": "scalar"}
            with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, "execution"):
                summarize(report)

    def test_exact_policy_identity(self):
        self.add_identity()
        rows = summarize(self.report)["variants"]
        self.assertFalse(rows["portable"]["identity_eligible"])
        row = rows["runtime-dispatch"]
        self.assertTrue(row["identity_eligible"])
        self.assertEqual(row["policy_identity"], {
            "deployment": "deployment-A", "compiler": "GCC", "compiler_version": "14",
            "profile": "runtime-dispatch", "highway_version": "1.4.0",
        })

    def test_diagnostic_only_identity(self):
        for field, value, status in (
            ("fingerprint", "deployment-B", "deployment_mismatch"),
            ("fingerprint", "", "partial"), ("state", "partial", "partial"),
            ("state", "unavailable", "unavailable"), ("compiler", "Clang", "build_mismatch"),
            ("compiler_version", "15", "build_mismatch"), ("profile", "native-local", "build_mismatch"),
            ("highway_version", "unknown", "partial"), ("highway_version", "1.2", "build_mismatch"),
        ):
            with self.subTest(field=field, value=value):
                self.add_identity()
                variant = self.report["variants"]["runtime-dispatch"]
                variant["native_identity"][field] = value
                variant.update(identity_eligible=True, policy_identity={"deployment": "stale"})
                row = summarize(self.report)["variants"]["runtime-dispatch"]
                self.assertEqual(row["identity_status"], status)
                self.assertFalse(row["identity_eligible"])
                self.assertIsNone(row["policy_identity"])
                self.assertEqual(row["native_speedup"], 2)

    def test_all_sources_required(self):
        for source in ("legacy", "observer", "baseline"):
            if source != "legacy":
                self.add_identity()
                if source == "observer":
                    self.report["python_identity"]["state"] = "partial"
                else:
                    self.report["variants"]["portable"]["native_identity"]["fingerprint"] = "other"
            row = summarize(self.report)["variants"]["runtime-dispatch"]
            self.assertFalse(row["identity_eligible"])
            self.assertIsNone(row["policy_identity"])

    def test_native_median_and_dispersion_exclude_warmups_and_rejections(self):
        original = copy.deepcopy(self.report)
        result = summarize(self.report)
        self.assertEqual(original, self.report)
        self.assertEqual(result["variants"]["portable"]["native_speedup"], 1)
        row = result["variants"]["runtime-dispatch"]
        self.assertEqual((row["accepted"], row["rejected"]), (3, 1))
        self.assertEqual((row["backend"], row["isa"]), ("highway", "NEON"))
        self.assertEqual(row["median_native_items_per_second"], 2e9)
        self.assertEqual(row["native_mad_items_per_second"], 5e8)
        self.assertEqual(row["native_speedup"], 2)
        self.assertEqual(row["median_round_trip_items_per_second"], 100e9 / 60)
        self.assertEqual(row["median_overhead_ns"], 10)

    def test_invalid_evidence(self):
        for path, bad in [
            ("forge_platform", "0.4.1"), ("forge_platform", "0.4.3"),
            ("complete", False), ("schema_version", 1), ("repetitions", 4),
            ("passes", 1), ("size", 25), ("retries_used", 0), ("warmups", 2),
            ("variants.portable.profile.effective", "diagnostic"),
            ("variants.runtime-dispatch.profile.compiler", "Clang"),
            ("variants.runtime-dispatch.profile.target", "Linux/x86_64"),
            ("variants.runtime-dispatch.isa", "SVE2"),
            ("attempts.0.controller.workload", "summary"),
            ("attempts.0.controller.before.affinity", []),
            ("attempts.0.controller.after.affinity", [3]),
            ("attempts.0.controller.measurement.config.units_per_run", 50),
            ("attempts.0.controller.measurement.config.interval_seconds", 0.2),
            ("attempts.0.controller.measurement.trials.0.elapsed_seconds", float("inf")),
            ("attempts.0.controller.measurement.units_per_second", 1),
            ("attempts.0.worker.measured", None), ("attempts.0.worker.passes", 1),
            ("attempts.0.worker.size", 100), ("attempts.0.worker.parity", False),
            ("attempts.0.worker.measured.native_elapsed_ns", float("nan")),
            ("attempts.0.worker.measured.native_elapsed_ns", True),
            ("attempts.0.worker.measured.round_trip_elapsed_ns", 10),
            ("attempts.0.worker.measured.overhead_ns", 0),
            ("attempts.0.worker.warmups.0.processed_items", -1),
            ("attempts.3.worker.measured.native_elapsed_ns", 0),
        ]:
            report = copy.deepcopy(self.report)
            target = report
            *keys, field = path.split(".")
            for key in keys:
                target = target[int(key) if key.isdigit() else key]
            target[field] = bad
            with self.subTest(path=path, bad=bad), self.assertRaises(ValueError):
                summarize(report)

    def test_missing_duration(self):
        del self.report["attempts"][1]["worker"]["measured"]["round_trip_elapsed_ns"]
        with self.assertRaises(ValueError):
            summarize(self.report)


if __name__ == "__main__":
    unittest.main()
