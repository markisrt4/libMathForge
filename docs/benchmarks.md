# Native numerical comparisons (MAR-150 MF-A07–A08)

The build-only mathforge_bench module calls the same C++20 libraries as
SDK consumers. It adds no installed targets, Python binding dependency or
production dispatch code. Forge Platform CPU comparison
helpers measure their own kernels. This driver instead passes native batches
to the public forge_platform.performance.benchmark callable API. That API
owns warmups, trial clocks, resource samples and units per second. CPU
inventory and affinity come from forge_platform.cpu.

## Collect matched reports

Use the same checkout, compiler and deployment ABI for each fresh build.
Install the Forge Platform 0.4.2 CPU SDK and Python package in advance.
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

See [precision research](precision.md) for isolated FP32 and FP64 comparisons,
accuracy references, working sets and compiler evidence.

## Work and parity

Except for the fixed ECEF table, each pass processes N items derived from a seeded shuffle of 1 through N, with N in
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
| quaternion_compose | Compose two active unit rotations | Apply both in order to each basis vector |
| slerp_general | Interpolate across a general arc | Rotation at the interpolated yaw |
| slerp_near_parallel | Interpolate nearly aligned rotations | Half-angle chord direction |
| covariance_rotation | Rotate a symmetric positive definite covariance | Check C′(Rv) = R(Cv) on each basis vector |
| frame_transform | Transform ECEF vectors to NED at varied origins | Convert back through ENU to ECEF |
| segment_distance | Distance to a closed minor arc on the mean Earth sphere | Angular distance to the equator or nearer endpoint |
| geodetic_to_ecef | WGS84 latitude, longitude and ellipsoidal height to ECEF | Fixed Cartesian components in meters |
| ecef_to_geodetic | ECEF to WGS84 coordinates | Fixed angles, height and altitude reference |

Rotation, covariance application and Mercator include input mapping and output stores. Floating comparisons
use absolute error at most 1e-12 except for ECEF distances described below. Any failed reference
aborts collection. Parity here complements the existing edge-case tests.
For untimed regression use the same driver with --check --all-targets
--sizes 1 7 100 257. With BUILD_TESTING enabled, GTest installed and Python
available, native CTest registers this check and synthetic comparison tests.
Neither asserts hardware speed. The checks need no Forge Python package.

## Geometric profile comparisons (MF-O03b)

The original native indices 0–4 retain their order. The six geometric
workloads occupy indices 5–10 in table order. Rebuild the module before
using the expanded Python registry. Both the standalone and persistent
worker paths use the same native batch entry point. These workloads use
`compiler` / `compiler-baseline` labels even in a dispatch build. Explicit
scan targets do not apply.

For indices 5–10 preparation creates up to 1,024 fixtures from the shuffled sample sequence.
Each pass cycles through these fixtures for exactly N operations. Large N
therefore increases work without growing the geometric working set beyond
that limit. Allocation, quaternion construction, covariance validation for
inputs and geographic setup happen before timing. The timed loop includes
fixture indexing, the production operation and a checksum of all output
components with one volatile store per pass. The checksum adds a serial
reduction under strict floating-point rules. Compare like-for-like builds
and inspect compiler remarks before attributing speedups to vectorization.

The quaternion pairs share roll and pitch with varying yaw offsets.
Untimed parity verifies that their positive dot products lie on opposite
sides of 0.9995 and below 1. General SLERP uses offsets of 0.6–1.6 radians,
while the near-parallel case uses 0.01–0.04 radians. Both use interior
fractions. The segment fixture varies latitude, longitude and arc length
with interior and endpoint projections. Parity compares distance divided
by the sphere radius in radians. Every distinct prepared fixture is checked.

With the portable and auto-vectorized Release modules from the build loop
above and `forge-platform==0.4.2` installed, collect matched reports with
the existing scheduler. Keep raw attempts for offline validation.

```bash
for workload in quaternion_compose slerp_general slerp_near_parallel \
                covariance_rotation frame_transform segment_distance \
                geodetic_to_ecef ecef_to_geodetic; do
    python3 benchmarks/comparative.py "$work/portable/mathforge_bench.so" \
        "$work/auto-vectorized/mathforge_bench.so" --workload "$workload" \
        --size 4097 --passes 8 --warmups 3 --repetitions 7 \
        --output "$work/$workload.json" --summary-only
    python3 benchmarks/compare.py "$work/$workload.json" --summary-only
done
```

