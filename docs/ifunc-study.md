# MF-O06 — Indirect function dispatch study

## MF-O06a feasibility

This is an opt-in research protocol, not a deployment policy. Reuse the
compiler qualification and comparative benchmark infrastructure described
in [compiler-qualification.md](compiler-qualification.md) for subsequent
performance work. Forge Platform compile-only capability probes do not
establish C++ linker or loader compatibility.

Record source revision, OS, architecture, compiler and linker versions,
Android API level where applicable, and ELF inspection tool version.
Use fresh directories under TMPDIR. Keep strict floating-point semantics
and do not enable host-specific ISA flags globally.

For each compiler, test a portable direct-call control and an explicit
GNU IFUNC with a resolver returning a pointer to a baseline-safe function.
The resolver must not call Forge Platform, allocate, use TLS, or depend
on constructors. Verify numerical output and inspect the final ELF symbol
type and relocations. Test separately in an executable, a PIC shared
library with an external executable caller, and a static archive linked
into an executable. Record compile, link, inspection and execution
outcomes independently. Unsupported configurations are not passes.

Separately test compiler-generated multiversioning using architecture-
appropriate attributes, including a default implementation. Inspect
whether the compiler actually emits IFUNC rather than assuming it does.
Qualify Python module loading, LTO and sanitizer configurations in later
work packages. No automatic dependency provisioning is required.

Initial targets: Android/Termux AArch64, Linux x86-64 GCC and Clang,
and Raspberry Pi 4/5 AArch64 when available. Retain portable fallback
on unsupported toolchains.

## Subsequent work

- MF-O06b: native dispatch overhead, comparing direct calls, cached
  pointers, guarded dispatch, IFUNC and compiler multiversioning.
- MF-O06c: representative mathematical kernels with numerical parity
  and multiple workload sizes.
- MF-O06d: installed SDK, Python module, LTO and sanitizer compatibility.
- MF-O06e: cross-platform qualification and adoption decision.

IFUNC resolution cannot replace workload-size preferences or per-call
hardware eligibility. Do not cache execution authorization across
threads, affinity changes or vector-length changes. No production
dispatch change is authorized by a feasibility or benchmark result.

## Preliminary Android evidence

At Android runtime API 37, Clang/LLD 21.1.8, separate objects and static archives linked into executables passed at target APIs 24, 29, 30 and 37 with R_AARCH64_IRELATIVE. Exported shared-library IFUNC with default-visible implementation crashed at all four targets. At target API 24, hiding the implementation changed the resolver from a GOT load (R_AARCH64_GLOB_DAT dependency) to PC-relative ADR and restored correct execution. Hiding only the resolver did not fix the crash. This supports but does not prove a relocation-order explanation. Keep resolver and implementations private and inspect final linked code. Older runtime APIs, archive-to-shared linkage, dlopen and Python remain unqualified. Raw evidence retained locally by maintainer.

### Archive-to-shared-module evidence

At revision 054bcf5, Android runtime API 37, Clang/LLD 21.1.8, PIC O2 without LTO, target APIs 24 and 37: all four public/private IFUNC shared modules linked from static archives passed conventional linking and RTLD_NOW/RTLD_LOCAL dlopen with wrapper lookup. Public IFUNC dlsym passed; private IFUNC dlsym correctly failed with undefined symbol. All 12 runtime checks passed. Private IFUNC emitted LOCAL HIDDEN and R_AARCH64_IRELATIVE; only the ordinary wrapper was exported among probe functions. Both resolver variants used PC-relative ADR to hidden baseline implementation. Prefer private IFUNC behind existing public API for further study. This is baseline-only feasibility, not hardware selection, Python, older Android runtime, LTO, sanitizer or performance qualification.

### Compiler-generated multiversioning evidence

