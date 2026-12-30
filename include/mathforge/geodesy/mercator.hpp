#pragma once
#include "mathforge/geodesy/coordinates.hpp"
#include "mathforge/geodesy/earth_model.hpp"

namespace mathforge {
/** @brief Dimensionless Mercator coordinates. The nominal square is [0,1] on both axes. */
struct NormalizedMercator {
    double u; ///< East from the western seam.
    double v; ///< South from the northern Web Mercator limit.
};

/** @brief Spherical Mercator coordinates relative to the equator and prime meridian. */
struct MercatorMeters {
    double x_m; ///< Easting in meters.
    double y_m; ///< Northing in meters.
};

/** @brief Dimensionless northing asinh(tan(latitude_rad)). Reject poles and invalid latitudes. */
[[nodiscard]] double mercator_ordinate(double latitude_rad);
/** @brief Latitude in radians for any finite dimensionless northing. */
[[nodiscard]] double inverse_mercator_ordinate(double ordinate);
/** @brief Clamp a valid latitude including poles to +/-atan(sinh(pi)) radians. */
[[nodiscard]] double clip_web_mercator_latitude(double latitude_rad);
/** @brief Unclipped projection with unwrapped longitude. Altitude is discarded. */
[[nodiscard]] NormalizedMercator normalized_mercator(GeodeticPoint point);
/** @brief Explicit Web clipping in latitude only. Longitude remains unwrapped. */
[[nodiscard]] NormalizedMercator web_mercator(GeodeticPoint point);
/** @brief Invert finite normalized coordinates, including values outside the nominal square. */
[[nodiscard]] GeodeticPoint inverse_normalized_mercator(NormalizedMercator point);
/** @brief Unclipped spherical Mercator in meters with explicit finite positive radius. */
[[nodiscard]] MercatorMeters forward_mercator(GeodeticPoint point, Sphere sphere);
/** @brief Invert projected meters without longitude wrapping. Returns no altitude. */
[[nodiscard]] GeodeticPoint inverse_mercator(MercatorMeters point, Sphere sphere);

/** @brief Scale normalized coordinates directly to meters without clipping or latitude inversion.
 */
[[nodiscard]] MercatorMeters normalized_to_meters(NormalizedMercator point, Sphere sphere);
/** @brief Convert projected meters to normalized coordinates with the same positive radius. */
[[nodiscard]] NormalizedMercator meters_to_normalized(MercatorMeters point, Sphere sphere);
} // namespace mathforge
