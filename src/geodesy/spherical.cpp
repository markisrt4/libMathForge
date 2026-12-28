#include "mathforge/geodesy/spherical.hpp"
#include "mathforge/core/angles.hpp"
#include "mathforge/core/constants.hpp"
#include "mathforge/core/interpolation.hpp"
#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace mathforge {
namespace {
void validate_sphere(Sphere sphere) {
    if (!std::isfinite(sphere.radius_m) || sphere.radius_m <= 0.0) {
        throw std::invalid_argument("Invalid sphere radius");
    }
}
void validate_fraction(double fraction) {
    if (!(fraction >= 0.0 && fraction <= 1.0)) {
        throw std::invalid_argument("Fraction must be in [0, 1]");
    }
}
GeodeticPoint altitude_between(GeodeticPoint point, GeodeticPoint first, GeodeticPoint second,
                               double fraction) {
    if (first.altitude_m && second.altitude_m &&
        first.altitude_reference == second.altitude_reference) {
        point.altitude_m = interpolate_linear(*first.altitude_m, *second.altitude_m, fraction);
        point.altitude_reference = first.altitude_reference;
    } else {
        point.altitude_m.reset();
        point.altitude_reference = AltitudeReference::Unknown;
    }
    return point;
}
} // namespace

GeodeticPoint normalized_geodetic(GeodeticPoint point) {
    if (!std::isfinite(point.latitude_rad) || std::abs(point.latitude_rad) > half_pi ||
        (point.altitude_m && !std::isfinite(*point.altitude_m))) {
        throw std::invalid_argument("Invalid geographic coordinate");
    }
    point.longitude_rad = wrap_signed(point.longitude_rad);
    return point;
}

double distance_m(GeodeticPoint first, GeodeticPoint second, Sphere sphere) {
    validate_sphere(sphere);
    first = normalized_geodetic(first);
    second = normalized_geodetic(second);
    const double dlat = second.latitude_rad - first.latitude_rad;
    const double dlon = shortest_angular_delta(first.longitude_rad, second.longitude_rad);
    const double s = std::sin(dlat / 2), t = std::sin(dlon / 2);
    const double a = s * s + std::cos(first.latitude_rad) * std::cos(second.latitude_rad) * t * t;
    return 2 * sphere.radius_m * std::asin(std::sqrt(std::clamp(a, 0.0, 1.0)));
}

double initial_bearing_rad(GeodeticPoint first, GeodeticPoint second) {
    first = normalized_geodetic(first);
    second = normalized_geodetic(second);
    const double dlon = shortest_angular_delta(first.longitude_rad, second.longitude_rad);
    const double y = std::sin(dlon) * std::cos(second.latitude_rad);
    const double x = std::cos(first.latitude_rad) * std::sin(second.latitude_rad) -
                     std::sin(first.latitude_rad) * std::cos(second.latitude_rad) * std::cos(dlon);
    if (std::hypot(x, y) < 1e-15) {
        throw std::invalid_argument("Bearing is undefined");
    }
    return wrap_positive(std::atan2(y, x));
}

GeodeticPoint destination(GeodeticPoint start, double bearing_rad, double distance_m,
                          Sphere sphere) {
    validate_sphere(sphere);
    start = normalized_geodetic(start);
    if (!std::isfinite(distance_m) || distance_m < 0.0) {
        throw std::invalid_argument("Invalid distance");
    }
    const double bearing = wrap_signed(bearing_rad);
    const double arc = distance_m / sphere.radius_m;
    const double lat = start.latitude_rad;
    const double value =
        std::sin(lat) * std::cos(arc) + std::cos(lat) * std::sin(arc) * std::cos(bearing);
    start.latitude_rad = std::asin(std::clamp(value, -1.0, 1.0));
    start.longitude_rad += std::atan2(std::sin(bearing) * std::sin(arc) * std::cos(lat),
                                      std::cos(arc) - std::sin(lat) * std::sin(start.latitude_rad));
    return normalized_geodetic(start);
}

GeodeticPoint interpolate_great_circle(GeodeticPoint first, GeodeticPoint second, double fraction,
                                       Sphere sphere) {
    validate_fraction(fraction);
    validate_sphere(sphere);
    first = normalized_geodetic(first);
    second = normalized_geodetic(second);
    if (fraction == 0.0) {
        return first;
    }
    if (fraction == 1.0) {
        return second;
    }
    const double length = distance_m(first, second, sphere);
    const auto point = length < 1e-8 ? first
                                     : destination(first, initial_bearing_rad(first, second),
                                                   length * fraction, sphere);
    return altitude_between(point, first, second, fraction);
}

GeodeticPoint interpolate_geographic_linear(GeodeticPoint first, GeodeticPoint second,
                                            double fraction) {
    validate_fraction(fraction);
    first = normalized_geodetic(first);
    second = normalized_geodetic(second);
    if (fraction == 0.0) {
        return first;
    }
    if (fraction == 1.0) {
        return second;
    }
    auto point = first;
    point.latitude_rad = interpolate_linear(first.latitude_rad, second.latitude_rad, fraction);
    point.longitude_rad = interpolate_angle(first.longitude_rad, second.longitude_rad, fraction);
    return altitude_between(point, first, second, fraction);
}
} // namespace mathforge
