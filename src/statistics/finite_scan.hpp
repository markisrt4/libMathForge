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

/// Stable private implementation identifiers, independent of Highway target bits.
enum class ScanImplementation { portable, avx2, neon, neon_without_aes, neon_bf16, sve2_128 };

/// Reports whether the requested implementation was compiled.
/// Availability alone does not authorize execution.
bool scan_implementation_available(ScanImplementation implementation);

ScanResult scan_finite(std::span<const double> samples);
} // namespace mathforge::detail
