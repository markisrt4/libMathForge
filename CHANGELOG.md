# Changelog

## 0.4.0 - 2027-01-01

- Add guarded automatic finite double scan selection. Highway
  NEON_WITHOUT_AES is preferred only for 1,048,576 elements on the
  qualified Android/aarch64 Release build and deployment. Other sizes,
  unknown identities and failed runtime guards retain portable execution.
- Reconcile native and Python deployment evidence using Forge Platform
  0.4.2. Comparative runs record the verified Python distribution version,
  requested implementation and observed execution for explicit candidates.
- Compare scalar and guarded SIMD scans in isolated workers using the same
  dispatch module. Retain full reports and support concise offline summaries.
  The explicit NEON scan measured 1.841542× median native speedup at the
  qualified size. Automatic dispatch verification covered selection and parity.
- Update CMake consumers to request MathForge 0.4. Preserve standalone
  portable builds, public APIs and numerical contracts.

See [release qualification](docs/release-qualification-0.4.0.md) for the
tested revisions, evidence and pending final checks.

## 0.3.1 - 2026-12-31

- Adopt Forge Platform 0.4 CPU SDK profiles while retaining standalone
  portable builds and strict floating-point settings.
- Provision Highway host dependencies on Debian-family Linux and Termux.
- Add isolated persistent benchmark workers and comparative scheduling
  through Forge Platform 0.4.1, with native and round-trip timing,
  parity checks, rejection evidence and offline report validation.
- Add strict comparative regression qualification and independent native
  build comparisons.
- Record 675 accepted comparative measurements across Ubuntu x86-64,
  Android ARM64 and Raspberry Pi 5 ARM64, with zero rejected measurements.
- Measure finite scan improvements of 59.40% with Ubuntu AVX2 and
  37.45% with Android compiler optimization over their portable baselines.
  Android default Highway SVE2_128 improves 18.55%.
- Record Android forced-target NEON throughput of approximately 2.66 times
  default SVE2 throughput in the separate standalone scan benchmark.
  Production target selection remains unchanged.
- Document the observed Ubuntu runtime-dispatch rotation regression
  (13.80% below portable) and benchmark qualification limits.
- Pass all seven Termux profile, SDK and Python qualification gates and
  34 native unit tests at revision 2f3c688. Native documentation warnings
  remain nonblocking.
- Record Pi 5 Highway NEON scan throughput 15.87% below portable,
  with all 18 reported standalone parity records passing.
- Complete all 21 profile, SDK and Python development qualification gates
  across Ubuntu, Termux and Pi 5, with 170 passing native test executions
  and 120 passing static analysis executions. Native documentation warnings
  remain nonblocking. Formal release certification is pending.
- Pi 5 performance measurements used GCC 14.2.0; Clang performance and
  matched pre-migration downstream comparisons remain unmeasured.
- Pi 4, SME kernel acceleration and intelligent per-kernel dispatch remain
  deferred.

See [performance evidence](docs/benchmarks.md) and
[SDK qualification](docs/sdk-qualification.md).

## 0.3.0 - 2026-12-31

- Keep standalone portable builds as the default. Optionally use Forge Platform
  0.3 CPU profiles for compiler optimization, diagnostics and dispatch builds.
- Add optional Highway finite-sample validation for nearest_rank and summarize.
  Preserve the public numerical APIs, ordering and compensated summation.
- Add compiler reports, runtime target reporting and opt-in native benchmarks.
  Raspberry Pi 5 performance qualification is pending.
- Extend SDK relocation, ARM64 cross-link and Python wheel regression coverage.
  Python wheels exclude the development SDK. Dispatch SDKs require the target
  Forge Platform package and, when enabled, Highway.
- Update CMake consumers to request MathForge 0.3 under SameMinorVersion.

## 0.2.0 - 2026-12-29

- Add spherical Mercator in normalized coordinates and meters, with explicit Web clipping.
- Add minor-arc proximity, exact spherical-cap envelopes and closed wrapped bounds.
- Add signed IEEE remainder angles alongside the existing half-open convention.
- Add nearest-rank quantiles and descriptive summaries for finite observations.
- Expose the additions through existing CMake components and typed Python bindings.
  Python GeodeticPoint.unwrapped preserves longitude for projection inputs.
- Preserve 0.1.0 API semantics. Consumers using SameMinorVersion should request 0.2.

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
