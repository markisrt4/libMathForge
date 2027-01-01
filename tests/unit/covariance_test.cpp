#include "mathforge/core/constants.hpp"
#include "mathforge/statistics/uncertainty.hpp"
#include <gtest/gtest.h>
#include <limits>
#include <stdexcept>

using namespace mathforge;

TEST(Statistics, PositiveSemidefinite) {
    EXPECT_DOUBLE_EQ(Covariance3(1, 1, 1, 1, 1, 1).xy(), 1);
    EXPECT_DOUBLE_EQ(Covariance3(1e200, 1e200, 1e200).zz(), 1e200);
    EXPECT_THROW((Covariance3{1, 1, 1, 2}), std::invalid_argument);
    EXPECT_THROW((Covariance3{1, 1, 1, -0.9, -0.9, -0.9}), std::invalid_argument);
    EXPECT_THROW((Covariance3{-1, 1, 1}), std::invalid_argument);
    EXPECT_THROW((Covariance3{std::numeric_limits<double>::infinity(), 1, 1}),
                 std::invalid_argument);
}

TEST(Statistics, ApplyAndRotate) {
    const Covariance3 c{4, 9, 16, 1, 2, 3};
    EXPECT_DOUBLE_EQ(c.apply({1, 2, 3}).x, 12);
    const auto rotated = c.rotate(Quaternion::from_euler(0, 0, half_pi));
    EXPECT_NEAR(rotated.xx(), 9, 1e-12);
    EXPECT_NEAR(rotated.yy(), 4, 1e-12);
    EXPECT_NEAR(rotated.xy(), -1, 1e-12);
    EXPECT_NEAR(rotated.xz(), -3, 1e-12);
    EXPECT_NEAR(rotated.yz(), 2, 1e-12);
    EXPECT_NEAR(rotated.zz(), 16, 1e-12);
}

TEST(Statistics, IndependentPropagation) {
    const Covariance3 p{1, 2, 3}, v{4, 5, 6}, a{7, 8, 9};
    EXPECT_DOUBLE_EQ(propagate_position(p, v, 2, a).xx(), 45);
    EXPECT_DOUBLE_EQ(propagate_position(p, v, 2).xx(), 17);
    EXPECT_DOUBLE_EQ(propagate_position(p, v, 0, a).zz(), 3);
    EXPECT_THROW(static_cast<void>(propagate_position(p, v, -1)), std::invalid_argument);
}
