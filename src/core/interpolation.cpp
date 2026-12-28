#include "mathforge/core/interpolation.hpp"
#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace mathforge {
double interpolate_linear(double first, double second, double fraction) {
    if (!std::isfinite(first) || !std::isfinite(second) || !std::isfinite(fraction)) {
        throw std::invalid_argument("Interpolation inputs must be finite");
    }
    return std::lerp(first, second, fraction);
}

double interpolate_clamped(double first, double second, double fraction) {
    if (!std::isfinite(fraction)) {
        throw std::invalid_argument("Fraction must be finite");
    }
    return interpolate_linear(first, second, std::clamp(fraction, 0.0, 1.0));
}

double exponential_response(double elapsed_s, double response_s) {
    if (!std::isfinite(elapsed_s) || elapsed_s < 0.0 || !std::isfinite(response_s) ||
        response_s <= 0.0) {
        throw std::invalid_argument("Invalid exponential response interval");
    }
    return -std::expm1(-elapsed_s / response_s);
}
} // namespace mathforge