Clang 21.1.8 rejects noinline combined with target_clones or target_version. Removing noinline, retaining separate translation units and disabling LTO yielded four successful executable configurations (target APIs 24 and 37, both attributes). Both emitted IFUNC and IRELATIVE; target_version selected the distinguishable dotprod implementation on runtime API 37. No specialized SIMD instruction was exercised. Both emitted 56-byte resolvers calling __init_cpu_features_resolver and testing __aarch64_cpu_features.

Archive-to-shared tests at target APIs 24 and 37, both attributes and default/hidden visibility: eight builds succeeded, all sixteen linked/dlopen execution checks failed with SIGSEGV (139). Hidden visibility removed implementation GOT loads but retained the PLT call to __init_cpu_features_resolver and exported compiler runtime symbols. The precise crash location remains unverified. Compiler FMV is not qualified for Android SDK use; investigate local binding and compiler runtime dependencies separately. Explicit private baseline-only IFUNC remains a viable research candidate, not a production authorization.

### Compiler FMV local-binding mitigation

Android runtime API 37, Clang/LLD 21.1.8, target APIs 24 and 37, hidden target_version archive into shared module: all ten builds linked. Controls failed all four linked/dlopen checks with SIGSEGV. Each of --exclude-libs,ALL, -Bsymbolic-functions, -Bsymbolic and combined exclusion/symbolic passed all four checks across both target APIs (16/16 mitigated checks), selecting dotprod in every case. All successful configurations replaced the resolver's PLT call to __init_cpu_features_resolver with a direct local branch and eliminated its JUMP_SLOT relocation. Archive exclusion also hid generated runtime and resolver exports. This strongly supports a relocation dependency explanation but the exact faulting instruction remains unverified. Global exclusion and symbolic binding are not approved SDK defaults; investigate archive-specific exclusion, public ABI preservation and downstream final-link requirements. No actual SIMD execution, older runtime, LTO, sanitizer or performance qualification yet.

### Scoped archive exclusion

At Android runtime API 37, Clang/LLD 21.1.8, target APIs 24 and 37, hidden target_version: all six configurations linked. Kernel-only archive exclusion failed four linked/dlopen checks; compiler-runtime-only and both-archive exclusion passed eight checks, selecting dotprod in all eight. The runtime archive discovered with -print-libgcc-file-name was libclang_rt.builtins-aarch64-android.a. Runtime exclusion removed the initializer JUMP_SLOT and produced a direct branch; excluding both archives additionally hid the generated resolver export. Prefer scoped exclusion for further research, not global binding changes. Final consumer link requirements, actual SIMD, fallback on other CPUs, older Android runtimes, LTO, sanitizers and performance remain unqualified. Proceed to isolated dispatch overhead measurement.

## Preliminary dispatch latency (MF-O06b.1)

Android AArch64 runtime API 37, Clang 21.1.8, O2 PIC hidden visibility, no LTO, executable 52K. Nine rotating rounds of ten million dependent calls per mechanism, 450 million measured calls, parity PASS. Median ns/call (MAD): direct 0.6344 (0.0007), cached 0.6348 (0.0008), guarded 0.6343 (0.0007), explicit IFUNC 0.8462 (0.0005), FMV 0.8453 (0.0006). Both IFUNC symbols LOCAL HIDDEN with IRELATIVE. IFUNC/FMV approximately 33% slower than direct, absolute penalty about 0.21 ns/call. Guarded identical implementations may be optimized into a single computation; inspect final assembly before interpreting conditional dispatch. Scheduling/frequency uncontrolled; executable-only dependent-call microbenchmark, not actual MathForge policy or kernel performance. Raw evidence retained locally. No production adoption justified yet.

### Assembly audit (MF-O06b.2)

Direct kernel is ADD/RET. Guarded kernel is ADRP/ADD/LDRB WZR/RET: volatile flag read retained but selection eliminated. Its timing is invalid as a conditional dispatch comparison. Explicit resolver is 12 bytes, FMV resolver 56 bytes. CPU affinity 0-7; frequency snapshot varies across cores and does not establish benchmark residency. Exact IFUNC call-site trampoline remains to be isolated. Repeat with opaque separate-TU implementations, real conditional selection and controlled affinity where supported.

