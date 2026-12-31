# Native numerical comparisons (MAR-150 MF-A07–A08)

The build-only mathforge_bench module calls the same C++20 libraries as
SDK consumers. It adds no installed targets, Python binding dependency or
production dispatch code. Existing Forge Platform v0.3.0 CPU comparison
helpers measure their own kernels. This driver instead passes native batches
to the public forge_platform.performance.benchmark callable API. That API
owns warmups, trial clocks, resource samples and units per second. CPU
inventory and affinity come from forge_platform.cpu.

## Collect matched reports

Use the same checkout, compiler and deployment ABI for each fresh build.
Install the Forge Platform 0.3 CPU SDK and Python package in advance.
Set SDK and HWY to absolute installed prefixes. Highway needs a shared or
PIC library suitable for linking into a module. Use an executable filesystem
on Termux. Nothing is downloaded. Run on the target with Python 3.10+
and Makefiles or Ninja, using a single configuration.

```bash
set -euo pipefail
work=$(mktemp -d "${TMPDIR:-/tmp}/mathforge-bench.XXXXXXXX")
git rev-parse HEAD > "$work/revision"
for profile in portable auto-vectorized runtime-dispatch; do
    build="$work/$profile"
    highway=OFF
    if [[ $profile == runtime-dispatch ]]; then highway=ON; fi
    cmake -S . -B "$build" -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF \
        -DCMAKE_PREFIX_PATH="$SDK;$HWY" -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
        -DMATHFORGE_BUILD_BENCHMARKS=ON -DMATHFORGE_PLATFORM=ON \
        -DMATHFORGE_PROFILE="$profile" -DMATHFORGE_HIGHWAY="$highway"
    cmake --build "$build" --target mathforge_bench --parallel 2
    python3 benchmarks/run.py "$build/mathforge_bench.so" --all-targets \
        --sizes 4097 65536 --passes 8 --warmups 3 --repetitions 7 > "$work/$profile.json"
done
python3 benchmarks/compare.py "$work/portable.json" "$work/auto-vectorized.json" \
    "$work/runtime-dispatch.json" > "$work/comparison.json"
echo "$work"
```

Omit runtime-dispatch and its report if Highway is unavailable. For a
standalone baseline use MATHFORGE_PLATFORM=OFF and retain the actual flags.
Portable with the SDK uses its O2 baseline, which can itself vectorize.
Auto-vectorized uses O3 on supported drivers. The driver records command
lines for the module and measured sources, including build paths. Keep
each module with its own profile and compile_commands.json. Cross-build
with the target packages and transfer those three files together.

## Work and parity

One pass covers a seeded shuffle of integers 1 through N, with N in
1..1048576. Allocation and shuffle occur before timing. Each timed call
includes one Python-to-native transition for the entire batch. Throughput
counts input items, including for operations returning a single summary.

| Workload | One pass | Untimed reference |
| --- | --- | --- |
| scan | Validate N finite doubles | Scalar predicate, including separate NaN tail rejection |
| summary | Validate, copy, sort and summarize | Exact extrema, count and nearest ranks, analytical mean |
| rotation | Rotate N vectors by a quarter turn around Z | Signed component permutation |
| covariance | Apply a fixed symmetric matrix to N vectors | Explicit component equations |
| mercator | Project and invert N normalized Mercator points | Original latitude and longitude in radians |

The last three include input mapping and output stores. Floating comparisons
use absolute error at most 1e-12 on these fixtures. Any failed reference
aborts collection. Parity here complements the existing edge-case tests.
For untimed regression use the same driver with --check --all-targets
--sizes 1 7 100 257. With BUILD_TESTING enabled, GTest installed and Python
available, native CTest registers this check and synthetic comparison tests.
Neither asserts hardware speed. The checks need no Forge Python package.

## Read the evidence

Default selection measures all five jobs. Only scan and the validation
stage of summary use Highway. With --all-targets the isolated driver also
restricts Highway to each supported and generated target, rechecking the
unmasked list before selection. It records the actual scan ISA and skips
mismatches. Never load this private module in an application sharing Highway
state. On Pi 4/5 ARM64 look for NEON. Compare SVE2 only where generated
and supported. On x86-64 use the reported targets. Compiler-baseline means
ordinary compiled code with no explicit ISA selection. Inspect compiler
remarks or disassembly for instruction evidence. SLEEF stays external.

Each measurement includes individual trials and aggregate resource data.
Comparison ratios divide candidate median throughput by portable median
throughput. Use equal sizes, passes, warmups and repetitions. Keep affinity
stable across the entire run, optionally launching the driver under taskset
on an allowed core. Unknown affinity is reported as null. Matching endpoints
cannot prove an absence of migration. Inspect dispersion, thermal conditions
and background load, alternate profile order and repeat on each board.
Keep the JSON and revision together. Ratios are descriptive only.

## Current findings and limits (MF-A09)

No measured reports are available for this revision. The source establishes
which work is eligible for acceleration. Highway handles finite validation
in scan and summary. Summary still copies and sorts its input and performs
ordered compensated summation. The scan ratio alone cannot predict the
end-to-end result. Rotation, covariance and Mercator compare compiler
profiles using the existing implementations. The synthetic comparison
fixtures provide no device performance evidence.

Prioritize native Raspberry Pi 5 (ARM64 Linux, Cortex-A76) measurements.
Collect matched portable, auto-vectorized and runtime-dispatch reports,
including actual NEON selection where supported. Record cooling and CPU
placement. Keep Pi 4, x86-64 and Android/Termux results separate. No
crossover size, preferred backend or speedup has been established. SLEEF
remains comparison-only. SME, intelligent backend selection and further
kernel optimization are deferred.

