"""Qualification of a single compiler variable across independent module builds."""

import hashlib
import json
from pathlib import Path
import re
import shlex

if __package__:
    from . import algorithm_evidence
    from .linker_banner import linker_banner, selected_linker
    from .run import GEOMETRIC, STUDY_UNITS, build_evidence
else:
    import algorithm_evidence
    from linker_banner import linker_banner, selected_linker
    from run import GEOMETRIC, STUDY_UNITS, build_evidence

LEVELS = {"portable": "O2", "auto-vectorized": "O3"}
MODES = ("default", "noinline", "forced")


def collect(path):
    directory = path.parent
    evidence = build_evidence(directory, study=True)
    meta = dict(line.split("=", 1) for line in (directory/"compiler-study.txt").read_text().splitlines())
    module, assembly = (directory/"compiler-study.sha256").read_text().splitlines()
    log = (directory/"compiler.log").read_bytes()
    binary = path.read_bytes()
    listing = (directory/"compiler-study.asm").read_bytes()
    if (not listing or not log or hashlib.sha256(binary).hexdigest() != module
            or hashlib.sha256(listing).hexdigest() != assembly):
        raise ValueError(f"Missing or stale compiler artifacts for {path}")
    lines = log.decode(errors="replace").splitlines()
    meta.update(module_sha256=module, module_bytes=len(binary), assembly_sha256=assembly,
                assembly_bytes=len(listing), log_sha256=hashlib.sha256(log).hexdigest(),
                remarks=[line for line in lines if "precision.cpp:" in line and
                         re.search("inlin|vectoriz|SLP", line, re.I)],
                symbols=[line for line in listing.decode(errors="replace").splitlines()
                         if line.endswith(">:") and ("norm_pass<" in line or "magnitude<" in line)])
    if "lto" in meta:
        cost = json.loads((directory/"compiler-cost.json").read_text())
        remarks = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in directory.glob("compiler-lto.yaml*")}
        if remarks != cost["remarks"]:
            raise ValueError("Changed LTO remarks")
        meta["cost"] = cost
        if "algorithm_controls" in meta:
            modes = meta["algorithm_controls"].split(",")
            meta["algorithm_controls"] = dict(zip(algorithm_evidence.CALLERS, modes, strict=True))
            meta["edges"] = algorithm_evidence.collect_edges(
                algorithm_evidence.CALLERS, lines, listing.decode(errors="replace"), directory, remarks, path)
        elif "algorithm" in meta:
            meta["edges"] = algorithm_evidence.collect(
                meta["algorithm"], lines, listing.decode(errors="replace"), directory, remarks)
        # Production and private copies have the same source basenames. Use
        # the invocations recorded on the two benchmark targets exclusively.
        evidence["commands"] = {unit: shlex.join(row["argv"]) for unit, row in cost["compile"].items()}
    evidence.update(module=str(path), study=meta)
    return evidence


def label(meta):
    suffix = "-"+meta["lto"] if "lto" in meta else ""
    if "algorithm_controls" in meta:
        suffix += "-ecef-"+"-".join(meta["algorithm_controls"][k] for k in algorithm_evidence.CALLERS)
    elif "algorithm" in meta:
        suffix += "-"+meta["algorithm"]+"-"+meta["algorithm_inline"]
    return meta["level"]+"-"+meta["inline"]+suffix


def strict_options(unit, args, meta):
    levels = [arg for arg in args if arg.startswith("-O")]
    if not levels or levels[-1] != "-"+meta["level"]:
        raise ValueError(f"{unit} effective optimization differs from {meta['level']}")
    for flag in ("-fno-fast-math", "-ffp-contract=off"):
        if flag not in args:
            raise ValueError(f"{unit} missing {flag}")
    for arg in args:
        if (arg in ("-Ofast", "-ffast-math", "-funsafe-math-optimizations", "-fassociative-math",
                    "-freciprocal-math", "-ffinite-math-only", "-fno-signed-zeros", "-fapprox-func")
                or arg.startswith(("-mfma", "-mrecip", "-ffp-model=", "@"))
                or (arg.startswith("-ffp-contract=") and arg != "-ffp-contract=off")
                or ("lto" in meta and arg.startswith(("-fprofile", "-fauto-profile", "-fuse-ld=gold")))):
            raise ValueError(f"{unit} incompatible option {arg}")


