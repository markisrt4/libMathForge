#pragma once
#include "mathforge/geodesy/coordinates.hpp"
#include "mathforge/geodesy/earth_model.hpp"

namespace mathforge {
/** @brief Shortest surface distance in meters to the closed minor great-circle arc.
 * Altitude does not contribute. Coincident and numerically antipodal endpoints
 * (within 8 double epsilons in radians) use the nearer endpoint only.
 * Throws invalid_argument for invalid coordinates or nonpositive/nonfinite radius.
 */
[[nodiscard]] double segment_distance_m(GeodeticPoint point, GeodeticPoint first,
                                        GeodeticPoint second, Sphere sphere);
} // namespace mathforge
