#include <cstdint>
#include <cstddef>

using Kernel = int32_t (*)(
    const int8_t*, const int8_t*, size_t);

extern "C" int32_t indirect(
    const int8_t*, const int8_t*, size_t);

int32_t multiversion(
    const int8_t*, const int8_t*, size_t);

__attribute__((used, retain))
Kernel volatile explicit_reference = indirect;

__attribute__((used, retain))
Kernel volatile fmv_reference = multiversion;
