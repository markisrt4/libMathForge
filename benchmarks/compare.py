"""Compare matched Forge Platform sample throughput against a portable run."""

import argparse
import json
from pathlib import Path
from statistics import median

if __package__:
    from .deployment import reconcile_group
    from .reporting import build_key, concise, portable, positive, summarize
else:
    from deployment import reconcile_group
    from reporting import build_key, concise, portable, positive, summarize


def rate(row):
    """Reject invalid evidence instead of treating failed trials as zero."""
    trials = row["measurement"]["trials"]
    affinity = row["affinity_before"]
    if (row["parity"] is not True or not affinity or affinity != row["affinity_after"]
            or any(type(cpu) is not int or cpu < 0 for cpu in affinity)
            or len(set(affinity)) != len(affinity)):
        raise ValueError("Failed parity or changed affinity")
    repetitions = row["measurement"]["config"]["repetitions"]
    if (type(repetitions) is not int or repetitions <= 0 or len(trials) != repetitions
            or any(t["returncode"] not in (None, 0) for t in trials)):
        raise ValueError("Missing or failed trial")
    return median(positive(t["units_per_second"]) for t in trials)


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
    _, deployment = reconcile_group((item.get("python_identity"), item) for item in (reference, candidate))
    rates = {}
    for row in reference["records"]:
        if row.get("selection") != "default" or "skipped" in row:
            continue
        identity = key(row)
        if identity in rates:
            raise ValueError("Duplicate portable baseline")
        rates[identity] = rate(row)
    for row in candidate["records"]:
        if "skipped" in row:
            continue
        current = rate(row)
        baseline = rates.get(key(row))
        if baseline is None:
            raise ValueError("No baseline with matching workload, affinity and trial settings")
        yield {**deployment, "profile": profile["effective"], "workload": row["workload"], "size": row["size"],
               "backend": row["backend"], "isa": row["isa"], "selection": row["selection"],
               "median_items_per_second": current, "portable_items_per_second": baseline,
               "ratio": current / baseline}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("portable", type=Path)
    parser.add_argument("candidates", type=Path, nargs="*")
    parser.add_argument("--summary-only", action="store_true", help="show concise schema 2 results")
    args = parser.parse_args()
    reference = json.loads(args.portable.read_text())
    if reference.get("schema") == 2:
        if args.candidates:
            parser.error("Schema 2 comparisons contain all variants in one file")
        try:
            output = summarize(reference)
            if args.summary_only:
                output = concise(reference, output)
        except ValueError as error:
            parser.error(str(error))
    else:
        if not args.candidates:
            parser.error("Schema 1 requires a portable file and at least one candidate")
        output = [row for path in args.candidates
                  for row in compare(reference, json.loads(path.read_text()))]
    print(json.dumps(output, indent=2, allow_nan=False))
