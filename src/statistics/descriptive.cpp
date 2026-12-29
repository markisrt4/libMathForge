// Nearest-rank convention from EarthForge 187a793, src/benchmarks/frame_times.cpp.
#include "mathforge/statistics/descriptive.hpp"
#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <vector>

namespace mathforge {
namespace {
std::vector<double> sorted_copy(std::span<const double> samples) {
    if (samples.empty() || !std::all_of(samples.begin(), samples.end(),
                                       [](double x) { return std::isfinite(x); })) {
        throw std::invalid_argument("Expected nonempty finite observations");
    }
    std::vector<double> sorted(samples.begin(), samples.end());
    std::sort(sorted.begin(), sorted.end());
    return sorted;
}

double quantile(std::span<const double> sorted, double probability) {
    // Compare against the empirical CDF directly. Multiplying 0.07 by 100
    // before taking ceil would erroneously select rank eight.
    std::size_t low = 0;
    std::size_t high = sorted.size() - 1;
    while (low < high) {
        const auto mid = low + (high - low) / 2;
        if (static_cast<double>(mid + 1) / static_cast<double>(sorted.size()) < probability) {
            low = mid + 1;
        } else {
            high = mid;
        }
    }
    return sorted[low];
}
} // namespace

double nearest_rank(std::span<const double> samples, double probability) {
    if (!(probability >= 0 && probability <= 1)) {
        throw std::invalid_argument("Expected probability in [0,1]");
    }
    return quantile(sorted_copy(samples), probability);
}

DescriptiveSummary summarize(std::span<const double> samples) {
    const auto sorted = sorted_copy(samples);
    // Scale before compensated summation to avoid overflow for repeated DBL_MAX.
    const double scale = std::max(std::abs(sorted.front()), std::abs(sorted.back()));
    long double sum = 0;
    long double correction = 0;
    if (scale > 0) {
        for (const double sample : samples) {
            const long double x = static_cast<long double>(sample) / scale;
            const long double next = sum + x;
            correction += std::abs(sum) >= std::abs(x) ? (sum - next) + x : (x - next) + sum;
            sum = next;
        }
    }
    const auto mean = static_cast<double>((sum + correction) / samples.size() * scale);
    return {samples.size(), sorted.front(), sorted.back(), mean, quantile(sorted, 0.5),
            quantile(sorted, 0.95), quantile(sorted, 0.99)};
}
} // namespace mathforge
