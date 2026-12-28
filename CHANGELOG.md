# Changelog

## 0.1.0 - 2026-12-28

Initial source-first release of libMathForge.

### Native mathematical infrastructure

- C++20 native mathematical library.
- Core angle, interpolation and smoothing primitives.
- Cartesian vectors and unit quaternion rotations.
- Explicit spherical Earth models and geographic interpolation.
- WGS84 geodetic conversions and reference-frame transformations.
- Geographic bounds and antimeridian handling.
- Body-axis angular motion integration.
- Covariance rotation and uncertainty propagation.

### Integration

- Modular CMake targets for Core, Geometry, Geodesy,
  Kinematics and Statistics.
- Aggregate MathForge CMake target.
- Relocatable native SDK with component discovery.
- Optional typed Python bindings backed by native C++.
- No mandatory Python runtime for native consumers.
- No runtime dependency on NavigationForge.

### Qualification

- Linux x86-64: GCC 13.3 and Clang 18.1.3.
- Termux ARM64: Clang 21.1.8.
- 66 native regression test executions passed.
- Six SDK qualification checks passed across both platforms.
- Twelve Python regression test executions passed.
- Twenty-two legacy numerical parity test executions passed.
- Strict mypy, clang-tidy and documentation checks passed.
- Termux typing validation uses the standard mypy parser.

Legacy numerical parity reference:

7973099365f304414bcff12d900c13f079317aaf
(libNavigationForge 0.3.0)

### Outstanding work

- Versioned shared SDK provisioning.
- Prebuilt binary distribution.
- EarthForge and NavigationForge integration.
- Additional Linux ARM64 and embedded SBC qualification.
