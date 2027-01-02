# Native dispatch reference (MF-O06b.3)

Frozen experimental sources, not installed SDK targets. See [research findings](../../../docs/ifunc-study.md). Qualified initially with Android runtime API 37, Clang/LLD 21.1.8 targeting AArch64 Android API 24. Source hashes independently verified by the maintainer.

## Build and run

From the repository root, use Bash on the target with Clang, readelf, llvm-objdump and optionally taskset. No downloads or production configuration changes. Compilation and linking of the actual sources are the initial capability probe; unsupported attributes or linker failures are not successful qualification. Loader execution and parity must also pass.

```bash
set -euo pipefail
src="$PWD/benchmarks/research/dispatch"
work=$(mktemp -d "${TMPDIR:-/tmp}/mathforge-dispatch.XXXXXXXX")
echo "Evidence: $work"
{
    git rev-parse HEAD
    clang++ --version
    uname -a
    sha256sum "$src/"*.cpp
    flags=(-std=c++20 -O2 -fPIC -fno-lto -fvisibility=hidden)
    for unit in implementations dispatch bench; do
        clang++ "${flags[@]}" -c "$src/$unit.cpp" -o "$work/$unit.o"
    done
    clang++ "${flags[@]}" "$work/bench.o" "$work/dispatch.o" \
        "$work/implementations.o" -o "$work/bench"
    readelf -Ws "$work/bench" > "$work/symbols.txt"
    readelf -Wr "$work/bench" > "$work/relocations.txt"
    llvm-objdump -d --demangle "$work/bench" > "$work/assembly.txt"
    "$work/bench"
} 2>&1 | tee "$work/probe.log"
```

For pinned comparisons, choose an allowed CPU from `/proc/self/status` and run `taskset -c "$cpu" "$work/bench"` with a separate log per CPU. Inspect the assembly for direct BL, cached BLR, actual conditional selection and IFUNC stubs. Confirm IFUNC symbols and IRELATIVE relocations. Record frequency and thermal conditions where available. Do not infer CPU residency from frequency snapshots.

Each run uses five mechanisms, 15 rotating rounds, ten million dependent calls per measurement, and five warmup batches. All parity checks must pass. No performance threshold is asserted. The guard is predictable and synthetic, not MathForge execution eligibility. FMV variants execute identical scalar arithmetic, not dot-product instructions. The original source relies on a transitive declaration of std::abort; preserve it for reference and correct explicitly in a future portable revision. No older Android runtime, shared SDK, sanitizer, LTO or non-Android qualification is implied.

## Frozen source SHA-256

```
6ba13331f4a058e7dbd67b765d274aa92411d6f5c374212539c8e58f25c84e9e  bench.cpp
a5e964bd25b587a500b6628d3491284706b06bd4a66d2f285e19f5c68314197a  dispatch.cpp
c10d5558fc22b5027b5a69d4d5c9ee6a830764cc5e110c05499600ca95dc318b  implementations.cpp
```
