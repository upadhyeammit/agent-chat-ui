"""Assemble Gradio Blocks: identity chrome, chat, streaming."""

from __future__ import annotations

import uuid
from typing import Any

import gradio as gr
import requests

from agent_ui.agent_stream import stream_assistant_text
from agent_ui.identity_store import IdentityStore
from agent_ui.models import LoginChromeState, new_chat_session
from agent_ui.tool_plots import build_tool_plot_appender, tool_result_charts_enabled

CUSTOM_CSS = """
.message img {
    width: 100% !important;
    max-width: 100% !important;
    height: auto !important;
    border-radius: 8px;
    margin: 8px 0;
}
.identity-bar {
    padding: 8px 0;
}
"""


def build_demo(cfg: dict[str, Any], store: IdentityStore) -> gr.Blocks:
    ui = cfg["ui"]
    prompts: list[str] = list(cfg["examples"]["prompts"])
    n_ex = len(prompts)
    agent_url = cfg["agent"]["stream_url"]
    features = cfg.get("features", {})
    plot_append = build_tool_plot_appender(
        cfg,
        enabled=tool_result_charts_enabled(features),
    )

    def available() -> list[tuple[str, str]]:
        return store.available_choices()

    def chrome_need_selection(session: dict) -> LoginChromeState:
        return LoginChromeState(
            session=session,
            status_markdown=ui["status_select_identity"],
            choices=available(),
            dropdown_value=None,
            dropdown_interactive=True,
            login_enabled=True,
            logout_enabled=False,
            msg_placeholder=ui["chat_placeholder_disabled"],
            msg_enabled=False,
            send_enabled=False,
            new_chat_enabled=False,
            examples_enabled=False,
        )

    def chrome_invalid_key(session: dict) -> LoginChromeState:
        return LoginChromeState(
            session=session,
            status_markdown=ui["status_identity_not_found"],
            choices=available(),
            dropdown_value=None,
            dropdown_interactive=True,
            login_enabled=True,
            logout_enabled=False,
            msg_placeholder=ui["chat_placeholder_disabled"],
            msg_enabled=False,
            send_enabled=False,
            new_chat_enabled=False,
            examples_enabled=False,
        )

    def chrome_claim_failed(session: dict) -> LoginChromeState:
        return LoginChromeState(
            session=session,
            status_markdown=ui["status_claimed"],
            choices=available(),
            dropdown_value=None,
            dropdown_interactive=True,
            login_enabled=True,
            logout_enabled=False,
            msg_placeholder=ui["chat_placeholder_disabled"],
            msg_enabled=False,
            send_enabled=False,
            new_chat_enabled=False,
            examples_enabled=False,
        )

    def chrome_logged_in(session: dict, selected_key: str, identity: dict) -> LoginChromeState:
        return LoginChromeState(
            session=session,
            status_markdown=_logged_in_markdown(ui, identity),
            choices=available(),
            dropdown_value=selected_key,
            dropdown_interactive=False,
            login_enabled=False,
            logout_enabled=True,
            msg_placeholder=ui["chat_placeholder_enabled"],
            msg_enabled=True,
            send_enabled=True,
            new_chat_enabled=True,
            examples_enabled=True,
        )

    with gr.Blocks(title=ui["page_title"]) as demo:
        session_state = gr.State(value=new_chat_session)

        gr.Markdown(ui["header_markdown"])

        with gr.Row(elem_classes="identity-bar"):
            identity_dd = gr.Dropdown(
                choices=available(),
                label=ui["dropdown_label"],
                interactive=True,
                scale=4,
            )
            login_btn = gr.Button(ui.get("button_login", "Login"), variant="primary", scale=1)
            logout_btn = gr.Button(ui.get("button_logout", "Log out"), variant="stop", scale=1, interactive=False)
            refresh_btn = gr.Button(ui.get("button_refresh", "Refresh list"), variant="secondary", scale=1)

        status_md = gr.Markdown(ui["status_please_login"])

        chatbot = gr.Chatbot(height=500, show_label=False)

        with gr.Row():
            msg = gr.Textbox(
                placeholder=ui["chat_placeholder_disabled"],
                show_label=False,
                scale=9,
                container=False,
                interactive=False,
            )
            submit_btn = gr.Button(ui.get("button_send", "Send"), variant="primary", scale=1, interactive=False)

        with gr.Row():
            new_chat_btn = gr.Button(ui.get("button_new_chat", "New chat"), variant="secondary", scale=0, interactive=False)

        gr.Markdown(ui["try_asking_label"])
        with gr.Row():
            example_buttons = [gr.Button(p, variant="secondary", size="sm", interactive=False) for p in prompts]

        def do_heartbeat(session: dict):
            store.heartbeat(session.get("user_key"))
            return session

        def refresh_dropdown():
            return gr.Dropdown(choices=available(), value=None)

        def handle_login(selected_key: str | None, session: dict):
            if not selected_key:
                return chrome_need_selection(session).to_gradio_tuple(n_ex)
            if selected_key not in store:
                return chrome_invalid_key(session).to_gradio_tuple(n_ex)
            if not store.claim(selected_key):
                return chrome_claim_failed(session).to_gradio_tuple(n_ex)

            identity = store[selected_key]
            uid = str(uuid.uuid4())[:8]
            new_sess = {
                "user_key": selected_key,
                "b64_token": identity["b64_token"],
                "user_id": identity["user_id"],
                "thread_id": f"thread_{uid}",
                "session_id": f"session_{uid}",
            }
            return chrome_logged_in(new_sess, selected_key, identity).to_gradio_tuple(n_ex)

        def handle_logout(session: dict):
            """Logout outputs match login plus cleared chatbot before example prompts."""
            store.release(session.get("user_key"))
            fresh = new_chat_session()
            st = LoginChromeState(
                session=fresh,
                status_markdown=ui["status_logged_out"],
                choices=available(),
                dropdown_value=None,
                dropdown_interactive=True,
                login_enabled=True,
                logout_enabled=False,
                msg_placeholder=ui["chat_placeholder_disabled"],
                msg_enabled=False,
                send_enabled=False,
                new_chat_enabled=False,
                examples_enabled=False,
            )
            t = st.to_gradio_tuple(n_ex)
            # t: session … new_chat_btn, *examples → insert cleared chat before examples
            return (*t[:8], [], *t[8:])

        def handle_new_chat(session: dict):
            uid = str(uuid.uuid4())[:8]
            session["thread_id"] = f"thread_{uid}"
            session["session_id"] = f"session_{uid}"
            return session, [], ""

        def respond(message: str, chat_history: list, session: dict):
            if not session.get("b64_token"):
                yield chat_history + [{"role": "assistant", "content": ui["login_first"]}], "", session
                return
            if not message.strip():
                yield chat_history, "", session
                return

            store.heartbeat(session.get("user_key"))
            chat_history = chat_history + [{"role": "user", "content": message}]
            yield chat_history + [{"role": "assistant", "content": ui.get("thinking_placeholder", "Thinking…")}], "", session

            assistant_message = ""
            try:
                for partial in stream_assistant_text(
                    agent_url,
                    message,
                    session,
                    append_tool_plots=plot_append,
                ):
                    assistant_message = partial
                    yield chat_history + [{"role": "assistant", "content": assistant_message}], "", session

                if not assistant_message:
                    yield chat_history + [{"role": "assistant", "content": ui["no_response"]}], "", session
            except requests.exceptions.ConnectionError:
                yield chat_history + [
                    {"role": "assistant", "content": ui["connection_error"].format(url=agent_url)}
                ], "", session
            except Exception as e:
                yield chat_history + [{"role": "assistant", "content": f"Error: {e!s}"}], "", session

        login_outputs = [
            session_state,
            status_md,
            identity_dd,
            login_btn,
            logout_btn,
            msg,
            submit_btn,
            new_chat_btn,
            *example_buttons,
        ]
        login_btn.click(handle_login, inputs=[identity_dd, session_state], outputs=login_outputs)

        logout_outputs = [
            session_state,
            status_md,
            identity_dd,
            login_btn,
            logout_btn,
            msg,
            submit_btn,
            new_chat_btn,
            chatbot,
            *example_buttons,
        ]
        logout_btn.click(handle_logout, inputs=[session_state], outputs=logout_outputs)

        refresh_btn.click(refresh_dropdown, outputs=[identity_dd])
        new_chat_btn.click(handle_new_chat, inputs=[session_state], outputs=[session_state, chatbot, msg])

        msg.submit(
            respond,
            [msg, chatbot, session_state],
            [chatbot, msg, session_state],
            show_progress="hidden",
        )
        submit_btn.click(
            respond,
            [msg, chatbot, session_state],
            [chatbot, msg, session_state],
            show_progress="hidden",
        )

        for btn in example_buttons:
            btn.click(lambda t: t, inputs=[btn], outputs=[msg])

        demo.load(
            do_heartbeat,
            inputs=[session_state],
            outputs=[session_state],
            every=30,
        )

    return demo


def _logged_in_markdown(ui: dict[str, str], identity: dict[str, Any]) -> str:
    display = identity["display_name"]
    ref = identity.get("reference", "")
    ref_text = ui["ref_suffix"].format(reference=ref) if ref else ""
    return ui["logged_in_prefix"].format(display=display) + ref_text


def launch_demo(cfg: dict[str, Any], store: IdentityStore) -> None:
    demo = build_demo(cfg, store)
    demo.launch(
        server_name="0.0.0.0",
        theme=gr.themes.Soft(),
        css=CUSTOM_CSS,
        max_threads=40,
    )
