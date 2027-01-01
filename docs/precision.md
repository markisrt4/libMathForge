# Precision inventory (MF-O08a)

The [numerical contracts](numerical-contracts.md) and C++20 implementations
remain authoritative. Public real inputs and outputs use double, including
the pybind11 boundary. No existing API selects precision from CPU features.
The following are research candidates only.

| Area | Current arithmetic and range hazards | Candidate to investigate |
| --- | --- | --- |
| Core and geometry | Double angles in radians, signed remainder and interpolation. Vector magnitude uses three-argument hypot. Normalization rejects zero and nonfinite norms. | FP32 for bounded local vectors and contiguous arrays. Compare wider products and FP64 dot accumulation under cancellation. |
| Quaternion and kinematics | Unit WXYZ construction divides by nested hypot. Composition renormalizes. Shortest-arc SLERP switches above 0.9995. Integration compounds errors. | Compare bounded FP32 rotations. Keep normalization, threshold decisions and repeated integration in FP64 pending drift studies. |
| Geodesy | WGS84 ECEF meters near 6.4 million have roughly 0.5 m binary32 spacing. Small coordinate differences, poles, dateline wrap and near-antipodal tests require angular resolution. | Retain FP64 positions, inverse iterations and segment predicates. Investigate FP32 local offsets only after FP64 origin subtraction. |
| Covariance and uncertainty | Six doubles, scaled PSD checks with 1e-12 tolerances, matrix products and rotated diagonal clamps. Squaring large components can overflow before a final result fits. | Compare FP32 matrix storage and FP64 accumulation on conditioned data. Preserve FP64 validation and propagation. |
| Statistics | Finite double scan, sorted exact ranks and scaled compensated long double mean. Scaling protects repeated DBL_MAX. Rounding to float can merge ranks or overflow. | Study streaming FP32 with wider reductions. A simple research reduction cannot replace the compensated mean. |

## Execution constraints

Binary32 has 24 significand bits and minimum positive subnormal 2^-149.
Binary64 has 53 and 2^-1074. Intermediate products, cancellation, rounding
mode and flush-to-zero behavior matter even when inputs fit. Storage size
alone cannot identify extra precision. Typical x86-64 System V long double
has 64 significand bits with padding, AArch64 Linux often has 113, and
some ABIs provide only 53. Use the measured numeric limits for each build.
Extra precision can be software-emulated.

| Architecture | Packed arithmetic constraints |
| --- | --- |
| x86-64 | SSE2 fits 4 floats or 2 doubles, AVX fits 8 or 4, AVX-512F fits 16 or 8. OS register state and execution scope matter. AVX2 alone gives no FMA guarantee. |
| AArch64 | Advanced SIMD has four FP32 or two FP64 lanes per 128 bits. SVE lengths are thread-specific. SVE2, SME and lower precision extensions require separate evidence. |
| ARM32 | NEON FP32 support does not imply vector FP64. Scalar double availability and ABI vary. |
| Other or unknown | Use baseline compiler evidence only. Do not infer packed execution from a platform name. |

Forge Platform 0.4.2 supplies CPU inventory, native calling-thread
`detect`, `supports` and `eligible`, and comparative scheduling with
controller affinity, cooldown and retry evidence. Its x86 eligibility
requires singleton affinity. MathForge's existing Highway scan guards
apply only to the finite double scan. Research arithmetic uses ordinary
compiler code generation. Capability snapshots cannot prove vectorization,
placement or instruction execution. Inspect compiler remarks and final
assembly alongside the actual compile command. Keep strict ordering and
contraction settings. Do not enable fast-math to obtain vectorized reductions.
