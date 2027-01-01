#include "mathforge/core/angles.hpp"
#include "mathforge/core/constants.hpp"
#include "mathforge/geodesy/bounds.hpp"
#include "mathforge/geodesy/mercator.hpp"
#include "mathforge/geodesy/segment.hpp"
#include <cmath>
#include <gtest/gtest.h>
#include <limits>
#include <stdexcept>

namespace {
using namespace mathforge;
constexpr Sphere unit{1};
constexpr double invalid = std::numeric_limits<double>::quiet_NaN();

TEST(Remainder, SignedTiesAndSeams) {
    EXPECT_EQ(wrap_signed(pi), -pi);
    EXPECT_EQ(remainder_angle(pi), pi);
    EXPECT_EQ(remainder_angle(3 * pi), -pi);
    EXPECT_TRUE(std::signbit(remainder_angle(-two_pi)));
    EXPECT_EQ(remainder_delta(0, pi), pi);
    EXPECT_EQ(remainder_delta(0, -pi), -pi);
    EXPECT_EQ(interpolate_remainder(0, pi, 0.5), half_pi);
    EXPECT_EQ(interpolate_remainder(0, -pi, 0.5), -half_pi);
    EXPECT_EQ(interpolate_remainder(pi - 0.25, -pi + 0.25, 0.5), pi);
    EXPECT_EQ(interpolate_remainder(-pi + 0.25, pi - 0.25, 0.5), -pi);
    const double huge = std::numeric_limits<double>::max();
    EXPECT_TRUE(std::isfinite(remainder_delta(-huge, huge)));
    EXPECT_THROW(static_cast<void>(remainder_angle(invalid)), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(interpolate_remainder(0, 1, 1.01)), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(interpolate_remainder(0, 1, invalid)), std::invalid_argument);
}

TEST(Mercator, AnalyticalScaleAndInverse) {
    const GeodeticPoint p{pi / 4, -half_pi};
    const double reference = std::log(1 + std::sqrt(2.0));
    EXPECT_NEAR(mercator_ordinate(p.latitude_rad), reference, 1e-15);
    for (const auto sphere : {unit, mean_earth, equatorial_earth}) {
        const auto meters = forward_mercator(p, sphere);
        EXPECT_DOUBLE_EQ(meters.x_m, -sphere.radius_m * half_pi);
        EXPECT_NEAR(meters.y_m / sphere.radius_m, reference, 1e-15);
        const auto back = inverse_mercator(meters, sphere);
        EXPECT_NEAR(back.latitude_rad, pi / 4, 1e-15);
        EXPECT_NEAR(back.longitude_rad, -half_pi, 1e-15);
        EXPECT_FALSE(back.altitude_m);
    }
    EXPECT_EQ(normalized_mercator(p).u, 0.25);
    EXPECT_EQ(normalized_mercator({}).v, 0.5);
    const auto projected = normalized_to_meters({1.25, -12}, unit);
    EXPECT_DOUBLE_EQ(projected.x_m, 1.5 * pi);
    EXPECT_DOUBLE_EQ(projected.y_m, 25 * pi);
    EXPECT_DOUBLE_EQ(meters_to_normalized(projected, unit).v, -12);
    const auto outside = inverse_normalized_mercator({1.25, -0.25});
    EXPECT_DOUBLE_EQ(outside.longitude_rad, 1.5 * pi);
    EXPECT_NEAR(normalized_mercator(outside).v, -0.25, 2e-15);
}

TEST(Mercator, ExplicitClippingAndInvalidInputs) {
    EXPECT_NEAR(clip_web_mercator_latitude(half_pi), 1.4844222297453324, 1e-15);
    EXPECT_EQ(web_mercator({half_pi, -pi}).v, 0);
    EXPECT_EQ(web_mercator({-half_pi, pi}).v, 1);
    EXPECT_EQ(web_mercator({0, pi}).u, 1);
    EXPECT_EQ(web_mercator({0, -pi}).u, 0);
    EXPECT_LT(normalized_mercator({1.5, 0}).v, 0);
    EXPECT_EQ(inverse_mercator_ordinate(-1000), -half_pi);
    EXPECT_THROW(static_cast<void>(mercator_ordinate(half_pi)), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(web_mercator({pi, 0})), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(forward_mercator({}, {0})), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(inverse_mercator({0, invalid}, unit)), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(inverse_normalized_mercator({invalid, 0})),
                 std::invalid_argument);
}

TEST(SphericalSegment, CrossTrackAndEndpointCases) {
    const GeodeticPoint east{0, half_pi};
    EXPECT_NEAR(segment_distance_m({0.2, 0.4}, {}, east, unit), 0.2, 1e-15);
    EXPECT_NEAR(segment_distance_m({0, -0.2}, east, {}, unit), 0.2, 1e-15);
    EXPECT_NEAR(segment_distance_m({0, -0.2}, {}, east, unit), 0.2, 1e-15);
    EXPECT_NEAR(segment_distance_m({0.2, 0.4}, east, {}, unit), 0.2, 1e-15);
    EXPECT_NEAR(segment_distance_m({0, pi}, {0, pi - 0.1}, {0, -pi + 0.1}, unit), 0, 1e-15);
    EXPECT_NEAR(segment_distance_m({0, 0.1}, {}, {}, mean_earth), 0.1 * mean_earth.radius_m, 1e-8);
    EXPECT_EQ(segment_distance_m({half_pi, 2}, {half_pi, 1}, {}, unit), 0);
    EXPECT_NEAR(segment_distance_m({half_pi, 0}, {1, 0}, {1, pi}, unit), 0, 1e-15);
    EXPECT_NEAR(segment_distance_m({1e-12, 1e-10}, {}, {0, 2e-10}, unit), 1e-12, 1e-24);
    EXPECT_THROW(static_cast<void>(segment_distance_m({}, {}, {}, {-1})), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(segment_distance_m({}, {invalid, 0}, {}, unit)),
                 std::invalid_argument);
}

TEST(SphericalSegment, AmbiguousAndResolvedAntipodes) {
    const GeodeticPoint mid{0, half_pi};
    EXPECT_DOUBLE_EQ(segment_distance_m(mid, {}, {0, pi}, unit), half_pi);
    EXPECT_NEAR(segment_distance_m(mid, {}, {0, std::nextafter(pi, 0)}, unit), half_pi, 1e-15);
    EXPECT_NEAR(segment_distance_m(mid, {}, {0, pi - 1e-10}, unit), 0, 1e-15);
    EXPECT_NEAR(segment_distance_m(mid, {0, pi - 1e-10}, {}, unit), 0, 1e-15);
}

TEST(SphericalBounds, ExactCapAndLegacyClipping) {
    const auto b = spherical_cap_bounds({pi / 3, pi}, pi / 12, unit);
    const double width = std::asin(2 * std::sin(pi / 12));
    EXPECT_NEAR(b.west_rad, pi - width, 1e-15);
    EXPECT_NEAR(b.east_rad, -pi + width, 1e-15);
    EXPECT_TRUE(bounds_contain(b, {pi / 3, -pi}));
    EXPECT_FALSE(bounds_contain(b, {pi / 3, 0}));
    EXPECT_LE(local_bounds({0, pi - 0.1}, 0.2, unit).east_rad, pi);
    const auto pole = spherical_cap_bounds({pi / 4, 1}, pi / 4, unit);
    EXPECT_EQ(pole.west_rad, -pi);
    EXPECT_EQ(pole.east_rad, pi);
    EXPECT_TRUE(bounds_contain(spherical_cap_bounds({}, pi, unit), {-half_pi, 2}));
    EXPECT_TRUE(bounds_contain(spherical_cap_bounds({0, pi}, 0, unit), {0, -pi}));
    EXPECT_THROW(static_cast<void>(spherical_cap_bounds({}, -1, unit)), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(spherical_cap_bounds({}, 1, {invalid})), std::invalid_argument);
}

TEST(SphericalBounds, ClosedWrappedRectangles) {
    const GeographicBounds wrapped{-1, 3, 1, -3};
    EXPECT_TRUE(bounds_intersect(wrapped, {1, -3, 1, 0}));
    EXPECT_TRUE(bounds_intersect({0, -pi, 0, -pi}, {0, pi, 0, pi}));
    EXPECT_TRUE(bounds_intersect({1, 1, half_pi, 2}, {1, -2, half_pi, -1}));
    EXPECT_FALSE(bounds_intersect(wrapped, {-1, -2, 1, 2}));
    EXPECT_FALSE(bounds_intersect(wrapped, {1.1, 3, 1.2, -3}));
    EXPECT_FALSE(bounds_intersect(wrapped, {1, 0, -1, 0}));
    EXPECT_FALSE(bounds_contain(wrapped, {invalid, 0}));
    EXPECT_FALSE(bounds_contain(wrapped, {0, two_pi}));
}
} // namespace