For the native comparison regression, configure with `BUILD_TESTING=ON`,
`MATHFORGE_BUILD_BENCHMARKS=ON`, `MATHFORGE_PLATFORM=ON` and
`MATHFORGE_REQUIRE_COMPARATIVE_TESTS=ON`. The existing CTest comparison
builds portable and auto-vectorized modules independently and validates
every registered workload without performance thresholds.

## WGS84 conversions (MF-O04g)

Indices 11 and 12 time one forward or inverse conversion per item. Both
cycle through the same [16 fixed pairs](../benchmarks/ecef_workloads.hpp)
in order. Choose a multiple of 16 for equal representation. Equatorial,
exact and near-polar, northern and southern mid-latitude cases include
heights from −430 m to 35,786,000 m. Increasing N repeats the table.
The common geometric pass consumes the results outside the production
routine, within the timed loop. No coordinate generation is timed.

The independent reference uses reduced latitude. For geodetic latitude φ,
longitude λ and height h, take a = 6378137 m, b = a(1 − 1/298.257223563)
and β = atan2(b sin φ, a cos φ). The reference cylindrical radius is
a cos β + h cos φ and Z is b sin β + h sin φ. Project the radius using
cos λ and sin λ for X and Y. Exact poles use X = Y = 0 and longitude zero.
Parity checks every pair in both directions even for N below 16. Absolute
limits are 1e-6 m per Cartesian component and height, and 1e-12 radians
per angle. The inverse must return an ellipsoidal altitude.

### Comparing MF-O04d revisions

From this checkout, export the same benchmark tree over two fresh source
trees. The production revisions immediately before and after MF-O04d are
`25a3799` and `587ed90`. Set SDK to the installed Forge Platform prefix.

```bash
set -euo pipefail
work=$(mktemp -d)
git rev-parse HEAD:benchmarks > "$work/benchmark-tree"
for rev in 25a3799 587ed90; do
    src="$work/$rev"
    mkdir "$src"
    git archive "$rev" | tar -x -C "$src"
    git archive HEAD benchmarks | tar -x -C "$src"
    git rev-parse "$rev" > "$src/revision"
    for profile in portable auto-vectorized; do
        build="$src/$profile"
        cmake -S "$src" -B "$build" -DCMAKE_BUILD_TYPE=Release \
            -DCMAKE_PREFIX_PATH="$SDK" -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
            -DMATHFORGE_BUILD_BENCHMARKS=ON -DBUILD_TESTING=OFF \
            -DMATHFORGE_PLATFORM=ON -DMATHFORGE_HIGHWAY=OFF -DMATHFORGE_PROFILE="$profile"
        cmake --build "$build" --target mathforge_bench --parallel 2
        python3 benchmarks/run.py "$build/mathforge_bench.so" --check --sizes 15 16 17 4096
    done
    for name in geodetic_to_ecef ecef_to_geodetic; do
        python3 benchmarks/comparative.py "$src/portable/mathforge_bench.so" \
            "$src/auto-vectorized/mathforge_bench.so" --workload "$name" --size 4096 \
            --output "$src/$name.json" --summary-only
    done
done
```

Compare median native rates and dispersion for the same direction and
profile across revisions. The reported speedup compares profiles within
one revision. Alternate revision order across runs and retain both reports.

## Read the evidence

Default selection measures all thirteen jobs. The standalone `--all-targets`
option also probes the native module's guarded candidates. Only the scan
batch executes an explicit scan request. Summary calls the production
algorithm, whose validation uses automatic selection. A standalone
summary row's selection label describes the scan probe and cannot qualify
an explicit SIMD summary implementation. Compiler-baseline means ordinary
compiled code with no explicit ISA selection. Inspect compiler remarks
or disassembly for instruction evidence. SLEEF stays external.

