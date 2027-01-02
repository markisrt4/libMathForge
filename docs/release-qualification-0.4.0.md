# MathForge 0.4.0 release qualification

**Candidate on `release/0.4.0`. Final local qualification is pending.**
The results below belong to the named revisions. They do not certify the
versioned candidate or any distribution artifact.

## Automatic dispatch verification

Mark reported the following results for
`9519f9d5da144b0d6310111119788da6ae7ead4f` with Forge Platform 0.4.2,
Clang 21.1.8 and Highway 1.4.0. This revision includes the production
preference and predates the 0.4.0 metadata update.

| Maintainer check | Passed |
| --- | ---: |
| Portable native tests | 49/49 |
| Auto-vectorized native tests | 49/49 |
| Runtime-dispatch native tests | 49/49 |
| Automatic benchmark parity | 20/20 |

| Input elements | Automatic scan | Automatic summary validation |
| ---: | --- | --- |
| 4,097 | portable / scalar | portable / scalar |
| 65,536 | portable / scalar | portable / scalar |
| 1,048,575 | portable / scalar | portable / scalar |
| 1,048,576 | highway / NEON_WITHOUT_AES | highway / NEON_WITHOUT_AES |

The summary column describes the finite-input scan shared by statistics
operations. Sorting, quantiles and accumulation retain their existing
numerical contracts. These checks verify selection and parity. They provide
no timing ratio for automatic dispatch or end-to-end summary.

## Explicit scan performance

The earlier [retained Android evidence](benchmarks.md#retained-android-evidence-mf-a12g4b)
for `c76002d33d7b72f55125404b645171f6e1ccbe42` measured explicit scalar
and guarded Highway NEON_WITHOUT_AES scans in the same runtime-dispatch
build. At 1,048,576 doubles the median native speedup was
**1.8415421791514643×**. Each variant had 15 accepted trials and zero
rejections. Relative median absolute deviations were 0.6549% for scalar
and 0.2726% for NEON. The [manifest](../benchmarks/evidence/v0.4.0/android-aarch64/SHA256SUMS)
covers the original compressed reports. Preserve their original build
metadata when reviewing the release.

The [production policy](dispatch-policy.md#production-decision-mf-a12g4b)
covers only that exact size and qualified Android/aarch64 Release identity.
Each call still checks compiled availability, Forge Platform eligibility and
Highway support. Any failed check or unmatched identity selects portable.

## Packaging and dependency audit

- [Forge Release](../forge-release.toml) reads `project.version` from
  `pyproject.toml`. CMake and Doxygen also declare 0.4.0. CMake checks the
  wheel build version, supplies the native version exposed by Python and
  generates the installed SDK version file.
- CMake consumers request MathForge 0.4 under `SameMinorVersion`.
  Installed and relocated consumers check the producer version and the
  linked library. The rejection checks cover minor 0.3 and a missing
  required component.
- Standalone portable builds require neither Forge Platform nor Highway.
  SDK discovery requests compatible Forge Platform 0.4.2 CPU with profile
  contract v1. Comparative qualification requires exactly
  `forge-platform==0.4.2`. Highway 1.4.0 is part of the qualified identity.
  The optional Highway dependency remains unpinned for general builds.
- Python requires 3.12 or later. Build requirements remain
  `scikit-build-core>=0.10,<1` and `pybind11>=2.13.6,<4`.
  The release contract expects portable CPython 3.12 Linux wheels for
  x86_64 and aarch64, `mathforge-0.4.0.tar.gz` and
  `mathforge-sdk-0.4.0.tar.gz`. The SDK archive includes the CMake
  dependency file, native sources, tests, benchmarks and retained evidence.
  The wheel uses the Python install component only.
- The quality bootstrap retains the Forge DevCore 0.12.13 pin and manifest
  digest in [ci/forge.lock](../ci/forge.lock). The release workflows derive
  artifact names from the requested version.

## Outstanding qualification

Mark will record the exact final revision, environments and outcomes for
the [full native quality matrix](../README.md#qualification),
[profile and dispatch checks](acceleration.md), [installed and relocated
SDK and isolated wheel checks](sdk-qualification.md), and
[benchmark parity and comparison checks](benchmarks.md). Keep the
automatic selection observations separate from explicit timing evidence.
Artifact verification and release certification remain separate gates.
