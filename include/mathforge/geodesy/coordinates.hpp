#pragma once
#include <optional>

namespace mathforge {
/** @brief Altitude reference surface. */
enum class AltitudeReference { Ellipsoid, MeanSeaLevel, Pressure, Unknown };
/** @brief Geographic coordinates in radians, optional altitude in meters. */
struct GeodeticPoint {
    /** @brief Latitude in radians. */
    double latitude_rad{};
    /** @brief Longitude in radians. */
    double longitude_rad{};
    /** @brief Optional altitude in meters. */
    std::optional<double> altitude_m{};
    /** @brief Reference surface for altitude. */
    AltitudeReference altitude_reference{AltitudeReference::Unknown};
};
/** @brief Validate coordinates and normalize longitude to [-pi, pi). */
[[nodiscard]] GeodeticPoint normalized_geodetic(GeodeticPoint point);
} // namespace mathforge
