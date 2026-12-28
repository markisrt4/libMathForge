#pragma once

namespace mathforge {
/** @brief Linear interpolation of finite values; finite fractions may extrapolate. */
[[nodiscard]] double interpolate_linear(double first, double second, double fraction);
/** @brief Linear interpolation with finite fraction clamped to [0, 1]. */
[[nodiscard]] double interpolate_clamped(double first, double second, double fraction);
/** @brief Exponential response fraction; elapsed >= 0 and response > 0, both finite. */
[[nodiscard]] double exponential_response(double elapsed_s, double response_s);
} // namespace mathforge
