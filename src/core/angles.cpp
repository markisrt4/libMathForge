#include "mathforge/core/angles.hpp"
#include "mathforge/core/constants.hpp"
#include <cmath>
#include <stdexcept>

namespace mathforge {
double wrap_signed(double angle_rad) {
    if (!std::isfinite(angle_rad)) {
        throw std::invalid_argument("Angle must be finite");
    }
    if (angle_rad >= -pi && angle_rad < pi) {
        return angle_rad;
    }
    double result = std::fmod(angle_rad, two_pi);
    if (result >= pi) {
        result -= two_pi;
    } else if (result < -pi) {
        result += two_pi;
    }
    return result;
}

double wrap_positive(double angle_rad) {
    double result = wrap_signed(angle_rad);
    if (result < 0.0) {
        result += two_pi;
    }
    return result >= two_pi ? 0.0 : result;
}

double shortest_angular_delta(double from_rad, double to_rad) {
    return wrap_signed(wrap_signed(to_rad) - wrap_signed(from_rad));
}

double interpolate_angle(double from_rad, double to_rad, double fraction) {
    if (!std::isfinite(fraction) || fraction < 0.0 || fraction > 1.0) {
        throw std::invalid_argument("Fraction must be in [0, 1]");
    }
    const double from = wrap_signed(from_rad);
    const double to = wrap_signed(to_rad);
    if (fraction == 1.0) {
        return to;
    }
    return wrap_signed(from + shortest_angular_delta(from, to) * fraction);
}
} // namespace mathforge
