#include "mathforge/core/angles.hpp"
#include "mathforge/core/constants.hpp"
#include "mathforge/core/interpolation.hpp"
#include <gtest/gtest.h>
#include <limits>
#include <stdexcept>

using namespace mathforge;

TEST(CoreAngles, Boundaries) {
    EXPECT_DOUBLE_EQ(wrap_signed(pi), -pi);
    EXPECT_DOUBLE_EQ(wrap_signed(-pi), -pi);
    EXPECT_DOUBLE_EQ(wrap_signed(two_pi), 0.0);
    EXPECT_DOUBLE_EQ(wrap_signed(1e-20), 1e-20);
    EXPECT_DOUBLE_EQ(wrap_positive(-half_pi), 3.0 * half_pi);
    EXPECT_LT(wrap_positive(-1e-20), two_pi);
    EXPECT_DOUBLE_EQ(shortest_angular_delta(0.0, pi), -pi);
}

TEST(CoreAngles, ShortestArc) {
    const double first = degrees_to_radians(179.0);
    const double second = degrees_to_radians(-179.0);
    EXPECT_NEAR(shortest_angular_delta(first, second), degrees_to_radians(2.0), 1e-12);
    EXPECT_NEAR(shortest_angular_delta(second, first), degrees_to_radians(-2.0), 1e-12);
    EXPECT_DOUBLE_EQ(interpolate_angle(first, second, 0.0), first);
    EXPECT_DOUBLE_EQ(interpolate_angle(first, second, 1.0), second);
    EXPECT_NEAR(interpolate_angle(first, second, 0.5), -pi, 1e-12);
    EXPECT_NEAR(radians_to_degrees(first), 179.0, 1e-12);
}

TEST(CoreInterpolation, Scalar) {
    EXPECT_DOUBLE_EQ(interpolate_linear(2.0, 6.0, 0.25), 3.0);
    EXPECT_DOUBLE_EQ(interpolate_linear(2.0, 6.0, 2.0), 10.0);
    EXPECT_DOUBLE_EQ(interpolate_clamped(2.0, 6.0, -1.0), 2.0);
    EXPECT_DOUBLE_EQ(interpolate_clamped(2.0, 6.0, 2.0), 6.0);
    const double largest = std::numeric_limits<double>::max();
    EXPECT_DOUBLE_EQ(interpolate_linear(-largest, largest, 0.5), 0.0);
}

TEST(CoreInterpolation, Exponential) {
    EXPECT_DOUBLE_EQ(exponential_response(0.0, 1.0), 0.0);
    EXPECT_NEAR(exponential_response(1.0, 1.0), 0.6321205588285577, 1e-15);
    EXPECT_DOUBLE_EQ(exponential_response(1e-20, 1.0), 1e-20);
}

TEST(CoreMath, InvalidInputs) {
    const double inf = std::numeric_limits<double>::infinity();
    const double nan = std::numeric_limits<double>::quiet_NaN();
    EXPECT_THROW(static_cast<void>(wrap_signed(inf)), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(wrap_positive(nan)), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(interpolate_angle(0.0, 1.0, -0.1)), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(interpolate_angle(0.0, 1.0, nan)), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(interpolate_linear(inf, 1.0, 0.5)), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(interpolate_clamped(0.0, 1.0, inf)), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(exponential_response(-1.0, 1.0)), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(exponential_response(1.0, 0.0)), std::invalid_argument);
}