Each measurement includes individual trials and aggregate resource data.
Comparison ratios divide candidate median throughput by portable median
throughput. Use equal sizes, passes, warmups and repetitions. Keep affinity
stable across the entire run, optionally launching the driver under taskset
on an allowed core. Unknown affinity is reported as null. Matching endpoints
cannot prove an absence of migration. Inspect dispersion, thermal conditions
and background load, alternate profile order and repeat on each board.
Keep the JSON and revision together. Ratios are descriptive only.

## Current findings and limits (MF-A09)

At the MF-A09 milestone, no measured reports were available. The source establishes
which work is eligible for acceleration. Highway handles finite validation
in scan and summary. Summary still copies and sorts its input and performs
ordered compensated summation. The scan ratio alone cannot predict the
end-to-end result. Rotation, covariance and Mercator compare compiler
profiles using the existing implementations. The synthetic comparison
fixtures provide no device performance evidence.

Prioritize native Raspberry Pi 5 (ARM64 Linux, Cortex-A76) measurements.
Collect matched portable, auto-vectorized and runtime-dispatch reports,
including actual NEON selection where supported. Record cooling and CPU
placement. Keep Pi 4, x86-64 and Android/Termux results separate. At that milestone, no
crossover size, preferred backend or speedup had been established. SLEEF
remains comparison-only. SME, intelligent backend selection and further
kernel optimization are deferred.

## Private persistent workers (MF-A11h.2a–2b)

The standalone run.py CLI retains schema 1. For repeated
requests against trusted local builds, use one Worker context per variant.
Each context starts a new Python interpreter on Linux or Termux and loads
one library with run.load_module. Only the child touches its native buffers
and private scan selection. Process separation does not sandbox native code.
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
| initialize | module path | Once per process. Returns pid, targets, workloads, scan_provenance and native_identity. |
| prepare | size, integer 1–1048576 | Allocates inputs. Every attempt clears parity. |
| select | target string | Requires preparation. Empty selects the default. Clears parity and returns backend and actual ISA. Unsupported native selection or ISA mismatch resets preparation. |
| parity | none | Requires preparation. Checks the complete native fixture. Only success enables batches. |
| batch | workload name, integer passes 1–65536, optional scan_target | Requires parity. Uses the shared workload index. Native failure clears parity. |
| reset | none | Restores the default target and clears preparation and parity. The library stays loaded. |
| shutdown | none | Acknowledges, restores automatic selection and exits. |

The owner raises RequestError for rejected commands. Correct the request or
prepare and verify again. A deadline expiry raises TimeoutError. EOF, broken
transport or an invalid reply raises WorkerError. These failures retire the
worker without replay. The deadline covers the send and complete reply,
including initialization, with a 30 second default and a 3600 second cap.
Use a context manager or close explicitly. Normal close waits up to one
second for exit after acknowledgment. Cleanup escalates from termination
to kill after one second and reaps the child. Closing again is safe.

### Batch timing and IPC overhead

Forge Platform v0.4.2 WorkloadAdapter leaves preparation and cleanup to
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

## Comparative worker integration (MF-A11h.2c–2d)

Only this workflow requires the Python distribution `forge-platform==0.4.2`.
The shared version in `cmake/ForgePlatform.version` sets the native SDK
minimum and the exact comparative Python requirement. Before starting workers,
the controller verifies installed distribution metadata and records that value
in schema 2’s `forge_platform` field. Offline validation requires the same
version without importing Forge Platform. Preserve older reports as historical
evidence and collect fresh measurements for current qualification.

The released callback order is part of the integration contract. The
standalone run.py command, worker protocol and existing report comparison
remain independent of this version check. Use the branch's Forge Platform
0.4.2 CPU SDK for SDK-enabled builds. Keep each module beside its matching
profile file and compile_commands.json in a separate single-config tree.

From the repository root, given two builds from the same MathForge source
and target ABI, collect one workload and size per invocation.

```bash
python3 benchmarks/comparative.py \
    "$work/portable/mathforge_bench.so" "$work/runtime-dispatch/mathforge_bench.so" \
    --workload scan --size 65536 --passes 8 --warmups 2 --repetitions 5 \
    --max-retries 2 --cooldown-celsius 70 --cooldown-seconds 30 \
    > "$work/scan-attempts.json"
```

