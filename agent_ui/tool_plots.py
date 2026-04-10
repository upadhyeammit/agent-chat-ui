"""
Render optional matplotlib charts from **structured tool JSON** returned in the chat stream.

This is not specific to “recommendations”: it walks whatever shape you declare under
``[tool_plots.json]`` in config (nested groups → per-group ``plots`` → time series).
The ROS / Resource Optimization profile happens to use API keys named ``recommendations`` /
``recommendation_terms``; another agent could use ``widgets`` / ``widget_terms`` with the same code.

When ``[features].tool_result_charts`` is true and tool payloads match the schema, CPU/memory
box plots are appended after the assistant text. Set the feature to false for a plain chat UI.
"""

from __future__ import annotations

import base64
import io
import json
from collections.abc import Iterator
from datetime import datetime
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

from agent_ui.plot_config import (
    ChartStyle,
    ResourceFilterSettings,
    ToolPlotJsonPaths,
    ToolPlotStatKeys,
    build_tool_plot_settings,
)


def detect_resource_filter(message: str, rf: ResourceFilterSettings) -> str:
    if rf.mode == "both":
        return "both"
    msg = message.lower()
    only_cpu = (
        (("only" in msg or "just" in msg) and "cpu" in msg and "memory" not in msg and "mem" not in msg)
        or ("cpu" in msg and "no memory" in msg)
    )
    only_mem = (
        (("only" in msg or "just" in msg) and ("memory" in msg or "mem" in msg) and "cpu" not in msg)
        or (("memory" in msg or "mem" in msg) and "no cpu" in msg)
    )
    if only_cpu:
        return "cpu"
    if only_mem:
        return "memory"
    return "both"


