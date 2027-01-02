"""Public native bindings, including positional constructors and exception mapping."""
import math

import pytest

import mathforge as mf


def test_mercator() -> None:
    sphere = mf.Sphere(2.0)
    assert mf.GeodeticPoint(0, math.pi).longitude_rad == -math.pi
    point = mf.GeodeticPoint.unwrapped(math.pi / 4, math.pi)
    meters = mf.forward_mercator(point, sphere)
    uv = mf.meters_to_normalized(meters, sphere)
    assert mf.normalized_to_meters(uv, sphere).y_m == pytest.approx(meters.y_m)
    assert meters.x_m == 2 * math.pi
    assert meters.y_m == pytest.approx(2 * math.asinh(1))
    assert mf.inverse_mercator(meters, sphere).latitude_rad == pytest.approx(point.latitude_rad)
    assert mf.inverse_mercator(mf.MercatorMeters(0, 0), sphere).longitude_rad == 0
    assert mf.web_mercator(mf.GeodeticPoint(math.pi / 2, 0)).v == 0
    assert mf.normalized_mercator(point).u == 1
    buffered = mf.inverse_normalized_mercator(mf.NormalizedMercator(1.25, -0.25))
    assert buffered.longitude_rad == pytest.approx(1.5 * math.pi)
    limit = mf.clip_web_mercator_latitude(math.pi / 2)
    assert mf.inverse_mercator_ordinate(math.pi) == limit
    with pytest.raises(ValueError):
        mf.mercator_ordinate(math.pi / 2)


def test_geometry_and_angles() -> None:
    sphere = mf.Sphere(1)
    p = mf.GeodeticPoint(0, math.pi)
    bounds = mf.spherical_cap_bounds(p, 0.25, sphere)
    assert mf.bounds_contain(bounds, mf.GeodeticPoint(0, -math.pi))
    assert mf.bounds_intersect(bounds, mf.GeographicBounds(-1, 3, 1, -3))
    a = mf.GeodeticPoint(0, 3)
    b = mf.GeodeticPoint(0, -3)
    assert mf.segment_distance_m(p, a, b, sphere) == pytest.approx(0)
    assert mf.remainder_angle(math.pi) == math.pi
    assert mf.remainder_delta(0, -math.pi) == -math.pi
    assert mf.interpolate_remainder(0, math.pi, 0.5) == math.pi / 2


def test_descriptive() -> None:
    summary = mf.summarize([3, 1, 2, 4])
    assert (summary.count, summary.minimum, summary.maximum, summary.mean) == (4, 1, 4, 2.5)
    assert (summary.p50, summary.p95, summary.p99) == (2, 4, 4)
    assert mf.nearest_rank((1, 2), 0.5) == 1
    with pytest.raises(ValueError):
        mf.summarize([math.inf])
    with pytest.raises(ValueError):
        mf.nearest_rank([], 0.5)


def test_statistics_wheel_scan_tail() -> None:
    samples = [float(i) for i in range(1, 258)]
    assert mf.summarize(samples).mean == 129
    assert mf.nearest_rank(samples, 0.5) == 129
    for index in (0, 127, 256):
        invalid = samples.copy()
        invalid[index] = math.nan
        with pytest.raises(ValueError):
            mf.summarize(invalid)
        with pytest.raises(ValueError):
            mf.nearest_rank(invalid, 0.5)
