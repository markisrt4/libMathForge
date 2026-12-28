# libMathForge contributor policy
Inspect, reuse, extend; commonize before specializing.
- Native C++20 is authoritative. Optional Python bindings must call native algorithms.
- Use namespace mathforge, SI units, explicit radians, reference frames and Earth models. Document public APIs with Doxygen.
- Preserve numerical contracts, tolerances, invalid-input behavior and source attribution from downstream implementations.
- No domain-library dependencies, mandatory Python, automatic dependency downloads or duplicate provisioning infrastructure.
- Work only on approved branches; check MERGE_HEAD before switching. Preserve unrelated changes. No merges, releases or workflow dispatch without approval.
- Agents implement and write regression tests; maintainer runs builds, tests, lint, qualification and benchmarks. Never claim unrun tests passed.
- Keep temporary diagnostics in TMPDIR, use forge-clipboard and preserve exit status.
