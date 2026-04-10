"""
Load TOML UI config with optional local overrides and env.

Default base file (kept for the ROS / Resource Optimization profile shipped in-repo)::

    <agent-chat-ui>/config/ros_ocp.toml

Override merge: ``config/local.toml`` (gitignored), then ``AGENT_STREAM_URL`` for the agent URL.
"""

from __future__ import annotations

import os
from pathlib import Path
import tomllib
from typing import Any

_ROOT = Path(__file__).resolve().parent
_CONFIG_DIR = _ROOT / "config"
_BASE = _CONFIG_DIR / "ros_ocp.toml"
_LOCAL = _CONFIG_DIR / "local.toml"


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, val in override.items():
        if key == "examples" and isinstance(val, dict):
            out["examples"] = val
        elif key in out and isinstance(out[key], dict) and isinstance(val, dict):
            out[key] = _deep_merge(out[key], val)
        else:
            out[key] = val
    return out


def load_ui_config() -> dict[str, Any]:
    with _BASE.open("rb") as f:
        cfg = tomllib.load(f)
    if _LOCAL.exists():
        with _LOCAL.open("rb") as f:
            cfg = _deep_merge(cfg, tomllib.load(f))
    url = os.environ.get("AGENT_STREAM_URL")
    if url:
        agent = dict(cfg.get("agent") or {})
        agent["stream_url"] = url
        cfg["agent"] = agent
    return cfg
