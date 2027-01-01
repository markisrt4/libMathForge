#include "mathforge/geodesy/reference_frames.hpp"
#include "mathforge/core/constants.hpp"
#include "mathforge/geodesy/earth_model.hpp"
#include <cmath>
#include <stdexcept>

namespace mathforge {
Vector3 geodetic_to_ecef(GeodeticPoint point) {
    point = normalized_geodetic(point);
    if (!point.altitude_m || point.altitude_reference != AltitudeReference::Ellipsoid) {
        throw std::invalid_argument("Ellipsoidal altitude is required");
    }
    const double s = std::sin(point.latitude_rad), c = std::cos(point.latitude_rad);
    const double n = wgs84_a_m / std::sqrt(1 - wgs84_e2 * s * s);
    const double h = *point.altitude_m;
    const double radial = (n + h) * c;
    return {radial * std::cos(point.longitude_rad), radial * std::sin(point.longitude_rad),
            (n * (1 - wgs84_e2) + h) * s};
}

GeodeticPoint ecef_to_geodetic(Vector3 vector) {
    const double p = std::hypot(vector.x, vector.y);
    const double b = wgs84_a_m * std::sqrt(1 - wgs84_e2);
    if (!vector.finite()) {
        throw std::invalid_argument("Invalid terrestrial ECEF point");
    }
    const double magnitude = vector.magnitude();
    if (!std::isfinite(magnitude) || magnitude < b / 2) {
        throw std::invalid_argument("Invalid terrestrial ECEF point");
    }
    if (p < 1e-8) {
        return {std::copysign(half_pi, vector.z), 0.0, std::abs(vector.z) - b,
                AltitudeReference::Ellipsoid};
    }
    double lat = std::atan2(vector.z, p * (1 - wgs84_e2));
    for (int i = 0; i < 20; ++i) {
        const double s = std::sin(lat);
        const double n = wgs84_a_m / std::sqrt(1 - wgs84_e2 * s * s);
        const double next = std::atan2(vector.z + wgs84_e2 * n * s, p);
        if (std::abs(next - lat) < 1e-13) {
            lat = next;
            const double slat = std::sin(lat);
            const double h = p * std::cos(lat) + vector.z * slat -
                             wgs84_a_m * std::sqrt(1 - wgs84_e2 * slat * slat);
            return normalized_geodetic(
                {lat, std::atan2(vector.y, vector.x), h, AltitudeReference::Ellipsoid});
        }
        lat = next;
    }
    throw std::invalid_argument("Geodetic conversion did not converge");
}

Vector3 ecef_vector_to_enu(Vector3 v, GeodeticPoint origin) {
    origin = normalized_geodetic(origin);
    const double s = std::sin(origin.latitude_rad), c = std::cos(origin.latitude_rad);
    const double t = std::sin(origin.longitude_rad), u = std::cos(origin.longitude_rad);
    return {-t * v.x + u * v.y, -s * u * v.x - s * t * v.y + c * v.z,
            c * u * v.x + c * t * v.y + s * v.z};
}

Vector3 enu_vector_to_ecef(Vector3 v, GeodeticPoint origin) {
    origin = normalized_geodetic(origin);
    const double s = std::sin(origin.latitude_rad), c = std::cos(origin.latitude_rad);
    const double t = std::sin(origin.longitude_rad), u = std::cos(origin.longitude_rad);
    return {-t * v.x - s * u * v.y + c * u * v.z, u * v.x - s * t * v.y + c * t * v.z,
            c * v.y + s * v.z};
}

Vector3 enu_to_ned(Vector3 vector) noexcept { return {vector.y, vector.x, -vector.z}; }

Vector3 transform_vector(Vector3 vector, ReferenceFrame source, ReferenceFrame target,
                         GeodeticPoint origin, const Quaternion* orientation,
                         ReferenceFrame orientation_frame) {
    if (source == target) {
        return vector;
    }
    if (orientation_frame == ReferenceFrame::Body) {
        throw std::invalid_argument("Invalid orientation frame");
    }
    if (source == ReferenceFrame::Body) {
        if (!orientation) {
            throw std::invalid_argument("Body orientation is required");
        }
        vector = orientation->rotate(vector);
        source = orientation_frame;
    }
    if (target == ReferenceFrame::Body) {
        if (!orientation) {
            throw std::invalid_argument("Body orientation is required");
        }
        return orientation->conjugate().rotate(
            transform_vector(vector, source, orientation_frame, origin));
    }
    if (source == target) {
        return vector;
    }
    if (source == ReferenceFrame::Ecef) {
        vector = ecef_vector_to_enu(vector, origin);
    } else if (source == ReferenceFrame::Ned) {
        vector = enu_to_ned(vector);
    }
    if (target == ReferenceFrame::Ecef) {
        return enu_vector_to_ecef(vector, origin);
    }
    if (target == ReferenceFrame::Ned) {
        return enu_to_ned(vector);
    }
    return vector;
}
} // namespace mathforge