def lto_options(unit, args, meta, family, link=False):
    mode = meta["lto"]
    if mode not in ("disabled", "full", "thin") or family not in ("Clang", "GNU"):
        raise ValueError("Unsupported LTO configuration")
    if family == "GNU" and mode == "thin":
        raise ValueError("GCC cannot provide ThinLTO")
    expected = [] if link else ["-fno-lto"]
    if mode != "disabled":
        expected += ["-flto="+mode] if family == "Clang" else ["-flto", "-flto-partition=none"]
    elif link:
        expected.append("-fno-lto")
    switches = [a for a in args if a.startswith(("-flto", "-fno-lto"))]
    if switches != expected:
        raise ValueError(f"{unit} LTO options {switches} expected {expected}")
    if link:
        if selected_linker(args) != ("LLD" if family == "Clang" else "GNU ld"):
            raise ValueError("Wrong linker selection")
        options = [a for a in args if a.startswith(("-Wl,--lto-", "-Wl,--opt-remarks-"))]
        wanted = []
        if family == "Clang" and mode != "disabled":
            wanted = ["-Wl,--lto-"+meta["level"], "-Wl,--lto-CG"+meta["level"],
                      "-Wl,--opt-remarks-filename,compiler-lto.yaml", "-Wl,--opt-remarks-format,yaml"]
        if options != wanted:
            raise ValueError("Incorrect LLD backend optimization or remarks")
        expected += wanted
    return [a for a in args if a not in expected]


def flags(unit, command, meta, family=None):
    args = shlex.split(command)
    strict_options(unit, args, meta)
    if "lto" in meta:
        args = lto_options(unit, args, meta, family)
    elif "-fno-lto" not in args or any(a.startswith("-flto") for a in args):
        raise ValueError(f"{unit} expected SDK LTO disablement")
    controls = meta.get("algorithm_controls")
    controlled = ("algorithm" in meta or controls is not None) and unit != "precision.cpp"
    expected = []
    if controlled and controls is not None:
        expected = [f"-DMF_ALGORITHM_{key}={value}" for key, value in controls.items()]
        if "forced" in controls.values() and family != "Clang":
            raise ValueError("Forced algorithm inlining requires Clang")
        if "-g" not in args:
            raise ValueError(f"{unit} missing combined inline debug evidence flag")
    elif controlled:
        expected = ["-DMF_ALGORITHM_TARGET_"+meta["algorithm"]+"=1",
                    "-DMF_ALGORITHM_"+meta["algorithm_inline"].upper()+"=1"]
        if meta["algorithm_inline"] == "forced" and family != "Clang":
            raise ValueError("Forced algorithm inlining requires Clang")
    headers = [arg for i, arg in enumerate(args) if i and args[i-1] == "-include"
               and Path(arg).name == "algorithm_inline.hpp"]
    if (len(headers) != int(controlled) or
            sorted(a for a in args if a.startswith("-DMF_ALGORITHM_")) != sorted(expected)):
        raise ValueError(f"{unit} algorithm control mismatch")
    if (unit == "precision.cpp" or controlled) and not any(
            arg.startswith(("-Rpass", "-fopt-info")) and "inline" in arg for arg in args):
        raise ValueError("Missing inlining diagnostics")
    definitions = [arg for arg in args if arg.startswith("-DMF_STUDY_")]
    wanted = ["-DMF_STUDY_"+meta["inline"].upper()+"=1"] if unit == "precision.cpp" else []
    if definitions != wanted:
        raise ValueError(f"{unit} inlining definition mismatch")
    # CMake's Release optimization precedes the SDK's final level. Keep all
    # other options except the study axis, its label and diagnostic switches.
    return [arg for arg in args if not arg.startswith(("-O", "-DMF_STUDY_", "-DMF_ALGORITHM_", "-Rpass",
                                                       "-fopt-info", "-DMATHFORGE_SCAN_PROFILE="))]


