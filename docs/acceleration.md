# CPU build profiles (MAR-150, MF-A02–A06)

The default `MATHFORGE_PROFILE=portable` and `MATHFORGE_PLATFORM=AUTO`
preserve the standalone build. AUTO searches for an installed ForgePlatform
0.4.2 CPU package only for other profiles. OFF always uses the standalone
baseline. ON requires the package even for portable builds. Use ON for
comparisons so a missing package cannot silently change the experiment.
Unknown profile names fail configuration.

## Integration audit

Forge Platform v0.4.2 exports a PIC static ForgePlatform::CPU,
the C++ profile function forge_platform_cpu_profile_v1 and a separate
variant helper. The Python compiler plan describes a C driver and host
observations. CMake consumes the C++ profile contract without downloads or configure-time
CPU probing. Guarded dispatch uses native CPU evidence at runtime. Compiler and target identity come
from the active CMake toolchain.

MathForge builds five PIC static libraries, an interface aggregate and
optional Python bindings. The five libraries and the optional benchmark
precision object receive profile options.
The existing Debug and Release presets already export compile commands.
Forge CI uses Debug, GCC and Clang with warnings as errors. Its defaults,
the GTest suites and the Python build remain unchanged. The SDK relocation
script builds with testing and Python disabled.

## SDK v1 policy

| Profile | GCC and Clang baseline | Intended use |
| --- | --- | --- |
| portable | -O2 | SDK comparison baseline |
| auto-vectorized | -O3, successful and missed vectorization remarks | Inspect compiler transformations |
| runtime-dispatch | -O2, CPU link | Target builds with optional Highway dispatch |
| native-local | -O2, CPU link | Native toolchain only, no implicit native ISA |
| diagnostic | -O2, debug information and vectorization remarks | Investigate missed loops |

The SDK sets strict FP options, disables contraction and LTO on supported
GNU-style drivers. Other drivers may receive no optimization flags or reports.
Standalone fallback retains the toolchain's normal configuration flags.
Keep external compiler flags baseline-safe. Leave PGO and IPO experiments
outside qualification. Highway generates the finite scan targets. MathForge applies the
[guarded selection policy](dispatch-policy.md) at runtime. Preserve finite-input validation, compensated
summation and quantile ordering in statistics when reviewing transformations.

For cross builds use a clean tree, a target toolchain file, a target-only
package search root and an SDK built for that ABI. Disable BUILD_TESTING
to avoid native GoogleTest discovery. The SDK rejects native-local with
cross compilation, an explicit compiler target or differing host and target
system names or processors. With no SDK, AUTO falls back to portable.
Host metadata never authorizes target instructions.

Core's private CPU link becomes a link-only static export for runtime-dispatch
and native-local. Supply both relocated prefixes through CMAKE_PREFIX_PATH
when consuming those installations. If Highway was enabled, Statistics also
carries a link-only dependency on hwy::hwy. Supply its target prefix as well.
The package resolves all required dependencies before loading its exported
targets, including for component consumers. Portable, diagnostic and
auto-vectorized installations need only MathForge.

## Maintainer evidence

With SDK set to the absolute installed native prefix, run from the repository
root in Bash. Use a fresh build directory per compiler, ABI and profile.

```bash
set -euo pipefail
build=$(mktemp -d "${TMPDIR:-/tmp}/mathforge-evidence.XXXXXXXX")
cmake --preset release -B "$build" -DCMAKE_PREFIX_PATH="$SDK" \
    -DMATHFORGE_PLATFORM=ON -DMATHFORGE_PROFILE=auto-vectorized
cmake --build "$build" --verbose --parallel 2 2>&1 | tee "$build/compiler.log"
ctest --test-dir "$build" --output-on-failure
scripts/validate_profiles.sh "$SDK"
scripts/validate_sdk.sh
scripts/validate_sdk.sh runtime-dispatch
for profile in portable auto-vectorized runtime-dispatch native-local diagnostic; do
    scripts/validate_sdk.sh "$profile" "$SDK"
done
```

The one-argument runtime-dispatch check forces SDK absence. The profile
script checks configuration and flags using Makefiles or Ninja on Linux
or Termux. Repeat evidence collection for diagnostic and portable with
GCC and Clang. Retain the revision, mathforge-profile-Release.txt,
compile_commands.json and compiler.log together. Compare source locations
and missed reasons, including Clang analysis remarks.
Clang uses a combined loop-vectorize and slp-vectorizer expression for
success, missed and analysis remarks. GCC's vec group covers loop and
basic-block SLP decisions. Inspect covariance products for SLP opportunities. A report about an
inlined standard library loop alone cannot establish kernel acceleration.
Require numerical parity and target measurements before claiming a speedup.

## Highway dispatch and parity

MATHFORGE_HIGHWAY defaults to AUTO. Only effective runtime-dispatch and
native-local builds search for an installed hwy CMake config. AUTO keeps
the scalar scan if the SDK or hwy::hwy is absent. OFF forces that scan.
ON requires both a dispatch profile backed by Forge Platform and Highway.
No dependency is downloaded. Use matching target packages and a baseline
toolchain for ARM64/NEON or x86-64. The selector checks compiled availability and
current execution eligibility before using a preferred target. SLEEF remains an external comparison only.

The shared sample check in nearest_rank and summarize uses unaligned
double loads and tests absolute magnitudes against infinity. NaNs fail
the ordered comparison. Only complete vectors are read, with std::isfinite
for remaining samples and targets lacking double vectors. Sorting,
empirical CDF comparisons and ordered long-double accumulation retain
their original implementations. Tiny fixed-size operations remain with
the compiler to avoid adding dispatch overhead without measurements.

For native qualification set SDK and HWY to installed prefixes. On Termux
these may both be the same prefix. Use GTest from the target environment.

```bash
set -euo pipefail
for mode in OFF ON; do
    build=$(mktemp -d "${TMPDIR:-/tmp}/mathforge-scan.XXXXXXXX")
    cmake --preset release -B "$build" -DCMAKE_PREFIX_PATH="$SDK;$HWY" \
        -DMATHFORGE_PROFILE=runtime-dispatch -DMATHFORGE_PLATFORM=ON \
        -DMATHFORGE_HIGHWAY="$mode"
    cmake --build "$build" --parallel 2
    cmake --build "$build" --target mathforge_backend_report
    "$build/mathforge_backend_report" | tee "$build/target.log"
    ctest --test-dir "$build" --output-on-failure
done
scripts/validate_sdk.sh runtime-dispatch "$SDK" "$HWY"
scripts/validate_sdk.sh native-local "$SDK" "$HWY"
```

The profile file records the configured backend. The build-only report
executes the same scan and prints its selected target, which may be scalar.
For cross compilation build the report with BUILD_TESTING=OFF and execute
it only on the deployment system. Keep the target log with compiler evidence.
The SDK script's third argument requires Highway and checks that removing
its package breaks consumer configuration. Omitting it forces Highway off.

Compare whole-operation timings across short and long samples on each
device. Sorting can dominate these calls. No speedup is assumed from
target selection or compiler remarks.

## Quaternion arithmetic review (MF-O04c)

At `8b8e98f`, composition uses distinct Hamilton product terms. Rotation
already reuses the doubled first cross product. Keep the nested `hypot`
normalization and component divisions. Squaring components directly can
overflow or underflow, and forming a reciprocal can overflow for a tiny
nonzero norm. Reassessing these paths requires target compiler output and
matched `quaternion_compose` and `rotation` measurements. Composition
includes normalization, so its timing cannot isolate normalization cost.
