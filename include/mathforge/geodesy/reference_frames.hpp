#pragma once
#include "mathforge/geodesy/coordinates.hpp"
#include "mathforge/geometry/quaternion.hpp"

namespace mathforge {
/** @brief Cartesian reference axes. */
enum class ReferenceFrame { Ecef, Enu, Ned, Body };
/** @brief Convert WGS84 ellipsoidal position to ECEF meters. */
[[nodiscard]] Vector3 geodetic_to_ecef(GeodeticPoint point);
/** @brief Convert terrestrial ECEF meters to WGS84 ellipsoidal position. */
[[nodiscard]] GeodeticPoint ecef_to_geodetic(Vector3 vector);
/** @brief Rotate ECEF vector into local ENU axes. */
[[nodiscard]] Vector3 ecef_vector_to_enu(Vector3 vector, GeodeticPoint origin);
/** @brief Rotate local ENU vector into ECEF axes. */
[[nodiscard]] Vector3 enu_vector_to_ecef(Vector3 vector, GeodeticPoint origin);
/** @brief Swap ENU and NED axes (self-inverse). */
[[nodiscard]] Vector3 enu_to_ned(Vector3 vector) noexcept;
/** @brief Rotate between frames; body orientation maps body to orientation_frame. */
[[nodiscard]] Vector3 transform_vector(Vector3 vector, ReferenceFrame source, ReferenceFrame target,
                                       GeodeticPoint origin,
                                       const Quaternion* orientation = nullptr,
                                       ReferenceFrame orientation_frame = ReferenceFrame::Ned);
} // namespace mathforge
