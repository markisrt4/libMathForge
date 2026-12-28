#pragma once
#include <numbers>

namespace mathforge {
/** @brief Pi in double precision. */
inline constexpr double pi = std::numbers::pi_v<double>;
/** @brief Radians in one full revolution. */
inline constexpr double two_pi = 2.0 * pi;
/** @brief Radians in a quarter revolution. */
inline constexpr double half_pi = pi / 2.0;
/** @brief Convert degrees to radians. */
[[nodiscard]] constexpr double degrees_to_radians(double degrees) noexcept {
    return degrees * (pi / 180.0);
}
/** @brief Convert radians to degrees. */
[[nodiscard]] constexpr double radians_to_degrees(double radians) noexcept {
    return radians * (180.0 / pi);
}
} // namespace mathforge
