#include <cstdint>

extern "C" __attribute__((visibility("hidden")))
uint32_t direct(uint32_t x) {
    return x + 1u;
}

extern "C" __attribute__((visibility("hidden")))
uint32_t alternate(uint32_t x) {
    return x + 1u;
}
