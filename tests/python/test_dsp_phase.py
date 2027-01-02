"""NumPy parity for streaming native phase discrimination."""
import mathforge
import numpy as np
import pytest


def test_phase_stream_f32() -> None:
    rng = np.random.default_rng(42)
    x = (rng.normal(size=4096) + 1j * rng.normal(size=4096)).astype(np.complex64)
    expected = np.angle(x * np.conj(np.concatenate((x[:1], x[:-1])))) * 0.75
    state = mathforge.PhaseDiscriminatorF32()
    actual = np.concatenate([state.process(x[:17], 0.75),
                             state.process(x[17:17], 0.75),
                             state.process(x[17:], 0.75)])
    assert actual.dtype == np.float32
    np.testing.assert_allclose(actual, expected, rtol=2e-6, atol=2e-6)
    state.reset()
    np.testing.assert_allclose(state.process(x, 0.75), expected, rtol=2e-6, atol=2e-6)
    with pytest.raises(TypeError):
        state.process(x[::2])


def test_phase_stream_f64() -> None:
    rng = np.random.default_rng(42)
    x = (rng.normal(size=4096) + 1j * rng.normal(size=4096)).astype(np.complex128)
    expected = np.angle(x * np.conj(np.concatenate((x[:1], x[:-1])))) * 0.75
    state = mathforge.PhaseDiscriminatorF64()
    actual = np.concatenate([state.process(x[:17], 0.75),
                             state.process(x[17:17], 0.75),
                             state.process(x[17:], 0.75)])
    assert actual.dtype == np.float64
    np.testing.assert_allclose(actual, expected, rtol=2e-6, atol=2e-6)
    state.reset()
    np.testing.assert_allclose(state.process(x, 0.75), expected, rtol=2e-6, atol=2e-6)
    with pytest.raises(TypeError):
        state.process(x[::2])