Omit the temperature threshold when no thermal gate is intended. Scheduling
is interleaved by default. Use --no-interleaved for grouped trials.
--timeout bounds each worker request. The controller owns one persistent
process per variant and closes all processes on exit,
including partial startup failures. A qualified report exits zero.
Incomplete comparisons emit the attempts and exit one. A complete comparison
that fails qualification emits qualification_error and exits two. Setup failures
or ambiguous callback evidence abort collection without a report.

### Explicit SIMD scan comparison (MF-A12g.3)

Use one freshly built `runtime-dispatch` module with Highway enabled.
Choose an allowed CPU for the run. Forge Platform requires singleton
affinity for x86 AVX2. For example, set `CPU` to an allowed logical CPU
number and run the following on a compatible x86 host.

```bash
module="$work/runtime-dispatch/mathforge_bench.so"
taskset -c "$CPU" python3 benchmarks/comparative.py "$module" \
    --workload scan --targets scalar AVX2 --size 65536 --passes 8 \
    --warmups 2 --repetitions 5 --max-retries 2 \
    --output "$work/explicit-scan.json" --summary-only
python3 benchmarks/compare.py "$work/explicit-scan.json" --summary-only
```

On eligible ARM systems replace `AVX2` with `NEON_WITHOUT_AES`.
Use the same cooldown options as for comparisons across builds.
`--targets` requires one `scalar` and at least one distinct guarded SIMD
candidate. The Python equivalent is `targets=["scalar", "AVX2"]` with a
one-element module list. The scalar baseline exercises the portable scan
in that same dispatch build. Both workers retain its production build
identity. Without `--targets` the original distinct-module mode applies.

Each requested ISA names one variant with a separate persistent worker.
The worker must advertise the candidate and select the requested backend
and ISA. The module checks actual execution on every pass using the
existing selector and runtime guards. No process-wide Highway override
is used. The worker reads the last pass after the native timer stops.
A failed pass invalidates the batch. Unavailable candidates abort setup.
A fallback cannot qualify as a successful SIMD trial.

Schema 2 keeps the resolved `module`, `available_targets` and `requested`
backend and ISA per explicit variant. `scan_selection` records the observed
selection. Every warmup and measured batch carries its own `actual` pair.
Offline validation requires the same module, profile and compile commands,
distinct worker PIDs, and agreement among all requests and observations.
The regular parity, thermal, affinity, retry and deployment identity
checks still apply. A diagnostic speedup with `identity_eligible=false`
cannot support policy generation. Only a reviewed policy change can activate a preference.

By default the controller prints full JSON. `--output` writes that evidence
to a new file instead. `--summary-only` prints compact JSON with trial
counts, actual execution, native rates, speedups and identity status.
For incomplete or invalid comparisons it prints counts and an error.
Use both options to retain raw evidence without printing it. The offline
command above recalculates the compact results from the saved attempts.

### Reading attempts

The private Python entry point `comparative.compare` returns the same
schema 2 evidence printed by the CLI. The schema_version field preserves
Forge Platform's ComparativeReport version. Its ordered results are retained
as attempts[].controller alongside their matching worker evidence.

- The variants map retains the build profile, compiler commands, worker PID
  and observed scan selection. Only scan and summary use that selection.
  Other workload rows describe compiler baseline code. Every adapter shares
  the workload, prepared sample count, passes, warmups and item unit.
  One invocation accounts for size times passes input items.
- Forge Platform owns trial ordering, cooldown, condition snapshots,
  observer affinity validation, bounded retries and completeness. Each
  numbered attempt retains the entire controller AdapterResult, including
  rejected measurements. Default variant keys are resolved module paths.
  Use complete and retries_used directly. A retry does not erase a rejection.
- In 0.4.2 each adapter check opens a callback group. The engine invokes
  the action once per configured warmup followed by one measured invocation.
  The controller joins groups in observed order to the returned results,
  checking variant, parity, unit, configuration and trial count. A thermal
  rejection happens before the check and consumes no group. Worker evidence
  is null in that case. A parity or placement rejection can have a check
  with no batch. Failed actions retain their phase and any completed calls.
  Only measured contains the timed batch. Warmup records stay separate.
