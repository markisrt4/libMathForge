#include "mathforge/dsp/phase.hpp"
#include <array>
#include <cmath>
#include <complex>
#include <numbers>
#include <span>

template<class T>
bool check_phase() {
    mathforge::PhaseDiscriminator<T> phase;
    const std::array<std::complex<T>, 3> input{{{1, 0}, {0, 1}, {-1, 0}}};
    std::array<T, 3> output{};
    phase.process(std::span(input).first(1), std::span(output).first(1));
    phase.process({}, {});
    phase.process(std::span(input).subspan(1), std::span(output).subspan(1), T{2});
    const auto near = [](T actual, T expected) {
        return std::abs(actual - expected) <= static_cast<T>(1e-6);
    };
    if (!near(output[0], T{0}) || !near(output[1], std::numbers::pi_v<T>) ||
        !near(output[2], std::numbers::pi_v<T>)) {
        return false;
    }
    phase.reset();
    phase.process(std::span(input).last(1), std::span(output).first(1));
    return near(output[0], T{0});
}

int main() {
    return check_phase<float>() && check_phase<double>() ? 0 : 1;
}