def cost_summary(meta):
    cost = meta["cost"]
    rows = cost["compile"].values()
    return {"lto": meta["lto"], "build_elapsed_ns": cost["build_elapsed_ns"],
            "compile_elapsed_ns": sum(row["elapsed_ns"] for row in rows),
            "compile_peak_rss_kib": max(row["peak_rss_kib"] for row in rows),
            "link_elapsed_ns": cost["link"]["elapsed_ns"],
            "link_peak_rss_kib": cost["link"]["peak_rss_kib"],
            "linker_version": cost["link"]["linker_version"]}


def validate_cost(meta, family, commands):
    cost = meta["cost"]
    link = cost["link"]
    if (cost["compile"].keys() != STUDY_UNITS or cost["log_sha256"] != meta["log_sha256"]
            or link["module_sha256"] != meta["module_sha256"]
            or cost["build_argv"] != ["cmake", "--build", ".", "--target", "mathforge_bench",
                                      "--parallel", "1", "--verbose"]):
        raise ValueError("Incomplete or mismatched clean build evidence")
    objects = set()
    for unit, row in [*cost["compile"].items(), ("link", link)]:
        for key in ("elapsed_ns", "peak_rss_kib"):
            if type(row[key]) is not int or row[key] <= 0:
                raise ValueError(f"Invalid {unit} {key}")
        argv = row["argv"]
        if not argv or argv[0] != meta["compiler_path"]:
            raise ValueError(f"Wrong compiler for {unit}")
        if unit != "link" and (shlex.split(commands[unit]) != argv or "-c" not in argv
                               or Path(argv[argv.index("-c")+1]).name != unit):
            raise ValueError(f"Changed compiler invocation for {unit}")
        if unit != "link":
            if "-o" not in argv:
                raise ValueError(f"Missing output object for {unit}")
            obj = argv[argv.index("-o")+1]
            if obj in objects or link["argv"].count(obj) != 1:
                raise ValueError(f"Missing or repeated link object for {unit}")
            objects.add(obj)
    totals = cost_summary(meta)
    if (type(cost["build_elapsed_ns"]) is not int or
            totals["compile_elapsed_ns"] + totals["link_elapsed_ns"] > cost["build_elapsed_ns"]):
        raise ValueError("Inconsistent serial build time")
    banner = linker_banner(link["linker_version"], "LLD" if family == "Clang" else "GNU ld")
    if banner != link["linker_version"]:
        raise ValueError("Expected a single stored linker version line")
    if family == "GNU" and meta["lto"] == "full" and "-fopt-info-optimized-missed" not in link["argv"]:
        raise ValueError("Missing GCC link diagnostics")
    if family == "Clang" and meta["lto"] != "disabled":
        pattern = r"compiler-lto\.yaml" if meta["lto"] == "full" else r"compiler-lto\.yaml\.thin\.\d+\.yaml"
        if not any(re.fullmatch(pattern, filename) for filename in cost["remarks"]):
            raise ValueError("Missing LLD remarks identity")
    elif cost["remarks"]:
        raise ValueError("Unexpected LLD remarks")
    for filename, digest in cost["remarks"].items():
        if (not re.fullmatch(r"compiler-lto\.yaml(?:\.thin\.\d+\.yaml)?", filename)
                or not re.fullmatch("[0-9a-f]{64}", digest)):
            raise ValueError("Invalid optimization remarks manifest")
    strict_options("link", link["argv"], meta)
    args = lto_options("link", link["argv"], meta, family, link=True)
    return link["linker_version"], [a for a in args if not a.startswith(("-O", "-fopt-info"))]


