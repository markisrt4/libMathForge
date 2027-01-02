# Integer dot-product research

MF-O06c.1e reference workload. Isolated research, not a public API. Exact sources verified by maintainer at ca1548d. Clang 21.1.8, Android target API 24, runtime API 37.

Run from this directory using Bash and an AArch64 Clang toolchain with DOTPROD support:

```bash
set -euo pipefail
src="$PWD"
root=$(mktemp -d "${TMPDIR:-/tmp}/mathforge-dot-reference.XXXXXXXX")
flags=(-std=c++20 -O3 -fno-lto)
clang++ "${flags[@]}" -march=armv8-a -fno-vectorize -fno-slp-vectorize -c "$src/scalar.cpp" -o "$root/scalar.o"
clang++ "${flags[@]}" -march=armv8-a -DKERNEL=automatic -c "$src/scalar.cpp" -o "$root/auto.o"
clang++ "${flags[@]}" -march=armv8-a -c "$src/neon.cpp" -o "$root/neon.o"
clang++ "${flags[@]}" -march=armv8.2-a+dotprod -DKERNEL=auto_dot -c "$src/scalar.cpp" -o "$root/auto-dot.o"
for k in 1 2 4 8; do
    sed "s/int32_t dotprod(/int32_t dot$k(/" "$src/multi.cpp" > "$root/dot$k.cpp"
    clang++ "${flags[@]}" -march=armv8.2-a+dotprod -DACCUMULATORS="$k" -c "$root/dot$k.cpp" -o "$root/dot$k.o"
done
clang++ "${flags[@]}" -march=armv8-a "$src/bench.cpp" "$root/"*.o -o "$root/bench"
for unit in auto-dot dot1 dot2 dot4 dot8; do
    llvm-objdump -d "$root/$unit.o" > "$root/$unit.asm"
    grep -w sdot "$root/$unit.asm"
done
taskset -c 6 "$root/bench" | tee "$root/cpu-6.log"
echo "Evidence: $root"
```

Choose an available CPU rather than assuming CPU 6 exists. The baseline caller checks HWCAP_ASIMDDP before executing specialized kernels. Exit 77 indicates unsupported hardware. The benchmark uses bounded lengths up to 65536 to avoid signed accumulation overflow, hot buffers, 15 rotating measured rounds and exact parity. No performance threshold is enforced. Frequency and thermal conditions are not controlled. See docs/ifunc-study.md for measured evidence.

## Frozen SHA-256 fingerprints

```
e23a50ece0e3556b92e3539f62cfda096c92301ff40e7da3c10e9c8ec32d2416  scalar.cpp
1d5912b6d6a19cf39e8aa6e2afb2848e08d1b10d54942449bff7562b64a712d7  neon.cpp
bd35a1545d6919dc27a2108b7fc73b591c4ed21be15e8a56897d9ae315e51b3c  multi.cpp
1abf268b0cbcdf6d0b6dbe3eeb7ac92fb487bc4bd723f22d20836ba25f07292b  bench.cpp
```
