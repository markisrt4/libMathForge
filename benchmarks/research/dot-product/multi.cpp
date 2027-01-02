#include <arm_neon.h>
#include <cstdint>
#include <cstddef>

#ifndef ACCUMULATORS
#define ACCUMULATORS 4
#endif

extern "C" int32_t dotprod(
    const int8_t* a, const int8_t* b, size_t n)
{
    constexpr size_t k = ACCUMULATORS;

    int32x4_t acc[k];

    for (size_t j = 0; j < k; ++j)
        acc[j] = vdupq_n_s32(0);

    size_t i = 0;

    for (; n-i >= 16*k; i += 16*k) {
        #pragma clang loop unroll(full)
        for (size_t j = 0; j < k; ++j) {
            acc[j] = vdotq_s32(
                acc[j],
                vld1q_s8(a+i+16*j),
                vld1q_s8(b+i+16*j));
        }
    }

    for (; n-i >= 16; i += 16)
        acc[0] = vdotq_s32(
            acc[0], vld1q_s8(a+i),
            vld1q_s8(b+i));

    for (size_t j = 1; j < k; ++j)
        acc[0] = vaddq_s32(acc[0], acc[j]);

    int32_t sum = vaddvq_s32(acc[0]);

    for (; i < n; ++i)
        sum += int32_t(a[i]) * int32_t(b[i]);

    return sum;
}
