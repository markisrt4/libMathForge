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
