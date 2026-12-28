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
