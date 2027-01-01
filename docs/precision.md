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
worker for each variant and uses Forge Platform's existing interleaving,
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
limits. Error maxima and counts cover these retained components. Absolute errors use output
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

### Rounding evidence (MF-O08d.11a)

For each retained component let x be the observed output, r the high-precision
Decimal mathematical reference and t the nearest representable value to r
in the worker format, with ties to even. The oracle rounds directly to the
binary rank, avoiding an intermediate binary64 rounding for FP32. Both
signs of zero compare equal.

| Field in `errors` | Definition |
| --- | --- |
| `max_absolute`, `max_absolute_decimal` | Largest absolute difference between x and r, also retained as a decimal string |
| `max_relative` | Largest absolute difference from r divided by abs(r), excluding r = 0 |
| `max_ulp` | Largest distance from x to t in representable steps |
| `correctly_rounded_count`, `correctly_rounded_fraction` | Number of finite outputs equal to t and that count divided by all retained components |
| `nonzero_rounded_to_zero` | Number of nonzero r with t = 0, independent of the observed output |
| `unexpected_zero` | Number of zero outputs with nonzero t |
| `max_rounding_adjusted_absolute` | Largest absolute difference between x and t |
| `max_rounding_adjusted_relative` | Largest absolute difference from t divided by abs(t), excluding t = 0 |

For example, a normalized component half the minimum positive subnormal
rounds to zero. Returning zero contributes 1 to mathematical relative error,
zero to adjusted absolute error and no adjusted relative sample. Returning
zero for the minimum subnormal itself counts as unexpected and costs one ULP.

Maxima exclude nonfinite outputs and are null without eligible samples.
The fraction is null for an empty sample. Counts cover the probe, without
multiplying by repetitions or passes. Finite Decimal precision limits
certainty near exact rounding boundaries. Agreement with this oracle
does not prove correct rounding for every input or test the sign of zero.
The existing parity screen is unchanged.

Run `python3 benchmarks/compare.py "$report" --summary-only` to replay
schema 2 evidence. Replay checks the recorded metrics against retained
observations and the regenerated oracle. Reports with the original six
error fields receive the additional metrics in the returned summary.
The archive remains unchanged. Partial metric sets fail validation.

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

## Range-aware norms (MF-O08d)

Magnitude interleaves six workers in one build. Normalization interleaves
ten with the MF-O08d.5 extensions below. Choose
`range_magnitude` for XYZ length, `range_normalize` for XYZ normalization
or `range_quaternion` for WXYZ normalization without composition.

- `fp32` and `fp64` use three-argument hypot for vectors and nested
  pairwise hypot for quaternions.
- The `_scaled` variants divide by the maximum absolute component before
  squaring and restore the scale after sqrt. Nonfinite inputs use hypot.
- The `_guarded` variants use sqrt of the ordered sum of squares when
  at least one component is nonzero and every nonzero absolute value
  lies in [2^-63, 2^62] for FP32 or [2^-511, 2^510] for FP64.
  This keeps each nonzero square normal and leaves room for four terms.
  All other rows use the robust implementation.

These three methods divide by the computed length for normalization. Zero or nonfinite
lengths produce NaN components as a private test sentinel. Native regressions
exercise those cases and representable lengths whose direct squares would
overflow or underflow. Timed fixtures use finite nonzero rows. Review
absolute, relative and ULP maxima against the Decimal reference together.
Tiny components can round to zero even with a representable length.

Three additional ranges use format-specific values. Compare algorithms
within each format using `speedup_vs_robust` (median throughput ratio).
The existing `native_speedup` always uses robust FP64 as its denominator.

- `mixed` combines large, ordinary and subnormal components within a row.
- `boundary` samples each inclusive guard endpoint and both adjacent values.
- `heterogeneous` alternates direct and fallback rows, including unsafe
  squares and mixed scales. Half of a complete 32-row tile uses each path.
  The predictable sequence measures combined guard and arithmetic cost.
  It cannot establish a branch misprediction rate.

Guarded `routing` records direct and fallback counts per pass and the
direct fraction. An untimed native scan uses the timed kernel's predicate.
Preparation and offline replay check counts against the deterministic
fixture including partial tiles. Preserve gradual underflow and strict FP.