## Private persistent workers (MF-A11h.2a–2b)

The standalone run.py CLI and its report remain unchanged. For repeated
requests against trusted local builds, use one Worker context per module.
Each context starts a new Python interpreter on Linux or Termux and loads
one library with run.load_module. Only the child touches its native buffers
and Highway selection mask. Process separation does not sandbox native code.
The owner issues one synchronous request at a time.

From the repository root with a built module, a single batch can be measured as follows

```python
from benchmarks.worker_client import Worker

with Worker("build/release/mathforge_bench.so", timeout=30) as worker:
    print(worker.info)
    worker.prepare(257)
    print(worker.select())  # default target
    worker.parity()
    print(worker.batch("scan", 2))
    worker.reset()
```

The private channel is an inherited Unix socket pair. Each frame is a
UTF-8 JSON object followed by LF, limited to 16384 bytes including LF.
The parent assigns increasing positive request IDs. For example,

```json
{"version":1,"id":2,"op":"prepare","args":{"size":257}}
{"version":1,"id":2,"result":{"size":257}}
{"version":1,"id":3,"op":"batch","args":{"workload":"scan","passes":2}}
{"version":1,"id":3,"error":"parity required"}
```

Replies contain either result or error. Invalid input without a usable ID
receives a null ID. Native stdout is discarded and stderr is inherited.

| Operation | Arguments | State and result |
| --- | --- | --- |
| initialize | module path | Once per process. Returns pid, targets and workloads. |
| prepare | size, integer 1–1048576 | Allocates inputs. Every attempt clears parity. |
| select | target string | Requires preparation. Empty selects the default. Clears parity and returns backend and actual ISA. Unsupported native selection or ISA mismatch resets preparation. |
| parity | none | Requires preparation. Checks the complete native fixture. Only success enables batches. |
| batch | workload name and integer passes 1–65536 | Requires parity. Uses the shared workload index. Native failure clears parity. |
| reset | none | Restores the default target and clears preparation and parity. The library stays loaded. |
| shutdown | none | Acknowledges, restores the default mask and exits. |

The owner raises RequestError for rejected commands. Correct the request or
prepare and verify again. A deadline expiry raises TimeoutError. EOF, broken
transport or an invalid reply raises WorkerError. These failures retire the
worker without replay. The deadline covers the send and complete reply,
including initialization, with a 30 second default and a 3600 second cap.
Use a context manager or close explicitly. Normal close waits up to one
second for exit after acknowledgment. Cleanup escalates from termination
to kill after one second and reaps the child. Closing again is safe.

### Batch timing and IPC overhead

Forge Platform v0.4.1 WorkloadAdapter leaves preparation and cleanup to
the caller. Its performance.benchmark API times complete actions with a
monotonic nanosecond clock and collects trial and resource data. It exposes
no separate primitive for nested invocation and transport intervals.
The private protocol uses the same Python time.monotonic_ns clock at each
boundary. No sampler, trial scheduling or schema 2 report is involved.

A successful version 1 batch reply adds two integer fields to result.
Worker.batch returns those fields plus two controller measurements.

| Field | Boundary or calculation |
| --- | --- |
| native_elapsed_ns | Immediately before calling the bound mf_batch through immediately after its return, including ctypes and all passes |
| processed_items | Successfully prepared sample count multiplied by requested passes |
| round_trip_elapsed_ns | Controller time from before JSON request encoding through complete reply decoding, before response validation |
| overhead_ns | round_trip_elapsed_ns minus native_elapsed_ns |

For example, the scan above processes 514 items. Summary also counts input
samples, even though it produces one summary per pass. Native timing excludes
preparation, target selection, parity, workload lookup, JSON handling and
socket traffic. Allocations internal to the measured operation still count.
Each process subtracts its own clock readings. No absolute timestamps are
compared across processes.

Overhead includes serialization, socket transport, worker command handling,
clock calls, scheduling delays and controller work inside the boundary.
It cannot isolate socket latency. Both durations are elapsed wall time and
can include preemption. Nanosecond units do not guarantee nanosecond
resolution. Zero overhead is valid at clock resolution. Increase passes
for very short workloads and retain both durations when interpreting results.

Failed native calls and nonpositive native intervals clear parity and
produce no measurement. The controller retires the worker for malformed
timing fields, a count inconsistent with preparation and passes, or a
round trip shorter than the native interval. It never clamps or retries a
rejected duration. Use matching worker and controller revisions. Older
callers can ignore the additional result fields, but empty legacy batch
replies cannot supply timing evidence.

### Maintainer validation

Use a native checkout with Python 3.10+, CMake and GoogleTest. The worker
tests use only the Python standard library and the built module. Running
`python3 benchmarks/test_worker.py` alone exercises the protocol with a
stand-in ABI and skips the process tests. To include real native workers
and the existing standalone regression checks, run

```bash
cmake -S . -B build/workers -DCMAKE_BUILD_TYPE=Release \
    -DBUILD_TESTING=ON -DMATHFORGE_BUILD_BENCHMARKS=ON
cmake --build build/workers --target mathforge_bench --parallel 2
ctest --test-dir build/workers -R '^mathforge_benchmark_' --output-on-failure --no-tests=error
```

Repeat in a separate runtime-dispatch build with the installed SDK and
Highway prefixes to exercise that module. No worker tests run during
cross compilation.
