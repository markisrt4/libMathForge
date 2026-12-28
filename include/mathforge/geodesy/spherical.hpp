#pragma once
#include "mathforge/geodesy/coordinates.hpp"
#include "mathforge/geodesy/earth_model.hpp"

namespace mathforge {
/** @brief Spherical surface distance in meters, excluding altitude. */
[[nodiscard]] double distance_m(GeodeticPoint first, GeodeticPoint second, Sphere sphere);
/** @brief Initial true bearing in [0, 2*pi); reject undefined bearings. */
[[nodiscard]] double initial_bearing_rad(GeodeticPoint first, GeodeticPoint second);
/** @brief Great-circle destination, preserving starting altitude and reference. */
[[nodiscard]] GeodeticPoint destination(GeodeticPoint start, double bearing_rad, double distance_m,
                                        Sphere sphere);
/** @brief Minor-arc interpolation with compatible altitude references. */
[[nodiscard]] GeodeticPoint interpolate_great_circle(GeodeticPoint first, GeodeticPoint second,
                                                     double fraction, Sphere sphere);
/** @brief Linear latitude and shortest longitude interpolation, fraction in [0, 1]. */
[[nodiscard]] GeodeticPoint interpolate_geographic_linear(GeodeticPoint first, GeodeticPoint second,
                                                          double fraction);
} // namespace mathforge
