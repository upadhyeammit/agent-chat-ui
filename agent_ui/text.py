"""Text helpers for streamed LLM output."""


def strip_leading_json_objects(text: str) -> str:
    """Remove one or more leading JSON objects so markdown can render after structured prefixes."""
    stripped = text.lstrip()
    while stripped.startswith("{"):
        depth = 0
        end = -1
        for i, ch in enumerate(stripped):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = i
                    break
        if end == -1:
            break
        after = stripped[end + 1 :].lstrip()
        if not after:
            break
        stripped = after
    if stripped == text.lstrip():
        return text
    return stripped
