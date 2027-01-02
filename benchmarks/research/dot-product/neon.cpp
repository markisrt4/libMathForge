#include <arm_neon.h>
#include <cstdint>
#include <cstddef>

extern "C" int32_t neon(
    const int8_t* a, const int8_t* b, size_t n)
{
    int32x4_t acc = vdupq_n_s32(0);
    size_t i = 0;

    for (; n-i >= 16; i += 16) {
        const int8x16_t va = vld1q_s8(a+i);
        const int8x16_t vb = vld1q_s8(b+i);

        acc = vpadalq_s16(acc,
            vmull_s8(vget_low_s8(va),
                     vget_low_s8(vb)));

        acc = vpadalq_s16(acc,
            vmull_high_s8(va, vb));
    }

    int32_t sum = vaddvq_s32(acc);

    for (; i < n; ++i)
        sum += int32_t(a[i]) * int32_t(b[i]);

    return sum;
}
