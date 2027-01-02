#include <cstdint>
#include <cstddef>

using Kernel = int32_t (*)(
    const int8_t*, const int8_t*, size_t);

extern "C" int32_t dotprod(
    const int8_t*, const int8_t*, size_t);

extern "C" int32_t guarded(
    const int8_t*, const int8_t*, size_t);

extern "C" int32_t indirect(
    const int8_t*, const int8_t*, size_t);

extern "C" Kernel cached_kernel();

int32_t multiversion(
    const int8_t*, const int8_t*, size_t);

#define LOOP(name, call) extern "C" int64_t name(     const int8_t* a, const int8_t* b,     size_t n, size_t calls) {     int64_t sum = 0;     for (size_t i = 0; i < calls; ++i)         sum += call(a,b,n);     return sum; }

LOOP(run_direct, dotprod)
LOOP(run_guarded, guarded)
LOOP(run_ifunc, indirect)
LOOP(run_fmv, multiversion)

extern "C" int64_t run_cached(
    const int8_t* a, const int8_t* b,
    size_t n, size_t calls)
{
    Kernel fn = cached_kernel();

    int64_t sum = 0;

    for (size_t i = 0; i < calls; ++i)
        sum += fn(a,b,n);

    return sum;
}
