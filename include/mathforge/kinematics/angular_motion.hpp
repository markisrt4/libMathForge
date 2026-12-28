#pragma once
#include "mathforge/geometry/quaternion.hpp"
#include <optional>

namespace mathforge {
/** @brief Integrate body-axis angular rates with midpoint steps of at most 20 ms.
 * @param orientation Initial active body orientation.
 * @param rate Angular velocity in radians per second.
 * @param dt_s Finite interval in [0, 60] seconds.
 * @param acceleration Optional angular acceleration in radians per second squared.
 * @return Integrated orientation.
 */
[[nodiscard]] Quaternion integrate_orientation(Quaternion orientation, Vector3 rate, double dt_s,
                                               std::optional<Vector3> acceleration = {});
} // namespace mathforge