- Controller elapsed time includes the call into the worker client and
  evidence bookkeeping. The process sampler observes the controller alone.
  Context affinity describes the observer. No worker CPU is requested or
  confirmed, and worker_placement remains null. Use the worker's native
  interval for the batch boundary described above. No worker resource or
  placement inference follows from controller observations.

### Integration regression

With the exact Python package installed, run
`python3 benchmarks/test_comparative.py`. The tests use the shared scheduler
and callable measurement loop with deterministic workers, clock and
observer inputs. They require no compiled modules. The native CTest entry
mathforge_benchmark_comparative uses the configured Python interpreter
and skips with code 77 if the exact distribution is absent. A skip leaves
comparative integration unqualified.

## Deployment identity (MF-A12f.2b)

For matched runs, enable the installed SDK with `MATHFORGE_PLATFORM=ON`
even for the portable reference. The build-only module reads the same
`ScanIdentity` snapshot as automatic scan dispatch. Each worker returns
its own `native_identity` during initialization, before any timed batch.
The controller separately records `python_identity` from Forge Platform
`cpu.discover_identity()`. Schema 2 stores the native observation under
each variant. Timed schema 1 reports store both observations at the top
level. Untimed parity still needs no Python SDK.

Both observations carry a state and an opaque fingerprint. Offline
comparison checks exact equality of complete fingerprints across the
group, including the baseline. It also checks the module's compiler ID
and version, effective profile and Highway version against its adjacent
build report. A portable SDK baseline can corroborate deployment without
a Highway version. A standalone module, a missing ABI entry point or a
fingerprint too large for the worker frame yields unavailable evidence.

Read `identity_status` for the individual result (`matched`, `partial`,
`unavailable`, `deployment_mismatch` or `build_mismatch`). A matched
candidate can still have `identity_eligible=false` if another observation
fails. Only a consistent group can supply a dispatch build's
`policy_identity` with deployment, compiler, compiler_version, profile
and highway_version. Otherwise the key is null. Older supported reports
without these fields remain usable for diagnostic timings. Offline
comparison recomputes the association from raw observations, without
probing the analysis host or trusting a cached summary.

Identity eligibility alone cannot qualify a preference. Retain the actual
implementation, workload, size, parity, placement and timing evidence
required by the [dispatch policy](dispatch-policy.md).

## Qualifying schema 2 results

For comparisons across builds include exactly one effective portable
build with the portable backend and scalar scan selection. Explicit scans
use the same-module scalar baseline described above. Keep the original JSON, including rejected
attempts. Recompute the summary offline from the saved measurements with
the standard library alone.

```bash
python3 benchmarks/compare.py "$work/scan-attempts.json"
python3 benchmarks/test_compare.py
```

The single-file command validates the evidence again and ignores cached
summary values. The existing multi-file schema 1 command still compares
standalone controller rates. Do not combine the two formats. Earlier
experimental worker files lack the per-attempt dimensions and shared
trial configuration required here. Collect fresh evidence for those runs.

Forge Platform's complete flag describes the scheduled comparison.
MathForge also checks the accepted count for each variant, retry totals,
parity, work dimensions, compiler, library version, target, configuration,
observer affinity, timing arithmetic and controller trial settings.
Optimization flags may differ. Inspect the retained command lines and
confirm a common source revision and deployment environment separately.
Incomplete reports still include trial_counts. A null summary means no
qualified speedup is available. Rejected attempts remain visible even
when retries restore completeness.

For each accepted measured batch, the numerator is size times passes.
Divide by the native interval in seconds for native items per second.
The summary takes the median of those rates. Native speedup is that
median divided by the portable median. A value of 1 means equal median
throughput. Native MAD is the median absolute deviation of trial rates
from their median, in items per second. With one trial MAD is zero and
provides no evidence of repeatability. Neither warmups nor rejected
attempts enter these statistics.

Round-trip throughput uses the same item count and the controller's
request interval. Median overhead is the median of each paired difference
in nanoseconds per batch. It includes serialization and scheduling as
well as IPC. It is distinct from the Forge Platform controller trial.
The report retains actual backend and ISA labels, including scalar fallback.
Matching observer affinity does not confirm worker placement. Qualification
does not establish CPU isolation, stable clocks or statistical significance.

