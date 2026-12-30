// Single-threaded, build-only ABI for the Forge Platform measurement driver.
#include "finite_scan.hpp"
#include "mathforge/geodesy/mercator.hpp"
#include "mathforge/statistics/covariance3.hpp"
#include "mathforge/statistics/descriptive.hpp"
#include <algorithm>
#include <cmath>
#include <iterator>
#include <limits>
#include <numeric>
#include <random>
#include <string>
#include <string_view>
#include <vector>
#ifdef MATHFORGE_BENCH_HIGHWAY
#include <hwy/targets.h>
#endif

namespace {
using namespace mathforge;

std::vector<double> samples;
std::vector<Vector3> vectors;
std::vector<GeodeticPoint> points;
const Quaternion rotation{1, 0, 0, 1};
const Covariance3 covariance{2, 3, 4, 1, 0, 0};
volatile double sink;

bool near(double actual, double expected) {
    return std::isfinite(actual) && std::abs(actual - expected) <= 1e-12;
}

Vector3 input(double value) {
    const double x = value / static_cast<double>(samples.size());
    return {x, 1 - x, -x};
}

bool valid_summary(const DescriptiveSummary& result) {
    const auto n = samples.size();
    const auto rank = [n](std::size_t percent) {
        return static_cast<double>((percent * n + 99) / 100);
    };
    return result.count == n && result.minimum == 1 && result.maximum == static_cast<double>(n) &&
           near(result.mean, (static_cast<double>(n) + 1) / 2) && result.p50 == rank(50) &&
           result.p95 == rank(95) && result.p99 == rank(99);
}
} // namespace

extern "C" bool mf_prepare(std::size_t size) noexcept {
    if (size == 0 || size > 1048576) {
        return false;
    }
    try {
        samples.resize(size);
        vectors.resize(size);
        points.resize(size);
        std::iota(samples.begin(), samples.end(), 1.0);
        std::mt19937 random(150);
        std::shuffle(samples.begin(), samples.end(), random);
        return true;
    } catch (...) {
        return false;
    }
}

extern "C" const char* mf_targets() {
    static std::string names;
    names.clear();
#ifdef MATHFORGE_BENCH_HIGHWAY
    for (const auto target : hwy::SupportedAndGeneratedTargets()) {
        names += hwy::TargetName(target);
        names += ' ';
    }
#endif
    return names.c_str();
}

extern "C" bool mf_select(const char* name) {
#ifdef MATHFORGE_BENCH_HIGHWAY
    // Remove the previous benchmark-only mask before checking real support.
    hwy::SetSupportedTargetsForTest(0);
    if (*name) {
        for (const auto target : hwy::SupportedAndGeneratedTargets()) {
            if (std::string_view(name) == hwy::TargetName(target)) {
                hwy::SetSupportedTargetsForTest(target);
                return true;
            }
        }
        return false;
    }
#endif
    return !*name;
}

extern "C" const char* mf_backend() {
    return mathforge::detail::scan_finite(samples).backend;
}

extern "C" const char* mf_isa() {
    return mathforge::detail::scan_finite(samples).target;
}

extern "C" bool mf_scan() {
    return mathforge::detail::scan_finite(samples).finite;
}

extern "C" bool mf_summary() noexcept {
    try {
        const auto result = mathforge::summarize(samples);
        sink = result.mean;
        return true;
    } catch (...) {
        return false;
    }
}

extern "C" bool mf_rotation() {
    for (std::size_t i = 0; i < samples.size(); ++i) {
        vectors[i] = rotation.rotate(input(samples[i]));
    }
    return true;
}

extern "C" bool mf_covariance() {
    for (std::size_t i = 0; i < samples.size(); ++i) {
        vectors[i] = covariance.apply(input(samples[i]));
    }
    return true;
}

extern "C" bool mf_mercator() noexcept {
    try {
        for (std::size_t i = 0; i < samples.size(); ++i) {
            const double x = input(samples[i]).x;
            points[i] = mathforge::inverse_normalized_mercator(
                mathforge::normalized_mercator({2 * x - 1, 6 * x - 3}));
        }
        return true;
    } catch (...) {
        return false;
    }
}

extern "C" bool mf_parity() noexcept {
    try {
        if (!mf_scan() || !mathforge::detail::portable_finite(samples)) {
            return false;
        }
        const auto saved = samples.back();
        samples.back() = std::numeric_limits<double>::quiet_NaN();
        const bool rejected = !mf_scan() && !mathforge::detail::portable_finite(samples);
        samples.back() = saved;
        if (!rejected || !valid_summary(mathforge::summarize(samples))) {
            return false;
        }
        mf_rotation();
        for (std::size_t i = 0; i < samples.size(); ++i) {
            const auto v = input(samples[i]);
            const auto r = vectors[i];
            if (!near(r.x, -v.y) || !near(r.y, v.x) || !near(r.z, v.z)) {
                return false;
            }
        }
        mf_covariance();
        for (std::size_t i = 0; i < samples.size(); ++i) {
            const auto v = input(samples[i]);
            const auto r = vectors[i];
            if (!near(r.x, 2 * v.x + v.y) || !near(r.y, v.x + 3 * v.y) || !near(r.z, 4 * v.z)) {
                return false;
            }
        }
        if (!mf_mercator()) {
            return false;
        }
        for (std::size_t i = 0; i < samples.size(); ++i) {
            const double x = input(samples[i]).x;
            if (!near(points[i].latitude_rad, 2 * x - 1) ||
                !near(points[i].longitude_rad, 6 * x - 3)) {
                return false;
            }
        }
        return true;
    } catch (...) {
        return false;
    }
}

// Keep the language boundary outside the repetition loop, even for short scans.
extern "C" bool mf_batch(std::size_t index, std::size_t passes) {
    static constexpr bool (*actions[])() = {mf_scan, mf_summary, mf_rotation, mf_covariance,
                                            mf_mercator};
    if (index >= std::size(actions) || passes == 0) {
        return false;
    }
    for (std::size_t i = 0; i < passes; ++i) {
        if (!actions[index]()) {
            return false;
        }
    }
    return true;
}
