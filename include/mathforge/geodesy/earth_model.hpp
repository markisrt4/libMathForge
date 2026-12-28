#pragma once

namespace mathforge {
/** @brief Explicit spherical model, radius in meters. */
struct Sphere {
    /** @brief Positive sphere radius in meters. */
    double radius_m;
};
/** @brief Mean Earth sphere used by NavigationForge. */
inline constexpr Sphere mean_earth{6371008.8};
/** @brief Equatorial-radius sphere used by EarthForge vehicle motion. */
inline constexpr Sphere equatorial_earth{6378137.0};
/** @brief WGS84 semi-major axis in meters. */
inline constexpr double wgs84_a_m = 6378137.0;
/** @brief WGS84 squared eccentricity. */
inline constexpr double wgs84_e2 = 6.6943799901413165e-3;
} // namespace mathforge
