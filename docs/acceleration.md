# CPU build profiles (MAR-150, MF-A02–A04)

The default `MATHFORGE_PROFILE=portable` and `MATHFORGE_PLATFORM=AUTO`
preserve the standalone build. AUTO searches for an installed ForgePlatform
0.3 CPU package only for other profiles. OFF always uses the standalone
baseline. ON requires the package even for portable builds. Use ON for
comparisons so a missing package cannot silently change the experiment.
Unknown profile names fail configuration.

## Integration audit

Forge Platform v0.3.0 (ce01fab9) exports a PIC static ForgePlatform::CPU,
the C++ profile function forge_platform_cpu_profile_v1 and a separate
variant helper. The Python compiler plan describes a C driver and host
observations. MathForge consumes only the CMake C++ contract. It downloads
nothing and performs no CPU probing. Compiler and target identity come
from the active CMake toolchain.

MathForge builds five PIC static libraries, an interface aggregate and
optional Python bindings. Only the five libraries receive profile options.
The existing Debug and Release presets already export compile commands.
Forge CI uses Debug, GCC and Clang with warnings as errors. Its defaults,
the GTest suites and the Python build remain unchanged. The SDK relocation
script builds with testing and Python disabled.

## SDK v1 policy

| Profile | GCC and Clang baseline | Intended use |
| --- | --- | --- |
| portable | -O2 | SDK comparison baseline |
| auto-vectorized | -O3, successful and missed vectorization remarks | Inspect compiler transformations |
| runtime-dispatch | -O2, CPU link | Target builds with a future guarded dispatch boundary |
| native-local | -O2, CPU link | Native toolchain only, no implicit native ISA |
| diagnostic | -O2, debug information and vectorization remarks | Investigate missed loops |

The SDK sets strict FP options, disables contraction and LTO on supported
GNU-style drivers. Other drivers may receive no optimization flags or reports.
Standalone fallback retains the toolchain's normal configuration flags.
Keep external compiler flags baseline-safe. Leave PGO and IPO experiments
outside qualification. No specialized objects or runtime selection are
introduced here. Future variants require separate compilation and a fresh
SDK eligibility check at use. Preserve finite-input validation, compensated
summation and quantile ordering in statistics when reviewing transformations.

For cross builds use a clean tree, a target toolchain file, a target-only
package search root and an SDK built for that ABI. Disable BUILD_TESTING
to avoid native GoogleTest discovery. The SDK rejects native-local with
cross compilation, an explicit compiler target or differing host and target
system names or processors. With no SDK, AUTO falls back to portable.
Host metadata never authorizes target instructions.

Core's private CPU link becomes a link-only static export for runtime-dispatch
and native-local. Supply both relocated prefixes through CMAKE_PREFIX_PATH
when consuming those installations. Other installations need only MathForge.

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
and missed reasons, including Clang analysis remarks. A report about an
inlined standard library loop alone cannot establish kernel acceleration.
Require numerical parity and target measurements before claiming a speedup.
