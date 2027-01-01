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

## Comparative precision experiments (MF-O08b)

Use one freshly built module per comparison. The controller starts one
worker for each format and uses Forge Platform's existing interleaving,
warmups, observer affinity checks, cooldown, retries and raw attempt log.
The research kernels share a C++ template compiled separately from the
production libraries with the selected profile. They have a private batch
entry point and leave the original 13 workload indices intact. Use
`comparative.py` for these experiments. Explicit scan targets do not apply.

| Workload | One input item and operation | Output scalars |
| --- | --- | ---: |
| fp_add | 3-vector plus its cyclic permutation | 3 |
| fp_multiply | Component product with (0.7, −0.3, 0.9) | 3 |
| fp_dot | Dot with the same vector | 1 |
| fp_magnitude | Three-argument hypot | 1 |
| fp_normalize | Divide each component by that magnitude | 3 |
| fp_matvec | Three cyclic rows using the dot coefficients | 3 |
| fp_compose | WXYZ Hamilton product with (1,1,1,1)/2 and normalized output | 4 |
| fp_rotate | Active rotation of a vector by (0.8,0,0,0.6) | 3 |
| fp_statistics | One scalar contributing to ordered sum of x/N and peak absolute value | 2 per pass |
| fp_array | Contiguous scalar affine transform 0.75x + 0.125 | 1 |

The quaternion input for composition has arbitrary nonzero scale to probe
normalization. Statistics uses the selected arithmetic width throughout.
Neither kernel reproduces all production input checks. Fixed coefficients
can be optimized by the compiler. No mixed-precision kernel is selected.

### Fixtures and working sets

A signed sequence of dyadic fractions with magnitudes from 16/64 to 46/64
is scaled by a power of two. A 32-item tile fills the entire contiguous
input allocation, including a partial last tile. Every pass traverses all
N items. Workers allocate and probe before measurement. The native interval
includes the batch call and output stores. A volatile function pointer keeps
passes observable. Accuracy checks read the output outside timing.

| `--input-range` | FP32 exponent | FP64 exponent |
| --- | ---: | ---: |
| ordinary (default) | 0 | 0 |
| large | 60 | 60 |
| small | −60 | −60 |
| near_overflow | 127 | 127 |
| subnormal | −128 | −128 |
| native_near_overflow | 127 | 1023 |
| native_subnormal | −128 | −1024 |

The first five ranges use identical numerical inputs. The last two compare
equivalent stress relative to each format's limits. Do not interpret them
as equal-value accuracy comparisons. Underflow handling depends on the active
environment. The worker leaves rounding, flush modes and vector lengths alone.

Use 256 items for a small working set and 1,048,576 for streaming. For
`fp_matvec` this gives 6 and 12 KiB, then 24 and 48 MiB for FP32 and FP64.
`buffer_bytes` counts allocated input and output payload per worker, excluding
allocator overhead, reference data, controller resources and library code.
Check actual cache sizes on the deployment. Large working sets can still
fit a last-level cache. These measurements do not establish DRAM bandwidth.

### Accuracy and evidence

The Python oracle reads the original dyadic inputs exactly. Decimal arithmetic
uses 100 and 180 significant digits with 800 additional digits for extreme
binary64 inputs. The worker checks agreement before using the higher precision.
The reference uses exact rational coefficients, square roots of sums of squares,
a Hamilton product matrix with the original input norm, a rational rotation
matrix and a full-period sum plus tail for the mean. Analytical cases and
rounding regressions are in `benchmarks/test_precision.py`.

Each variant retains the first period of observed results (or the whole
reduction), effective input exponent, worker SIMD snapshot and long double
limits. Errors are maxima over these components. Absolute errors use output
units. The decimal string retains values below binary64 range. Relative errors
exclude zero references. ULP counts are representable steps from the directly
rounded reference, with nearest-even ties and signed zeros collapsed.
Nonfinite results are counted and fail parity. Repeated probes must agree.
The gross-error screen scales machine epsilon and the minimum subnormal
by the fixture scale, allowing 32 rounding units plus N for sequential
reductions. It is a research sanity check only. Inspect the actual errors,
especially for cancellation and underflow. A failed probe cannot qualify
a throughput ratio.

The schema 2 precision summary identifies `precision_baseline=fp64`.
`native_speedup` divides the variant's median native items/s by the FP64
median. Inspect absolute MAD, relative MAD (MAD divided by median), accepted
and rejected counts, and raw trials. Offline reporting recomputes errors
and statistics. Precision summaries confer no production policy eligibility.
The CPU record is null without the SDK. With the SDK, support and eligibility
are sampled in the worker before timing. Observer affinity is separate.
`vectorization_remarks` extracts precision.cpp vector diagnostics from the
adjacent compiler.log. Null means no log and an empty list means no matching
lines. Preserve the full clean-build log, compile commands and disassembly.
Keep the log with its original build to avoid attributing stale diagnostics.

### Maintainer commands

Use a fresh directory, a native UNIX toolchain, GoogleTest, the Forge Platform
0.4.2 CPU prefix in SDK and `forge-platform==0.4.2` in the active Python
environment. Repeat with `portable` for a profile comparison.

```bash
set -euo pipefail
build=$(mktemp -d)
git rev-parse HEAD > "$build/revision"
cmake -S . -B "$build" -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$SDK" \
    -DMATHFORGE_PROFILE=auto-vectorized -DMATHFORGE_PLATFORM=ON \
    -DMATHFORGE_HIGHWAY=OFF -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
    -DBUILD_TESTING=ON -DMATHFORGE_BUILD_BENCHMARKS=ON \
    -DMATHFORGE_REQUIRE_COMPARATIVE_TESTS=ON
cmake --build "$build" --verbose --parallel 2 > "$build/compiler.log" 2>&1
ctest --test-dir "$build" --output-on-failure --no-tests=error

for size in 256 1048576; do
    for range in ordinary large small near_overflow subnormal native_near_overflow native_subnormal; do
        for job in fp_add fp_multiply fp_dot fp_magnitude fp_normalize fp_matvec \
                   fp_compose fp_rotate fp_statistics fp_array; do
            report="$build/$job-$range-$size.json"
            python3 benchmarks/comparative.py "$build/mathforge_bench.so" \
                --workload "$job" --input-range "$range" --size "$size" \
                --passes 8 --warmups 3 --repetitions 7 --max-retries 2 \
                --output "$report" --summary-only
            python3 benchmarks/compare.py "$report" --summary-only
        done
    done
done
```

Use the [existing thermal and placement controls](benchmarks.md) appropriate
for the device. For example, add `--cooldown-celsius 70 --cooldown-seconds 30`
only where thermal observations are available. Increase passes for short
batches. Retain failed reports and investigate before continuing the matrix.