## Retained Android evidence (MF-A12g.4b)

Keep each full schema 2 report under
`benchmarks/evidence/v<release>/<platform>-<architecture>/` as a gzip
compressed JSON file. Include the workload, candidate and size in the
filename. Store SHA-256 checksums of the compressed files in the adjacent
`SHA256SUMS`. Preserve accepted and rejected attempts, raw build metadata
and identity evidence. Keep new runs separate from archives cited by policy.
Record the measured source revision with the decision.

The [Android archive](../benchmarks/evidence/v0.4.0/android-aarch64/)
was committed in `7ae090f`. The supplied source revision
`c76002d33d7b72f55125404b645171f6e1ccbe42` is its parent. The JSON
contains build commands and identities but no Git revision. The manifest
verifies file integrity independently of that revision attribution.

From the repository root, verify the compressed files and recompute results
with the existing offline validator, without running benchmarks.

```bash
set -euo pipefail
archive=benchmarks/evidence/v0.4.0/android-aarch64
(cd "$archive" && sha256sum -c SHA256SUMS)
for report in "$archive"/*.json.gz; do
    gzip -dc "$report" | python3 benchmarks/compare.py /dev/stdin
done
```

Each run compared explicit scalar and guarded Highway `NEON_WITHOUT_AES`
in separate workers loading the same runtime-dispatch module. All three
reports had 15 accepted trials per variant, zero rejections and zero
retries. Both workers and the Python observer agreed on the complete
deployment identity. All parity checks passed and all recorded warmups
and measurements matched their requested backend and ISA.

| Items | Median native speedup | Scalar relative MAD | NEON relative MAD | Decision |
| ---: | ---: | ---: | ---: | --- |
| 4,097 | 1.476889× | 27.87% | 14.00% | Portable |
| 65,536 | 1.266161× | 13.26% | 15.76% | Portable |
| 1,048,576 | 1.8415421791514643× | 0.6549% | 0.2726% | Guarded preference |

