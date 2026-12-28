#pragma once
#include "mathforge/geometry/quaternion.hpp"

namespace mathforge {
/** @brief Symmetric positive semidefinite covariance in a caller-declared frame. */
class Covariance3 {
  public:
    /** @brief Construct and validate the six independent matrix entries. */
    Covariance3(double xx = 0, double yy = 0, double zz = 0, double xy = 0, double xz = 0,
                double yz = 0);
    /** @brief X variance. */
    [[nodiscard]] double xx() const noexcept { return xx_; }
    /** @brief Y variance. */
    [[nodiscard]] double yy() const noexcept { return yy_; }
    /** @brief Z variance. */
    [[nodiscard]] double zz() const noexcept { return zz_; }
    /** @brief XY covariance. */
    [[nodiscard]] double xy() const noexcept { return xy_; }
    /** @brief XZ covariance. */
    [[nodiscard]] double xz() const noexcept { return xz_; }
    /** @brief YZ covariance. */
    [[nodiscard]] double yz() const noexcept { return yz_; }
    /** @brief Matrix-vector multiplication. */
    [[nodiscard]] Vector3 apply(Vector3 vector) const noexcept;
    /** @brief Rotate covariance by R C R transpose. */
    [[nodiscard]] Covariance3 rotate(const Quaternion& rotation) const;

  private:
    double xx_;
    double yy_;
    double zz_;
    double xy_;
    double xz_;
    double yz_;
};
} // namespace mathforge
