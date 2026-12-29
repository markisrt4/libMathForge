#include "mathforge/geodesy/bounds.hpp"
#include "mathforge/core/angles.hpp"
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

// EarthForge 187a793, Geography::nearby and GeographicExtent::contains.
GeographicBounds spherical_cap_bounds(GeodeticPoint center, double radius_m, Sphere sphere) {
    if (!std::isfinite(radius_m) || radius_m < 0 || !std::isfinite(sphere.radius_m) ||
        sphere.radius_m <= 0) {
        throw std::invalid_argument("Invalid cap radius or sphere");
    }
    const double lat = normalized_geodetic(center).latitude_rad;
    const double lon = remainder_angle(center.longitude_rad);
    const double d = std::min(pi, radius_m / sphere.radius_m);
    GeographicBounds result{std::max(-half_pi, lat - d), -pi, std::min(half_pi, lat + d), pi};
    if (std::abs(lat) + d < half_pi) {
        const double width = std::asin(std::min(1.0, std::sin(d) / std::cos(lat)));
        result.west_rad = remainder_angle(lon - width);
        result.east_rad = remainder_angle(lon + width);
    }
    return result;
}

namespace {
bool valid(GeographicBounds b) noexcept {
    return -half_pi <= b.south_rad && b.south_rad <= b.north_rad && b.north_rad <= half_pi &&
           std::abs(b.west_rad) <= pi && std::abs(b.east_rad) <= pi;
}

bool covers(GeographicBounds b, double lon) noexcept {
    const auto inside = [b](double x) {
        return b.west_rad <= b.east_rad ? b.west_rad <= x && x <= b.east_rad
                                        : b.west_rad <= x || x <= b.east_rad;
    };
    return inside(lon) || (std::abs(lon) == pi && inside(-lon));
}
} // namespace

bool bounds_contain(GeographicBounds bounds, GeodeticPoint point) noexcept {
    return valid(bounds) && std::abs(point.longitude_rad) <= pi &&
           bounds.south_rad <= point.latitude_rad && point.latitude_rad <= bounds.north_rad &&
           (std::abs(point.latitude_rad) == half_pi || covers(bounds, point.longitude_rad));
}

bool bounds_intersect(GeographicBounds first, GeographicBounds second) noexcept {
    if (!valid(first) || !valid(second) || first.south_rad > second.north_rad ||
        second.south_rad > first.north_rad) {
        return false;
    }
    return (first.north_rad == half_pi && second.north_rad == half_pi) ||
           (first.south_rad == -half_pi && second.south_rad == -half_pi) ||
           covers(first, second.west_rad) || covers(second, first.west_rad);
}
} // namespace mathforge
