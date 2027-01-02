# libMathForge
Shared native mathematical infrastructure for the TechForge ecosystem.

Version 0.4.0 is in preparation. See the [changelog](CHANGELOG.md) and
[release qualification record](docs/release-qualification-0.4.0.md).

## Build
Install CMake 3.22+, a C++20 compiler and GoogleTest for testing. No dependencies are downloaded by CMake.
```sh
cmake --preset debug
cmake --build --preset debug
ctest --preset debug
cmake --install build/debug --prefix /path/to/sdk
```
For a dependency-free native build configure with BUILD_TESTING=OFF. Python is not required.
Consumers use find_package(MathForge 0.4 CONFIG REQUIRED COMPONENTS Core) and link MathForge::Core.
Spherical Mercator, minor-arc distance and wrapped bounds use MathForge::Geodesy.
Nearest-rank quantiles and summaries use MathForge::Statistics. Signed remainder
angles use MathForge::Core. All three components are available through the
aggregate target and the optional typed Python package.

Quality bootstrap: scripts/install_forge_ci.sh; then ci/forge --help.


## Mathematical components

The initial native API exports Core, Geometry, Geodesy, Kinematics and
Statistics, as well as the aggregate MathForge::MathForge target.
See [numerical contracts](docs/numerical-contracts.md) and
[Python integration](docs/python.md).

Optional Python bindings are built with scikit-build-core and pybind11.
Native-only builds do not require either dependency.

## Qualification

See [SDK and wheel qualification](docs/sdk-qualification.md) for the portable,
Highway, ARM64 Linux and Termux matrix.

Run `./ci/forge quality --profile full` for the native quality matrix,
`bash scripts/validate_sdk.sh` for installed SDK relocation, and
`bash scripts/validate_python.sh` for isolated wheel and Python validation.
Legacy parity requires a separately installed reference NavigationForge
revision; see docs/python.md. These checks are complementary, not substitutes.

See [CPU build profiles](docs/acceleration.md) for optional Forge Platform integration,
compiler reports and relocated SDK checks.

[Native numerical benchmarks](docs/benchmarks.md) are opt-in and use Forge Platform
for CPU evidence, resource sampling and repeated measurement.
