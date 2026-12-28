#include "mathforge/statistics/covariance3.hpp"
#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace mathforge {
Covariance3::Covariance3(double xx, double yy, double zz, double xy, double xz, double yz)
    : xx_(xx), yy_(yy), zz_(zz), xy_(xy), xz_(xz), yz_(yz) {
    if (!std::isfinite(xx) || !std::isfinite(yy) || !std::isfinite(zz) || !std::isfinite(xy) ||
        !std::isfinite(xz) || !std::isfinite(yz) || std::min({xx, yy, zz}) < 0.0) {
        throw std::invalid_argument("Invalid covariance");
    }
    const double scale = std::max({xx, yy, zz, std::abs(xy), std::abs(xz), std::abs(yz)});
    if (scale == 0.0) {
        return;
    }
    const double a = xx / scale, b = yy / scale, c = zz / scale;
    const double d = xy / scale, e = xz / scale, f = yz / scale;
    if (std::min({a * b - d * d, a * c - e * e, b * c - f * f}) < -1e-12 ||
        a * b * c + 2 * d * e * f - a * f * f - b * e * e - c * d * d < -1e-12) {
        throw std::invalid_argument("Covariance is not positive semidefinite");
    }
}

Vector3 Covariance3::apply(Vector3 v) const noexcept {
    return {xx_ * v.x + xy_ * v.y + xz_ * v.z, xy_ * v.x + yy_ * v.y + yz_ * v.z,
            xz_ * v.x + yz_ * v.y + zz_ * v.z};
}

Covariance3 Covariance3::rotate(const Quaternion& rotation) const {
    const auto inverse = rotation.conjugate();
    const auto a = inverse.rotate({1, 0, 0});
    const auto b = inverse.rotate({0, 1, 0});
    const auto c = inverse.rotate({0, 0, 1});
    const auto dot = [this](Vector3 u, Vector3 v) { return u.dot(apply(v)); };
    return {std::max(0.0, dot(a, a)),
            std::max(0.0, dot(b, b)),
            std::max(0.0, dot(c, c)),
            dot(a, b),
            dot(a, c),
            dot(b, c)};
}
} // namespace mathforge
