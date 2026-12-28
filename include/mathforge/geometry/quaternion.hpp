#pragma once
#include "mathforge/geometry/vector3.hpp"

namespace mathforge {
/** @brief Active unit quaternion, scalar-first WXYZ. */
class Quaternion {
  public:
    /** @brief Normalize components; reject zero or nonfinite norm.
     * @param w Scalar component.
     * @param x X component.
     * @param y Y component.
     * @param z Z component.
     */
    Quaternion(double w = 1.0, double x = 0.0, double y = 0.0, double z = 0.0);
    /** @brief Scalar component.
     * @return Scalar component.
     */
    [[nodiscard]] double w() const noexcept { return w_; }
    /** @brief X component.
     * @return X component.
     */
    [[nodiscard]] double x() const noexcept { return x_; }
    /** @brief Y component.
     * @return Y component.
     */
    [[nodiscard]] double y() const noexcept { return y_; }
    /** @brief Z component.
     * @return Z component.
     */
    [[nodiscard]] double z() const noexcept { return z_; }
    /** @brief Active ZYX rotation from roll, pitch and yaw in radians.
     * @param roll_rad Roll in radians.
     * @param pitch_rad Pitch in radians.
     * @param yaw_rad Yaw in radians.
     * @return Unit rotation.
     */
    [[nodiscard]] static Quaternion from_euler(double roll_rad, double pitch_rad, double yaw_rad);
    /** @brief Roll, pitch and yaw in radians; roll is zero at gimbal lock.
     * @return Roll, pitch and yaw as x, y and z.
     */
    [[nodiscard]] Vector3 to_euler() const;
    /** @brief Inverse rotation.
     * @return Conjugate unit quaternion.
     */
    [[nodiscard]] Quaternion conjugate() const;
    /** @brief Apply other, then this rotation.
     * @param other Rotation applied first.
     * @return Composed rotation.
     */
    [[nodiscard]] Quaternion compose(const Quaternion& other) const;
    /** @brief Rotate a vector without normalizing its magnitude.
     * @param vector Input Cartesian vector.
     * @return Rotated vector.
     */
    [[nodiscard]] Vector3 rotate(Vector3 vector) const noexcept;
    /** @brief Shortest-arc interpolation, fraction in [0, 1].
     * @param other Final rotation.
     * @param fraction Interpolation fraction.
     * @return Interpolated unit rotation.
     */
    [[nodiscard]] Quaternion slerp(const Quaternion& other, double fraction) const;

  private:
    double w_;
    double x_;
    double y_;
    double z_;
};
} // namespace mathforge
