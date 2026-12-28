#pragma once
#include "mathforge/geodesy/coordinates.hpp"
#include "mathforge/geodesy/earth_model.hpp"

namespace mathforge {
/** @brief Nonwrapping geographic rectangle, inclusive limits in radians. */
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
} // namespace mathforge
