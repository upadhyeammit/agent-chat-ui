# agent-chat-ui

A small [Gradio](https://www.gradio.app/) web UI for the agent HTTP streaming API: optional login identities (JSON files), streaming chat, and optional matplotlib charts when tool results match a configurable JSON shape. The in-repo profile targets **ROS / Resource Optimization**; behavior is driven by TOML, not hardcoded product strings.

## Prerequisites

- **Python 3.11+** (`tomllib` for configuration).
- An **agent** reachable at the configured stream URL (default `http://localhost:8010/api/v1/stream` in `config/ros_ocp.toml`).
- **matplotlib** when structured tool charts are enabled (`requirements.txt`).

## Installation

1. Clone and enter this directory:

   ```bash
   git clone https://github.com/<org-or-user>/agent-chat-ui.git
   cd agent-chat-ui
   ```

2. Create and activate a virtual environment (recommended):

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate   # Linux / macOS
   # .venv\Scripts\activate    # Windows
   ```

3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

## Configuration

### Default config path

`ui_config.py` loads, in order:

1. **Base:** `config/ros_ocp.toml` (path is fixed in code; ROS profile shipped with the repo).
2. **Overrides:** `config/local.toml` if it exists (gitignored; copy from `config/local.toml.example`).
3. **Environment:** `AGENT_STREAM_URL` overrides the agent stream URL after TOML merge.

### What you can change in TOML

| Area | Section / keys | Notes |
|------|----------------|--------|
| Agent URL | `[agent].stream_url` or `AGENT_STREAM_URL` | |
| UI copy & buttons | `[ui]` | Titles, placeholders, button labels, thinking message |
| Identity files | `[identity]` | `identities_dir`, timeouts, **`file_payload_key`**, **`token_envelope_key`**, display field keys — defaults match Insights-style ROS tokens |
| Tool charts | `[features].tool_result_charts` | Legacy: `recommendation_charts` |
| Chart JSON paths | `[tool_plots.json]` | **`group_block_key`**, **`terms_map_key`**, series keys, etc. ROS uses `recommendations` / `recommendation_terms`; legacy keys `recommendations_root_key` / `recommendation_terms_key` still work |
| Example prompts | `[examples].prompts` | |
| Term labels for charts | `[term_labels]` | |
| Chart titles & style | `[charts]` | |

**Identities:** put one JSON file per login under the configured directory (default `sample_identities/`). Do not commit real production tokens; use synthetic demos for public repos.

**Example — override agent URL only:**

```bash
export AGENT_STREAM_URL=http://127.0.0.1:8010/api/v1/stream
```

## Usage

```bash
python launch_ui.py
```

The app binds to **0.0.0.0**; use the URL printed in the terminal. Flow: select identity → **Login** → chat. Optional charts append when `tool_result_charts` is on and tool JSON matches `[tool_plots.json]`.

Disable structured tool charts in `config/local.toml`:

```toml
[features]
tool_result_charts = false
```

## Project layout

| Path | Purpose |
|------|---------|
| `launch_ui.py` | Entry: load config, identity store, launch Gradio |
| `ui_config.py` | Merge TOML, apply `AGENT_STREAM_URL` |
| `config/ros_ocp.toml` | Default ROS-oriented profile |
| `config/local.toml` | Optional overrides (gitignored) |
| `sample_identities/` | Demo identity JSON (directory name from `[identity]`) |
| `agent_ui/gradio_app.py` | Gradio layout and handlers |
| `agent_ui/agent_stream.py` | HTTP SSE client for the agent |
| `agent_ui/tool_plots.py` | Optional structured-tool charts |
| `agent_ui/plot_config.py` | Tool JSON path and chart style settings |
| `agent_ui/identity_config.py` | Identity file / token envelope settings |
| `agent_ui/identity_store.py` | Load identities, claim/release sessions |

## How to contribute

1. **Issues and PRs** are welcome; larger behavior changes benefit from an issue first.
2. Prefer **TOML** for product copy, identity layout, and tool JSON navigation — avoid hardcoding those in Python.
3. **Secrets:** no API keys or real identity payloads in the repo; keep `local.toml` out of git.
4. Update **`requirements.txt`** if you add dependencies.
5. Match existing **`agent_ui/`** patterns: small modules, minimal unrelated churn.
