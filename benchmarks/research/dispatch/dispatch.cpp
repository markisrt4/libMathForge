#include <cstdint>

using Kernel = uint32_t (*)(uint32_t);

extern "C" uint32_t direct(uint32_t);
extern "C" uint32_t alternate(uint32_t);

extern "C" Kernel resolve_dispatch() {
    return direct;
}

extern "C" __attribute__((ifunc("resolve_dispatch")))
uint32_t indirect(uint32_t);

extern "C" {
    volatile bool enabled = true;
}

extern "C" uint32_t guarded(uint32_t x) {
    return enabled ? direct(x) : alternate(x);
}

extern "C" Kernel cached_kernel() {
    return direct;
}

__attribute__((target_version("default")))
uint32_t multiversion(uint32_t x) {
    return x + 1u;
}

__attribute__((target_version("dotprod")))
uint32_t multiversion(uint32_t x) {
    return x + 1u;
}
