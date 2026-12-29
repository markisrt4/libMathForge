#pragma once
#include <cstddef>
#include <span>

namespace mathforge {
/** @brief Descriptive values in the input sample units. */
struct DescriptiveSummary {
    std::size_t count; ///< Number of observations.
    double minimum;    ///< Smallest sample.
    double maximum;    ///< Largest sample.
    double mean;       ///< Arithmetic mean.
    double p50;        ///< Nearest-rank median.
    double p95;        ///< Nearest-rank 95th percentile.
    double p99;        ///< Nearest-rank 99th percentile.
};

/** @brief Return sorted rank ceil(probability * count), with zero selecting the minimum.
 * Rejects empty or nonfinite samples and probabilities outside [0,1] with invalid_argument.
 * The input may be unsorted and remains unchanged.
 */
[[nodiscard]] double nearest_rank(std::span<const double> samples, double probability);
/** @brief Summarize finite observations, including negatives, without changing their order.
 * Throws invalid_argument on empty input or any nonfinite observation.
 */
[[nodiscard]] DescriptiveSummary summarize(std::span<const double> samples);
} // namespace mathforge
