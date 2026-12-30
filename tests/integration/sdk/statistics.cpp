#include "mathforge/statistics/descriptive.hpp"
#include <array>
#include <limits>
#include <numeric>
#include <stdexcept>

#if defined(MATHFORGE_CHECK_ARM64) && !defined(__aarch64__)
#error "Expected an ARM64 compiler target"
#endif

int main() {
    std::array<double, 257> values{};
    std::iota(values.begin(), values.end(), 1.0);
    if (mathforge::summarize(values).mean != 129 ||
        mathforge::nearest_rank(values, 0.5) != 129) {
        return 1;
    }
    values.back() = std::numeric_limits<double>::quiet_NaN();
    try {
        static_cast<void>(mathforge::summarize(values));
    } catch (const std::invalid_argument&) {
        return 0;
    }
    return 1;
}
