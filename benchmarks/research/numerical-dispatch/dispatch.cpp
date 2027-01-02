#include <cstdint>
#include <cstddef>

using Kernel = int32_t (*)(
    const int8_t*, const int8_t*, size_t);

extern "C" int32_t dotprod(
    const int8_t*, const int8_t*, size_t);

extern "C" int32_t automatic(
    const int8_t*, const int8_t*, size_t);

extern "C" Kernel resolve_dot()
{
    return dotprod;
}

extern "C" __attribute__((ifunc("resolve_dot")))
int32_t indirect(
    const int8_t*, const int8_t*, size_t);

extern "C" {
    volatile bool enabled = true;
}

extern "C" int32_t guarded(
    const int8_t* a, const int8_t* b, size_t n)
{
    return enabled ?
        dotprod(a,b,n) : automatic(a,b,n);
}

extern "C" Kernel cached_kernel()
{
    return dotprod;
}

__attribute__((target_version("default")))
int32_t multiversion(
    const int8_t* a, const int8_t* b, size_t n)
{
    return automatic(a,b,n);
}

__attribute__((target_version("dotprod")))
int32_t multiversion(
    const int8_t* a, const int8_t* b, size_t n)
{
    return dotprod(a,b,n);
}
