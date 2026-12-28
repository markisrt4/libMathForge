#include "mathforge/geodesy/bounds.hpp"
#include "mathforge/core/constants.hpp"
#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace mathforge {
double wrap_longitude_inclusive(double longitude_rad) {
    if (!std::isfinite(longitude_rad)) {
        throw std::invalid_argument("Longitude must be finite");
    }
    if (longitude_rad >= -pi && longitude_rad <= pi) {
        return longitude_rad;
    }
    double result = std::fmod(longitude_rad, two_pi);
    if (result > pi) {
        result -= two_pi;
    } else if (result < -pi) {
        result += two_pi;
    }
    return result;
}

GeographicBounds local_bounds(GeodeticPoint center, double radius_m, Sphere sphere) {
    if (!std::isfinite(radius_m) || radius_m < 0.0 || !std::isfinite(sphere.radius_m) ||
        sphere.radius_m <= 0.0) {
        throw std::invalid_argument("Invalid query radius or sphere");
    }
    center = normalized_geodetic(center);
    const double lat_delta = radius_m / sphere.radius_m;
    const double lon_delta = lat_delta / std::max(1e-6, std::abs(std::cos(center.latitude_rad)));
    return {std::max(-half_pi, center.latitude_rad - lat_delta),
            std::max(-pi, center.longitude_rad - lon_delta),
            std::min(half_pi, center.latitude_rad + lat_delta),
            std::min(pi, center.longitude_rad + lon_delta)};
}
} // namespace mathforge