### Controlled dispatch benchmark (MF-O06b.3)

Android runtime API 37, Clang/LLD 21.1.8, O2 PIC no LTO, separate implementation and dispatch translation units. All eight taskset CPU configurations passed parity. Assembly confirms guarded LDRB/CMP/conditional branch and distinct tail branches; cached loop LDR/BLR; direct BL; IFUNC and FMV calls to linker stubs, with two IRELATIVE relocations.

Median ns/call (direct, cached, guarded, IFUNC, FMV):

| CPU | Direct | Cached | Guarded | IFUNC | FMV |
|---|---:|---:|---:|---:|---:|
| 0 | .8332 | .8310 | 1.1129 | 1.1072 | 1.1076 |
| 1 | .8297 | .8303 | 1.1070 | 1.1077 | 1.1104 |
| 2 | .8282 | .8285 | 1.1049 | 1.1050 | 1.1045 |
| 3 | .8292 | .8290 | 1.1056 | 1.1048 | 1.1050 |
| 4 | .8289 | .8289 | 1.1056 | 1.1052 | 1.1054 |
| 5 | .8293 | .8288 | 1.1051 | 1.1053 | 1.1055 |
| 6 | .6345 | .6342 | .8454 | .8460 | .8461 |
| 7 | .6352 | .6347 | .8463 | .8461 | .8452 |

IFUNC and FMV approximately 33% slower than direct on this dependent increment microbenchmark; cached pointer approximately equal to direct; guarded approximately equal to IFUNC. No production adoption justified by this result. Guard is synthetic and predictable, not actual MathForge eligibility policy. Frequency and thermal state uncontrolled; no cross-platform or real-kernel conclusions. Raw source and evidence retained locally in mathforge-dispatch-controlled.qbSGmprx. Preserve benchmark source before cleanup; investigate representative kernels and SDK loading next. Do not cache execution authorization across calls.

### Reference reproduction (MF-O06b.4)

All three frozen source hashes verified. At a7bcba0, committed sources rebuilt on Android with Clang 21.1.8; two local hidden IFUNC symbols and IRELATIVE relocations, genuine conditional guard, parity PASS. CPU 6 medians ns/call: direct .6355, cached .6351, guarded .8461, IFUNC .8460, FMV .8462. All within 0.16% of original CPU 6 medians. Manual opt-in reference documented under benchmarks/research/dispatch. Initial dispatch study complete; cross-platform and production qualification remain open.

## Numerical workload feasibility (MF-O06c.1a)

Android runtime API 37, Clang 21.1.8 targeting API 24. Separate baseline armv8-a caller and armv8.2-a+dotprod implementation compiled and linked without LTO. OS HWCAP_ASIMDDP present. Explicit vdotq_s32 produced SDOT v0.4s, v1.16b, v2.16b followed by ADDV reduction; exact signed integer parity passed all 256 deterministic 16-element fixtures. Raw evidence: mathforge-dotprod.5ysSAw7I. This establishes instruction feasibility, not throughput or FMV specialization performance. Integer dot product is an isolated research workload, not an existing public DSP API.

### Preliminary integer dot kernel comparison (MF-O06c.1b)

Clang 21.1.8 O3 no LTO, CPU 6 pinned, hot repeated buffers, common function-pointer call mechanism. Scalar vectorization disabled; auto and explicit NEON armv8-a; explicit DOTPROD armv8.2-a+dotprod. SDOT present, all parity checks passed. Median ns/call:

| N | Scalar | Auto | NEON | DOTPROD |
|---:|---:|---:|---:|---:|
|16|4.440|2.535|1.058|1.058|
|32|9.133|1.687|1.054|1.054|
|64|23.650|2.320|2.109|2.109|
|128|58.268|3.444|2.952|2.952|
|256|140.038|5.958|6.423|4.639|
|1024|629.707|21.160|45.300|14.763|
|4096|2587.765|82.699|261.897|90.472|
|65536|41822.344|1299.635|5143.438|1709.948|

DOTPROD peaks at 42.65x scalar, 1.43x auto at N=1024; auto wins at N=4096 and 65536. Tiny measurements require assembly inspection and repetition; no dispersion reported, no frequency/thermal control, no FMV measured. Investigate compiler loop unrolling and accumulator dependencies; compare auto-vectorization with DOTPROD enabled and matched multiple-accumulator variants before drawing ISA conclusions. Raw evidence mathforge-dot-kernels.vxYicM33. No production preference established.

### Main-loop assembly inspection (MF-O06c.1c)

Scalar uses one MADD accumulator per element. Baseline auto-vectorized main loop processes 32 elements with eight independent vector accumulators (SMULL/SMULL2 and SADDW/SADDW2). Explicit NEON processes 16 with one accumulator and two dependent SADALP updates; explicit DOTPROD processes 16 with one SDOT accumulator. Both intrinsic functions contain compiler-generated vectorized remainder paths whose 32-element loops are unreachable after the main loop leaves fewer than 16 elements. Object text sizes scalar 76, auto 380, NEON 476, DOTPROD 376 bytes. Assembly confirms dependency structure, not its isolated causal contribution to timing. Next compare auto DOTPROD and multiple independent explicit accumulators.

### Accumulator scaling (MF-O06c.1d)

CPU 6, Clang O3, all four configurations passed parity; assembly confirms independent SDOT destinations. Normalized speedups versus each run's scalar baseline:

| N | Auto DOTPROD (4 run) | Explicit 1 | Explicit 2 | Explicit 4 | Explicit 8 |
|---:|---:|---:|---:|---:|---:|
|16|1.750|3.513|3.341|3.508|3.513|
|32|6.159|7.190|7.297|7.185|5.394|
|64|16.030|10.196|16.066|18.700|9.361|
|128|23.016|18.391|23.014|34.519|34.508|
|256|41.515|28.873|41.509|55.341|55.306|
|1024|66.333|42.053|63.569|82.986|81.895|
|4096|57.685|28.608|56.747|87.157|86.411|
|65536|43.867|24.369|43.711|43.622|43.616|

Four accumulators at N=4096: 33.669 ns vs baseline auto 93.699 ns (2.78x), auto DOTPROD 50.870 ns (1.51x). Object text auto-dot 292, explicit 1/2/4/8 416/448/484/572 bytes. Absolute baseline shifts between runs; compare within-run ratios provisionally, then collect all candidates in one rotating schedule with dispersion and thermal/frequency evidence. Four is a promising candidate, not a qualified preference. Raw evidence mathforge-dot-accumulators.5HwBsEwj. No FMV timing yet.

### Matched numerical comparison (MF-O06c.1e)

Eight candidates linked into one executable, 15 rotating measured rounds, CPUs 0 and 6 pinned separately, Clang 21.1.8 O3 no LTO. Both builds/executions passed (one executable, two runs); 160 exact fixture comparisons per CPU plus timed checksums. SDOT destinations verified. Median ns/call (CPU 0 / CPU 6):

