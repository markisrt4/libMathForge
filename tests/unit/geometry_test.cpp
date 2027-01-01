#include "mathforge/core/constants.hpp"
#include "mathforge/geometry/quaternion.hpp"
#include <gtest/gtest.h>
#include <limits>
#include <stdexcept>

using namespace mathforge;

TEST(Geometry, VectorOperations) {
    const Vector3 a{3, 4, 0};
    EXPECT_DOUBLE_EQ(a.magnitude(), 5);
    EXPECT_DOUBLE_EQ(a.normalized().x, 0.6);
    EXPECT_DOUBLE_EQ(a.dot({0, 0, 1}), 0);
    EXPECT_DOUBLE_EQ(a.cross({0, 0, 1}).x, 4);
    EXPECT_DOUBLE_EQ(interpolate_vector(a, {5, 6, 2}, 0.5).z, 1);
    EXPECT_THROW(static_cast<void>(Vector3{}.normalized()), std::invalid_argument);
}

TEST(Geometry, QuaternionRotation) {
    const auto q = Quaternion::from_euler(0, 0, half_pi);
    const auto v = q.rotate({2, 0, 0});
    EXPECT_NEAR(v.x, 0, 1e-12);
    EXPECT_NEAR(v.y, 2, 1e-12);
    EXPECT_NEAR(q.conjugate().rotate(v).x, 2, 1e-12);
    EXPECT_NEAR(q.compose(q).rotate({1, 0, 0}).x, -1, 1e-12);
}

TEST(Geometry, EulerAndGimbalLock) {
    const auto angles = Quaternion::from_euler(0.2, -0.3, 0.4).to_euler();
    EXPECT_NEAR(angles.x, 0.2, 1e-12);
    EXPECT_NEAR(angles.y, -0.3, 1e-12);
    EXPECT_NEAR(angles.z, 0.4, 1e-12);
    EXPECT_DOUBLE_EQ(Quaternion::from_euler(0.2, half_pi, 0.4).to_euler().x, 0);
}

TEST(Geometry, ShortestSlerp) {
    const auto q = Quaternion::from_euler(0, 0, degrees_to_radians(179));
    const auto r = Quaternion::from_euler(0, 0, degrees_to_radians(-179));
    EXPECT_NEAR(q.slerp(r, 0.5).rotate({1, 0, 0}).x, -1, 1e-12);
    const Quaternion opposite{-q.w(), -q.x(), -q.y(), -q.z()};
    EXPECT_NEAR(q.slerp(opposite, 0.5).w(), q.w(), 1e-12);
    EXPECT_THROW(static_cast<void>(q.slerp(r, 2)), std::invalid_argument);
    EXPECT_THROW((Quaternion{0, 0, 0, 0}), std::invalid_argument);
    EXPECT_THROW((Quaternion{std::numeric_limits<double>::infinity(), 0, 0, 0}),
                 std::invalid_argument);
}

TEST(Geometry, GeneralSlerpFollowsShortestArc) {
    const Quaternion start;
    const auto end = Quaternion::from_euler(0, 0, half_pi);
    const Quaternion opposite{-end.w(), -end.x(), -end.y(), -end.z()};
    for (const auto& target : {end, opposite}) {
        for (const double fraction : {0.0, 0.25, 0.75, 1.0}) {
            const auto expected = Quaternion::from_euler(0, 0, fraction * half_pi);
            const auto actual = start.slerp(target, fraction);
            EXPECT_NEAR(actual.w(), expected.w(), 1e-12);
            EXPECT_NEAR(actual.x(), expected.x(), 1e-12);
            EXPECT_NEAR(actual.y(), expected.y(), 1e-12);
            EXPECT_NEAR(actual.z(), expected.z(), 1e-12);
        }
    }
    for (const double invalid : {-0.1, std::numeric_limits<double>::quiet_NaN()}) {
        EXPECT_THROW(static_cast<void>(start.slerp(end, invalid)), std::invalid_argument);
    }
}
