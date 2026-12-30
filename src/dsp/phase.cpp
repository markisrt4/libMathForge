#include "mathforge/dsp/phase.hpp"
#include <stdexcept>

namespace mathforge {
template<class T>
void PhaseDiscriminator<T>::process(std::span<const std::complex<T>> input,
                                    std::span<T> output, T scale) {
    if (input.size() != output.size()) {
        throw std::invalid_argument("phase input/output lengths differ");
    }
    if (input.empty()) return;
    auto previous = previous_.value_or(input.front());
    for (std::size_t i = 0; i < input.size(); ++i) {
        const auto current = input[i];
        output[i] = std::arg(current * std::conj(previous)) * scale;
        previous = current;
    }
    previous_ = previous;
}
template class PhaseDiscriminator<float>;
template class PhaseDiscriminator<double>;
} // namespace mathforge
