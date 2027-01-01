# Compiler optimization qualification

## MF-O05a inventory

Reviewed Forge Platform v0.4.2 (3022852de9c5958d3a8493e7363f5e84ce1654aa).
Its CMake profile v1 applies a profile once per target. GNU-style GCC and
Clang drivers receive strict FP, contraction off and LTO off. Portable
selects O2 and auto-vectorized selects O3. Both may vectorize. The diagnostic
profile adds debug information and successful loop remarks at O2. The
ISA variant function builds separate CPU-specific objects and is outside
this study. The Python cpu/compiler.py probes C snippets. Its results
cannot describe the final C++ module. The performance package already
provides interleaving, observer affinity, cooldown and trial rejection.

MathForgeAcceleration.cmake requests additional vectorization diagnostics
for auto-vectorized and diagnostic profiles and emits the profile manifest.
The five static libraries and precision object participate. The original
native.cpp driver uses build configuration defaults. CMake Release flags
can precede profile flags, so inspect the last effective option per unit.
No existing profile selects an inlining policy. Clang uses one regex per
remark kind. Preserve loop and SLP matches when adding inline diagnostics.

The precision.cpp function table already instantiates arithmetic operations
and normalization by float/double, three/four components and method.
The volatile invocation boundary keeps repeated passes observable.
Component count is independent of SIMD register width. Inspect instantiated
code before attributing performance to specialization. Keep the existing
Decimal references, routing checks and geometric parity checks.

The [comparative runner](benchmarks.md) already handles independent native
modules and [precision workloads](precision.md) within a single module.
Its portable-baseline and FP64-baseline rules cannot distinguish multiple
inlining builds of one profile or compare one fixed precision across builds.
Use a separate opt-in comparison identity and reuse the worker, scheduler,
attempt ledger and offline statistics. Keep deployment policy unchanged.

## MF-O05b inlining and specialization

Use independent fresh Release directories with the SDK enabled and
`MATHFORGE_BUILD_BENCHMARKS=ON`. The default `MATHFORGE_BENCH_INLINE=off`
leaves standard builds unchanged. The opt-in settings `default`, `noinline`
and `forced` control only the templated magnitude helper inside norm_pass.
The latter two require GCC/Clang attribute support. They do not globally
change library or standard math inlining. All study builds also apply the
same SDK profile to native.cpp. No new operation IDs or runtime branches
are needed. Look for the float and double specializations with widths 3
and 4 and the robust, scaled, guarded, hybrid and hybrid_unit strategies.

Keep verbose build output as compiler.log beside compile_commands.json.
The precision object requests inline and vectorization remarks. Archive
compiler-study.txt, the linked module, compiler-study.asm and the paired
compiler-study.sha256 digests. Inspect calls inside norm_pass and compare
them with compiler decisions. A missing standalone magnitude symbol alone
does not prove inlining. Module bytes include headers, symbols and padding.

## MF-O05c independent optimization builds

Use one native UNIX host, compiler, source checkout, generator and SDK
prefix throughout. These commands assume GoogleTest, an objdump compatible
with `-d -C`, and Forge Platform 0.4.2 for both Python and C++. Use a clean
environment without injected optimizer or architecture flags. Repeat in
a new root for each compiler. Start from the repository root.

```bash
set -euo pipefail
root=$(mktemp -d)
git rev-parse HEAD > "$root/revision"
for level in O2 O3; do
    profile=portable
    if [ "$level" = O3 ]; then profile=auto-vectorized; fi
    for mode in default noinline forced; do
        build="$root/$level-$mode"
        cmake -S . -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
            -DCMAKE_PREFIX_PATH="$SDK" -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
            -DMATHFORGE_PROFILE="$profile" -DMATHFORGE_PLATFORM=ON \
            -DMATHFORGE_HIGHWAY=OFF -DMATHFORGE_BUILD_BENCHMARKS=ON \
            -DMATHFORGE_BENCH_INLINE="$mode" -DBUILD_TESTING=ON
        cmake --build "$build" --verbose --parallel 2 > "$build/compiler.log" 2>&1
        ctest --test-dir "$build" --output-on-failure --no-tests=error
    done
done
```

