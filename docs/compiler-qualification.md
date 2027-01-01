# Compiler optimization qualification

## MF-O05a inventory

Reviewed Forge Platform v0.4.2 (3022852de9c5958d3a8493e7363f5e84ce1654aa).
Its CMake profile v1 applies a profile once per target. GNU-style GCC and
Clang drivers receive strict FP, contraction off and LTO off. Portable
selects O2 and auto-vectorized selects O3. Both may vectorize. The diagnostic
profile adds debug information and successful loop remarks at O2. The
ISA variant function builds separate CPU-specific objects and is outside
this study. The Python cpu/compiler.py probes C snippets. Its results
cannot describe the final C++ module. The performance package already
provides interleaving, observer affinity, cooldown and trial rejection.

MathForgeAcceleration.cmake requests additional vectorization diagnostics
for auto-vectorized and diagnostic profiles and emits the profile manifest.
The five static libraries and precision object participate. The original
native.cpp driver uses build configuration defaults. CMake Release flags
can precede profile flags, so inspect the last effective option per unit.
No existing profile selects an inlining policy. Clang uses one regex per
remark kind. Preserve loop and SLP matches when adding inline diagnostics.

The precision.cpp function table already instantiates arithmetic operations
and normalization by float/double, three/four components and method.
The volatile invocation boundary keeps repeated passes observable.
Component count is independent of SIMD register width. Inspect instantiated
code before attributing performance to specialization. Keep the existing
Decimal references, routing checks and geometric parity checks.

The [comparative runner](benchmarks.md) already handles independent native
modules and [precision workloads](precision.md) within a single module.
Its portable-baseline and FP64-baseline rules cannot distinguish multiple
inlining builds of one profile or compare one fixed precision across builds.
Use a separate opt-in comparison identity and reuse the worker, scheduler,
attempt ledger and offline statistics. Keep deployment policy unchanged.
