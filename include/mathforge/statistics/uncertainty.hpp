#pragma once
#include "mathforge/statistics/covariance3.hpp"
#include <optional>

namespace mathforge {
/** @brief Propagate independent position, velocity and acceleration errors in one fixed frame.
 * @param position Position covariance in m^2.
 * @param velocity Velocity covariance in m^2/s^2.
 * @param dt_s Finite nonnegative interval in seconds.
 * @param acceleration Optional acceleration covariance in m^2/s^4.
 * @return Position covariance in m^2.
 */
[[nodiscard]] Covariance3 propagate_position(const Covariance3& position, const Covariance3& velocity,
                                             double dt_s,
                                             std::optional<Covariance3> acceleration = {});
} // namespace mathforge
