"""Load tool-result JSON → box plot settings from UI config (generic vs ROS presets)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class ToolPlotJsonPaths:
    """
    JSON keys for navigating nested tool payloads (values are API-specific).

    Neutral names: ``group_block_key`` / ``terms_map_key``. For ROS, set them to
    ``recommendations`` / ``recommendation_terms`` in TOML (see ``config/ros_ocp.toml``).
    Legacy TOML keys ``recommendations_root_key`` / ``recommendation_terms_key`` are still read.
    """

    group_block_key: str = "recommendations"
    terms_map_key: str = "recommendation_terms"
    plots_key: str = "plots"
    plots_data_key: str = "plots_data"
    datapoints_key: str = "datapoints"
    container_key: str = "container"
    # If set, also walk data[this_key] as a list of objects with the same inner shape.
    # Empty string disables walking an alternate list wrapper on the root object.
    alternate_list_key: str = "data"
    series_cpu_key: str = "cpuUsage"
    series_memory_key: str = "memoryUsage"


@dataclass(frozen=True, slots=True)
class ToolPlotStatKeys:
    """Field names inside each cpu/memory series object."""

    median: str = "median"
    q1: str = "q1"
    q3: str = "q3"
    min_key: str = "min"
    max_key: str = "max"
    format_key: str = "format"


@dataclass(frozen=True, slots=True)
class ChartStyle:
    """Matplotlib styling for the two series."""

    cpu_color: str = "#5DADE2"
    memory_color: str = "#58D68D"
    cpu_value_format: str = "%.1f"
    memory_value_format: str = "%.0f"
    legend_box: str = "Box: Q1 to Q3 (middle 50% of usage)"
    legend_median: str = "Red line: Median usage"
    legend_whiskers: str = "Whiskers: Min to Max observed"


@dataclass(frozen=True, slots=True)
class ResourceFilterSettings:
    """How to choose cpu-only / memory-only / both charts from the user message."""

    mode: str = "heuristic"  # "heuristic" | "both"


def build_tool_plot_settings(cfg: dict[str, Any]) -> tuple[ToolPlotJsonPaths, ToolPlotStatKeys, ChartStyle, ResourceFilterSettings]:
    tp = cfg.get("tool_plots") or {}
    j = tp.get("json") or {}
    st = tp.get("stats") or {}
    ch = cfg.get("charts") or {}
    rf = (tp.get("resource_filter") or cfg.get("resource_filter") or {}) or {}

    paths = ToolPlotJsonPaths(
        group_block_key=j.get(
            "group_block_key",
            j.get("recommendations_root_key", "recommendations"),
        ),
        terms_map_key=j.get(
            "terms_map_key",
            j.get("recommendation_terms_key", "recommendation_terms"),
        ),
        plots_key=j.get("plots_key", "plots"),
        plots_data_key=j.get("plots_data_key", "plots_data"),
        datapoints_key=j.get("datapoints_key", "datapoints"),
        container_key=j.get("container_key", "container"),
        alternate_list_key=(j.get("alternate_list_key") or "data"),
        series_cpu_key=j.get("series_cpu_key", "cpuUsage"),
        series_memory_key=j.get("series_memory_key", "memoryUsage"),
    )
    stats = ToolPlotStatKeys(
        median=st.get("median", "median"),
        q1=st.get("q1", "q1"),
        q3=st.get("q3", "q3"),
        min_key=st.get("min_key", "min"),
        max_key=st.get("max_key", "max"),
        format_key=st.get("format_key", "format"),
    )
    style = ChartStyle(
        cpu_color=ch.get("cpu_color", "#5DADE2"),
        memory_color=ch.get("memory_color", "#58D68D"),
        cpu_value_format=ch.get("cpu_value_format", "%.1f"),
        memory_value_format=ch.get("memory_value_format", "%.0f"),
        legend_box=ch.get(
            "legend_box",
            "Box: Q1 to Q3 (middle 50% of usage)",
        ),
        legend_median=ch.get("legend_median", "Red line: Median usage"),
        legend_whiskers=ch.get("legend_whiskers", "Whiskers: Min to Max observed"),
    )
    rmode = rf.get("mode", "heuristic")
    if rmode not in ("heuristic", "both"):
        rmode = "both"
    resource = ResourceFilterSettings(mode=rmode)

    return paths, stats, style, resource
