// Adapted from EarthForge 187a793, src/geography/nearby.cpp.
#include "mathforge/geodesy/segment.hpp"
#include "mathforge/core/angles.hpp"
#include "mathforge/core/constants.hpp"
#include "mathforge/geometry/vector3.hpp"
#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>

namespace mathforge {
namespace {
// Up, east, north at the origin. Expand around the nearer of origin and antipode
// so the small tangent components do not come from subtracting two large terms.
Vector3 relative(GeodeticPoint p, GeodeticPoint origin) {
    const bool polar = std::abs(origin.latitude_rad) == half_pi;
    const double lon =
        polar ? p.longitude_rad : remainder_angle(p.longitude_rad - origin.longitude_rad);
    const bool opposite = std::abs(lon) > half_pi;
    const double a = opposite ? std::copysign(pi - std::abs(lon), lon) : lon;
    const double lat = p.latitude_rad + (opposite ? origin.latitude_rad : -origin.latitude_rad);
    const double c = std::abs(p.latitude_rad) == half_pi ? 0 : std::cos(p.latitude_rad);
    if (polar) {
        const double sign = std::copysign(1.0, origin.latitude_rad);
        return {sign * std::sin(p.latitude_rad), c * std::sin(a), -sign * c * std::cos(lon)};
    }
    const double half = std::sin(a / 2);
    const double shift = 2 * c * half * half;
    const double up = std::cos(lat) - shift * std::cos(origin.latitude_rad);
    const double north = shift * std::sin(origin.latitude_rad);
    return {opposite ? -up : up, c * std::sin(a), std::sin(lat) + (opposite ? -north : north)};
}

double angle(Vector3 v) { return std::atan2(std::hypot(v.y, v.z), v.x); }
} // namespace

double segment_distance_m(GeodeticPoint point, GeodeticPoint first, GeodeticPoint second,
                          Sphere sphere) {
    if (!std::isfinite(sphere.radius_m) || sphere.radius_m <= 0) {
        throw std::invalid_argument("Invalid sphere radius");
    }
    point = normalized_geodetic(point);
    first = normalized_geodetic(first);
    second = normalized_geodetic(second);
    const auto a = relative(point, first);
    const auto b = relative(point, second);
    const auto ab = relative(second, first);
    const double tangent = std::hypot(ab.y, ab.z);
    double best = std::min(angle(a), angle(b));
    // Both endpoint tangents must face the query for an interior perpendicular.
    if (tangent > 8 * std::numeric_limits<double>::epsilon()) {
        const double along = ab.y * a.y + ab.z * a.z;
        if (along > 0) {
            const auto ba = relative(first, second);
            if (ba.y * b.y + ba.z * b.z > 0) {
                const double normal = ab.y * a.z - ab.z * a.y;
                const double radial = a.x * tangent;
                best = std::min(best, std::atan2(std::abs(normal), std::hypot(along, radial)));
            }
        }
    }
    return sphere.radius_m * best;
}
} // namespace mathforge
