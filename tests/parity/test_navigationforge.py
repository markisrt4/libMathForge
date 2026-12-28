"""Opt-in comparison against an independently installed legacy NavigationForge."""
import math

import pytest

import mathforge as mf

pytest.importorskip("navigationforge")
from navigationforge import angular_motion, geospatial, reference_frames
from navigationforge.kinematics import Vector3
from navigationforge.orientation import Quaternion


@pytest.mark.parametrize("lat,lon,bearing,length", [
    (0.0, 0.0, 1.2, 100.0),
    (math.radians(79), math.radians(179.9), 1.5, 50000.0),
    (-1.1, -3.13, -1.4, 20000.0),
])
def test_spherical(lat: float, lon: float, bearing: float, length: float) -> None:
    old = geospatial.GeoPoint(lat, lon)
    new = mf.GeodeticPoint(lat, lon)
    expected = geospatial.destination(old, bearing, length)
    actual = mf.destination(new, bearing, length, mf.mean_earth)
    assert actual.latitude_rad == pytest.approx(expected.latitude_rad, abs=1e-12, rel=0)
    assert actual.longitude_rad == pytest.approx(expected.longitude_rad, abs=1e-12, rel=0)
    assert mf.distance_m(new, actual, mf.mean_earth) == pytest.approx(
        geospatial.distance_m(old, expected), abs=1e-6, rel=0)
    assert mf.initial_bearing_rad(new, actual) == pytest.approx(
        geospatial.initial_bearing_rad(old, expected), abs=1e-9, rel=0)
    midpoint = mf.interpolate_great_circle(new, actual, 0.5, mf.mean_earth)
    legacy = geospatial.interpolate_position(old, expected, 0.5)
    assert midpoint.latitude_rad == pytest.approx(legacy.latitude_rad, abs=1e-12, rel=0)
    assert midpoint.longitude_rad == pytest.approx(legacy.longitude_rad, abs=1e-12, rel=0)


@pytest.mark.parametrize("lat,lon,height", [(0.0, 0.0, 0.0), (1.2, -2.3, 1234.0),
                                           (math.pi / 2, 0.0, 100.0)])
def test_wgs84(lat: float, lon: float, height: float) -> None:
    old = geospatial.GeoPoint(lat, lon, height, geospatial.AltitudeReference.ELLIPSOID)
    new = mf.GeodeticPoint(lat, lon, height, mf.AltitudeReference.ELLIPSOID)
    expected = reference_frames.geodetic_to_ecef(old)
    actual = mf.geodetic_to_ecef(new)
    assert (actual.x, actual.y, actual.z) == pytest.approx(
        (expected.x, expected.y, expected.z), abs=1e-6, rel=0)
    legacy = reference_frames.ecef_to_geodetic(expected)
    result = mf.ecef_to_geodetic(actual)
    assert result.latitude_rad == pytest.approx(legacy.latitude_rad, abs=1e-12, rel=0)
    assert result.longitude_rad == pytest.approx(legacy.longitude_rad, abs=1e-12, rel=0)
    assert result.altitude_m == pytest.approx(legacy.altitude_m, abs=1e-6, rel=0)


def test_angular_motion() -> None:
    old = Quaternion.from_euler(0.2, -0.3, 0.4)
    new = mf.Quaternion.from_euler(0.2, -0.3, 0.4)
    rate = (0.1, -0.2, 0.3)
    acceleration = (0.01, 0.03, -0.02)
    expected = angular_motion.integrate_orientation(old, Vector3(*rate), 2.3,
                                                     Vector3(*acceleration))
    actual = mf.integrate_orientation(new, mf.Vector3(*rate), 2.3,
                                      mf.Vector3(*acceleration))
    assert (actual.w, actual.x, actual.y, actual.z) == pytest.approx(
        (expected.w, expected.x, expected.y, expected.z), abs=1e-12, rel=0)


def test_quaternion() -> None:
    old = Quaternion.from_euler(0.2, -0.3, 3.12)
    new = mf.Quaternion.from_euler(0.2, -0.3, 3.12)
    old_end = Quaternion.from_euler(-0.1, 0.4, -3.12)
    new_end = mf.Quaternion.from_euler(-0.1, 0.4, -3.12)
    for fraction in (0.0, 0.25, 0.5, 1.0):
        expected = old.slerp(old_end, fraction)
        actual = new.slerp(new_end, fraction)
        assert (actual.w, actual.x, actual.y, actual.z) == pytest.approx(
            (expected.w, expected.x, expected.y, expected.z), abs=1e-12, rel=0)
        assert (actual.to_euler().x, actual.to_euler().y, actual.to_euler().z) == pytest.approx(
            expected.to_euler(), abs=1e-12, rel=0)


def test_covariance() -> None:
    from navigationforge import uncertainty

    values = (4.0, 9.0, 16.0, 1.0, 0.2, -0.3)
    old = uncertainty.Covariance3(*values)
    new = mf.Covariance3(*values)
    expected = old.rotate(Quaternion.from_euler(0.2, -0.3, 0.4))
    actual = new.rotate(mf.Quaternion.from_euler(0.2, -0.3, 0.4))
    for field in ("xx", "yy", "zz", "xy", "xz", "yz"):
        assert getattr(actual, field) == pytest.approx(getattr(expected, field), abs=1e-12, rel=0)
    expected = uncertainty.propagate_position(old, old, 2.3, old)
    actual = mf.propagate_position(new, new, 2.3, new)
    for field in ("xx", "yy", "zz", "xy", "xz", "yz"):
        assert getattr(actual, field) == pytest.approx(getattr(expected, field), abs=1e-10, rel=0)


@pytest.mark.parametrize("lat,lon", [(0.0, 0.0), (math.pi / 2 - 1e-6, math.pi - 1e-6)])
def test_bounds(lat: float, lon: float) -> None:
    from navigationforge.geographic_bounds import GeographicBounds

    expected = GeographicBounds.local(geospatial.GeoPoint(lat, lon), 1000)
    actual = mf.local_bounds(mf.GeodeticPoint(lat, lon), 1000, mf.mean_earth)
    for field in ("south_rad", "west_rad", "north_rad", "east_rad"):
        assert getattr(actual, field) == pytest.approx(getattr(expected, field), abs=1e-12, rel=0)
