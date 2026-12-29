"""Validation and transport behavior for optional generation backends."""
from __future__ import annotations

import pytest

from oilpainting_studio.canvas3d.backends import ConditionalBackend, probe_comfy_readiness, validate_condition_channels


@pytest.mark.parametrize("backend,channels", [
    (ConditionalBackend.WAN_DEPTH, {"depth"}),
    (ConditionalBackend.LTX_GUIDE, {"clay"}),
])
def test_supported_backend_channels(backend, channels):
    validate_condition_channels(backend, channels)


@pytest.mark.parametrize("backend,channels", [
    (ConditionalBackend.WAN_DEPTH, {"normal"}),
    (ConditionalBackend.LTX_GUIDE, {"depth"}),
    (ConditionalBackend.WAN_DEPTH, {"relation"}),
    (ConditionalBackend.LTX_GUIDE, {"edge", "clay"}),
])
def test_unsupported_channels_fail_closed(backend, channels):
    with pytest.raises(ValueError, match="not injected|requires only"):
        validate_condition_channels(backend, channels)


def test_local_probe_does_not_claim_generation(monkeypatch):
    class DummyClient:
        def __init__(self, **kwargs):
            pass
        def __enter__(self):
            raise RuntimeError("offline")
        def __exit__(self, *args):
            return False

    monkeypatch.setattr("httpx.Client", DummyClient)
    result = probe_comfy_readiness(timeout=0.01)
    assert not result["reachable"]
    assert result["error_type"] == "RuntimeError"
    assert not result["actual_generation_submitted"]
    assert not result["generative_inference_verified"]
