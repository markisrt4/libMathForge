# Numerical dispatch policy v1 (MF-A12b.1)

This document defines the private selection contract for 0.4.0. It is not
an executable policy or evidence of a qualified production implementation.
The first kernel is the finite double scan shared by statistics operations.
Public C++ and Python numerical contracts remain unchanged.

## Selection contract

A preference record identifies schema version, kernel and numerical contract,
deployment identity, compiler and version, effective build profile, Highway
version, workload size or qualified size interval, preferred implementation,
and evidence revision and reference. Implementation identifiers are semantic
names, not Highway bit positions or function addresses. A portable baseline
is mandatory. Unknown schema, incomplete identity, conflicting records or
unqualified preferences resolve to portable. No wildcard hardware preference
is inferred from a single device. No interpolation across workload sizes is
authorized by a single measurement.

Availability means a compiled implementation exists. Eligibility means its
complete instruction and execution-scope requirements are satisfied now.
Preference means matched evidence supports selecting it for this workload.
Selection requires all three. A missing or ineligible preferred implementation
falls back to portable. No implicit selection of a different SIMD target.

Forge Platform owns CPU evidence and execution eligibility. Highway owns
its generated targets and target-specific prerequisites. MathForge owns
numerical parity and performance preferences. Use both relevant eligibility
checks; a generic ISA flag alone does not establish Highway target safety.
Respect the Forge Platform v1 singleton x86 affinity requirement. Never
pin a caller or change vector lengths. Do not cache execution authorization
across calls, threads, affinity changes or vector-length changes. Cache only
immutable policy data and preferences with matching identity.

Use private target-specific Highway function pointers where available.
Do not force Highway global state using SetSupportedTargetsForTest,
DisableTargets or GetChosenTarget().Update(). SupportedTargets itself
updates Highway internal state; do not describe it as side-effect-free.
Retain test-only overrides in isolated benchmark processes and verify
their interaction with the new selector before collecting new evidence.

## Initial evidence inventory

See [comparative benchmarks](benchmarks.md) for the historical evidence
and [CPU build profiles](acceleration.md) for the existing build contract.

| Deployment | Candidate | Evidence | Activation |
| --- | --- | --- | --- |
| Ubuntu VMware, Core Ultra 5 245HX, GCC 13.3.0, Highway 1.0.7 | AVX2 | 1.594x portable scan median at 65536 items | Pending |
| Raspberry Pi 5, GCC 14.2.0, Highway 1.2.0 | Portable | Default NEON scan 0.841x portable at 65536 items | Baseline |
| Samsung S26 Ultra, Clang 21.1.8, Highway 1.4.0 | NEON | Standalone forced NEON about 2.66x default SVE2 at 65536 items | Pending |
| Raspberry Pi 4 or unknown deployment | Portable | No matched qualification | Baseline |

The Android forced-target results use a different timing boundary from
comparative portable results. They cannot establish a portable-relative
speedup. Historical results lack complete archived raw evidence and do
not authorize automatic SIMD preferences. Requalify the actual selector
and record exact source and build identities before activating a rule.
Do not extrapolate to other processors or compiler versions.

## Activation and diagnostics

Forge Platform 0.4.2 provides native deployment identity through
`<forge_platform/identity.hpp>`. The scan selector uses
`cpu::deployment_identity(cpu::discover_identity())` and retains the
fingerprint only for `IdentityState::complete`. Missing or incomplete
identity and unmatched policy records select portable. Never infer a board
model from instruction masks. A fingerprint identifies a deployment only.
Every candidate still requires the existing runtime execution guards.

Use the [benchmark identity checks](benchmarks.md#deployment-identity-mf-a12f2b)
before considering evidence for a preference. Require the exact native
`ScanPolicyIdentity` tuple and consistent complete deployment evidence
from the observer and every worker. Missing, partial or conflicting
evidence permits diagnostics only. Never fill gaps from the analysis host
or infer eligibility from a speedup.

Keep standalone and explicit portable builds unchanged. Preserve existing
build options and distinguish diagnostic overrides from automatic policy.
Any explicit target override must still pass availability and eligibility.
Report kernel, policy version, requested and actual implementation, match
status and fallback reason through private diagnostics.

Before activation, require matched comparative measurements of portable
and the selected implementation in the actual dispatch build, including
dispatch overhead, parity and short-input behavior. Use the existing
benchmark infrastructure, retain raw reports, and verify placement and
measurement boundaries. Regression tests must cover unknown identity,
missing variants, unsupported targets, conflicting evidence and unchanged
numerical behavior. The maintainer owns execution and qualification.

No online tuning, new SIMD kernels, compiler switching at runtime, or
public API expansion is included in this release.
