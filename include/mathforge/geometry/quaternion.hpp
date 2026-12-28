#pragma once
#include "mathforge/geometry/vector3.hpp"

namespace mathforge {
/** @brief Active unit quaternion, scalar-first WXYZ. */
class Quaternion {
  public:
    /** @brief Normalize components; reject zero or nonfinite norm. */
    Quaternion(double w = 1.0, double x = 0.0, double y = 0.0, double z = 0.0);
    /** @brief Scalar component. */
    [[nodiscard]] double w() const noexcept { return w_; }
    /** @brief X component. */
    [[nodiscard]] double x() const noexcept { return x_; }
    /** @brief Y component. */
    [[nodiscard]] double y() const noexcept { return y_; }
    /** @brief Z component. */
    [[nodiscard]] double z() const noexcept { return z_; }
    /** @brief Active ZYX rotation from roll, pitch and yaw in radians. */
    [[nodiscard]] static Quaternion from_euler(double roll_rad, double pitch_rad, double yaw_rad);
    /** @brief Roll, pitch and yaw in radians; roll is zero at gimbal lock. */
    [[nodiscard]] Vector3 to_euler() const;
    /** @brief Inverse rotation. */
    [[nodiscard]] Quaternion conjugate() const;
    /** @brief Apply other, then this rotation. */
    [[nodiscard]] Quaternion compose(const Quaternion& other) const;
    /** @brief Rotate a vector without normalizing its magnitude. */
    [[nodiscard]] Vector3 rotate(Vector3 vector) const noexcept;
    /** @brief Shortest-arc interpolation, fraction in [0, 1]. */
    [[nodiscard]] Quaternion slerp(const Quaternion& other, double fraction) const;

  private:
    double w_;
    double x_;
    double y_;
    double z_;
};
} // namespace mathforge