After the clean build and tests above, retain compiler.log and inspect
`vectorization_remarks` for precision.cpp alongside disassembly of the
norm loops. Shared template source locations can cover multiple variants.

```bash
for job in range_magnitude range_normalize range_quaternion; do
    for range in ordinary large small near_overflow subnormal native_near_overflow \
                 native_subnormal mixed boundary heterogeneous; do
        for size in 256 1048576; do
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


### Hybrid normalization (MF-O08d.5)

Rebuild the private module before collecting new evidence. Both
`range_normalize` and `range_quaternion` add two methods per format.
They share the inclusive direct guard above. For a finite nonzero row
outside the guard, let s be the largest absolute component, r = v / s
and d = sqrt(sum(r²)). All divisions use the selected format.

| Method suffix | Scaled path | Numerical consequence |
| --- | --- | --- |
| `_hybrid` | v / (s × d) | Reconstructing length can overflow or round coarsely in the subnormal range. |
| `_hybrid_unit` | r / d | The divisor stays between one and two in exact arithmetic. Tiny components can still round away during scaling. |

For two equal maximum finite components the reconstructed length overflows,
triggering the NaN sentinel. For two equal minimum positive subnormals the
length rounds to one minimum subnormal under round-to-nearest, producing
two unit components. The scaled-coordinate method should give approximately
1/√2 for both components in either case. Native edge tests cover these
examples separately from timed parity. Both hybrids route all-zero rows
and rows containing infinity or NaN to robust hypot and reject invalid
lengths with the same sentinel. Preserve gradual underflow.

Hybrid `routing` includes `direct`, `scaled`, `robust` and their
`_fraction` fields per pass. Native counts use the same classifier outside
timing. Offline validation independently reconstructs all three counts
and fractions. Expect zero robust rows in the finite nonzero timing matrix.
Historical six-worker normalization evidence remains readable. Compare
same-format throughput and dispersion alongside Decimal errors before
drawing conclusions about the extra divisions or branch costs.

The matrix above includes both methods automatically. For a focused
comparison after the maintainer build and tests, run

```bash
for job in range_normalize range_quaternion; do
    report="$build/$job-heterogeneous.json"
    python3 benchmarks/comparative.py "$build/mathforge_bench.so" \
        --workload "$job" --input-range heterogeneous --size 4096 \
        --passes 8 --warmups 3 --repetitions 7 --max-retries 2 \
        --output "$report" --summary-only
    python3 benchmarks/compare.py "$report" --summary-only
done
```

## Standalone normalization qualification (MF-O08d.11b)

Use the native benchmark module from the maintainer build above. This
campaign calls each kernel once per batch without clocks, worker scheduling
or speedup calculations. It writes a separate numerical report. Keep it
with the revision and module build records. Use the existing comparative
runner for performance measurements.

```bash
ctest --test-dir "$build" -R '^mathforge_benchmark_(precision|workers)$' \
    --output-on-failure --no-tests=error
python3 benchmarks/qualify_normalization.py "$build/mathforge_bench.so" \
    --seed 811 --samples 6 --output "$build/normalization-smoke.json"
python3 benchmarks/qualify_normalization.py "$build/mathforge_bench.so" \
    --seed 811 --samples 4096 --output "$build/normalization-811.json"