Use the SDK's portable O2 and auto-vectorized O3 profiles without additional
level overrides. CMake records compiler and source digests. The collector
checks the linked module and disassembly against the post-link manifest,
retains compiler log and assembly hashes, matching remarks and symbol
headings, and reads the actual compile commands for both benchmark sources
and all five libraries. Keep full logs, binaries and disassembly with each
report. Replay checks recorded identities, flags and measurements. It cannot
authenticate the archive or recover missing sidecars.

```bash
compare_study() {
    local report="$root/$1.json"
    shift
    python3 benchmarks/comparative.py --compiler-study "$@" \
        --size 4096 --passes 8 --warmups 3 --repetitions 7 --max-retries 2 \
        --summary-only --output "$report"
    python3 benchmarks/compare.py "$report" --summary-only
}
levels=("$root/O2-default/mathforge_bench.so" "$root/O3-default/mathforge_bench.so")
for job in quaternion_compose slerp_general slerp_near_parallel covariance_rotation \
           frame_transform segment_distance geodetic_to_ecef ecef_to_geodetic; do
    compare_study "level-$job" "${levels[@]}" --workload "$job"
done
for fmt in fp32 fp64; do
    for job in fp_add fp_multiply fp_dot fp_matvec fp_compose fp_rotate range_normalize range_quaternion; do
        compare_study "level-$fmt-$job" "${levels[@]}" --workload "$job" --study-variant "$fmt"
    done
    for level in O2 O3; do
        for job in range_normalize range_quaternion; do
            for suffix in '' _scaled _guarded _hybrid _hybrid_unit; do
                compare_study "inline-$level-$job-$fmt$suffix" \
                    "$root/$level-default/mathforge_bench.so" \
                    "$root/$level-noinline/mathforge_bench.so" \
                    "$root/$level-forced/mathforge_bench.so" \
                    --workload "$job" --study-variant "$fmt$suffix" --input-range heterogeneous
            done
        done
    done
done
```

Each report varies one axis. `compiler_baseline` identifies O2 at fixed
inlining or compiler-default inlining at fixed level. Precision comparisons
hold one label fixed across workers. They reuse the oracle, routing checks
and retained observations and reject differing numerical outputs. Native
workloads retain their existing parity checks. Inspect median native rates,
MAD, trial rejections, deployment status and module bytes together. Partial
CPU identity limits conclusions to the measured run. No compiler result
authorizes dispatch. The study does not isolate vectorization from other
O3 transformations. Use the remarks and disassembly to investigate causes.

## MF-O05d link-time optimization

Use native Linux, Ninja, Python 3.10+, a recent Clang/LLD pair, objdump,
GoogleTest and Forge Platform 0.4.2 (CPU SDK prefix in `SDK` and Python
package in the active environment). The configure probe links a small
program with the selected options without running it. An incompatible
linker, unsupported remark flags or unsupported mode fails configuration.
GCC with GNU ld.bfd supports disabled and full only. For that experiment
set CXX to g++ and omit thin from both loops and the module list below.

An unset `MATHFORGE_BENCH_LTO` retains the previous build. Explicit
`disabled`, `full` and `thin` select the same private module source layout
using the five libraries' source lists directly. This keeps bitcode out
of installed archives and avoids archive plugin differences. Use the new
disabled build as the control. Historical reports still replay separately.

Forge Platform v1 supplies strict FP, contraction off, the selected level
and `-fno-lto`. The study leaves CMake IPO off. Enabled modes append the
specific LTO switch after the SDK option on the private targets only.
The link driver receives explicit FP, optimization and LTO flags. Clang
uses LLD with matching optimizer and code generation levels. GCC full
uses `-flto -flto-partition=none`. The external CPU SDK remains prebuilt.
Do not add compiler wrappers, caches, feedback profiles or custom flags.

