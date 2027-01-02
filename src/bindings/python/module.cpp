#include "mathforge/core/angles.hpp"
#include "mathforge/core/constants.hpp"
#include "mathforge/core/interpolation.hpp"
#include "mathforge/core/version.hpp"
#include "mathforge/geodesy/bounds.hpp"
#include "mathforge/geodesy/mercator.hpp"
#include "mathforge/geodesy/reference_frames.hpp"
#include "mathforge/geodesy/segment.hpp"
#include "mathforge/geodesy/spherical.hpp"
#include "mathforge/kinematics/angular_motion.hpp"
#include "mathforge/statistics/descriptive.hpp"
#include "mathforge/statistics/uncertainty.hpp"
#include "mathforge/dsp/phase.hpp"
#include <pybind11/numpy.h>
#include <cstdint>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include <vector>

namespace py = pybind11;
using namespace mathforge;

template<class T>
void bind_phase(py::module_& m, const char* name) {
    using State = PhaseDiscriminator<T>;
    py::class_<State>(m, name)
        .def(py::init<>())
        .def("reset", &State::reset)
        .def("process", [](State& state,
                          py::array_t<std::complex<T>, py::array::c_style> input,
                          T scale) {
            if (input.ndim() != 1) throw py::value_error("expected one-dimensional IQ");
            if (reinterpret_cast<std::uintptr_t>(input.data()) % alignof(std::complex<T>) != 0)
                throw py::value_error("unaligned IQ input");
            py::array_t<T> output(input.size());
            state.process({input.data(), static_cast<std::size_t>(input.size())},
                          {output.mutable_data(), static_cast<std::size_t>(output.size())}, scale);
            return output;
        }, py::arg("input").noconvert(), py::arg("scale") = T{1});
}

