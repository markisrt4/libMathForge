"""Linux compiler/linker launcher and serial, clean benchmark build recorder."""

import hashlib
import json
import os
import resource
import subprocess
import sys
import tempfile
from pathlib import Path
from time import monotonic_ns

if __package__:
    from .linker_banner import linker_banner, selected_linker
else:
    from linker_banner import linker_banner, selected_linker


def launch(phase, command):
    destination = os.environ.get("MF_STUDY_RECORDS")
    if not destination:
        os.execvp(command[0], command)
    unit = Path(command[command.index("-c")+1]).name if phase == "compile" else "link"
    start = monotonic_ns()
    result = subprocess.run(command, stdout=subprocess.PIPE if phase == "link" else None,
                            stderr=subprocess.STDOUT if phase == "link" else None)
    elapsed = monotonic_ns() - start
    peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    if result.stdout:
        sys.stdout.buffer.write(result.stdout)
    result.check_returncode()
    row = {"argv": command, "elapsed_ns": elapsed, "peak_rss_kib": peak}
    if phase == "link":
        text = result.stdout.decode(errors="replace")
        row["linker_version"] = linker_banner(text, selected_linker(command))
        row["module_sha256"] = hashlib.sha256(Path(command[command.index("-o")+1]).read_bytes()).hexdigest()
    with (Path(destination)/(unit+".json")).open("x") as stream:
        json.dump(row, stream)


def build(directory):
    from run import STUDY_UNITS

    manifest = (directory/"compiler-study.txt").read_text()
    if not manifest.startswith("lto="):
        raise ValueError("Configure a fresh explicit LTO study directory first")
    # A new directory and exactly one launcher record per source exclude cache hits.
    with tempfile.TemporaryDirectory(dir=directory) as records:
        command = ["cmake", "--build", ".", "--target", "mathforge_bench", "--parallel", "1", "--verbose"]
        with (directory/"compiler.log").open("xb") as stream:
            start = monotonic_ns()
            subprocess.run(command, cwd=directory, check=True, stdout=stream, stderr=subprocess.STDOUT,
                           env={**os.environ, "MF_STUDY_RECORDS": records})
            elapsed = monotonic_ns() - start
        rows = {p.stem: json.loads(p.read_text()) for p in Path(records).glob("*.json")}
        if rows.keys() != STUDY_UNITS | {"link"}:
            raise ValueError("Incomplete clean build. Use a fresh directory without compiler caches.")
        link = rows.pop("link")
        result = {"compile": rows, "link": link, "build_elapsed_ns": elapsed,
                  "build_argv": command, "log_sha256": hashlib.sha256((directory/"compiler.log").read_bytes()).hexdigest()}
        # Thin backends emit a separate .thin.<task>.yaml for each module.
        result["remarks"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                             for p in sorted(directory.glob("compiler-lto.yaml*"))}
        with (directory/"compiler-cost.json").open("x") as stream:
            json.dump(result, stream, indent=2)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "build":
        build(Path(sys.argv[2]).resolve())
    elif len(sys.argv) > 2 and sys.argv[1] in ("compile", "link"):
        launch(sys.argv[1], sys.argv[2:])
    else:
        raise SystemExit("usage: python3 benchmarks/study_cost.py build DIRECTORY")
