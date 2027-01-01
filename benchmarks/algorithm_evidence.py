"""Conservative call-edge evidence for the forward ECEF workload."""

import re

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


def collect(target, lines, listing, directory, files):
    remarks = [line for line in lines if target in line and inline_remark(line, target)]
    for filename in files:
        text = (directory/filename).read_text(errors="replace")
        for record in re.split(r"(?m)(?=^--- !)", text):
            if target in record and inline_remark(record, target):
                remarks.append(record)
    calls = []
    caller = ""
    for line in listing.splitlines():
        header = HEADER.match(line)
        if header:
            caller = header[1]
        elif target in line:
            branch = BRANCH.search(line)
            if branch and edge(caller, branch[1], target):
                calls.append([caller, line])
    return {"inlined": remarks, "calls": calls}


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
    observed = ("mixed" if calls and remarks else "call" if calls else
                "inlined" if remarks else "unknown")
    verified = None
    if requested != "default" and observed != "unknown":
        verified = observed == ("inlined" if requested == "forced" else "call")
    return {"algorithm": target, "requested": requested, "observed": observed,
            "request_verified": verified, "inline_records": len(remarks), "direct_calls": len(calls)}
