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
} // namespace mathforge
