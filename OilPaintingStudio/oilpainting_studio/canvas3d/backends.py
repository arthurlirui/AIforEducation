"""Explicit limits of available reconstruction and conditional-video backends."""
from __future__ import annotations

from enum import StrEnum


class ConditionalBackend(StrEnum):
    WAN_DEPTH = "wan_depth"
    LTX_GUIDE = "ltx_guide"


SUPPORTED_CHANNELS = {
    ConditionalBackend.WAN_DEPTH: frozenset({"depth"}),
    ConditionalBackend.LTX_GUIDE: frozenset({"clay"}),
}


def validate_condition_channels(backend: ConditionalBackend | str, channels: set[str] | frozenset[str]) -> None:
    """Reject unsupported injection rather than pretending all passes are used.

    Additional G-buffer channels remain useful for verification and refinement;
    currently they are not advertised as injected into the existing Wan/LTX
    ComfyUI workflows.
    """
    backend = ConditionalBackend(backend)
    requested = frozenset(channels)
    if {"normal", "edge", "relation"} & requested:
        raise ValueError("normal/edge/relation are not injected by the current backends")
    unknown = requested - {"depth", "clay"}
    if unknown:
        raise ValueError(f"unknown condition channels: {sorted(unknown)}")
    if not requested.issubset(SUPPORTED_CHANNELS[backend]):
        raise ValueError(f"{backend.value} requires only {sorted(SUPPORTED_CHANNELS[backend])}")


def probe_comfy_readiness(host: str = "127.0.0.1", port: int = 8188, timeout: float = 1.0) -> dict:
    """Read-only localhost health probe; never submits or claims a generation."""
    import httpx
    result = {
        "host": host,
        "port": port,
        "reachable": False,
        "actual_generation_submitted": False,
        "generative_inference_verified": False,
    }
    url = f"http://{host}:{port}/system_stats"
    try:
        with httpx.Client(trust_env=False, timeout=timeout) as client:
            response = client.get(url)
            response.raise_for_status()
            stats = response.json()
        result.update({"reachable": True, "system_stats_observed": isinstance(stats, dict)})
    except Exception as error:  # Discovery test records failure, it must not crash experiments.
        result["error_type"] = type(error).__name__
    return result
