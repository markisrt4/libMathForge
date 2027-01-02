"""Regression checks for the installed native Python interface."""
import math
import tomllib
from importlib.metadata import version
from pathlib import Path

import pytest

import mathforge as mf


def test_core() -> None:
    project = Path(__file__).resolve().parents[2] / "pyproject.toml"
    expected = tomllib.loads(project.read_text())["project"]["version"]
    assert mf.__version__ == version("mathforge") == expected
    assert mf.wrap_signed(math.pi) == -math.pi
    assert mf.interpolate_linear(2, 4, 0.5) == 3
    with pytest.raises(ValueError):
        mf.wrap_signed(math.inf)


def test_geometry() -> None:
    q = mf.Quaternion.from_euler(0, 0, math.pi / 2)
    v = q.rotate(mf.Vector3(2, 0, 0))
    assert v.x == pytest.approx(0, abs=1e-12)
    assert v.y == pytest.approx(2, abs=1e-12)
    assert q.conjugate().rotate(v).x == pytest.approx(2, abs=1e-12)
    with pytest.raises(ValueError):
        mf.Quaternion(0, 0, 0, 0)


def test_geodesy() -> None:
    a = mf.GeodeticPoint(0, 0)
    b = mf.destination(a, math.pi / 2, 100, mf.equatorial_earth)
    assert mf.distance_m(a, b, mf.equatorial_earth) == pytest.approx(100, abs=1e-6)
    p = mf.GeodeticPoint(1.2, -2.3, 1234, mf.AltitudeReference.ELLIPSOID)
    result = mf.ecef_to_geodetic(mf.geodetic_to_ecef(p))
    assert result.latitude_rad == pytest.approx(p.latitude_rad, abs=1e-12)
    assert result.longitude_rad == pytest.approx(p.longitude_rad, abs=1e-12)
    assert result.altitude_m == pytest.approx(1234, abs=1e-6)
    assert mf.wrap_longitude_inclusive(math.pi) == math.pi


def test_frames() -> None:
    origin = mf.GeodeticPoint(0.8, -1.2)
    v = mf.Vector3(3, 4, 5)
    q = mf.Quaternion.from_euler(0.2, 0.3, 0.4)
    ecef = mf.transform_vector(v, mf.ReferenceFrame.BODY, mf.ReferenceFrame.ECEF, origin, q)
    back = mf.transform_vector(ecef, mf.ReferenceFrame.ECEF, mf.ReferenceFrame.BODY, origin, q)
    assert back.x == pytest.approx(v.x, abs=1e-12)
    assert back.y == pytest.approx(v.y, abs=1e-12)
    assert back.z == pytest.approx(v.z, abs=1e-12)


def test_kinematics() -> None:
    q = mf.integrate_orientation(mf.Quaternion(), mf.Vector3(0, 0, 0.2), 2,
                                 mf.Vector3(0, 0, 0.3))
    assert q.to_euler().z == pytest.approx(1, abs=1e-12)
    with pytest.raises(ValueError):
        mf.integrate_orientation(q, mf.Vector3(), 61)


def test_statistics() -> None:
    p = mf.Covariance3(1, 2, 3)
    v = mf.Covariance3(4, 5, 6)
    a = mf.Covariance3(7, 8, 9)
    assert mf.propagate_position(p, v, 2, a).xx == 45
    assert mf.propagate_position(p, v, 2).xx == 17
    with pytest.raises(ValueError):
        mf.Covariance3(1, 1, 1, 2)
