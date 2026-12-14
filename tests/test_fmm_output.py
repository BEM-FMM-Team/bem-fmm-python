import ctypes

import pytest

import bemfmm.charge.fmm3d as fmm3d

# ucrtbase on windows has no printf export, it is inline in the headers
_puts = fmm3d._native_c_runtime().puts
_puts.argtypes = [ctypes.c_char_p]
_puts.restype = ctypes.c_int


def test_native_fmm_output_filters_only_reallocation(monkeypatch, capfd):
    def fake_lfmm3d(*args, **kwargs):
        _puts(b" Reallocating\nFMM warning")
        return "result"

    monkeypatch.setattr(fmm3d, "_lfmm3d", fake_lfmm3d)

    assert fmm3d.lfmm3d() == "result"
    assert capfd.readouterr().out == "FMM warning\n"


def test_native_fmm_output_is_forwarded_if_fmm_raises(monkeypatch, capfd):
    def failing_lfmm3d(*args, **kwargs):
        _puts(b"Reallocating\nFMM error")
        raise RuntimeError("native failure")

    monkeypatch.setattr(fmm3d, "_lfmm3d", failing_lfmm3d)

    with pytest.raises(RuntimeError, match="native failure"):
        fmm3d.lfmm3d()
    assert capfd.readouterr().out == "FMM error\n"
