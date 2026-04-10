"""Launch the Gradio UI for agent-chat-ui: load config, identity store, and open the app."""

from __future__ import annotations

from pathlib import Path

from agent_ui.gradio_app import launch_demo
from agent_ui.identity_config import build_identity_json_settings
from agent_ui.identity_store import IdentityStore
from ui_config import load_ui_config

_APP_DIR = Path(__file__).resolve().parent


def main() -> None:
    cfg = load_ui_config()
    store = IdentityStore(
        _APP_DIR / cfg["identity"]["identities_dir"],
        int(cfg["identity"]["stale_timeout_seconds"]),
        build_identity_json_settings(cfg),
    )
    launch_demo(cfg, store)


if __name__ == "__main__":
    main()
