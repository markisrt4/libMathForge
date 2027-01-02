# Numerical dispatch research

MF-O06c.2 reference sources, verified byte-for-byte at 6cd1d7c. Research only; not a production dispatch policy. Requires AArch64 ELF Clang with GNU IFUNC and target_version support, DOTPROD hardware, and compatible loader. Tested on Android API 37 with target API 24 and Clang 21.1.8.

From this directory, run in Bash:

```bash
set -euo pipefail
src="$PWD"
kernels="$src/../dot-product"
root=$(mktemp -d "${TMPDIR:-/tmp}/mathforge-numerical-reference.XXXXXXXX")
flags=(-std=c++20 -O3 -fno-lto -fPIC -fvisibility=hidden)
clang++ "${flags[@]}" -march=armv8.2-a+dotprod -DACCUMULATORS=4 -c "$kernels/multi.cpp" -o "$root/dotprod.o"
clang++ "${flags[@]}" -march=armv8-a -DKERNEL=automatic -c "$kernels/scalar.cpp" -o "$root/automatic.o"
for unit in dispatch loops; do
    clang++ "${flags[@]}" -march=armv8-a -c "$src/$unit.cpp" -o "$root/$unit.o"
done
clang++ "${flags[@]}" -march=armv8-a "$src/bench.cpp" "$root/loops.o" "$root/dispatch.o" "$root/dotprod.o" "$root/automatic.o" -o "$root/bench"
readelf -Wr "$root/bench" | grep IRELATIVE
llvm-objdump -d "$root/bench" > "$root/bench.asm"
taskset -c 6 "$root/bench" | tee "$root/cpu-6.log"
echo "Evidence: $root"
```

Choose an available CPU. The driver checks HWCAP_ASIMDDP before invoking specialized kernels; exit 77 means unsupported. The explicit resolver returns a fixed specialized address and is not a production capability detector. Cached acquisition is once per batch; the guard is predictable. Timing uses hot buffers, 15 rotating measured rounds and checksum parity, not a performance threshold.

For a separate runtime selection probe, link main-fixed.cpp and references.cpp with dispatch.o, dotprod.o and automatic.o using the same baseline flags. Extract the IRELATIVE slot offsets and expected target symbol offsets from that exact executable with readelf -Wr and readelf -Ws. Pass four hexadecimal offsets in order: explicit slot, dotprod, FMV slot, specialized wrapper (_Z12multiversionPKaS0_m._Mdotprod). The FMV resolver symbol is _Z12multiversionPKaS0_m.resolver. Never reuse offsets across builds. This separate probe does not establish selection in the timing executable itself.

See docs/ifunc-study.md for results and limitations. No automatic build or SDK integration.
