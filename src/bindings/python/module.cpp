#include "mathforge/core/angles.hpp"
#include "mathforge/core/constants.hpp"
#include "mathforge/core/interpolation.hpp"
#include "mathforge/core/version.hpp"
#include "mathforge/geodesy/bounds.hpp"
#include "mathforge/geodesy/reference_frames.hpp"
#include "mathforge/geodesy/spherical.hpp"
#include "mathforge/kinematics/angular_motion.hpp"
#include "mathforge/statistics/uncertainty.hpp"
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

namespace py = pybind11;
using namespace mathforge;

PYBIND11_MODULE(_native, m) {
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
}
