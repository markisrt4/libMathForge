#include "mathforge/core/constants.hpp"
#include "mathforge/geodesy/reference_frames.hpp"
#include "mathforge/geodesy/spherical.hpp"
#include <gtest/gtest.h>
#include <limits>
#include <stdexcept>

using namespace mathforge;

TEST(Geodesy, ExplicitSpheres) {
    const GeodeticPoint a{0, 0}, b{0, half_pi};
    EXPECT_NEAR(distance_m(a, b, mean_earth), half_pi * mean_earth.radius_m, 1e-6);
    EXPECT_NEAR(distance_m(a, b, equatorial_earth), half_pi * equatorial_earth.radius_m, 1e-6);
    EXPECT_NEAR(initial_bearing_rad(a, b), half_pi, 1e-12);
    EXPECT_NEAR(destination(a, half_pi, 100, equatorial_earth).longitude_rad,
                100 / equatorial_earth.radius_m, 1e-12);
    EXPECT_THROW(static_cast<void>(initial_bearing_rad(a, a)), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(distance_m(a, b, Sphere{0})), std::invalid_argument);
}

TEST(Geodesy, InterpolationAndAltitude) {
    const GeodeticPoint a{0.8, degrees_to_radians(179), 100, AltitudeReference::Ellipsoid};
    const GeodeticPoint b{0.8, degrees_to_radians(-179), 200, AltitudeReference::Ellipsoid};
    const auto great = interpolate_great_circle(a, b, 0.5, mean_earth);
    const auto linear = interpolate_geographic_linear(a, b, 0.5);
    EXPECT_GT(great.latitude_rad, linear.latitude_rad);
    EXPECT_NEAR(std::abs(great.longitude_rad), pi, 1e-12);
    EXPECT_NEAR(std::abs(linear.longitude_rad), pi, 1e-12);
    ASSERT_TRUE(great.altitude_m.has_value());
    EXPECT_DOUBLE_EQ(*great.altitude_m, 150);
    auto incompatible = b;
    incompatible.altitude_reference = AltitudeReference::Pressure;
    EXPECT_FALSE(interpolate_great_circle(a, incompatible, 0.5, mean_earth).altitude_m);
}

TEST(Geodesy, EcefRoundTrip) {
    const GeodeticPoint point{1.2, -2.3, 1234, AltitudeReference::Ellipsoid};
    const auto result = ecef_to_geodetic(geodetic_to_ecef(point));
    EXPECT_NEAR(result.latitude_rad, point.latitude_rad, 1e-12);
    EXPECT_NEAR(result.longitude_rad, point.longitude_rad, 1e-12);
    ASSERT_TRUE(result.altitude_m.has_value());
    EXPECT_NEAR(*result.altitude_m, 1234, 1e-6);
    EXPECT_DOUBLE_EQ(geodetic_to_ecef({0, 0, 0, AltitudeReference::Ellipsoid}).x, wgs84_a_m);
    EXPECT_THROW(static_cast<void>(ecef_to_geodetic({})), std::invalid_argument);
    const double large = std::numeric_limits<double>::max();
    EXPECT_THROW(static_cast<void>(ecef_to_geodetic({large, large, large})), std::invalid_argument);
    const double infinity = std::numeric_limits<double>::infinity();
    EXPECT_THROW(static_cast<void>(ecef_to_geodetic({0, 0, infinity})), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(geodetic_to_ecef({})), std::invalid_argument);
}

TEST(Geodesy, FrameRoundTrip) {
    const GeodeticPoint origin{0.8, -1.2};
    const Vector3 v{3, 4, 5};
    const auto q = Quaternion::from_euler(0.2, 0.3, 0.4);
    const auto ecef = transform_vector(v, ReferenceFrame::Body, ReferenceFrame::Ecef, origin, &q);
    const auto back =
        transform_vector(ecef, ReferenceFrame::Ecef, ReferenceFrame::Body, origin, &q);
    EXPECT_NEAR(back.x, v.x, 1e-12);
    EXPECT_NEAR(back.y, v.y, 1e-12);
    EXPECT_NEAR(back.z, v.z, 1e-12);
    EXPECT_THROW(
        static_cast<void>(transform_vector(v, ReferenceFrame::Body, ReferenceFrame::Ned, origin)),
        std::invalid_argument);
}