### Clean builds and correctness

Use a fresh directory per build. Keep the printed root for the comparisons.
The recorder refuses to overwrite an existing log. Its first build targets
only the module. Build the remaining tests separately.

```bash
set -euo pipefail
export CXX=clang++
root=$(mktemp -d)
echo "$root"
git rev-parse HEAD > "$root/revision"
for level in O2 O3; do
    profile=portable
    if [ "$level" = O3 ]; then profile=auto-vectorized; fi
    for mode in disabled full thin; do
        build="$root/$level-$mode"
        cmake -S . -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
            -DCMAKE_PREFIX_PATH="$SDK" -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
            -DMATHFORGE_PROFILE="$profile" -DMATHFORGE_PLATFORM=ON \
            -DMATHFORGE_HIGHWAY=OFF -DMATHFORGE_BUILD_BENCHMARKS=ON \
            -DMATHFORGE_BENCH_INLINE=default -DMATHFORGE_BENCH_LTO="$mode" \
            -DBUILD_TESTING=ON
        python3 benchmarks/study_cost.py build "$build"
        cmake --build "$build" --parallel 2
        ctest --test-dir "$build" --output-on-failure --no-tests=error
    done
done
```

### Runtime comparisons

```bash
for level in O2 O3; do
    modules=("$root/$level-disabled/mathforge_bench.so"
             "$root/$level-full/mathforge_bench.so"
             "$root/$level-thin/mathforge_bench.so")
    for pair in quaternion_compose slerp_general covariance_rotation frame_transform \
                segment_distance fp_add/fp32 fp_dot/fp64 range_normalize/fp32_hybrid_unit \
                range_quaternion/fp64_hybrid_unit; do
        job=${pair%/*}
        args=()
        if [[ "$pair" == */* ]]; then args=(--study-variant "${pair#*/}"); fi
        report="$root/$level-${pair//\//-}.json"
        python3 benchmarks/comparative.py --compiler-study "${modules[@]}" \
            --workload "$job" "${args[@]}" --size 4096 --passes 8 \
            --warmups 3 --repetitions 7 --max-retries 2 --summary-only --output "$report"
        python3 benchmarks/compare.py "$report" --summary-only
    done
done
```

Only one axis may vary. Compare median native items/s, MAD and rejection
counts against disabled at the same level first. Inspect geometric parity
and precision probe agreement before interpreting gains. Compare O2 with
O3 separately by passing two modules at fixed LTO and inlining. No study
result changes production policy.

Keep compiler-cost.json and compiler.log alongside all MF-O05b artifacts.
Clang records YAML link remarks including ThinLTO task files. GCC emits
link diagnostics into the log. Replay checks recorded commands, strict flags,
object membership, linker identity, hashes and serial cost consistency.
Collection checks files on disk. Retain the originals for independent review.

The launcher sums compiler invocation wall times and measures the final
driver link separately, including LTO backend work. Clean elapsed time
also includes serial build orchestration, recording and disassembly.
Peak RSS in KiB uses Linux RUSAGE_CHILDREN per launcher. Compile peak is
the largest invocation peak. These are high-water marks for individual
processes, not simultaneous process-tree totals. Ninja runs one job at a
time. Linker-internal threading and diagnostic I/O can affect costs.
Treat these as secondary measurements to runtime throughput.

## MF-O05e.1 algorithm-specific inlining

Study one function at a time in the existing forward ECEF workload. The
three comparisons observe these call sites.

| MATHFORGE_BENCH_ALGORITHM | Caller |
| --- | --- |
| geodetic_to_ecef | mathforge::bench::forward |
| normalized_geodetic | mathforge::geodetic_to_ecef |
| wrap_signed | mathforge::normalized_geodetic |

