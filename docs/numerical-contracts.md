# Numerical contracts
Preserve NavigationForge scalar-first active quaternions, ZYX Euler rotations and shortest-arc SLERP. Preserve distinct mean Earth (6371008.8 m) and equatorial sphere (6378137 m) models, WGS84 ellipsoidal transforms, explicit longitude wrapping and both geographic interpolation methods. Preserve downstream coordinate ordering through adapters. SI units and double precision are the default. Existing regression tolerances must not be relaxed. Camera and observation policies stay downstream.

## Spherical Mercator

Include `mathforge/geodesy/mercator.hpp`. Coordinates use latitude then longitude
in radians. Projection uses the horizontal components only. Inverses return no
altitude and preserve unwrapped longitude. Nonfinite horizontal inputs and
unrepresentable results raise `std::invalid_argument` (Python `ValueError`).
Use `GeodeticPoint.unwrapped(lat, lon)` in Python to retain +π or multiple turns.
The ordinary Python constructor continues to normalize longitude to [−π, π).

- `mercator_ordinate` computes y = asinh(tan(latitude)) on the open interval
  (−π/2, π/2). `inverse_mercator_ordinate` computes atan(sinh(y)). Extreme
  northings can round to a pole, which has no finite forward projection.
- `forward_mercator` returns east and north in meters, (R longitude, R y).
  Supply the same finite positive Sphere to `inverse_mercator`.
- `normalized_mercator` returns ((longitude/π + 1)/2, (1 − y/π)/2).
  `inverse_normalized_mercator` accepts coordinates outside the nominal square.
- `normalized_to_meters` and `meters_to_normalized` apply the affine change of
  origin and scale directly, preserving buffered coordinates beyond the poles'
  representable inverse latitude range.
- `clip_web_mercator_latitude` accepts both poles and clamps at ±atan(sinh(π)).
  `web_mercator` applies this limit and maps the limits exactly to v = 0 and 1.
  Neither method selects a zoom, tile, pixel scale or longitude wrap.

## Spherical geometry

Use `geodesy/segment.hpp` and `geodesy/bounds.hpp` under `mathforge/`.
Supply a finite positive sphere radius in meters. Distance ignores altitude
after coordinate validation. A perpendicular contributes only when it lies on
the minor arc. Endpoint tangent magnitudes at or below eight double epsilons
use the nearer endpoint because a vanishing arc or ambiguous antipodal plane
does not determine a stable perpendicular. Nearly antipodal arcs above this
cutoff remain sensitive to endpoint rounding.

For `spherical_cap_bounds`, d = radius_m / sphere.radius_m. A cap touching
either pole spans [−π, π]. Otherwise its longitude half-width is
asin(sin(d)/cos(latitude)). Negative or nonfinite radii are rejected.
The existing `local_bounds` remains approximate and clips at the seam.

`bounds_contain` and `bounds_intersect` use closed intervals. West greater than
east wraps across the seam. Equal west and east specify one meridian. Signed
seam endpoints coincide, and all longitudes coincide at each pole. Invalid
latitudes, reversed latitude limits and longitudes outside [−π, π] return false.

## Remainders and statistics

In `core/angles.hpp`, `remainder_angle` uses the nearest integer quotient with
ties to even, so π stays π and 3π becomes −π. `remainder_delta` reduces both
inputs before subtraction to avoid overflow. `interpolate_remainder` reduces
the result again, including at fractions 0 and 1. Inputs must be finite and
fractions must lie in [0,1]. Use the original `wrap_signed` for [−π, π).

In `statistics/descriptive.hpp`, `nearest_rank` uses the first empirical CDF
value at least as large as the requested probability in [0,1]. Zero selects
the minimum. An even-sized median is the lower middle observation.
`summarize` returns count, extrema, compensated arithmetic mean and nearest
ranks at 50%, 95% and 99%. Both APIs sort a private copy. Empty or nonfinite
observations and invalid probabilities raise invalid_argument. Negative values
are valid. Callers own sampling windows, units and domain restrictions.

Compatibility references are libEarthForge 187a793, notably geography/features.cpp,
geography/nearby.cpp, datasets/tile.cpp, datasets/mvt_geometry.cpp,
scene/entities.cpp and benchmarks/frame_times.cpp under src/.
