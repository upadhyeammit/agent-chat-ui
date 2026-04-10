"""Load JSON identities and enforce single-session claims per identity key."""

from __future__ import annotations

import base64
import json
import threading
import time
from pathlib import Path
from typing import Any

from agent_ui.identity_config import IdentityJsonSettings


class IdentityStore:
    def __init__(
        self,
        identities_dir: Path,
        stale_timeout_seconds: int,
        json_settings: IdentityJsonSettings | None = None,
    ) -> None:
        self._dir = identities_dir
        self._stale_timeout = stale_timeout_seconds
        self._json = json_settings or IdentityJsonSettings()
        self._by_key: dict[str, dict[str, Any]] = {}
        self._active: dict[str, float] = {}
        self._lock = threading.Lock()
        self.reload()

    def reload(self) -> None:
        self._by_key.clear()
        if not self._dir.is_dir():
            return
        jk = self._json
        for path in sorted(self._dir.glob("*.json")):
            try:
                data = json.loads(path.read_text())
                key = path.stem
                inner = data[jk.file_payload_key]
                envelope = {jk.token_envelope_key: inner}
                self._by_key[key] = {
                    "display_name": data.get(jk.display_name_key, key),
                    "user_id": data.get(jk.user_id_key, key),
                    "reference": data.get(jk.reference_key, ""),
                    "b64_token": base64.b64encode(
                        json.dumps(envelope).encode()
                    ).decode(),
                }
            except (json.JSONDecodeError, KeyError, TypeError):
                continue

    def __contains__(self, key: str) -> bool:
        return key in self._by_key

    def __getitem__(self, key: str) -> dict[str, Any]:
        return self._by_key[key]

    def _cleanup_stale(self) -> None:
        now = time.time()
        stale = [k for k, t in self._active.items() if now - t > self._stale_timeout]
        for k in stale:
            del self._active[k]

    def available_choices(self) -> list[tuple[str, str]]:
        with self._lock:
            self._cleanup_stale()
            return [
                (v["display_name"], k)
                for k, v in self._by_key.items()
                if k not in self._active
            ]

    def claim(self, key: str) -> bool:
        with self._lock:
            self._cleanup_stale()
            if key in self._active:
                return False
            self._active[key] = time.time()
            return True

    def release(self, key: str | None) -> None:
        if not key:
            return
        with self._lock:
            self._active.pop(key, None)

    def heartbeat(self, key: str | None) -> None:
        if not key:
            return
        with self._lock:
            if key in self._active:
                self._active[key] = time.time()
