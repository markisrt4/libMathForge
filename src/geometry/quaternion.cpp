#include "mathforge/geometry/quaternion.hpp"
#include "mathforge/core/constants.hpp"
#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace mathforge {
Quaternion::Quaternion(double w, double x, double y, double z) : w_(w), x_(x), y_(y), z_(z) {
    const double n = std::hypot(std::hypot(w, x), std::hypot(y, z));
    if (!std::isfinite(n) || n == 0.0) {
        throw std::invalid_argument("Invalid quaternion");
    }
    w_ /= n;
    x_ /= n;
    y_ /= n;
    z_ /= n;
}

Quaternion Quaternion::from_euler(double roll_rad, double pitch_rad, double yaw_rad) {
    const double cr = std::cos(roll_rad / 2), sr = std::sin(roll_rad / 2);
    const double cp = std::cos(pitch_rad / 2), sp = std::sin(pitch_rad / 2);
    const double cy = std::cos(yaw_rad / 2), sy = std::sin(yaw_rad / 2);
    return {cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy,
            cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy};
}

Vector3 Quaternion::to_euler() const {
    const double sine = 2 * (w_ * y_ - z_ * x_);
    if (std::abs(sine) >= 1 - 1e-12) {
        return {0.0, std::copysign(half_pi, sine), 2 * std::atan2(z_, w_)};
    }
    return {std::atan2(2 * (w_ * x_ + y_ * z_), 1 - 2 * (x_ * x_ + y_ * y_)),
            std::asin(sine),
            std::atan2(2 * (w_ * z_ + x_ * y_), 1 - 2 * (y_ * y_ + z_ * z_))};
}

Quaternion Quaternion::conjugate() const { return {w_, -x_, -y_, -z_}; }

Quaternion Quaternion::compose(const Quaternion& b) const {
    return {w_ * b.w_ - x_ * b.x_ - y_ * b.y_ - z_ * b.z_,
            w_ * b.x_ + x_ * b.w_ + y_ * b.z_ - z_ * b.y_,
            w_ * b.y_ - x_ * b.z_ + y_ * b.w_ + z_ * b.x_,
            w_ * b.z_ + x_ * b.y_ - y_ * b.x_ + z_ * b.w_};
}

Vector3 Quaternion::rotate(Vector3 vector) const noexcept {
    const Vector3 axis{x_, y_, z_};
    const Vector3 t = axis.cross(vector) * 2.0;
    return vector + t * w_ + axis.cross(t);
}

Quaternion Quaternion::slerp(const Quaternion& other, double fraction) const {
    if (!(fraction >= 0.0 && fraction <= 1.0)) {
        throw std::invalid_argument("Fraction must be in [0, 1]");
    }
    double dot = w_ * other.w_ + x_ * other.x_ + y_ * other.y_ + z_ * other.z_;
    const double sign = dot < 0.0 ? -1.0 : 1.0;
    dot = std::abs(dot);
    if (dot > 0.9995) {
        return {w_ + fraction * (sign * other.w_ - w_),
                x_ + fraction * (sign * other.x_ - x_),
                y_ + fraction * (sign * other.y_ - y_),
                z_ + fraction * (sign * other.z_ - z_)};
    }
    const double angle = std::acos(std::min(1.0, dot));
    const double left = std::sin((1 - fraction) * angle) / std::sin(angle);
    const double right = sign * std::sin(fraction * angle) / std::sin(angle);
    return {left * w_ + right * other.w_, left * x_ + right * other.x_,
            left * y_ + right * other.y_, left * z_ + right * other.z_};
}
} // namespace mathforge
