#pragma once

namespace mathforge {
/** @brief Normalize finite radians to [-pi, pi); throw on nonfinite input. */
[[nodiscard]] double wrap_signed(double angle_rad);
/** @brief Normalize finite radians to [0, 2*pi); throw on nonfinite input. */
[[nodiscard]] double wrap_positive(double angle_rad);
/** @brief Shortest signed displacement; antipodal ties select -pi. */
[[nodiscard]] double shortest_angular_delta(double from_rad, double to_rad);
/** @brief Interpolate the shortest arc with fraction in [0, 1], returning signed radians. */
[[nodiscard]] double interpolate_angle(double from_rad, double to_rad, double fraction);

/** @brief IEEE remainder modulo two pi, retaining signed zero and nearest-even ties. */
[[nodiscard]] double remainder_angle(double angle_rad);
/** @brief Reduce both finite inputs before differencing, with signed half-turns. */
[[nodiscard]] double remainder_delta(double from_rad, double to_rad);
/** @brief Interpolate reduced angles by IEEE remainder, fraction in [0,1]. */
[[nodiscard]] double interpolate_remainder(double from_rad, double to_rad, double fraction);
} // namespace mathforge
