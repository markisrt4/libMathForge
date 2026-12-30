# Streaming phase discrimination

MathForge::DSP provides PhaseDiscriminator<float> and PhaseDiscriminator<double>.
The algorithm is extracted from libSDRForge's FM multiplex discriminator
(commit 1f126b67669b7635025aa7f5c1fca2ff6a6fd7c0), excluding its DC filter
and radio-specific scaling policy. Each output is arg(current * conj(previous))
times scale. The first sample uses itself as predecessor; empty blocks preserve
state. Input/output spans must be disjoint and equal in length. No intermediate
arrays are allocated. Standard floating-point complex arithmetic applies,
including overflow and nonfinite propagation.

Python PhaseDiscriminatorF32/F64 accept aligned contiguous one-dimensional
complex64/complex128 arrays respectively, without implicit conversion, and
allocate a corresponding real output. Calls retain the GIL. Reset before
reusing a state for an unrelated stream. Numerical parity is tolerance-based,
not bitwise. Performance has not yet been qualified.