Leaving the target empty preserves existing builds. Each experimental
module force-includes the same private declaration header. Only the
selected function receives the requested attribute. The other functions
retain compiler-default inlining. The attribute applies to that function
throughout the private module. Nothing is added to installed headers or
library targets. Use an explicit MF-O05d LTO configuration because the
three calls cross translation units. Disabled LTO can leave even forced
calls out of line. Forced mode requires Clang. GCC supports the default
and noinline controls.

### Matched qualification

Use the MF-O05d prerequisites and a fresh root. This example fixes O3,
full LTO and default precision-helper inlining. Repeat in a fresh root
with portable for O2 or with thin or disabled for another LTO choice.

```bash
set -euo pipefail
export CXX=clang++
root=$(mktemp -d)
git rev-parse HEAD > "$root/revision"
for target in geodetic_to_ecef normalized_geodetic wrap_signed; do
    modules=()
    for mode in default noinline forced; do
        build="$root/$target-$mode"
        cmake -S . -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
            -DCMAKE_PREFIX_PATH="$SDK" -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
            -DMATHFORGE_PLATFORM=ON -DMATHFORGE_HIGHWAY=OFF \
            -DMATHFORGE_BUILD_BENCHMARKS=ON -DBUILD_TESTING=ON \
            -DMATHFORGE_PROFILE=auto-vectorized -DMATHFORGE_BENCH_LTO=full \
            -DMATHFORGE_BENCH_INLINE=default \
            -DMATHFORGE_BENCH_ALGORITHM="$target" \
            -DMATHFORGE_BENCH_ALGORITHM_INLINE="$mode"
        python3 benchmarks/study_cost.py build "$build"
        ctest --test-dir "$build" -R '^mathforge_benchmark_(comparison|parity)$' \
            --output-on-failure --no-tests=error
        modules+=("$build/mathforge_bench.so")
    done
    python3 benchmarks/comparative.py --compiler-study "${modules[@]}" \
        --workload geodetic_to_ecef --size 4096 --passes 8 --warmups 3 \
        --repetitions 7 --max-retries 2 --output "$root/$target.json" --summary-only
    python3 benchmarks/compare.py "$root/$target.json" --summary-only
done
```

Inspect `algorithm_inlining` beside throughput, dispersion and module size.
A successful matching inline remark gives `inlined`. A matching direct call
or tail branch in the linked disassembly gives `call`. Both signals give
`mixed`. Neither gives `unknown`. Missing symbols, missed remarks and
compiler flags alone cannot establish an inline decision. The default
has no requested transformation. Its `request_verified` is null, as is
any inconclusive request without observations. Mixed evidence does not
verify a uniform transformation. `changed_from_default` compares only
unambiguous observations. An honored request can reproduce the default.

Keep the MF-O05d artifacts. The report retains matching remarks and call
instructions under `study.edges` for offline classification. These static
observations cannot prove execution frequency. Indirect calls, transformed
or eliminated callers, unsupported diagnostic formats and stripped symbols
can prevent attribution. Treat timing differences as diagnostic when
verification or a change from default is absent.

## MF-O05e.7 combined ECEF inlining

Use a fresh directory per combination. Setting any of the three controls
below explicitly selects combined mode. Omitted controls then use `default`.
Each accepts `default`, `noinline` or `forced` (Clang only for forced).
Leave the single-function selector unset. The original MF-O05e.1 interface
and its reports remain separate. Include an explicitly all-default combined
build in every comparison. Keep the compiler, SDK, sources, helper mode,
strict FP flags, optimization level and LTO mode fixed within a report.

Run with the MF-O05d prerequisites and SDK prefix in Bash. This example
compares the default, two simultaneous requests and a third added request.
Repeat in a fresh root for O2 (`portable`) or another LTO mode.

