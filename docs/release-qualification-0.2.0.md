# MathForge 0.2.0 Release Qualification

## Qualified implementation

- Revision: bd7a0f36dfbe91ad4576d771c8685fd1bfe7ef47
- Branch: feature/geospatial-mathematics

## Platforms

| Check | Android/Termux ARM64 | Debian 13 x86-64 |
|---|---|---|
| GCC 14.2 strict Debug | N/A | PASS |
| Clang strict Debug | 21.1.8 PASS | 19.1.7 PASS |
| Native regression | 32/32 | 64/64 |
| Python version | 3.14.10 | 3.13.5 |
| Python wheel build/install | PASS | PASS |
| Python regression | 9/9 | 9/9 |
| Strict mypy 2.5.0 | PASS | PASS |
| Installed SDK regression | 2/2 | 2/2 |
| SDK relocation | PASS | PASS |
| Missing component rejection | PASS | PASS |
| Python dependency integrity | PASS | PASS |

Total: 118 successful test executions across platforms
and compiler configurations.

## Qualification limitations

Direct CMake, CTest, installed SDK and Python validation
were used because Forge CI 0.12.7 native provisioning
was unavailable.

The managed Forge CI quality gate is not certified by
this qualification.

Debian required system GoogleTest, GoogleMock and Python
development packages.

The generated Python wheels were validated locally and
are not certified as portable binary distributions.

## Compatibility

Existing 0.1.0 API semantics are preserved by regression
coverage. New numerical behavior is documented in
numerical-contracts.md.
