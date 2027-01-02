#include <cstdint>
#include <cstddef>

#ifndef KERNEL
#define KERNEL scalar
#endif

extern "C" int32_t KERNEL(
    const int8_t* a, const int8_t* b, size_t n)
{
    int32_t sum = 0;
    for (size_t i = 0; i < n; ++i)
        sum += int32_t(a[i]) * int32_t(b[i]);
    return sum;
}
