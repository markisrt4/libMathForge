"""Conservative call-edge evidence for the forward ECEF workload."""

import re
import shutil
import subprocess

CALLERS = {"geodetic_to_ecef": "forward", "normalized_geodetic": "geodetic_to_ecef",
           "wrap_signed": "normalized_geodetic"}
HEADER = re.compile(r"^\s*[0-9a-fA-F]+ <(.+)>:$")
BRANCH = re.compile(r"\b(?:callq?|jmpq?|bl|b|jal)\s+(?:0x)?[0-9a-fA-F]+\s+<([^>]+)>")


def named(symbol, name):
    """Accept demangled MathForge symbols or the corresponding Itanium name."""
    prefix = "bench::" if name == "forward" else ""
    encoded = "5bench7forward" if name == "forward" else str(len(name))+name
    return (re.search(r"mathforge::"+prefix+name+r"(?=[(,>])", symbol) is not None or
            "9mathforge"+encoded+"E" in symbol)


def edge(caller, callee, target):
    return named(caller, CALLERS[target]) and named(callee, target)


def inline_remark(line, target):
    if line.startswith("--- !Passed"):
        fields = dict(re.findall(r"(?m)^\s*(?:-\s+)?(Pass|Name|Function|Callee):[ \t]+([^\n]+)", line))
        return (fields.get("Pass", "").strip() in ("inline", "always-inline")
                and fields.get("Name", "").strip() == "Inlined"
                and edge(fields.get("Function", ""), fields.get("Callee", ""), target))
    # Positive GCC and Clang diagnostics only. A missed remark is not a final call.
    match = re.search(r"(?:remark: (.+?) inlined into |optimized: Inlining (.+?) into )(.+)", line)
    return bool(match and "not inlined" not in line and "never inlined" not in line
                and edge(match[3], match[1] or match[2], target))


def debug_frames(text):
    """GNU addr2line -afi emits alternating function/location lines per PC."""
    frames = {}
    address = None
    for line in text.splitlines():
        if re.fullmatch(r"0x[0-9a-fA-F]+", line):
            address = int(line, 16)
            frames[address] = []
        elif address is not None:
            frames[address].append(line)
    return {pc: rows[::2] for pc, rows in frames.items() if len(rows) % 2 == 0}


def frame_edge(stack, target):
    return any(edge(caller, callee, target) for callee, caller in zip(stack, stack[1:]))


def collect_edges(targets, lines, listing, directory, files, module=None):
    result = {target: {"inlined": [], "calls": []} for target in targets}

    def record(text):
        for target in targets:
            if target in text and inline_remark(text, target):
                result[target]["inlined"].append(text)

    for line in lines:
        record(line)
    for filename in files:
        text = (directory/filename).read_text(errors="replace")
        for item in re.split(r"(?m)(?=^--- !)", text):
            record(item)

    instructions = {}
    caller = ""
    relevant = False
    for line in listing.splitlines():
        header = HEADER.match(line)
        if header:
            caller = header[1]
            relevant = caller == "mf_batch" or any(named(caller, name) for name in CALLERS.values())
        elif caller and relevant:
            pc = re.match(r"\s*([0-9a-fA-F]+):", line)
            if pc:
                instructions[int(pc[1], 16)] = (caller, line)

    stacks = {}
    if module is not None and instructions:
        tool = shutil.which("addr2line") or shutil.which("llvm-addr2line")
        if tool:
            output = subprocess.run([tool, "-a", "-f", "-i", "-e", str(module)],
                                    input="".join(f"{pc:#x}\n" for pc in instructions),
                                    capture_output=True, text=True, check=True)
            stacks = debug_frames(output.stdout)
    for pc, (caller, line) in instructions.items():
        stack = stacks.get(pc, [])
        branch = BRANCH.search(line)
        for target, data in result.items():
            if "frame" not in data and frame_edge(stack, target):
                data["frame"] = {"pc": hex(pc), "stack": stack}
            if branch:
                # An inlined parent may retain a call to the next function.
                for origin in [caller, *stack]:
                    if edge(origin, branch[1], target):
                        data["calls"].append([origin, line])
                        break
    return result


def collect(target, lines, listing, directory, files):
    return collect_edges((target,), lines, listing, directory, files)[target]


def assessment(meta):
    target = meta["algorithm"]
    requested = meta["algorithm_inline"]
    evidence = meta["edges"]
    if target not in CALLERS or requested not in ("default", "forced", "noinline"):
        raise ValueError("Invalid algorithm inlining selection")
    remarks, calls = evidence["inlined"], evidence["calls"]
    if not isinstance(remarks, list) or not isinstance(calls, list):
        raise ValueError("Invalid algorithm evidence")
    for remark in remarks:
        if not inline_remark(remark, target):
            raise ValueError("Unrelated inline remark")
    for caller, instruction in calls:
        branch = BRANCH.search(instruction)
        if not branch or not edge(caller, branch[1], target):
            raise ValueError("Unrelated disassembly call")
    frame = evidence.get("frame")
    if frame is not None and (not re.fullmatch("0x[0-9a-f]+", frame["pc"])
                              or not isinstance(frame["stack"], list)
                              or not frame_edge(frame["stack"], target)):
        raise ValueError("Unrelated inline frame")
    inlined = bool(remarks or frame)
    observed = ("mixed" if calls and inlined else "call" if calls else
                "inlined" if inlined else "unknown")
    verified = None
    if requested != "default" and observed != "unknown":
        verified = observed == ("inlined" if requested == "forced" else "call")
    return {"algorithm": target, "requested": requested, "observed": observed,
            "request_verified": verified, "inline_records": len(remarks), "direct_calls": len(calls)}


def combined(meta):
    controls = meta["algorithm_controls"]
    if set(controls) != set(CALLERS) or set(meta["edges"]) != set(CALLERS):
        raise ValueError("Missing or unexpected ECEF boundary")
    outcomes = {}
    for target in CALLERS:
        evidence = meta["edges"][target]
        outcome = assessment({"algorithm": target, "algorithm_inline": controls[target], "edges": evidence})
        outcome["inline_frame"] = evidence.get("frame") is not None
        outcomes[target] = outcome
    return outcomes


def compare_controls(meta, baseline):
    results, original = combined(meta), combined(baseline)
    for target, row in results.items():
        before, after = original[target]["observed"], row["observed"]
        row["default_observed"] = before
        row["changed_from_default"] = (before != after if {before, after} <= {"call", "inlined"} else None)
    return results
