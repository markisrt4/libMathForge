#include "finite_scan.hpp"
#include <array>
#include <iostream>

int main() {
    constexpr std::array<double, 257> samples{};
    const auto result = mathforge::detail::scan_finite(samples);
    std::cout << "operation=finite-scan backend=" << result.backend << " target=" << result.target
              << '\n';
    return result.finite ? 0 : 1;
}