```

The default is 1024 rows per domain, width and format. Each of 24 batches
shares its rows across robust, scaled, guarded, hybrid and hybrid_unit.
Six rows exercise a full guard-boundary cycle. Larger samples extend the
same stream. Memory grows with rows in one batch. Decimal checks of extreme
exponents can take substantially longer than ordinary cases.

The generator writes IEEE binary32 or binary64 sign, exponent and fraction
bits directly. The seed, domain, format and width select independent Python
random streams. Retain the recorded Python version and module SHA-256 for
reproduction. Use the same floating-point environment with gradual underflow.

- Ordinary rows use unbiased exponents −2 through 1. Broad rows draw
  independent exponents uniformly across the normal range.
- Subnormal rows use nonzero random significands. Near-overflow rows put
  one or two components in the highest finite exponent bin. Some true
  lengths exceed the format even though the directions are representable.
- Mixed rows combine large, subnormal and ordinary components. Boundary
  rows cycle through both guard limits and their immediate neighbors.
  Signs and component positions vary in all domains.

Each row receives both Decimal evaluations described above. A relative
disagreement above 1e-90 or any disagreement in rounded rank aborts the
campaign. Convergence is evidence of stability at these precisions and
cannot establish exact rounding in every possible case.

Read `results` by workload, format and domain. Each method reports the
rounding metrics above over every component in its batch. `ulp_percentiles`
uses nearest ranks (ceiling of probability times finite count) for p50,
p90, p95 and p99. Nonfinite components remain in the correctly rounded
fraction denominator. They are excluded from ULP statistics, which are
null if no finite component remains. Inspect `nonfinite` alongside the
distribution. No universal ULP limit or performance qualification applies.

`worst` retains the first maximum finite ULP case. `first_nonfinite`
separately retains the first invalid output. Each gives zero-based row and
component indices, the entire input and output as most-significant-byte-first
hexadecimal bit patterns and the Decimal reference strings. Re-run with the
recorded seed and at least row index plus one samples to regenerate that
input. Retain the original sample count to reproduce the full distribution.

## External normalization qualification (MF-O09b)

Add `--external` to the standalone numerical campaign. The default run
still needs no NumPy or SciPy. The external run requires NumPy. SciPy
enables BLAS and Rotation, and threadpoolctl identifies loaded runtimes.
The reference environment uses NumPy 2.6.0, SciPy 1.18.1, mpmath 1.4.1,
threadpoolctl 3.8.0 and Forge Platform 0.4.2. These are research environment
versions only. The oracle continues to use Decimal independently of mpmath.

With the benchmark module built above and the research environment active,
run the optional regression cases and a small comparison.

```bash
python3 benchmarks/test_precision.py
python3 benchmarks/test_worker.py "$build/mathforge_bench.so" LifecycleTest.test_optional_external_campaign
python3 benchmarks/qualify_normalization.py "$build/mathforge_bench.so" \
    --external --seed 811 --samples 6 --output "$build/external-smoke.json"
python3 benchmarks/qualify_normalization.py "$build/mathforge_bench.so" \
    --external --seed 811 --samples 4096 --output "$build/external-811.json"
```

The same generated array feeds all native methods and a read-only NumPy
view for every domain, width and format. Each batch gains an `external`
mapping alongside the existing `methods`. The campaign checks oracle
convergence at both output widths. No time or speedup is measured.

| Adapter | Operation and observed precision |
| --- | --- |
| numpy_norm | Divide each row by its NumPy Euclidean norm along the component axis. |
| numpy_scaled | Divide by the maximum absolute component, then divide the scaled coordinates by their Euclidean norm. Record scale, coordinates and norm dtypes. |
| scipy_blas | Call snrm2 for FP32 or dnrm2 for FP64 per row. Record the wrapper return type and use the BLAS routine's declared result precision for the divisor. |
| scipy_rotation | Supply WXYZ explicitly and request WXYZ without sign canonicalization. Record serialized quaternion storage dtype when exposed and the actual as_quat output dtype. Three-component rows are unsupported. |

Internal arithmetic precision is opaque where the library does not expose
it. In particular, `internal_arithmetic_dtype: null` for Rotation means
unknown. The adapter inspects the first accepted quaternion's serialized storage
when available. Storage and returned arrays cannot establish accumulator
precision. A change in returned dtype within a batch stops qualification
before stacking can promote the results and distort ULP distances.
Read ULP and rounding statistics at **output** precision. A promoted result
is scored directly in binary64 and retains 64-bit output patterns alongside
the original 32-bit inputs. Compare absolute errors across different widths.

Check status before comparing distributions. `unsupported` includes a reason.
Rotation exceptions on individual inputs produce `partial` or `rejected`
with original row indices, reasons and the first rejected input's bits.
Only returned rows have output metrics. Check `returned_rows` against `rows`
and the rejected list. A `complete` adapter may return nonfinite values or
unexpected zeros. These remain in the shared counts and retained cases.
Numerical warnings from NumPy are suppressed locally while scoring the
actual IEEE results. The campaign imposes no accuracy threshold.

`external_runtime` records installed versions, NumPy runtime diagnostics,
the native CPU snapshot, thread environment controls and threadpoolctl's
loaded library paths, versions, threading layers and thread counts where
available. Missing diagnostics do not establish an absent capability.
A loaded BLAS or SIMD feature does not prove execution of a particular
kernel. The campaign does not change thread counts.

## Comparative batch performance (MF-O09c.1)

Use the maintainer build and external environment above with Forge Platform
0.4.2. NumPy is required only for the external modes. Install optional SciPy
and threadpoolctl in the worker interpreter's environment. Workers run
with Python user-site packages disabled. Set thread controls before starting
Python and use the same placement and cooldown settings for related runs.

```bash
ctest --test-dir "$build" -R 'mathforge_benchmark_(workers|native_comparative)' \
    --output-on-failure --no-tests=error
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
for allocation in inclusive preallocated; do
    report="$build/quaternion-fp32-ordinary-$allocation.json"
    python3 benchmarks/comparative.py "$build/mathforge_bench.so" \
        --workload range_quaternion --batch-format fp32 --seed 811 \
        --input-range ordinary --allocation "$allocation" --size 256 \
        --passes 8 --warmups 3 --repetitions 7 --max-retries 2 \
        --summary-only --output "$report"
    python3 benchmarks/compare.py "$report" --summary-only
