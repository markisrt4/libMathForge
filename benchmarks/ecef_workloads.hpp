#pragma once

#include "mathforge/geodesy/reference_frames.hpp"
#include <cmath>
#include <iterator>

namespace mathforge::bench {

struct CoordinatePair {
    GeodeticPoint geodetic;
    Vector3 ecef;
};

// Fixed WGS84 references from the reduced-latitude construction in docs/benchmarks.md.
// Neither timed direction uses the other direction to generate its inputs.
inline constexpr CoordinatePair coordinates[] = {
    {{0.65, -1.2, 1234, AltitudeReference::Ellipsoid},
     {1842498.5797012353, -4739185.710543971, 3839577.5055012894}},
    {{0, 0, 0, AltitudeReference::Ellipsoid},
     {6378137.0, 0.0, 0.0}},
    {{1.5707963267948966, 0, 150, AltitudeReference::Ellipsoid},
     {0, 0, 6356902.314245179}},
    {{-0.4, 2.1, -430, AltitudeReference::Ellipsoid},
     {-2967102.394876664, 5073289.772323549, -2468222.0790650365}},
    {{-1.1, -2.8, 35786000, AltitudeReference::Ellipsoid},
     {-18027738.98247999, -6409399.005492456, -37554007.30838667}},
    {{0, 1.5707963267948966, 400000, AltitudeReference::Ellipsoid},
     {0, 6778137.0, 0.0}},
    {{-1.5707963267948966, 0, -20, AltitudeReference::Ellipsoid},
     {0, 0, -6356732.314245179}},
    {{1.56, 3.14, 42, AltitudeReference::Ellipsoid},
     {-69091.100583087, 110.03828240546147, 6356421.345172345}},
    {{-0.75, -0.5, 8850, AltitudeReference::Ellipsoid},
     {4107579.7132599107, -2243981.0245857323, -4331245.361514536}},
    {{0.01, -3.14, -100, AltitudeReference::Ellipsoid},
     {-6377712.146827376, -10157.49473362893, 63352.35859318926}},
    {{1.2, -2.3, 1234, AltitudeReference::Ellipsoid},
     {-1544670.4549637127, -1728816.2451790562, 5923272.038882576}},
    {{-1.56, 1.7, 15000, AltitudeReference::Ellipsoid},
     {-8922.826085925593, 68675.44234295693, -6371378.473423544}},
    {{0.88, 0.73, 20200000, AltitudeReference::Ellipsoid},
     {12625039.03091135, 11298368.736175157, 20461632.910655018}},
    {{-0.22, -1.9, 0, AltitudeReference::Ellipsoid},
     {-2012606.8960978927, -5891096.643591489, -1382800.9823682872}},
    {{0.51, 2.9, -15, AltitudeReference::Ellipsoid},
     {-5409126.966442303, 1332838.0612106028, 3095280.0786159947}},
    {{-0.92, 0.4, 380000, AltitudeReference::Ellipsoid},
     {3778586.8103433605, 1597560.8798266335, -5353527.799699055}},
};

inline const CoordinatePair& coordinate_at(std::size_t i) {
    return coordinates[i % std::size(coordinates)];
}

inline Vector3 forward(const CoordinatePair& pair) { return geodetic_to_ecef(pair.geodetic); }
inline GeodeticPoint inverse(const CoordinatePair& pair) { return ecef_to_geodetic(pair.ecef); }

inline double checksum(const GeodeticPoint& point) {
    return point.latitude_rad + point.longitude_rad + point.altitude_m.value();
}

inline bool coordinate_parity(bool (*near)(double, double)) {
    const auto meters = [](double actual, double expected) {
        return std::abs(actual - expected) <= 1e-6;
    };
    for (const auto& pair : coordinates) {
        const auto v = forward(pair);
        const auto p = inverse(pair);
        if (!meters(v.x, pair.ecef.x) || !meters(v.y, pair.ecef.y) || !meters(v.z, pair.ecef.z) ||
            !near(p.latitude_rad, pair.geodetic.latitude_rad) ||
            !near(p.longitude_rad, pair.geodetic.longitude_rad) ||
            p.altitude_reference != AltitudeReference::Ellipsoid || !p.altitude_m ||
            !meters(*p.altitude_m, *pair.geodetic.altitude_m)) {
            return false;
        }
    }
    return true;
}

} // namespace mathforge::bench
