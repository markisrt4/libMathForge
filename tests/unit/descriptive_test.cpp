#include "mathforge/statistics/descriptive.hpp"
#include "finite_scan.hpp"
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
TEST(Descriptive, FiniteScanMatchesScalarAtEveryTailAndOffset) {
    using Limits = std::numeric_limits<double>;
    std::array<double, 131> storage{};
    constexpr double valid[] = {0.0, -0.0, Limits::denorm_min(), -Limits::min(),
                                Limits::max(), Limits::lowest()};
    for (std::size_t i = 0; i < storage.size(); ++i) {
        storage[i] = valid[i % std::size(valid)];
    }
    for (std::size_t length = 1; length <= 129; ++length) {
        auto samples = std::span(storage).subspan(1, length);
        ASSERT_EQ(detail::scan_finite(samples).finite, detail::portable_finite(samples));
        for (auto& sample : samples) {
            const double saved = sample;
            for (double invalid : {Limits::infinity(), -Limits::infinity(), Limits::quiet_NaN()}) {
                sample = invalid;
                ASSERT_EQ(detail::scan_finite(samples).finite, detail::portable_finite(samples))
                    << "length=" << length << " offset=" << (&sample - samples.data());
            }
            sample = saved;
        }
    }
}

TEST(Descriptive, DispatchedScanPreservesRanksMeanAndRejection) {
    std::array<double, 257> samples{};
    std::iota(samples.begin(), samples.end(), -128.0);
    std::reverse(samples.begin(), samples.end());
    const auto original = samples;
    const auto summary = summarize(samples);
    EXPECT_NEAR(summary.mean, 0.0, 1e-14);
    EXPECT_EQ(summary.p50, 0.0);
    EXPECT_EQ(summary.p95, 116.0);
    EXPECT_EQ(summary.p99, 126.0);
    EXPECT_EQ(nearest_rank(samples, 0.5), 0.0);
    EXPECT_EQ(samples, original);
    for (auto index : {0u, 127u, 256u}) {
        samples[index] = -std::numeric_limits<double>::infinity();
        EXPECT_THROW(static_cast<void>(summarize(samples)), std::invalid_argument);
        EXPECT_THROW(static_cast<void>(nearest_rank(samples, 1)), std::invalid_argument);
        samples[index] = original[index];
    }
}
} // namespace
