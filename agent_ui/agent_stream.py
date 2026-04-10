"""HTTP SSE streaming from the agent /stream endpoint."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from typing import Any

import requests

from agent_ui.text import strip_leading_json_objects


def stream_assistant_text(
    stream_url: str,
    message: str,
    session: dict[str, Any],
    *,
    append_tool_plots: Callable[[str, list[str], str], str] | None,
    timeout: int = 300,
) -> Iterator[str]:
    """
    Yields assistant text chunks, then optionally one final chunk with structured
    tool charts appended (when append_tool_plots is set and tool JSON matches config).
    """
    payload = {
        "message": message,
        "user_id": session.get("user_id", "anonymous"),
        "stream_tokens": True,
        "thread_id": session["thread_id"],
        "session_id": session["session_id"],
        "token": session["b64_token"],
    }
    raw_tokens = ""
    last_yielded = ""
    tool_results: list[str] = []

    with requests.post(stream_url, json=payload, stream=True, timeout=timeout) as response:
        for line in response.iter_lines():
            if not line:
                continue
            decoded_line = line.decode("utf-8").strip()
            if not decoded_line or decoded_line.startswith(":"):
                continue
            if decoded_line == "[DONE]" or decoded_line == "data: [DONE]":
                continue
            try:
                if decoded_line.startswith("data: "):
                    decoded_line = decoded_line[6:]
                if decoded_line.startswith("event:"):
                    continue
                data = json.loads(decoded_line)
                msg_type = data.get("type")

                if msg_type == "token":
                    token = data.get("content", "")
                    if token and isinstance(token, str):
                        raw_tokens += token
                        cleaned = strip_leading_json_objects(raw_tokens)
                        if raw_tokens.lstrip().startswith("{") and cleaned == raw_tokens:
                            continue
                        if cleaned and cleaned != last_yielded:
                            last_yielded = cleaned
                            yield cleaned
                elif msg_type == "message":
                    content = data.get("content", {})
                    if isinstance(content, dict):
                        msg_role = content.get("type", "")
                        if msg_role == "tool":
                            tool_results.append(content.get("content", ""))
                            continue
                        text = content.get("content", "")
                        if text:
                            text = strip_leading_json_objects(text)
                        if text and text.lstrip().startswith("{"):
                            continue
                        sources = content.get("sources", [])
                        if sources and text:
                            source_labels = [s.get("label", "") for s in sources if s.get("label")]
                            if source_labels:
                                text += "\n\n**Sources:** " + ", ".join(source_labels)
                        if text and not raw_tokens:
                            last_yielded = text
                            yield text
            except json.JSONDecodeError:
                continue

    if append_tool_plots and tool_results:
        extra = append_tool_plots(message, tool_results, last_yielded)
        if extra:
            yield extra
