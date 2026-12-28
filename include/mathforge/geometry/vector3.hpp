#pragma once
#include "mathforge/core/interpolation.hpp"
#include <cmath>
#include <stdexcept>

namespace mathforge {
/** @brief Cartesian vector with caller-defined consistent units. */
struct Vector3 {
    double x{};
    double y{};
    double z{};
    /** @brief Check all components for finiteness. */
    [[nodiscard]] bool finite() const noexcept {
        return std::isfinite(x) && std::isfinite(y) && std::isfinite(z);
    }
    /** @brief Euclidean magnitude. */
    [[nodiscard]] double magnitude() const noexcept { return std::hypot(x, y, z); }
    /** @brief Unit vector; reject zero or nonfinite magnitude. */
    [[nodiscard]] Vector3 normalized() const {
        const double n = magnitude();
        if (!finite() || !std::isfinite(n) || n == 0.0) {
            throw std::invalid_argument("Invalid vector norm");
        }
        return {x / n, y / n, z / n};
    }
    /** @brief Vector addition. */
    [[nodiscard]] Vector3 operator+(Vector3 other) const noexcept {
        return {x + other.x, y + other.y, z + other.z};
    }
    /** @brief Vector subtraction. */
    [[nodiscard]] Vector3 operator-(Vector3 other) const noexcept {
        return {x - other.x, y - other.y, z - other.z};
    }
    /** @brief Scalar multiplication. */
    [[nodiscard]] Vector3 operator*(double scale) const noexcept {
        return {x * scale, y * scale, z * scale};
    }
    /** @brief Inner product. */
    [[nodiscard]] double dot(Vector3 other) const noexcept {
        return x * other.x + y * other.y + z * other.z;
    }
    /** @brief Right-handed cross product. */
    [[nodiscard]] Vector3 cross(Vector3 other) const noexcept {
        return {y * other.z - z * other.y, z * other.x - x * other.z,
                x * other.y - y * other.x};
    }
};
/** @brief Component-wise linear interpolation. */
[[nodiscard]] inline Vector3 interpolate_vector(Vector3 a, Vector3 b, double fraction) {
    return {interpolate_linear(a.x, b.x, fraction), interpolate_linear(a.y, b.y, fraction),
            interpolate_linear(a.z, b.z, fraction)};
}
} // namespace mathforge
