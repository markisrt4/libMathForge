#include "mathforge/core/angles.hpp"
#include "mathforge/core/version.hpp"
#include "mathforge/geodesy/bounds.hpp"
#include "mathforge/geodesy/mercator.hpp"
#include "mathforge/geodesy/segment.hpp"
#include "mathforge/geodesy/spherical.hpp"
#include "mathforge/kinematics/angular_motion.hpp"
#include "mathforge/statistics/descriptive.hpp"
#include "mathforge/statistics/uncertainty.hpp"

int main() {
    using namespace mathforge;
    const auto q = integrate_orientation(Quaternion{}, Vector3{}, 0.0);
    const auto c = propagate_position(Covariance3{1, 2, 3}, Covariance3{}, 1.0);
    const double samples[] = {1, 2};
    const auto cap = spherical_cap_bounds({}, 1, mean_earth);
    if (!bounds_contain(cap, {}) || web_mercator({}).u != 0.5 ||
        segment_distance_m({}, {}, {}, mean_earth) != 0 || remainder_angle(0) != 0 ||
        summarize(samples).mean != 1.5) {
        return 1;
    }
    return version() == MATHFORGE_EXPECTED_VERSION && q.w() == 1.0 && c.xx() == 1.0 &&
                   distance_m({}, {}, mean_earth) == 0.0
               ? 0
               : 1;
}
