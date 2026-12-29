// Projection conventions from EarthForge 187a793, features.cpp and mvt_geometry.cpp.
#include "mathforge/geodesy/mercator.hpp"
#include "mathforge/core/constants.hpp"
#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace mathforge {
namespace {
double finite_value(double value) {
    if (!std::isfinite(value)) {
        throw std::invalid_argument("Non-finite Mercator input or result");
    }
    return value;
}

double radius(Sphere sphere) {
    if (finite_value(sphere.radius_m) <= 0) {
        throw std::invalid_argument("Expected positive sphere radius");
    }
    return sphere.radius_m;
}

NormalizedMercator normalized(double longitude_rad, double ordinate) {
    return {(finite_value(longitude_rad) / pi + 1) * 0.5, (1 - ordinate / pi) * 0.5};
}
} // namespace

double mercator_ordinate(double latitude_rad) {
    if (!(std::abs(latitude_rad) < half_pi)) {
        throw std::invalid_argument("Spherical Mercator requires a nonpolar latitude");
    }
    return std::asinh(std::tan(latitude_rad));
}

double inverse_mercator_ordinate(double ordinate) {
    // Avoid overflowing sinh once the result rounds to the pole.
    if (std::abs(finite_value(ordinate)) > 40) {
        return std::copysign(half_pi, ordinate);
    }
    return std::atan(std::sinh(ordinate));
}

double clip_web_mercator_latitude(double latitude_rad) {
    if (!(std::abs(latitude_rad) <= half_pi)) {
        throw std::invalid_argument("Invalid latitude");
    }
    const double limit = inverse_mercator_ordinate(pi);
    return std::clamp(latitude_rad, -limit, limit);
}

NormalizedMercator normalized_mercator(GeodeticPoint point) {
    return normalized(point.longitude_rad, mercator_ordinate(point.latitude_rad));
}

NormalizedMercator web_mercator(GeodeticPoint point) {
    const double latitude = clip_web_mercator_latitude(point.latitude_rad);
    const double y = std::abs(latitude) == inverse_mercator_ordinate(pi)
                         ? std::copysign(pi, latitude)
                         : std::clamp(mercator_ordinate(latitude), -pi, pi);
    return normalized(point.longitude_rad, y);
}

GeodeticPoint inverse_normalized_mercator(NormalizedMercator point) {
    const double v = finite_value(point.v);
    // Beyond this range latitude already rounds to a pole, even for buffered inputs.
    const double lat = std::abs(v) > 8 ? std::copysign(half_pi, -v)
                                       : inverse_mercator_ordinate(pi * (1 - 2 * v));
    return {lat, finite_value(pi * (2 * point.u - 1))};
}

MercatorMeters forward_mercator(GeodeticPoint point, Sphere sphere) {
    const double r = radius(sphere);
    return {finite_value(r * point.longitude_rad), finite_value(r * mercator_ordinate(point.latitude_rad))};
}

GeodeticPoint inverse_mercator(MercatorMeters point, Sphere sphere) {
    const double r = radius(sphere);
    return {inverse_mercator_ordinate(point.y_m / r), finite_value(point.x_m / r)};
}

MercatorMeters normalized_to_meters(NormalizedMercator point, Sphere sphere) {
    const double r = radius(sphere);
    return {finite_value((point.u - 0.5) * r * two_pi),
            finite_value((0.5 - point.v) * r * two_pi)};
}

NormalizedMercator meters_to_normalized(MercatorMeters point, Sphere sphere) {
    const double r = radius(sphere);
    return {finite_value(point.x_m / two_pi / r + 0.5),
            finite_value(0.5 - point.y_m / two_pi / r)};
}
} // namespace mathforge
