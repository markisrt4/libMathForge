#pragma once
#include <algorithm>
#include <cmath>
#include <span>

namespace mathforge::detail {
struct ScanResult {
    bool finite;
    const char* backend;
    const char* target;
};

inline bool portable_finite(std::span<const double> samples) {
    return std::all_of(samples.begin(), samples.end(), [](double x) { return std::isfinite(x); });
}

ScanResult scan_finite(std::span<const double> samples);
} // namespace mathforge::detail
