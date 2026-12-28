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
