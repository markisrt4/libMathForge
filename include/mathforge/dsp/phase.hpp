#pragma once
#include <complex>
#include <optional>
#include <span>

namespace mathforge {
/** @brief Streaming adjacent-sample phase difference in radians, optionally scaled.
 * @tparam T Floating-point sample precision (float or double).
 * First sample uses itself as predecessor. Empty blocks preserve state.
 * Input and output must not overlap. Instances require external synchronization.
 */
template<class T> class PhaseDiscriminator {
public:
    /** @brief Clear previous sample. */
    void reset() noexcept { previous_.reset(); }
    /** @brief Process a block; throws invalid_argument for unequal lengths.
     * Nonfinite samples follow standard complex arithmetic propagation.
     */
    void process(std::span<const std::complex<T>> input, std::span<T> output,
                 T scale = T{1});
private:
    std::optional<std::complex<T>> previous_;
};
extern template class PhaseDiscriminator<float>;
extern template class PhaseDiscriminator<double>;
} // namespace mathforge
