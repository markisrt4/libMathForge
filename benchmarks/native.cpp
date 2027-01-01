// Single-threaded, build-only ABI for the Forge Platform measurement driver.
#include "ecef_workloads.hpp"
#include "geometry_workloads.hpp"
#include "scan_selector.hpp"
#ifdef MATHFORGE_SCAN_COMPILER
#include "scan_identity.hpp"
#endif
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

namespace {
using namespace mathforge;

std::vector<double> samples;
std::vector<Vector3> vectors;
std::vector<GeodeticPoint> points;
const Quaternion rotation{1, 0, 0, 1};
const Covariance3 covariance{2, 3, 4, 1, 0, 0};
volatile double sink;

const bench::Fixture& fixture_at(std::size_t i) {
    return bench::fixtures[i % bench::capacity];
}

template <auto operation, auto input_at = fixture_at> bool geometric_pass() noexcept {
    try {
        double total = 0;
        for (std::size_t i = 0; i < samples.size(); ++i) {
            total += bench::checksum(operation(input_at(i)));
        }
        sink = total;
        return std::isfinite(total);
    } catch (...) {
        return false;
    }
}

using detail::ScanImplementation;
struct Candidate {
    const char* name;
    ScanImplementation implementation;
};
constexpr Candidate candidates[] = {
    {"scalar", ScanImplementation::portable},
    {"AVX2", ScanImplementation::avx2},
    {"NEON_WITHOUT_AES", ScanImplementation::neon_without_aes},
};
const Candidate* requested = nullptr;
detail::ScanResult last_scan{false, "", ""};

detail::ScanExecution execute_scan() {
    if (requested) {
        return detail::scan_finite_report(samples,
            {requested->implementation, detail::ScanPolicyStatus::matched});
    }
    return detail::scan_finite_automatic_report(samples);
}

bool actual_matches(const detail::ScanExecution& execution) {
    if (!requested) {
        return true;
    }
    const auto backend = requested->implementation == ScanImplementation::portable
                             ? "portable" : "highway";
    return std::string_view(execution.result.target) == requested->name &&
           std::string_view(execution.result.backend) == backend;
}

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

// Borrowed, NUL-terminated strings from the production snapshot or build literals.
extern "C" const char* mf_identity(const char* field) noexcept {
#ifdef MATHFORGE_SCAN_COMPILER
    const auto& identity = mathforge::detail::scan_identity();
    const auto key = identity.view();
    const std::string_view name(field);
    if (name == "state") return identity.state();
    if (name == "fingerprint") return key.deployment.data();
    if (name == "compiler") return key.compiler.data();
    if (name == "compiler_version") return key.compiler_version.data();
    if (name == "profile") return key.profile.data();
    if (name == "highway_version") return key.highway_version.data();
#else
    if (std::string_view(field) == "state") return "unavailable";
#endif
    return "";
}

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
        bench::prepare(samples);
        return true;
    } catch (...) {
        return false;
    }
}

extern "C" const char* mf_targets() {
    static std::string names;
    names.clear();
    const auto* previous = requested;
    for (const auto& candidate : candidates) {
        requested = &candidate;
        if (actual_matches(execute_scan())) {
            names += candidate.name;
            names += ' ';
        }
    }
    requested = previous;
    return names.c_str();
}

extern "C" bool mf_select(const char* name) {
    requested = nullptr;
    if (!*name) {
        return true;
    }
    for (const auto& candidate : candidates) {
        if (std::string_view(name) == candidate.name) {
            requested = &candidate;
            return true;
        }
    }
    return false;
}

extern "C" const char* mf_backend() {
    return execute_scan().result.backend;
}

extern "C" const char* mf_isa() {
    return execute_scan().result.target;
}

// Read the observed pass after timing without executing another scan.
extern "C" const char* mf_last_backend() {
    return last_scan.backend;
}

extern "C" const char* mf_last_isa() {
    return last_scan.target;
}

extern "C" bool mf_scan() {
    const auto execution = execute_scan();
    last_scan = execution.result;
    return execution.result.finite && actual_matches(execution);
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
        const auto invalid = execute_scan();
        const bool rejected = !invalid.result.finite && actual_matches(invalid) &&
                              !mathforge::detail::portable_finite(samples);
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
        return bench::parity(near) && bench::coordinate_parity(near);
    } catch (...) {
        return false;
    }
}

// Keep the language boundary outside the repetition loop, even for short scans.
extern "C" bool mf_batch(std::size_t index, std::size_t passes) {
    // Append only. The first five indices are the original worker ABI.
    static constexpr bool (*actions[])() = {
        mf_scan, mf_summary, mf_rotation, mf_covariance, mf_mercator,
        geometric_pass<bench::compose>, geometric_pass<bench::slerp>,
        geometric_pass<bench::slerp_near>, geometric_pass<bench::rotate_covariance>,
        geometric_pass<bench::transform>, geometric_pass<bench::segment>,
        geometric_pass<bench::forward, bench::coordinate_at>,
        geometric_pass<bench::inverse, bench::coordinate_at>};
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
