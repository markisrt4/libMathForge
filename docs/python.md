# Python interface

MathForge's C++20 implementation is authoritative. The optional Python extension
uses pybind11 and scikit-build-core; no mathematical fallback is provided.

In an isolated Python 3.12+ environment, install the project with
`python -m pip install '.[test]'`. Run `python -m pytest tests/python` and
`python -m mypy python/mathforge tests/python`. Build a wheel with
`python -m pip wheel --no-deps .`.

Native-only builds leave MATHFORGE_BUILD_PYTHON disabled. They do not require
Python or pybind11. The native SDK relocation check is
`bash scripts/validate_sdk.sh`.

The optional legacy comparison suite is run explicitly with
`python -m pytest tests/parity` in an environment containing an independently
installed, recorded revision of NavigationForge. A skipped suite is not parity
evidence. Record the legacy revision alongside the results. NavigationForge is
not a package dependency.

The Python interface uses radians, meters, seconds, explicit sphere models,
WXYZ active unit quaternions and immutable exposed value fields. Existing
NavigationForge API compatibility belongs in downstream adapters.

## MF-A09 wheel checks

The wheel selects only the Python CMake install component. The development
archives, headers and CMake exports remain available through normal SDK
installation. The wheel check inspects the extension, type stub and
py.typed marker, then imports from a fresh environment outside the checkout,
checks dependencies and runs the Python regression and strict typing suites.

Use `bash scripts/validate_python.sh` for the standalone wheel. Passing two
absolute prefixes as `bash scripts/validate_python.sh "$SDK" "$HWY"` requires
the runtime-dispatch profile with Forge Platform and Highway. The existing
pip workflow requires access to the build and test requirements. For offline
use set PIP_NO_INDEX=1 and PIP_FIND_LINKS to a populated local wheelhouse.
Use PYTHON to select a native Python 3.12+ interpreter.

For the accelerated wheel, static dependencies must be position independent.
If linking shared Highway, its library must be available to the target loader
after installation. CMAKE_PREFIX_PATH alone only addresses build discovery.
The script does not bundle or repair external libraries. A local import
cannot certify a self-contained redistribution. On Termux retain the
standard-parser mypy workaround. Build Linux and Termux wheels separately.
