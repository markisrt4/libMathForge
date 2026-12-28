# libMathForge
Shared native mathematical infrastructure for the TechForge ecosystem.

Version 0.1.0 is under development. The initial scope is shared mathematics for EarthForge and NavigationForge.

## Build
Install CMake 3.22+, a C++20 compiler and GoogleTest for testing. No dependencies are downloaded by CMake.
```sh
cmake --preset debug
cmake --build --preset debug
ctest --preset debug
cmake --install build/debug --prefix /path/to/sdk
```
For a dependency-free native build configure with BUILD_TESTING=OFF. Python is not required.
Consumers use find_package(MathForge 0.1 CONFIG REQUIRED COMPONENTS Core) and link MathForge::Core.
The optional Python bindings and additional mathematical components are planned, not yet implemented.

Quality bootstrap: scripts/install_forge_ci.sh; then ci/forge --help.


## Mathematical components

The initial native API exports Core, Geometry, Geodesy, Kinematics and
Statistics, as well as the aggregate MathForge::MathForge target.
See [numerical contracts](docs/numerical-contracts.md) and
[Python integration](docs/python.md).

Optional Python bindings are built with scikit-build-core and pybind11.
Native-only builds do not require either dependency.

## Qualification

Run `./ci/forge quality --profile full` for the native quality matrix,
`bash scripts/validate_sdk.sh` for installed SDK relocation, and
`bash scripts/validate_python.sh` for isolated wheel and Python validation.
Legacy parity requires a separately installed reference NavigationForge
revision; see docs/python.md. These checks are complementary, not substitutes.
