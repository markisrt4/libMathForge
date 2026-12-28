#include "mathforge/kinematics/angular_motion.hpp"
#include "mathforge/core/constants.hpp"
#include <gtest/gtest.h>
#include <limits>
#include <stdexcept>

using namespace mathforge;

TEST(Kinematics, ConstantRate) {
    const auto q = integrate_orientation({}, {0, 0, half_pi}, 1.0);
    EXPECT_NEAR(q.rotate({1, 0, 0}).y, 1.0, 1e-12);
    EXPECT_NEAR(q.to_euler().z, half_pi, 1e-12);
}

TEST(Kinematics, AcceleratedRate) {
    const auto q = integrate_orientation({}, {0, 0, 0.2}, 2.0, Vector3{0, 0, 0.3});
    EXPECT_NEAR(q.to_euler().z, 1.0, 1e-12);
}

TEST(Kinematics, IntervalLimits) {
    EXPECT_DOUBLE_EQ(integrate_orientation({}, {0, 0, 1}, 0).w(), 1.0);
    EXPECT_DOUBLE_EQ(integrate_orientation({}, {}, 60).w(), 1.0);
    EXPECT_THROW(static_cast<void>(integrate_orientation({}, {}, 60.01)), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(integrate_orientation({}, {}, -1)), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(integrate_orientation(
                     {}, {}, std::numeric_limits<double>::quiet_NaN())), std::invalid_argument);
}
