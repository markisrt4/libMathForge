"""NumPy parity for streaming native phase discrimination."""
import pytest

np = pytest.importorskip("numpy")
import mathforge


@pytest.mark.parametrize("dtype,cls", [
    (np.complex64, mathforge.PhaseDiscriminatorF32),
    (np.complex128, mathforge.PhaseDiscriminatorF64),
])
def test_phase_stream(dtype, cls):
    rng = np.random.default_rng(42)
    x = (rng.normal(size=4096) + 1j*rng.normal(size=4096)).astype(dtype)
    expected = np.angle(x * np.conj(np.concatenate((x[:1], x[:-1])))) * 0.75
    state = cls()
    actual = np.concatenate([state.process(x[:17], 0.75),
                             state.process(x[17:17], 0.75),
                             state.process(x[17:], 0.75)])
    np.testing.assert_allclose(actual, expected, rtol=2e-6, atol=2e-6)
    state.reset()
    np.testing.assert_allclose(state.process(x, 0.75), expected, rtol=2e-6, atol=2e-6)
    with pytest.raises(TypeError):
        state.process(x[::2])
