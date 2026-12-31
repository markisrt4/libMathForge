#pragma once
#include <algorithm>
#include <cmath>
#include <span>

namespace mathforge::detail {
/// Result and execution provenance of a finite-value scan.
struct ScanResult {
    bool finite;         ///< Whether all samples are finite.
    const char* backend; ///< Numerical backend used for the scan.
    const char* target;  ///< Execution target selected by the backend.
};

inline bool portable_finite(std::span<const double> samples) {
    return std::all_of(samples.begin(), samples.end(), [](double x) { return std::isfinite(x); });
}

ScanResult scan_finite(std::span<const double> samples);
} // namespace mathforge::detail