done
```

Use a new file per run. Substitute `range_normalize` for XYZ, `fp64` for
binary64 and any of `ordinary`, `broad`, `subnormal`, `near_overflow`,
`mixed` or `boundary` for the input range. Size counts rows. Start small.
Full-batch Decimal qualification and replay can dominate wall time and
memory for large sizes. The reported times exclude both. Omitting
`--batch-format` retains the original comparative modes.

### Reading the measurements

Each scheduled implementation has a persistent worker. Forge Platform
interleaves trials by default and retains the existing observer affinity,
thermal, retry and rejection checks. Observer affinity does not certify
worker placement. The parity callback verifies repeatability against the
untimed output bytes. Numerical eligibility is evaluated separately.

- `timer=api` measures a Python loop calling one complete batch per pass.
  MathForge calls the private ctypes adapter. NumPy uses axis-wise norm
  and division, optionally in scaled coordinates. SciPy BLAS runs a
  **Python loop over rows** calling snrm2 or dnrm2, followed by batch
  division. Rotation uses one stacked WXYZ conversion and extraction.
- `timer=native` measures the two MathForge `_kernel` controls with one
  ctypes call for all passes and a preallocated destination. As in the
  existing native benchmark, the interval includes the single call boundary.
  No external Python interval is labeled as kernel time.
- `inclusive` allocates the returned array per API call. `preallocated`
  reuses the output buffer. Temporary scales, scaled coordinates, norm
  arrays and the BLAS result list still allocate where applicable.
  Input and output byte counts describe array payloads, excluding temporary
  storage, allocator overhead, retained evidence and process memory.
  Rotation lacks an output-buffer API and only supports quaternions.
- Median latency and its median absolute deviation (MAD) are nanoseconds
  per batch pass. Throughput and its MAD are rows per second. Round-trip
  and overhead medians cover the whole multi-pass worker request. Overhead
  is round-trip time less the worker interval. Raw attempts include warmups,
  measured intervals, controller observations and rejected trials.

### Numerical eligibility and replay

Before scheduling, each worker runs the selected API on the same seeded
fixture. The controller scores every output component with the converged
oracle at the returned precision. A nonfinite result, unexpected zero or
absolute component error above 32 output-format machine epsilons on the
unit scale excludes the method from speedup comparisons. This research
screen does not imply a ULP guarantee. Inspect dtype promotion and the
full error distributions before interpreting ratios.

A repeatable invalid output can still have diagnostic timing. Each
`speedup_vs_robust` or `speedup_vs_hybrid_unit` divides median throughput
by the matching baseline within the same timer class. The ratio is null
if either side fails numerical qualification. Unsupported methods and
rejected stacked calls appear in `skipped` without performance claims.
An exception rejecting a stacked Rotation call leaves every row unreturned.
Use MF-O09b for individual rejection diagnostics.

Schema 2 reports retain the compiler profile, commands, available vector
remarks, module and fixture fingerprints, package versions, SIMD and
thread-pool snapshots, exact base64 probe outputs and raw timing evidence.
Offline comparison regenerates inputs and references, checks hashes,
recomputes errors and trial statistics and verifies MathForge API/kernel
output agreement. It needs no external numerical libraries. Fingerprints
support consistency checks and do not authenticate the archive.
