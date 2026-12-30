#include "mathforge/dsp/phase.hpp"
#include <array>
#include <numbers>
#include <stdexcept>
#include <gtest/gtest.h>

TEST(PhaseDiscriminator, StreamingAndReset) {
    mathforge::PhaseDiscriminator<double> phase;
    const std::array<std::complex<double>, 3> input{{{1,0},{0,1},{-1,0}}};
    std::array<double, 3> output{};
    phase.process(std::span(input).first(1), std::span(output).first(1));
    phase.process({}, {});
    phase.process(std::span(input).subspan(1), std::span(output).subspan(1), 2.0);
    EXPECT_NEAR(output[0], 0.0, 1e-12);
    EXPECT_NEAR(output[1], std::numbers::pi, 1e-12);
    EXPECT_NEAR(output[2], std::numbers::pi, 1e-12);
    phase.reset();
    phase.process(std::span(input).last(1), std::span(output).first(1));
    EXPECT_NEAR(output[0], 0.0, 1e-12);
    EXPECT_THROW(phase.process(input, std::span(output).first(1)), std::invalid_argument);
}
TEST(PhaseDiscriminator, FloatPrecision) {
    mathforge::PhaseDiscriminator<float> phase;
    const std::array<std::complex<float>, 2> input{{{1,0},{0,-1}}};
    std::array<float, 2> output{};
    phase.process(input, output);
    EXPECT_NEAR(output[1], -std::numbers::pi_v<float>/2, 1e-6F);
}
