"""Typed shapes for UI state and Gradio login chrome (single place for output tuples)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class LoginChromeState:
    """Maps to Gradio outputs for login bar + chat controls + example buttons."""

    session: dict[str, Any]
    status_markdown: str
    choices: list[tuple[str, str]]
    dropdown_value: str | None
    dropdown_interactive: bool
    login_enabled: bool
    logout_enabled: bool
    msg_placeholder: str
    msg_enabled: bool
    send_enabled: bool
    new_chat_enabled: bool
    examples_enabled: bool

    def to_gradio_tuple(self, n_example_prompts: int):
        import gradio as gr

        return (
            self.session,
            gr.Markdown(self.status_markdown),
            gr.Dropdown(
                choices=self.choices,
                value=self.dropdown_value,
                interactive=self.dropdown_interactive,
            ),
            gr.Button(interactive=self.login_enabled),
            gr.Button(interactive=self.logout_enabled),
            gr.Textbox(interactive=self.msg_enabled, placeholder=self.msg_placeholder),
            gr.Button(interactive=self.send_enabled),
            gr.Button(interactive=self.new_chat_enabled),
            *[gr.Button(interactive=self.examples_enabled) for _ in range(n_example_prompts)],
        )


def new_chat_session() -> dict[str, Any]:
    import uuid

    uid = str(uuid.uuid4())[:8]
    return {
        "user_key": None,
        "b64_token": None,
        "user_id": None,
        "thread_id": f"thread_{uid}",
        "session_id": f"session_{uid}",
    }