| N | Scalar | Auto | NEON | Auto DOT | DOT1 | DOT2 | DOT4 | DOT8 |
|---:|---|---|---|---|---|---|---|---|
|16|4.570/4.787|2.609/2.737|1.085/1.137|2.610/2.735|1.302/1.365|1.302/1.365|1.302/1.369|1.302/1.365|
|32|9.348/9.797|1.953/2.047|1.085/1.137|1.519/1.592|1.302/1.365|1.302/1.365|1.302/1.365|1.736/1.820|
|64|24.344/25.522|2.387/2.502|2.170/2.274|1.519/1.592|2.387/2.502|1.519/1.592|1.302/1.365|2.604/2.729|
|128|60.107/62.898|3.545/3.715|3.074/3.185|2.605/2.730|3.300/3.412|2.605/2.729|1.737/1.820|1.737/1.820|
|256|144.084/150.996|6.131/6.426|6.578/7.048|3.472/3.639|4.992/5.232|3.472/3.639|2.605/2.730|2.604/2.730|
|1024|648.610/679.490|21.777/22.837|46.627/49.017|9.717/10.180|15.410/16.150|10.200/10.690|7.813/8.190|7.817/8.190|
|4096|2664.971/2794.939|84.259/88.326|269.257/282.085|46.416/48.670|93.113/97.580|46.616/48.776|29.175/30.575|30.535/31.989|
|65536|43964.167/45083.959|1366.198/1402.135|5396.302/5534.844|1001.250/1026.458|1807.083/1844.323|1012.031/1026.406|1005.261/1026.875|1001.459/1026.927|

DOT4 peak 91.34/91.41x scalar and 2.89x auto on both CPUs at 4096. Reported DOT4 MAD rounds to 0.000 ns at 4096 (not proof of zero variance). NEON wins at 16/32; DOT4 strong at 64–4096; auto DOT and multiple accumulator variants effectively tie at 65536. CPU6 scaling_max_freq declined 4742400 to 4396800 kHz across snapshots; temperature and frequency not continuously monitored. Hot buffers, one device, no production preference. Raw logs and source fingerprints retained in mathforge-dot-matched.k5A0RpIa. Next preserve exact source and compare dispatch with identical kernel bodies.

### Numerical dispatch feasibility (MF-O06c.2a)

Android executable with separate TUs, O3 PIC hidden no LTO: build and all 60 numerical parity checks passed, including guard fallback parity separately. Two local hidden IFUNC symbols and two R_AARCH64_IRELATIVE relocations. Explicit resolver 12 bytes, linked NOP/ADR/RET directly addresses DOTPROD-4 (444-byte function). FMV resolver 56 bytes, default and dotprod wrappers each 4-byte branch in object. Guard contains genuine volatile load/compare and two branch paths. Parity does not establish FMV selected specialized target; inspect resolved relocation slot and linked branches before timing. Existing feasibility driver calls all candidates via function pointers, so it cannot establish direct-call dispatch overhead. Evidence mathforge-numerical-dispatch.YPNVyEfx. No production change.

### Runtime selection (MF-O06c.2b)

Retained address references generate two IRELATIVE slots; address references themselves point to four-instruction IPLT stubs (ADRP/LDR/ADD/BR). Specialized FMV wrapper tail-branches directly to DOTPROD-4. Initial inspection lacked symbol references, then executable discovery incorrectly assumed an empty dlpi_name; corrected using AT_PHDR matching dlpi_phdr. Final probe on CPUs 0 and 6 passed: slot 0x5970 resolved to DOTPROD-4 offset 0xf48; slot 0x5978 resolved to specialized FMV wrapper offset 0xf0c. Distinct load bases 0x57ecd2c000 and 0x6423f3c000, both exit zero. Evidence mathforge-fmv-selection.QPfVuZjB/selection-fixed.log. Selection verified for this executable, not a general Android compatibility guarantee. Next compare separate native call loops using identical kernel bodies.

### Matched numerical dispatch timing (MF-O06c.2c)

Separate native call loops, O3 PIC hidden no LTO, identical intended DOTPROD-4 body, 15 rotating measured rounds plus warmup, CPUs 0 and 6. Build, checksum parity and benchmark passed on both. Direct BL, cached BLR (acquisition once per batch), guarded BL, IFUNC and FMV BL to linkage stubs; two IRELATIVE slots. Median overhead percentages relative to direct, columns cached/guarded/IFUNC/FMV:

| n | CPU 0 | CPU 6 |
|---:|---|---|
|0|3.90/19.12/15.29/23.09|-0.14/16.56/16.54/33.09|
|1|2.57/12.66/10.14/13.49|0.01/16.63/16.71/33.28|
|16|2.98/15.04/11.96/21.07|0.12/16.70/16.71/33.38|
|32|2.65/12.83/10.08/20.08|-0.08/16.63/16.63/33.30|
|64|1.75/9.97/7.74/10.01|0.81/16.87/16.36/31.16|
|128|1.23/7.63/5.64/7.42|1.68/13.77/13.62/25.13|
|256|1.31/4.99/3.67/5.23|1.80/10.88/9.81/18.97|
|1024|0.31/1.57/1.26/1.57|3.27/2.08/-0.13/2.48|
|4096|-0.03/0.39/0.32/5.02|1.36/1.80/2.25/14.32|
|65536|-0.69/-0.78/-0.88/-0.76|-0.04/-0.04/0.06/0.03|

CPU6 n=16 medians 1.385/1.387/1.617/1.617/1.848 ns (direct/cached/guarded/IFUNC/FMV), MAD <=0.002 ns. FMV n=4096 regression on both CPUs unexplained; do not attribute solely to wrapper. Frequency/thermal uncontrolled; hot buffers, predictable guard, one device. Runtime selection confirmed in preceding executable but not this timing executable. Preliminary recommendation: no Android production IFUNC adoption based on current evidence; retain portable policy and investigate cached implementation pointers subject to eligibility. Evidence mathforge-numerical-timing.hn5FXmpT. Source SHA256 bench.cpp d4e40ba9e6e56d5e274091ded47a76cd701e2ba531a268f9fb201e8dd21a92d5; loops.cpp 7cb14304c7c5a9a5ad5931c71db675f1e3d501f3270b16ddc428070f4483aa8b. Preserve sources and verify timing executable selection before closing.

### Independent reproduction (MF-O06c.2d/e)

All five numerical dispatch source SHA256 fingerprints matched at 6cd1d7c. Clean repository rebuild at 917dfd3 using Clang 21.1.8 aarch64 Android24 passed build, SDOT inspection, two IRELATIVE relocations, native call-path inspection and checksum parity on CPU6. Evidence mathforge-numerical-reference.udzIP10t/reference.log. At n=16 medians direct/cached/guarded/IFUNC/FMV 1.268/1.268/1.480/1.480/1.690 ns; relative overhead -0.05/16.66/16.68/33.27 percent for non-direct modes, within 0.17 percentage points of original. FMV n=4096 regression reproduced at 9.32 percent versus 14.32 percent previously; cause unresolved. Absolute timings vary, frequency not controlled. Timing executable runtime slot inspection remains pending. No production adoption recommended for Android based on current evidence.

### Binary reproducibility and Android disposition (MF-O06c.2f)

Original and independent repository timing executables compare byte-for-byte identical (SHA256 dd93981756f5b1e4f7bbb8c222bc552e637660303e52bc8d1dab3f0cd2d5d6ec). Automatic, dispatch and DOTPROD object hashes match earlier evidence. Linked IPLT stubs 0x9160 and 0x9170 reference slots 0xd590 and 0xd598; expected targets DOTPROD-4 0x422c and FMV specialized wrapper 0x41f0. Separate selection executable verified runtime resolution; timing executable slots were not independently inspected. This limitation is accepted for research closeout, not production qualification.

Initial Android investigation complete. Do not adopt explicit IFUNC or compiler FMV in the production SDK based on current evidence. Preserve conventional workload-aware policy and portable fallback; investigate cached implementation pointers only with eligibility checks preserved. Prioritize numerical kernel optimization. Retain standalone research sources and reproduction instructions. Linux x86-64, Raspberry Pi 4/5, older Android runtimes, full SDK/LTO/sanitizer compatibility and production downstream workloads remain unqualified; defer further investigation until justified. No release branch or production build changes.
