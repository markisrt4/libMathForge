#include "mathforge/statistics/uncertainty.hpp"
#include <cmath>
#include <stdexcept>

namespace mathforge {
Covariance3 propagate_position(const Covariance3& position, const Covariance3& velocity, double dt_s,
                               std::optional<Covariance3> acceleration) {
    if (!std::isfinite(dt_s) || dt_s < 0.0) {
        throw std::invalid_argument("Invalid propagation interval");
    }
    const auto a = acceleration.value_or(Covariance3{});
    const double t2 = dt_s * dt_s;
    const auto combine = [t2](double p, double v, double acc) {
        return p + (v == 0.0 ? 0.0 : t2 * v) +
               (acc == 0.0 ? 0.0 : t2 * (t2 * acc / 4));
    };
    return {combine(position.xx(), velocity.xx(), a.xx()),
            combine(position.yy(), velocity.yy(), a.yy()),
            combine(position.zz(), velocity.zz(), a.zz()),
            combine(position.xy(), velocity.xy(), a.xy()),
            combine(position.xz(), velocity.xz(), a.xz()),
            combine(position.yz(), velocity.yz(), a.yz())};
}
} // namespace mathforge