```bash
export CXX=clang++
root=$(mktemp -d)
git rev-parse HEAD > "$root/revision"
modules=()
for modes in default-default-default forced-noinline-default forced-noinline-forced; do
    IFS=- read -r forward normalized wrap <<< "$modes"
    build="$root/$modes"
    cmake -S . -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_PREFIX_PATH="$SDK" -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
        -DMATHFORGE_PLATFORM=ON -DMATHFORGE_HIGHWAY=OFF \
        -DMATHFORGE_BUILD_BENCHMARKS=ON -DBUILD_TESTING=ON \
        -DMATHFORGE_PROFILE=auto-vectorized -DMATHFORGE_BENCH_LTO=full \
        -DMATHFORGE_BENCH_INLINE=default \
        -DMATHFORGE_BENCH_INLINE_GEODETIC_TO_ECEF="$forward" \
        -DMATHFORGE_BENCH_INLINE_NORMALIZED_GEODETIC="$normalized" \
        -DMATHFORGE_BENCH_INLINE_WRAP_SIGNED="$wrap"
    python3 benchmarks/study_cost.py build "$build"
    ctest --test-dir "$build" -R '^mathforge_benchmark_(comparison|parity)$' \
        --output-on-failure --no-tests=error
    modules+=("$build/mathforge_bench.so")
done
python3 benchmarks/comparative.py --compiler-study "${modules[@]}" \
    --workload geodetic_to_ecef --size 4096 --passes 8 --warmups 3 \
    --repetitions 7 --max-retries 2 --output "$root/combined.json" --summary-only
python3 benchmarks/compare.py "$root/combined.json" --summary-only
```

Inspect `algorithm_controls` for every variant. Labels list the callees in
chain order, from `bench::forward` through `geodetic_to_ecef`,
`normalized_geodetic` and `wrap_signed`. Each entry compares the observed
edge with its all-default counterpart, even for an unchanged request.
A change on such an edge suggests an interaction. Isolate one variable
at a time before assigning causality.

Combined builds include debug information in the private module, so compare
file sizes only within the matched set. With GNU `addr2line` or
`llvm-addr2line` on PATH, the collector checks linked instruction addresses
for adjacent inline frames. It retains a matching PC and function stack
under `study.edges` for offline replay. This provides positive evidence even
when forced inlining emits no remark. A missing tool or incomplete debug
information can leave edges unknown. The same mixed and unknown rules as
MF-O05e.1 apply. Keep the unstripped module and disassembly for inspection.

## MF-O05e.11b collateral performance

Reuse the MF-O05e.7 combined modules in their original build directories
with the manifests, logs, remarks, cost records and disassembly intact.
No recompilation is required. Use the updated Python scripts. With the
same Bash `modules` array as above, including the all-default control,
run a fresh comparison for each workload.

```bash
out=$(mktemp -d)
for workload in ecef_to_geodetic frame_transform segment_distance \
                quaternion_compose slerp_general slerp_near_parallel covariance_rotation; do
    python3 benchmarks/comparative.py --compiler-study "${modules[@]}" \
        --workload "$workload" --size 4096 --passes 8 --warmups 3 \
        --repetitions 7 --max-retries 2 --output "$out/$workload.json" --summary-only
    python3 benchmarks/compare.py "$out/$workload.json" --summary-only
done
```

Compare native speedup and dispersion against the matched default **within
each workload**. Explicit LTO mode, optimization level, helper setting,
strict FP, build identity and numerical parity requirements still apply.
The single-function study remains limited to forward ECEF.

The summary's `inlining_evidence` labels `geodetic_to_ecef` as primary and
the other registered geometric workloads as collateral. The per-variant
`algorithm_controls` describe static evidence for the forward ECEF chain
in the module. Even a verified transformation leaves `edge_execution`
unmeasured. Accepted trials establish parity and timing for the selected
workload only. A collateral timing change cannot establish which function
ran or caused the change. Offline replay derives this distinction from
existing records, including historical combined reports.
