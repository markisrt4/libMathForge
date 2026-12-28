#include "mathforge/core/version.hpp"
#include "mathforge/geodesy/spherical.hpp"
#include "mathforge/kinematics/angular_motion.hpp"
#include "mathforge/statistics/uncertainty.hpp"

int main() {
    using namespace mathforge;
    const auto q = integrate_orientation(Quaternion{}, Vector3{}, 0.0);
    const auto c = propagate_position(Covariance3{1, 2, 3}, Covariance3{}, 1.0);
    return version() == "0.1.0" && q.w() == 1.0 && c.xx() == 1.0 &&
                   distance_m({}, {}, mean_earth) == 0.0
               ? 0
               : 1;
}
