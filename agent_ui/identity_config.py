"""Configurable identity file layout and token envelope (ROS profile = default keys)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class IdentityJsonSettings:
    """
    How to read each JSON file in the configured identity directory and build the JSON that is base64-encoded
    for the agent ``token`` field.

    ROS defaults: read nested object under ``identity``, send ``{"identity": <object>}``.
    """

    file_payload_key: str = "identity"
    token_envelope_key: str = "identity"
    display_name_key: str = "display_name"
    user_id_key: str = "user_id"
    reference_key: str = "reference"


def build_identity_json_settings(cfg: dict[str, Any]) -> IdentityJsonSettings:
    id_sec = cfg.get("identity") or {}
    return IdentityJsonSettings(
        file_payload_key=id_sec.get("file_payload_key", "identity"),
        token_envelope_key=id_sec.get("token_envelope_key", "identity"),
        display_name_key=id_sec.get("display_name_key", "display_name"),
        user_id_key=id_sec.get("user_id_key", "user_id"),
        reference_key=id_sec.get("reference_key", "reference"),
    )