def validate(variants, workload=None):
    if len(variants) < 2:
        raise ValueError("Expected independent study builds")
    identities, pids, modules = {}, set(), set()
    algorithms = {}
    axis = None
    default = "default"
    common = None
    for name, row in variants.items():
        meta, profile = row["study"], row["profile"]
        level, mode = meta["level"], meta["inline"]
        if "algorithm_controls" in meta:
            if workload not in GEOMETRIC:
                raise ValueError("Combined controls require a geometric workload")
            if "lto" not in meta:
                raise ValueError("Combined controls require an explicit LTO mode")
            if "algorithm" in meta or "algorithm_inline" in meta:
                raise ValueError("Cannot mix combined and single-function controls")
            algorithm_evidence.combined(meta)
            current = (level, mode, meta["lto"], "combined")
            if axis is not None and axis != current:
                raise ValueError("Combined controls require fixed optimization, helper inlining and LTO")
            axis = current
            default = ("default",)*len(algorithm_evidence.CALLERS)
            algorithms[tuple(meta["algorithm_controls"][k] for k in algorithm_evidence.CALLERS)] = name
        elif any(k in meta for k in ("algorithm", "algorithm_inline", "edges")):
            if workload != "geodetic_to_ecef" or "lto" not in meta:
                raise ValueError("Algorithm study requires forward ECEF and explicit LTO mode")
            algorithm_evidence.assessment(meta)
            current = (level, mode, meta["lto"], meta["algorithm"])
            if axis is not None and axis != current:
                raise ValueError("Change only the selected algorithm's inlining control")
            axis = current
            algorithms[meta["algorithm_inline"]] = name
        if (mode not in MODES or level not in LEVELS.values() or level != LEVELS.get(profile["effective"])
                or profile["requested"] != profile["effective"] or profile["configuration"] != "Release"
                or profile["backend"] != "portable" or not profile["provider"].startswith("ForgePlatform-")
                or name != label(meta)):
            raise ValueError(f"{name} invalid study profile")
        for field in ("compiler_sha256", "sources_sha256", "module_sha256", "assembly_sha256", "log_sha256"):
            if not re.fullmatch("[0-9a-f]{64}", meta[field]):
                raise ValueError(f"{name} invalid {field}")
        for field in ("module_bytes", "assembly_bytes"):
            if type(meta[field]) is not int or meta[field] <= 0:
                raise ValueError(f"{name} invalid {field}")
        native = row["native_identity"]
        if (native["profile"] != profile["effective"]
                or native["compiler"]+" "+native["compiler_version"] != profile["compiler"]):
            raise ValueError(f"{name} loaded compiler identity mismatch")
        commands = row["commands"]
        if set(commands) != STUDY_UNITS:
            raise ValueError("Missing compiler commands")
        family = native["compiler"]
        link = validate_cost(meta, family, commands) if "lto" in meta else None
        identity = (link, [profile[k] for k in ("compiler", "compiler_target", "target", "host", "mathforge", "provider")],
                    [meta[k] for k in ("compiler_path", "compiler_sha256", "sources_sha256", "cmake", "generator")],
                    {unit: flags(unit, cmd, meta, family) for unit, cmd in commands.items()})
        if common is not None and common != identity:
            raise ValueError(f"{name} differing compiler, platform, sources or unrelated flags")
        common = identity
        identities[level, mode, meta.get("lto")] = name
        modules.add(row["module"])
        pids.add(row["pid"])
    if len(pids) != len(variants) or len(modules) != len(variants):
        raise ValueError("Expected isolated compiler workers and distinct modules")
    if algorithms:
        if len(algorithms) != len(variants) or default not in algorithms:
            raise ValueError("Include a matched algorithm default baseline")
        return algorithms[default]
    levels, modes, ltos = zip(*identities)
    if len(set(ltos)) > 1:
        if len(set(levels)) != 1 or len(set(modes)) != 1 or "disabled" not in ltos:
            raise ValueError("Change only LTO and include the disabled baseline")
        return identities[levels[0], modes[0], "disabled"]
    if len(set(modes)) == 1:
        return identities["O2", modes[0], ltos[0]]
    if len(set(levels)) != 1 or "default" not in modes:
        raise ValueError("Change only one compiler variable and include the default baseline")
    return identities[levels[0], "default", ltos[0]]
