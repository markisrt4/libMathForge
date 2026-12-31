"""Compare matched Forge Platform sample throughput against a portable run."""

import argparse
import json
from pathlib import Path
from statistics import median

if __package__:
    from .reporting import build_key, portable, summarize
else:
    from reporting import build_key, portable, summarize


def rate(row):
    """Reject invalid evidence instead of treating failed trials as zero."""
    trials = row["measurement"]["trials"]
    if not row["parity"] or row["affinity_before"] != row["affinity_after"]:
        raise ValueError("Failed parity or changed affinity")
    if not trials or any(t["returncode"] or not t["units_per_second"] for t in trials):
        raise ValueError("Missing or failed trial")
    return median(t["units_per_second"] for t in trials)


def key(row):
    config = row["measurement"]["config"]
    return (row["workload"], row["size"], row["passes"], config["warmups"],
            config["repetitions"], tuple(row["affinity_before"] or ()))


def compare(reference, candidate):
    """Match work and environment without requiring identical optimization flags."""
    base = reference["profile"]
    profile = candidate["profile"]
    if not portable(base):
        raise ValueError("First report must be portable")
    if reference["cpu"] != candidate["cpu"] or build_key(base) != build_key(profile):
        raise ValueError("Different CPU, compiler, target or configuration")
    rates = {key(row): rate(row) for row in reference["records"] if row["selection"] == "default"}
    for row in candidate["records"]:
        if "skipped" in row:
            continue
        current = rate(row)
        baseline = rates.get(key(row))
        if baseline is None:
            raise ValueError("No baseline with matching workload, affinity and trial settings")
        yield {"profile": profile["effective"], "workload": row["workload"], "size": row["size"],
               "backend": row["backend"], "isa": row["isa"], "selection": row["selection"],
               "median_items_per_second": current, "portable_items_per_second": baseline,
               "ratio": current / baseline}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("portable", type=Path)
    parser.add_argument("candidates", type=Path, nargs="*")
    args = parser.parse_args()
    reference = json.loads(args.portable.read_text())
    if reference.get("schema") == 2:
        if args.candidates:
            parser.error("Schema 2 comparisons contain all variants in one file")
        try:
            output = summarize(reference)
        except ValueError as error:
            parser.error(str(error))
    else:
        if not args.candidates:
            parser.error("Schema 1 requires a portable file and at least one candidate")
        output = [row for path in args.candidates
                  for row in compare(reference, json.loads(path.read_text()))]
    print(json.dumps(output, indent=2, allow_nan=False))
