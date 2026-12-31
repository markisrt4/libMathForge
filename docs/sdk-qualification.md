# MF-A09 SDK and wheel qualification

The default native build remains standalone. Forge Platform 0.4 CPU and
Highway are optional, separately installed target packages. The public
MathForge SDK uses SameMinorVersion. Request 0.3 for this candidate.
The negative version check rejects a 0.2 request.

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
