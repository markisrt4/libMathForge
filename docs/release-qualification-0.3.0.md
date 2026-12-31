# MathForge 0.3.0 release readiness

**Published manually as a source release on 2026-12-31; not Forge-certified.**
MAR-150 MF-A10. The historical preparation record below is retained for context.

## Post-release reconciliation (MF-A10g)

- Released revision: `72bebbde3a4b023fbd743ea658f073076a6540c7`.
- Tag, release/0.3.0 and main matched at post-release verification.
- Forge CI 0.12.12 Full local validation passed with native documentation warnings; two native test executions passed 34/34 each.
- Termux Clang 21.1.8 portable and runtime-dispatch fallback SDKs passed installed and relocated consumer tests (12/12 total), including expected missing-component rejection.
- Termux CPython 3.14 Android ARM64 wheel built and installed; version, dependency integrity, 10 Python tests and strict mypy passed. The wheel was not published.
- Hosted publication run 52912944279 failed before runner steps due to GitHub billing restrictions. Product enrollment was also unavailable in the installed Forge CI version.
- Manual GitHub release published the Python sdist, native SDK source archive and SHA256SUMS. Both downloaded archives subsequently passed checksum verification.
- Linux wheels, hosted provenance and independent certification were not delivered. Actual accelerated backend execution, Pi performance, remaining deployment and compiler evidence are not established by these results.

Release: https://github.com/markisrt4/libMathForge/releases/tag/v0.3.0

The following historical audit and gate definitions are not a current certification claim. Outstanding acceleration and performance work is carried forward for v0.3.1.

## Audit before candidate changes

The acceleration branch at 93d31a2 and both main and
feature/forge-devcore-onboarding at 5e2a7b0 share the managed contributor
policy, ci/forge wrapper, forge-ci.toml and checksum-checked Forge CI
0.12.7 bootstrap. The onboarding ref has no additional commits over main.
The native matrix covers GCC and Clang Debug with warnings as errors.
Its source roots omit benchmarks. Native quality alone cannot certify
the opt-in module, installed consumers or Python distribution.

Shared Forge DevCore at 446df46 describes onboarding assessment, product
contracts and candidate preparation in docs/onboarding-standards.md,
docs/release-contracts.md and docs/release-candidate-preparation.md.
MathForge has no tracked product release contract or hosted workflow on
these refs. External enrollment is unverified. Leave pin changes,
enrollment and workflow ownership with the existing onboarding effort.
Use its product contract when available. Do not substitute the DevCore
distribution release process. The [prior qualification](release-qualification-0.2.0.md)
records unavailable managed native provisioning. Confirm resolution before
claiming Forge CI certification.

At audit time CMake, native version(), Python package metadata, downstream
requests and assertions still targeted 0.2.0. Doxygen showed 0.1.0 and the
changelog ended at 0.2.0. The SDK installed no MathForge license. The wheel
test checked payload and import but lacked a distribution-to-native version
check. Resolve these source discrepancies before collecting evidence.

## Candidate source changes

The unreleased candidate now declares 0.3.0 in CMake, Doxygen and Python.
The native version comes from CMake and feeds the Python binding. The
wheel build checks scikit-build-core's project version when supplied.
Consumers should request MathForge 0.3. The SDK check rejects the previous
0.2 minor and checks the installed version. SDK and wheel checks compare
the packaged license against the repository copy. The wheel check also
compares installed distribution metadata with the loaded extension.

Retain mathforge-profile-Release.txt from each build. It identifies the
MathForge version, Forge Platform provider, effective backend and Highway
version when reported. Resolve unknown versions from the installed package
records before qualification. These changes still require execution.
The managed bootstrap, quality settings and onboarding refs are unchanged.

## Historical gate requirements

| Gate | Required evidence | State |
| --- | --- | --- |
| Managed quality | Clean candidate SHA, actual engine version, read-only Full results and all applicable Release gates under the shared policy | Pending |
| Native compatibility | GCC and Clang regression, numerical parity, Doxygen, package versions, portable and optional dependency matrix | Pending |
| Deployment | Installed and moved SDK consumers on x86-64 Linux, ARM64 Linux and Termux, separate ARM64 cross-link record | Pending |
| Python | Per supported interpreter and ABI, wheel contents, isolated install, type and regression checks, loader dependency review | Pending |
| Performance | Raspberry Pi 5 native matched reports, parity and selected target evidence | Pending |
| Distribution | Approved deliverables, dependency provenance, license notices, artifact hashes and revision binding, independent clean consumer evidence | Pending |

Run the existing `ci/forge quality --check --plain` Full check on the exact
clean review head in the managed environment. Record failures, warnings,
skips and their disposition. Use the shared Release policy for certification.
A missing runner or unavailable dependency remains an open gate. Keep
provisioning separate. Repeat evidence collection after revision changes.

Follow the [SDK matrix](sdk-qualification.md), [wheel checks](python.md)
and [benchmark procedure](benchmarks.md). Include timing-independent
benchmark regression with BUILD_TESTING and MATHFORGE_BUILD_BENCHMARKS
enabled. Record compiler reports for diagnostic and auto-vectorized builds.
Pi 5 Cortex-A76 is primary. Retain Pi 4 compatibility and separate Termux
evidence. No speedup threshold or new ISA implementation is required.
SME, adaptive backend selection and new kernel work remain deferred.

## Provenance and distribution decisions

For each delivered file retain its filename, SHA-256, exact clean source
revision, target triple and ABI, compiler and flags, effective profile,
dependency versions, origins and hashes, license files, linkage and runtime
requirements in the shared release evidence. Review command paths before
sharing. A package name or successful local lookup alone cannot establish
provenance.

- Standalone portable remains the default. Preserve MathForge's MIT notice.
  Keep SDK archives and headers separate from the typed Python wheel.
- Forge Platform v0.3.0 source inspected at ce01fab934d9e24c6f6c2761d5dd94d5349bbab4
  is MIT licensed. The 0.3 CMake request permits compatible patches.
  Verify the installed package actually used. Dispatch SDK consumers need
  ForgePlatform::CPU. Preserve notices for redistributed linked code.
- Highway is optional and discovered via hwy::hwy without a fixed version.
  Record the actual package revision, patches, applicable notices and
  shared or PIC static linkage. Include any required runtime libraries in
  the deployment plan. SLEEF is outside the dependency set.
- Retain Python, pybind11 and scikit-build-core versions and wheel build
  inputs. GoogleTest, pytest and mypy are validation tools. The Forge
  Platform Python performance driver is confined to benchmarking.
- Confirm intended binary platforms before distribution. Check wheel tags,
  dynamic dependencies, loader paths and minimum runtime on clean targets.
  Local pip success does not justify a manylinux claim. Distinguish Android
  Bionic from Linux glibc. Keep unqualified accelerated wheels local.
  Use the shared onboarding process for hosted publication readiness.
