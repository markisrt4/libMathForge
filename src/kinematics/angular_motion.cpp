#include "mathforge/kinematics/angular_motion.hpp"
#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace mathforge {
Quaternion integrate_orientation(Quaternion orientation, Vector3 rate, double dt_s,
                                 std::optional<Vector3> acceleration) {
    if (!(dt_s >= 0.0 && dt_s <= 60.0) || !rate.finite() ||
        (acceleration && !acceleration->finite())) {
        throw std::invalid_argument("Invalid angular motion");
    }
    const int steps = std::max(1, static_cast<int>(std::ceil(dt_s / 0.02)));
    const double step = dt_s / steps;
    for (int index = 0; index < steps; ++index) {
        const double t = (index + 0.5) * step;
        const Vector3 current = acceleration ? rate + *acceleration * t : rate;
        const double magnitude = current.magnitude();
        if (!std::isfinite(magnitude)) {
            throw std::invalid_argument("Invalid angular rate");
        }
        if (magnitude != 0.0) {
            const double half = magnitude * step / 2;
            const double scale = std::sin(half) / magnitude;
            orientation = orientation.compose(Quaternion(std::cos(half), current.x * scale,
                                                         current.y * scale, current.z * scale));
        }
    }
    return orientation;
}
} // namespace mathforge
