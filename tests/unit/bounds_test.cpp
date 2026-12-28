#include "mathforge/geodesy/bounds.hpp"
#include "mathforge/core/constants.hpp"
#include <gtest/gtest.h>
#include <stdexcept>

using namespace mathforge;

TEST(GeographicBounds, ClippedQuery) {
    const auto b = local_bounds({half_pi - 1e-6, pi - 1e-6}, 1000, mean_earth);
    EXPECT_DOUBLE_EQ(b.north_rad, half_pi);
    EXPECT_DOUBLE_EQ(b.east_rad, pi);
    EXPECT_GE(b.west_rad, -pi);
    EXPECT_THROW(static_cast<void>(local_bounds({}, -1, mean_earth)), std::invalid_argument);
}

TEST(GeographicBounds, InclusiveSeam) {
    EXPECT_DOUBLE_EQ(wrap_longitude_inclusive(pi), pi);
    EXPECT_DOUBLE_EQ(wrap_longitude_inclusive(-pi), -pi);
    EXPECT_DOUBLE_EQ(wrap_longitude_inclusive(3 * pi), pi);
    EXPECT_DOUBLE_EQ(wrap_longitude_inclusive(-3 * pi), -pi);
}
