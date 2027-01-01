#pragma once

#include "mathforge/geodesy/reference_frames.hpp"
#include "mathforge/geodesy/segment.hpp"
#include "mathforge/statistics/covariance3.hpp"
#include <algorithm>
#include <cmath>
#include <span>
#include <vector>

namespace mathforge::bench {

// Bound the extra working set even for million-item scan comparisons.
inline constexpr std::size_t capacity = 1024;
struct Fixture {
    Quaternion start, general, parallel;
    double fraction, roll, pitch, yaw, turn, small_turn;
    Covariance3 covariance;
    Vector3 vector;
    GeodeticPoint point, first, second;
};

inline std::vector<Fixture> fixtures;

inline void prepare(std::span<const double> samples) {
    fixtures.clear();
    const auto count = std::min(capacity, samples.size());
    fixtures.reserve(count);
    for (std::size_t i = 0; i < count; ++i) {
        const double u = samples[i] / (static_cast<double>(samples.size()) + 1);
        const double roll = 0.2 + u, pitch = 0.7 - u, yaw = 3 * u - 1.5;
        const double turn = 0.6 + u, small = 0.01 + 0.03 * u;
        const double lon = 4 * u - 2;
        const double end = lon + (u < 0.5 ? 0.3 : -0.1);
        fixtures.push_back({Quaternion::from_euler(roll, pitch, yaw),
                            Quaternion::from_euler(roll, pitch, yaw + turn),
                            Quaternion::from_euler(roll, pitch, yaw + small),
                            0.15 + 0.6 * u, roll, pitch, yaw, turn, small,
                            {2 + u, 4 - u, 6 + u, 0.3, -0.2, 0.4},
                            {1 + u, 2 - u, -0.5 - u},
                            {0.1 + 0.6 * u, lon}, {0, lon - 0.2 - u}, {0, end}});
    }
}

inline Quaternion compose(const Fixture& f) { return f.start.compose(f.general); }
inline Quaternion slerp(const Fixture& f) { return f.start.slerp(f.general, f.fraction); }
inline Quaternion slerp_near(const Fixture& f) { return f.start.slerp(f.parallel, f.fraction); }
inline Covariance3 rotate_covariance(const Fixture& f) { return f.covariance.rotate(f.start); }
inline Vector3 transform(const Fixture& f) {
    return transform_vector(f.vector, ReferenceFrame::Ecef, ReferenceFrame::Ned, f.point);
}
inline double segment(const Fixture& f) {
    return segment_distance_m(f.point, f.first, f.second, mean_earth);
}

// Consume all output components, with only one volatile store per pass.
inline double checksum(double d) { return d; }
inline double checksum(Vector3 v) { return v.x + v.y + v.z; }
inline double checksum(const Quaternion& q) { return q.w() + q.x() + q.y() + q.z(); }
inline double checksum(const Covariance3& c) {
    return c.xx() + c.yy() + c.zz() + c.xy() + c.xz() + c.yz();
}

inline double dot(const Quaternion& a, const Quaternion& b) {
    return a.w() * b.w() + a.x() * b.x() + a.y() * b.y() + a.z() * b.z();
}

inline bool parity(bool (*near)(double, double)) {
    const auto same = [near](Vector3 a, Vector3 b) {
        return near(a.x, b.x) && near(a.y, b.y) && near(a.z, b.z);
    };
    for (const auto& f : fixtures) {
        const double general = dot(f.start, f.general);
        const double parallel = dot(f.start, f.parallel);
        if (!(general > 0 && general < 0.9995 && parallel > 0.9995 && parallel < 1)) {
            return false;
        }
        // A yaw offset follows a great circle. Normalized linear interpolation
        // takes the argument of the chord point in the half-angle plane.
        const double half = f.small_turn / 2;
        const double offset = 2 * std::atan2(f.fraction * std::sin(half),
                                            1 - f.fraction + f.fraction * std::cos(half));
        const auto expected = [&](double angle) {
            return Quaternion::from_euler(f.roll, f.pitch, f.yaw + angle);
        };
        const auto q = compose(f);
        const auto a = slerp(f);
        const auto b = slerp_near(f);
        const auto rotated = rotate_covariance(f);
        for (const Vector3 axis : {Vector3{1, 0, 0}, Vector3{0, 1, 0}, Vector3{0, 0, 1}}) {
            if (!same(q.rotate(axis), f.start.rotate(f.general.rotate(axis))) ||
                !same(a.rotate(axis), expected(f.fraction * f.turn).rotate(axis)) ||
                !same(b.rotate(axis), expected(offset).rotate(axis)) ||
                !same(rotated.apply(f.start.rotate(axis)), f.start.rotate(f.covariance.apply(axis)))) {
                return false;
            }
        }
        // For equatorial arcs the closest point is due south or the eastern endpoint.
        const double delta = std::max(0.0, f.point.longitude_rad - f.second.longitude_rad);
        const double distance = std::acos(std::cos(f.point.latitude_rad) * std::cos(delta));
        if (!same(enu_vector_to_ecef(enu_to_ned(transform(f)), f.point), f.vector) ||
            !near(segment(f) / mean_earth.radius_m, distance)) {
            return false;
        }
    }
    return !fixtures.empty();
}
} // namespace mathforge::bench
