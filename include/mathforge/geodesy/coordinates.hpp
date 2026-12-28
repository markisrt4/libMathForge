#pragma once
#include <optional>

namespace mathforge {
/** @brief Altitude reference surface. */
enum class AltitudeReference { Ellipsoid, MeanSeaLevel, Pressure, Unknown };
/** @brief Geographic coordinates in radians, optional altitude in meters. */
struct GeodeticPoint {
    double latitude_rad{};
    double longitude_rad{};
    std::optional<double> altitude_m{};
    AltitudeReference altitude_reference{AltitudeReference::Unknown};
};
/** @brief Validate coordinates and normalize longitude to [-pi, pi). */
[[nodiscard]] GeodeticPoint normalized_geodetic(GeodeticPoint point);
} // namespace mathforge
