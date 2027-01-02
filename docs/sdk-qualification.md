# MF-A09 SDK and wheel qualification

The default native build remains standalone. Forge Platform 0.4.2 CPU and
Highway are optional, separately installed target packages. The public
MathForge SDK uses SameMinorVersion. Request 0.4 for this candidate.
The negative version check rejects a 0.3 request. See the
[0.4.0 qualification record](release-qualification-0.4.0.md) for current status.

## Native Linux and Termux

Run from the checkout with Bash, CMake 3.22+, a C++20 compiler and an
executable temporary directory. SDK and HWY denote absolute installation
prefixes, which may coincide. Use the target's native dependencies.
On Termux use Clang, app-private storage and the Termux Python interpreter.
For packages under the standard Termux prefix set SDK and HWY to "$PREFIX".
Android and GNU/Linux binaries require separate builds even on ARM64.

```bash
set -euo pipefail
bash scripts/validate_sdk.sh
bash scripts/validate_sdk.sh runtime-dispatch
bash scripts/validate_sdk.sh runtime-dispatch "$SDK"
bash scripts/validate_sdk.sh runtime-dispatch "$SDK" "$HWY"
bash scripts/validate_python.sh
bash scripts/validate_python.sh "$SDK" "$HWY"
```

The first two SDK checks force standalone and missing-provider fallback.
The third exercises the CPU dependency without Highway. The fourth requires
both packages. Repeat on ARM64 Linux with MATHFORGE_EXPECT_PROCESSOR=aarch64
exported to check the target processor and consumer compiler. For a toolchain
reporting arm64 use that spelling. Keep x86-64 in the native regression matrix.

Each SDK run uses a fresh Release build and a relative lib directory. It
inspects installed package metadata for producer paths, then builds separate
component, aggregate and Statistics-only executables twice, before and after
moving the SDK. Native runs execute all three at each location. The checks
cover private compile settings, optional and required unknown components,
incompatible version requests and required link dependencies. Dependency
prefixes stay in place. Consumers need them on their CMake search path for
the accelerated static SDK. Re-run with independently relocated dependency
prefixes when qualifying those packages.

## ARM64 Linux cross-linking

Use the supplied Debian-style toolchain with a preinstalled
aarch64-linux-gnu-g++ and its target development files. SDK_ARM and HWY_ARM
must point to **target** installations with compatible ABI and sysroot.
Keep this environment separate from native wheel checks.

```bash
(
    set -euo pipefail
    export CMAKE_TOOLCHAIN_FILE="$PWD/cmake/toolchains/aarch64-linux-gnu.cmake"
    export MATHFORGE_EXPECT_PROCESSOR=aarch64
    bash scripts/validate_sdk.sh
    bash scripts/validate_sdk.sh runtime-dispatch "$SDK_ARM" "$HWY_ARM"
)
```

The same toolchain configures producer, consumers and rejection checks.
Cross runs stop at linking and never invoke CTest on target binaries.
The compiler retains its deployment baseline. Cortex-A76 on Raspberry Pi 5
is the primary native measurement target. A successful ARM64 link cannot
qualify runtime dispatch, Python ABI compatibility or performance. Repeat
native checks on Pi 5 and retain Pi 4 as a compatibility target.

## Evidence

Record the revision, OS/ABI, compiler, dependency versions, commands and
exit statuses. Keep native execution, cross-linking and wheel results
separate. The historical 0.2.0 qualification predates these changes.
See [wheel details](python.md) and [performance evidence](benchmarks.md).

## v0.3.1 qualification record (MF-A11i)

### Android ARM64 / Termux

Operator-reported qualification at clean revision
`2f3c68848a639b79346555a0e6ffdbea6d935046`, 2026-12-31.
The target was a Samsung Galaxy S26 Ultra with Clang 21.1.8,
Forge Platform 0.4.1 and Highway 1.4.0.

| Gate | Result |
| --- | --- |
| Compiler profile validation | PASS |
| Standalone portable SDK | PASS |
| Runtime-dispatch fallback SDK | PASS |
| Forge Platform SDK integration | PASS |
| Highway SDK integration | PASS |
| Portable Python wheel validation | PASS |
| Accelerated Python wheel validation | PASS |
| Native naming and formatting | PASS |
| Native build and static analysis | PASS |
| Native CTest | 34 passed, zero failed, skipped or disabled |
| Native documentation | WARN: 167 incomplete declarations, zero diagnostic lines |

Forge CI reported qualification passed, exit code zero, with four passing
stages and one warning. The native matrix executed one variant.
The operator retained the seven validation logs under the temporary
directory mathforge-final.jkdp8OvV and the native quality diagnostic
quality-native-fllc7tfp.log. Raw logs are not archived in this repository.

### Ubuntu x86-64

Operator-reported development qualification, 2026-12-31, on Ubuntu
24.04.5 in a VMware guest. Comparative builds used GCC 13.3.0,
Highway 1.0.7 and Forge Platform 0.4.1. All seven profile, SDK and
Python gates passed; portable and accelerated Python 3.12 wheel
validation each reported ten passing tests and strict typing checks.
SDK evidence: mathforge-final.wutFiets (reported log tails).

Native quality passed with warnings, exit zero, in 102.30 seconds.
Both compiler variants passed 34 CTest executions each and 24 static
analysis executions each. Native documentation remained a warning.
Diagnostic: quality-native-emv2q3rw.log.

### Raspberry Pi 5 ARM64

Operator-reported development qualification, 2026-12-31, on Debian
13.7, Cortex-A76, GCC 14.2.0, Clang 19.1.7, Python 3.13.5,
Forge Platform 0.4.1 and Highway 1.2.0. Comparative performance
builds used GCC, not Clang; Highway selected NEON.

All seven profile, SDK and Python gates passed, exit zero.
Evidence: mathforge-final.EDaqjluG. Temperature was 52.1 C before
and 57.1 C after SDK qualification, with throttle flags 0x0 at both
observations. These are endpoint observations, not continuous monitoring.

Native quality passed with warnings, exit zero, in 291.15 seconds.
Both compiler variants passed 34 CTest executions each and 24 static
analysis executions each. Native documentation remained a warning.
Diagnostic: quality-native-s1ud5mc5.log. A temporary writable ccache
directory resolved the initial cache permission failure; all 52
cacheable calls were misses in the fresh cache. The working tree was
reported clean. Installed Forge CI 0.12.13 differed from the 0.12.12
repository pin; reconcile before release certification.

Pi 4 qualification remains deferred.

### Development qualification summary

| Gate | Ubuntu | Termux | Pi 5 |
| --- | --- | --- | --- |
| Profile, SDK and Python gates | 7/7 | 7/7 | 7/7 |
| Native CTest executions | 68/68 | 34/34 | 68/68 |
| Static analysis executions | 48/48 | 24/24 | 48/48 |
| Comparative measurements accepted | 225/225 | 225/225 | 225/225 |
| Native quality | PASS with warnings | PASS with warnings | PASS with warnings |

The combined evidence covers 21 profile, SDK and Python gates, 170
native test executions, 120 static analysis executions and 675 accepted
comparative measurements with zero rejections. Counts represent
executions, not distinct tests. See [performance evidence](benchmarks.md).
Pi 5 Highway scan throughput was 15.87% below portable; no matched
pre-migration downstream comparison or Clang performance comparison
has been performed. Raw reports are not archived here, and the exact
Ubuntu and Pi 5 qualification revisions were not captured in the
reported summaries.

### Release boundary

This record describes development-branch evidence, not certification of
a published 0.3.1 artifact. Reconcile the release branch and qualify the
final versioned candidate before publication.
