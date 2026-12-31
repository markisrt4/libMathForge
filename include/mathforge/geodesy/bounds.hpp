#pragma once
#include "mathforge/geodesy/coordinates.hpp"
#include "mathforge/geodesy/earth_model.hpp"

namespace mathforge {
/** @brief Inclusive rectangle in radians. West > east wraps across the antimeridian. */
struct GeographicBounds {
    /** @brief Southern latitude in radians. */
    double south_rad;
    /** @brief Western longitude in radians. */
    double west_rad;
    /** @brief Northern latitude in radians. */
    double north_rad;
    /** @brief Eastern longitude in radians. */
    double east_rad;
};
/** @brief Approximate local query bounds clipped at poles and date line. */
[[nodiscard]] GeographicBounds local_bounds(GeodeticPoint center, double radius_m, Sphere sphere);
/** @brief Normalize longitude to [-pi, pi], retaining either signed seam endpoint. */
[[nodiscard]] double wrap_longitude_inclusive(double longitude_rad);

/** @brief Tight spherical-cap envelope. Touching either pole includes all longitudes. */
[[nodiscard]] GeographicBounds spherical_cap_bounds(GeodeticPoint center, double radius_m,
                                                    Sphere sphere);
/** @brief Inclusive membership, with equivalent seam endpoints and pole longitudes.
 * Invalid rectangles or points return false. Altitude is ignored.
 */
[[nodiscard]] bool bounds_contain(GeographicBounds bounds, GeodeticPoint point) noexcept;
/** @brief Inclusive overlap of wrapped rectangles, including pole contact. Invalid returns false.
 */
[[nodiscard]] bool bounds_intersect(GeographicBounds first, GeographicBounds second) noexcept;
} // namespace mathforge