def _fig_to_base64(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode()


def _style_boxplot(ax, bp, color, positions, short_labels, title, ylabel, fmt):
    for box in bp["boxes"]:
        box.set_facecolor(color)
        box.set_alpha(0.75)
        box.set_edgecolor("#333333")
        box.set_linewidth(1.2)
    for whisker in bp["whiskers"]:
        whisker.set_color("#555555")
        whisker.set_linewidth(1.0)
        whisker.set_linestyle("--")
    for cap in bp["caps"]:
        cap.set_color("#555555")
        cap.set_linewidth(1.2)
    for median in bp["medians"]:
        median.set_color("#E74C3C")
        median.set_linewidth(2.5)

    ax.set_xticks(positions)
    ax.set_xticklabels(short_labels, fontsize=11, rotation=25, ha="right")
    ax.set_title(title, fontsize=15, fontweight="bold", pad=12)
    ax.set_ylabel(ylabel, fontsize=13, labelpad=8)
    ax.tick_params(axis="y", labelsize=11)
    ax.yaxis.set_major_formatter(ticker.FormatStrFormatter(fmt))
    ax.grid(axis="y", linestyle="--", alpha=0.35, color="#999999")
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _add_legend(fig, style: ChartStyle):
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    legend_elements = [
        Patch(facecolor="#CCCCCC", edgecolor="#333333", label=style.legend_box),
        Line2D([0], [0], color="#E74C3C", linewidth=2.5, label=style.legend_median),
        Line2D([0], [0], color="#555555", linewidth=1, linestyle="--", label=style.legend_whiskers),
    ]
    fig.legend(
        handles=legend_elements,
        loc="lower center",
        ncol=3,
        fontsize=11,
        frameon=True,
        fancybox=True,
        shadow=False,
        edgecolor="#CCCCCC",
        bbox_to_anchor=(0.5, -0.01),
    )


def _render_single_chart(
    stats, positions, short_labels, title, ylabel, color, fmt, style: ChartStyle
) -> str:
    fig, ax = plt.subplots(figsize=(18, 6), facecolor="#FAFAFA")
    width = max(0.45, 0.85 - 0.05 * len(positions))
    bp = ax.bxp(stats, positions=positions, showfliers=False, patch_artist=True, widths=width)
    _style_boxplot(ax, bp, color, positions, short_labels, title, ylabel, fmt)
    _add_legend(fig, style)
    fig.subplots_adjust(bottom=0.22, top=0.88, left=0.06, right=0.97)
    b64 = _fig_to_base64(fig)
    return (
        f'<img src="data:image/png;base64,{b64}" '
        f'style="width:100%;max-width:100%;border-radius:8px;margin:8px 0;" '
        f'alt="{title}">'
    )


def _stat_box(series: dict[str, Any], sk: ToolPlotStatKeys) -> dict[str, float]:
    return {
        "med": series.get(sk.median, 0),
        "q1": series.get(sk.q1, 0),
        "q3": series.get(sk.q3, 0),
        "whislo": series.get(sk.min_key, 0),
        "whishi": series.get(sk.max_key, 0),
    }


def _iter_plot_jobs(
    data: dict[str, Any],
    paths: ToolPlotJsonPaths,
) -> Iterator[tuple[str, dict[str, Any], str]]:
    """Yield (group_key, plots_object, container_heading) for each chart payload in tool JSON."""

    def from_payload(payload: dict[str, Any], default_container: str) -> Iterator[tuple[str, dict[str, Any], str]]:
        root = payload.get(paths.group_block_key)
        if not isinstance(root, dict):
            return
        terms = root.get(paths.terms_map_key)
        if not isinstance(terms, dict):
            return
        cname = payload.get(paths.container_key, default_container)
        if not isinstance(cname, str):
            cname = str(cname) if cname else default_container
        for group_key, term_data in terms.items():
            if isinstance(term_data, dict) and paths.plots_key in term_data:
                yield group_key, term_data[paths.plots_key], cname

    yield from from_payload(data, data.get(paths.container_key, ""))

    alt = paths.alternate_list_key
    if alt:
        lst = data.get(alt)
        if isinstance(lst, list):
            for item in lst:
                if isinstance(item, dict):
                    yield from from_payload(item, item.get(paths.container_key, ""))


def _render_box_plots_for_term(
    term_name: str,
    plots_obj: dict[str, Any],
    resource_filter: str,
    *,
    term_labels: dict[str, str],
    charts: dict[str, str],
    paths: ToolPlotJsonPaths,
    stats_keys: ToolPlotStatKeys,
    style: ChartStyle,
) -> str:
    plots_data = plots_obj.get(paths.plots_data_key, {})
    if not isinstance(plots_data, dict) or not plots_data:
        return ""

    timestamps = sorted(plots_data.keys())
    if not timestamps:
        return ""

    short_labels = []
    for ts in timestamps:
        try:
            dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            short_labels.append(dt.strftime("%b %d, %H:%M"))
        except ValueError:
            short_labels.append(ts[:16])

    cpu_stats = []
    mem_stats = []
    cpu_unit = ""
    mem_unit = ""
    ck = paths.series_cpu_key
    mk = paths.series_memory_key
    sk = stats_keys

    for ts in timestamps:
        point = plots_data[ts]
        if not isinstance(point, dict):
            continue
        cpu = point.get(ck) or {}
        mem = point.get(mk) or {}
        if not isinstance(cpu, dict):
            cpu = {}
        if not isinstance(mem, dict):
            mem = {}
        if not cpu_unit:
            cpu_unit = cpu.get(sk.format_key, "")
        if not mem_unit:
            mem_unit = mem.get(sk.format_key, "")
        cpu_stats.append(_stat_box(cpu, sk))
        mem_stats.append(_stat_box(mem, sk))

    if not cpu_stats:
        return ""

    n_points = plots_obj.get(paths.datapoints_key, len(timestamps))
    label = term_labels.get(term_name, term_name)
    positions = list(range(len(cpu_stats)))
    cpu_title = charts.get("cpu_title", "CPU — {label}  ({n_points} data points)").format(
        label=label, n_points=n_points
    )
    mem_title = charts.get(
        "memory_title", "Memory — {label}  ({n_points} data points)"
    ).format(label=label, n_points=n_points)
    cpu_fallback = charts.get("cpu_fallback_unit", "")
    mem_fallback = charts.get("memory_fallback_unit", "")

    out: list[str] = []
    if resource_filter in ("both", "cpu"):
        out.append(
            _render_single_chart(
                cpu_stats,
                positions,
                short_labels,
                cpu_title,
                cpu_unit or cpu_fallback,
                style.cpu_color,
                style.cpu_value_format,
                style,
            )
        )
    if resource_filter in ("both", "memory"):
        out.append(
            _render_single_chart(
                mem_stats,
                positions,
                short_labels,
                mem_title,
                mem_unit or mem_fallback,
                style.memory_color,
                style.memory_value_format,
                style,
            )
        )

    return "\n\n" + "\n<br>\n".join(out) + "\n"


def extract_and_render_plots(
    tool_results: list[str],
    resource_filter: str,
    *,
    term_labels: dict[str, str],
    charts: dict[str, str],
    paths: ToolPlotJsonPaths,
    stats_keys: ToolPlotStatKeys,
    style: ChartStyle,
) -> str:
    markdown_parts: list[str] = []

    for result_text in tool_results:
        try:
            data = json.loads(result_text)
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(data, dict):
            continue

        for term_name, plots_obj, container_name in _iter_plot_jobs(data, paths):
            if not isinstance(plots_obj, dict):
                continue
            prefix = f"**{container_name}**\n" if container_name else ""
            chart = _render_box_plots_for_term(
                term_name,
                plots_obj,
                resource_filter,
                term_labels=term_labels,
                charts=charts,
                paths=paths,
                stats_keys=stats_keys,
                style=style,
            )
            if chart:
                markdown_parts.append(prefix + chart)

    return "\n".join(markdown_parts)


def build_tool_plot_appender(
    cfg: dict[str, Any],
    *,
    enabled: bool,
):
    """
    Returns a callback ``(message, tool_results, last_text) -> str`` to append chart markdown,
    or None when disabled or when no tool payload matches the configured schema.
    """
    if not enabled:
        return None

    paths, stats_keys, style, rf = build_tool_plot_settings(cfg)
    term_labels = cfg.get("term_labels") or {}
    charts = cfg.get("charts") or {}

    def append(message: str, tool_results: list[str], last_yielded: str) -> str:
        if not last_yielded or not tool_results:
            return ""
        resource_filter = detect_resource_filter(message, rf)
        plots_md = extract_and_render_plots(
            tool_results,
            resource_filter,
            term_labels=term_labels,
            charts=charts,
            paths=paths,
            stats_keys=stats_keys,
            style=style,
        )
        if not plots_md:
            return ""
        return last_yielded + "\n\n---\n" + plots_md

    return append


# Back-compat alias
build_plot_appender = build_tool_plot_appender


def tool_result_charts_enabled(features: dict[str, Any]) -> bool:
    """Use ``tool_result_charts`` when set; otherwise legacy ``recommendation_charts`` (default on)."""
    if "tool_result_charts" in features:
        return bool(features["tool_result_charts"])
    return bool(features.get("recommendation_charts", True))