Relative MAD is 100 times the median absolute deviation of accepted native
rates divided by their median. At 1,048,576 items the medians were 3.3913
and 6.2453 billion items/s for scalar and NEON respectively. Each trial
used three warmup batches and one measured batch of 32 passes. The run
was interleaved with a 70 °C cooldown gate. Observer affinity covered CPUs
0–7. Worker placement was unconfirmed. These timings compare explicit
guarded paths. The [maintainer's automatic dispatch verification](release-qualification-0.4.0.md#automatic-dispatch-verification)
records selection and parity on a later revision. See the [production decision](dispatch-policy.md#production-decision-mf-a12g4b).

## v0.3.1 comparative performance (MF-A11h.7)

Operator-supplied measurements from the numerical acceleration expansion
branch on 2026-12-31. Ubuntu 24.04.5 x86-64 ran in a VMware guest on an
Intel Core Ultra 5 245HX with GCC 13.3.0 and Highway 1.0.7. Android
AArch64 ran under Termux on a Samsung Galaxy S26 Ultra with Clang 21.1.8
and Highway 1.4.0. Raspberry Pi 5 ran Debian 13.7 AArch64 on four
Cortex-A76 cores at up to 2.4 GHz with GCC 14.2.0 and Highway 1.2.0.
All three used Forge Platform 0.4.1.

The comparative runs used 65,536 items, 32 passes, three warmups and
15 measured repetitions per profile and workload. Each platform reported
225 accepted measurements and zero rejected measurements (675 total). Native rates
include the ctypes call boundary. Values below are median millions of
input items per second, rounded.

| Platform | Workload | Portable | Auto-vectorized | Runtime-dispatch |
| --- | --- | ---: | ---: | ---: |
| Ubuntu | Scan | 5979.97 | 5940.45 | 9532.29 |
| Ubuntu | Summary | 18.547 | 18.793 | 18.751 |
| Ubuntu | Rotation | 284.55 | 282.22 | 245.30 |
| Ubuntu | Covariance | 324.06 | 317.62 | 326.50 |
| Ubuntu | Mercator | 14.798 | 14.636 | 14.794 |
| Android | Scan | 1190.75 | 1636.67 | 1411.58 |
| Android | Summary | 7.276 | 7.273 | 7.259 |
| Android | Rotation | 287.77 | 288.13 | 287.45 |
| Android | Covariance | 220.21 | 218.73 | 219.05 |
| Android | Mercator | 10.917 | 10.919 | 10.910 |
| Pi 5 | Scan | 1872.15 | 1877.18 | 1574.97 |
| Pi 5 | Summary | 6.687 | 6.733 | 6.665 |
| Pi 5 | Rotation | 70.022 | 70.737 | 69.934 |
| Pi 5 | Covariance | 105.083 | 104.774 | 105.229 |
| Pi 5 | Mercator | 6.512 | 6.549 | 6.562 |

Ubuntu AVX2 scan improved 59.40% over portable. Android auto-vectorized
scan improved 37.45%, and default Highway SVE2_128 improved 18.55%.
The Ubuntu runtime-dispatch rotation result was 13.80% below portable;
rotation uses compiler baseline code, not a Highway rotation kernel.
The cause is not established. Android non-scan workloads remained within
0.7% of portable. These results do not establish whole-library speedups.

### Android forced-target scan

Separate standalone measurements, in billions of input items per second:

| Selection | 4097 items | 65536 items |
| --- | ---: | ---: |
| Default (SVE2_128) | 1.383 | 1.436 |
| SVE2_128 | 1.391 | 1.437 |
| NEON_BF16 | 3.491 | 3.815 |
| NEON | 3.482 | 3.814 |
| NEON_WITHOUT_AES | 3.477 | 3.813 |

All ten reported scan parity checks passed. NEON_BF16 delivered about
2.66 times default throughput at the larger size. Target labels do not
imply that the double-precision scan uses BF16 arithmetic. These standalone
rates have a different timing boundary from the comparative worker rates
and must not be combined into a portable-relative speedup.

### Raspberry Pi 5 findings

The default Highway NEON scan was 15.87% below portable, while
auto-vectorized was 0.27% above portable. Scan native MAD was 6.12,
1.90 and 5.69 million items/s for portable, auto-vectorized and
runtime-dispatch respectively. Other workloads stayed within 1.03%
of portable. The portable backend label does not exclude compiler
vectorization. The cause of the NEON regression is not established.

Separate standalone scan measurements (billions of items/s):

| Selection | 4097 items | 65536 items |
| --- | ---: | ---: |
| Default (NEON) | 1.333 | 1.536 |
| NEON | 1.335 | 1.533 |
| NEON_WITHOUT_AES | 1.335 | 1.542 |

All 18 reported standalone workload/target/size parity records passed.
The operator reported 52.7 degrees Celsius and throttled=0x0 both
at preflight and result retrieval. These snapshots do not establish
continuous thermal or frequency stability.

Evidence directory: /tmp/mathforge-pi5.o2rnLFos. The operator reported
the following SHA-256 module fingerprints:

| Profile | SHA-256 |
| --- | --- |
| Portable | e909ad569248c9d888cd8d64d2cd0527ac36cc9d1d44b4bbaec335f99a2494da |
| Auto-vectorized | 2a600f6605d71fc2a25610896174867826b10fc0fca07d8c2f6334ad7f221646 |
| Runtime-dispatch | 52078b0a66eb8deb435e1c0119e9402bbca2d028a7da1e804356b83c1a446aa6 |

### Qualification limits

The tables summarize operator-reported results rather than archived raw
reports in this repository. Exact Android build revision, worker placement,
thermal stability and forced-target affinity evidence have not been
independently verified here. Ubuntu ran in a virtual machine. The results
do not establish statistical significance or a universal ISA preference.
Raspberry Pi 4 measurements, SME kernel acceleration and intelligent
per-kernel dispatch remain deferred. Production dispatch is unchanged.
Native SDK and Python release qualification are separate gates.

See [compiler qualification](compiler-qualification.md) for the opt-in
O2/O3 and normalization helper inlining comparisons and offline replay.