PYBIND11_MODULE(_native, m) {
    bind_phase<float>(m, "PhaseDiscriminatorF32");
    bind_phase<double>(m, "PhaseDiscriminatorF64");
    m.doc() = "Native MathForge mathematical primitives";
    m.attr("__version__") = std::string(version());
    m.attr("pi") = pi;
    m.attr("two_pi") = two_pi;
    m.attr("half_pi") = half_pi;
    m.def("degrees_to_radians", &degrees_to_radians);
    m.def("radians_to_degrees", &radians_to_degrees);
    m.def("wrap_signed", &wrap_signed);
    m.def("wrap_positive", &wrap_positive);
    m.def("shortest_angular_delta", &shortest_angular_delta);
    m.def("interpolate_angle", &interpolate_angle);
    m.def("interpolate_linear", &interpolate_linear);
    m.def("interpolate_clamped", &interpolate_clamped);
    m.def("exponential_response", &exponential_response);

    py::class_<Vector3>(m, "Vector3")
        .def(py::init<double, double, double>(), py::arg("x") = 0, py::arg("y") = 0,
             py::arg("z") = 0)
        .def_readonly("x", &Vector3::x)
        .def_readonly("y", &Vector3::y)
        .def_readonly("z", &Vector3::z)
        .def("finite", &Vector3::finite)
        .def("magnitude", &Vector3::magnitude)
        .def("normalized", &Vector3::normalized)
        .def("dot", &Vector3::dot)
        .def("cross", &Vector3::cross)
        .def("__add__", &Vector3::operator+, py::is_operator())
        .def("__sub__", &Vector3::operator-, py::is_operator())
        .def("__mul__", &Vector3::operator*, py::is_operator());
    m.def("interpolate_vector", &interpolate_vector);
    py::class_<Quaternion>(m, "Quaternion")
        .def(py::init<double, double, double, double>(), py::arg("w") = 1, py::arg("x") = 0,
             py::arg("y") = 0, py::arg("z") = 0)
        .def_property_readonly("w", &Quaternion::w)
        .def_property_readonly("x", &Quaternion::x)
        .def_property_readonly("y", &Quaternion::y)
        .def_property_readonly("z", &Quaternion::z)
        .def_static("from_euler", &Quaternion::from_euler, py::arg("roll_rad"),
                    py::arg("pitch_rad"), py::arg("yaw_rad"))
        .def("to_euler", &Quaternion::to_euler)
        .def("conjugate", &Quaternion::conjugate)
        .def("compose", &Quaternion::compose)
        .def("rotate", &Quaternion::rotate)
        .def("slerp", &Quaternion::slerp);
    py::enum_<AltitudeReference>(m, "AltitudeReference")
        .value("ELLIPSOID", AltitudeReference::Ellipsoid)
        .value("MEAN_SEA_LEVEL", AltitudeReference::MeanSeaLevel)
        .value("PRESSURE", AltitudeReference::Pressure)
        .value("UNKNOWN", AltitudeReference::Unknown);
    py::class_<GeodeticPoint>(m, "GeodeticPoint")
        .def(py::init([](double lat, double lon, std::optional<double> alt, AltitudeReference ref) {
                 return normalized_geodetic({lat, lon, alt, ref});
             }),
             py::arg("latitude_rad"), py::arg("longitude_rad"), py::arg("altitude_m") = py::none(),
             py::arg("altitude_reference") = AltitudeReference::Unknown)
        .def_static(
            "unwrapped",
            [](double latitude_rad, double longitude_rad) {
                auto point = normalized_geodetic({latitude_rad, longitude_rad});
                point.longitude_rad = longitude_rad;
                return point;
            },
            "Create a validated horizontal point retaining the supplied longitude in radians.")
        .def_readonly("latitude_rad", &GeodeticPoint::latitude_rad)
        .def_readonly("longitude_rad", &GeodeticPoint::longitude_rad)
        .def_readonly("altitude_m", &GeodeticPoint::altitude_m)
        .def_readonly("altitude_reference", &GeodeticPoint::altitude_reference);
    py::class_<Sphere>(m, "Sphere")
        .def(py::init<double>(), py::arg("radius_m"))
        .def_readonly("radius_m", &Sphere::radius_m);
    m.attr("mean_earth") = py::cast(mean_earth);
    m.attr("equatorial_earth") = py::cast(equatorial_earth);
    m.attr("wgs84_a_m") = wgs84_a_m;
    m.attr("wgs84_e2") = wgs84_e2;
    m.def("normalized_geodetic", &normalized_geodetic);
    m.def("distance_m", &distance_m);
    m.def("initial_bearing_rad", &initial_bearing_rad);
    m.def("destination", &destination);
    m.def("interpolate_great_circle", &interpolate_great_circle);
    m.def("interpolate_geographic_linear", &interpolate_geographic_linear);
    py::class_<GeographicBounds>(m, "GeographicBounds")
        .def(py::init<double, double, double, double>())
        .def_readonly("south_rad", &GeographicBounds::south_rad)
        .def_readonly("west_rad", &GeographicBounds::west_rad)
        .def_readonly("north_rad", &GeographicBounds::north_rad)
        .def_readonly("east_rad", &GeographicBounds::east_rad);
    m.def("local_bounds", &local_bounds);
    m.def("wrap_longitude_inclusive", &wrap_longitude_inclusive);
    py::enum_<ReferenceFrame>(m, "ReferenceFrame")
        .value("ECEF", ReferenceFrame::Ecef)
        .value("ENU", ReferenceFrame::Enu)
        .value("NED", ReferenceFrame::Ned)
        .value("BODY", ReferenceFrame::Body);
    m.def("geodetic_to_ecef", &geodetic_to_ecef);
    m.def("ecef_to_geodetic", &ecef_to_geodetic);
    m.def("ecef_vector_to_enu", &ecef_vector_to_enu);
    m.def("enu_vector_to_ecef", &enu_vector_to_ecef);
    m.def("enu_to_ned", &enu_to_ned);
    m.def("transform_vector", &transform_vector, py::arg("vector"), py::arg("source"),
          py::arg("target"), py::arg("origin"), py::arg("orientation") = py::none(),
          py::arg("orientation_frame") = ReferenceFrame::Ned);
    m.def("integrate_orientation", &integrate_orientation, py::arg("orientation"), py::arg("rate"),
          py::arg("dt_s"), py::arg("acceleration") = py::none());
    py::class_<Covariance3>(m, "Covariance3")
        .def(py::init<double, double, double, double, double, double>(), py::arg("xx") = 0,
             py::arg("yy") = 0, py::arg("zz") = 0, py::arg("xy") = 0, py::arg("xz") = 0,
             py::arg("yz") = 0)
        .def_property_readonly("xx", &Covariance3::xx)
        .def_property_readonly("yy", &Covariance3::yy)
        .def_property_readonly("zz", &Covariance3::zz)
        .def_property_readonly("xy", &Covariance3::xy)
        .def_property_readonly("xz", &Covariance3::xz)
        .def_property_readonly("yz", &Covariance3::yz)
        .def("apply", &Covariance3::apply)
        .def("rotate", &Covariance3::rotate);
    m.def("propagate_position", &propagate_position, py::arg("position"), py::arg("velocity"),
          py::arg("dt_s"), py::arg("acceleration") = py::none());
    py::class_<NormalizedMercator>(m, "NormalizedMercator")
        .def(py::init<double, double>())
        .def_readonly("u", &NormalizedMercator::u)
        .def_readonly("v", &NormalizedMercator::v);
    py::class_<MercatorMeters>(m, "MercatorMeters")
        .def(py::init<double, double>())
        .def_readonly("x_m", &MercatorMeters::x_m)
        .def_readonly("y_m", &MercatorMeters::y_m);
    py::class_<DescriptiveSummary>(m, "DescriptiveSummary")
        .def_readonly("count", &DescriptiveSummary::count)
        .def_readonly("minimum", &DescriptiveSummary::minimum)
        .def_readonly("maximum", &DescriptiveSummary::maximum)
        .def_readonly("mean", &DescriptiveSummary::mean)
        .def_readonly("p50", &DescriptiveSummary::p50)
        .def_readonly("p95", &DescriptiveSummary::p95)
        .def_readonly("p99", &DescriptiveSummary::p99);
    m.def("remainder_angle", &remainder_angle);
    m.def("remainder_delta", &remainder_delta);
    m.def("interpolate_remainder", &interpolate_remainder);
    m.def("mercator_ordinate", &mercator_ordinate);
    m.def("inverse_mercator_ordinate", &inverse_mercator_ordinate);
    m.def("clip_web_mercator_latitude", &clip_web_mercator_latitude);
    m.def("normalized_mercator", &normalized_mercator);
    m.def("web_mercator", &web_mercator);
    m.def("inverse_normalized_mercator", &inverse_normalized_mercator);
    m.def("normalized_to_meters", &normalized_to_meters);
    m.def("meters_to_normalized", &meters_to_normalized);
    m.def("forward_mercator", &forward_mercator);
    m.def("inverse_mercator", &inverse_mercator);
    m.def("segment_distance_m", &segment_distance_m);
    m.def("spherical_cap_bounds", &spherical_cap_bounds);
    m.def("bounds_contain", &bounds_contain);
    m.def("bounds_intersect", &bounds_intersect);
    m.def("nearest_rank", [](const std::vector<double>& samples, double probability) {
        return nearest_rank(samples, probability);
    });
    m.def("summarize", [](const std::vector<double>& samples) { return summarize(samples); });
}
