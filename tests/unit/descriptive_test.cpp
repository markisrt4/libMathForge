#include "mathforge/statistics/descriptive.hpp"
#include <array>
#include <gtest/gtest.h>
#include <limits>
#include <numeric>
#include <stdexcept>

namespace {
using namespace mathforge;

TEST(Descriptive, NearestRankWithoutInterpolation) {
    std::array<double, 100> values{};
    std::iota(values.begin(), values.end(), 1.0);
    EXPECT_EQ(nearest_rank(values, 0), 1);
    EXPECT_EQ(nearest_rank(values, 0.07), 7);
    EXPECT_EQ(nearest_rank(values, 0.501), 51);
    EXPECT_EQ(nearest_rank(values, 1), 100);
    const auto s = summarize(values);
    EXPECT_EQ(s.count, 100u);
    EXPECT_EQ(s.minimum, 1);
    EXPECT_EQ(s.maximum, 100);
    EXPECT_DOUBLE_EQ(s.mean, 50.5);
    EXPECT_EQ(s.p50, 50);
    EXPECT_EQ(s.p95, 95);
    EXPECT_EQ(s.p99, 99);
}

TEST(Descriptive, UnsortedTiesAndExtremes) {
    const double values[] = {4, -2, 1, 1};
    const auto s = summarize(values);
    EXPECT_EQ(values[0], 4);
    EXPECT_EQ(s.mean, 1);
    EXPECT_EQ(s.p50, 1);
    EXPECT_EQ(s.p95, 4);
    const double zero[] = {0};
    EXPECT_EQ(summarize(zero).mean, 0);
    const double largest = std::numeric_limits<double>::max();
    const double large[] = {largest, largest};
    EXPECT_EQ(summarize(large).mean, largest);
    const double mixed[] = {-1e20, 3, 1e20};
    EXPECT_DOUBLE_EQ(summarize(mixed).mean, 1);
}

TEST(Descriptive, InvalidSamplesAndProbabilities) {
    EXPECT_THROW(static_cast<void>(summarize({})), std::invalid_argument);
    EXPECT_THROW(static_cast<void>(nearest_rank({}, 0.5)), std::invalid_argument);
    const double valid[] = {1};
    for (double p : {-0.1, 1.1, std::numeric_limits<double>::quiet_NaN()}) {
        EXPECT_THROW(static_cast<void>(nearest_rank(valid, p)), std::invalid_argument);
    }
    for (double x : {std::numeric_limits<double>::infinity(),
                     std::numeric_limits<double>::quiet_NaN()}) {
        const double bad[] = {1, x};
        EXPECT_THROW(static_cast<void>(summarize(bad)), std::invalid_argument);
        EXPECT_THROW(static_cast<void>(nearest_rank(bad, 0)), std::invalid_argument);
    }
}
} // namespace
