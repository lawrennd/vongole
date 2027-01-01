"""Pipeline introspection helpers (CIP-0002 Wave 1).

Pure free functions over an explicit manifest mapping — no referia import.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

__all__ = ["pipeline_dag_figure", "pipeline_stage_params_md"]


def pipeline_dag_figure(manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Build a Plotly-like figure dict for the pipeline DAG."""
    nodes = list(manifest.get("nodes") or [])
    edges = list(manifest.get("edges") or [])
    if not nodes:
        return {"data": [], "layout": {"title": "Empty pipeline"}}

    ids = [n["id"] for n in nodes]
    indeg = {i: 0 for i in ids}
    adj = {i: [] for i in ids}
    for e in edges:
        adj[e["from"]].append(e["to"])
        indeg[e["to"]] = indeg.get(e["to"], 0) + 1
    layer = {i: 0 for i in ids}
    changed = True
    while changed:
        changed = False
        for frm, tos in adj.items():
            for to in tos:
                cand = layer[frm] + 1
                if cand > layer[to]:
                    layer[to] = cand
                    changed = True
    by_layer: dict[int, list[str]] = {}
    for i, L in layer.items():
        by_layer.setdefault(L, []).append(i)
    pos: dict[str, tuple[float, float]] = {}
    for L, members in sorted(by_layer.items()):
        members = sorted(members)
        for j, nid in enumerate(members):
            y = 1.0 - (j + 0.5) / max(len(members), 1)
            pos[nid] = (float(L), y)

    edge_x: list[Any] = []
    edge_y: list[Any] = []
    for e in edges:
        x0, y0 = pos[e["from"]]
        x1, y1 = pos[e["to"]]
        edge_x += [x0, x1, None]
        edge_y += [y0, y1, None]

    node_x = [pos[n["id"]][0] for n in nodes]
    node_y = [pos[n["id"]][1] for n in nodes]
    texts = []
    for n in nodes:
        n_agg = sum(
            1
            for k in n.get("parameters") or []
            if k.get("multiverse_eligible") and k.get("cost_class") == "aggregate"
        )
        texts.append(
            f"{n['title']}<br>aggregate axes: {n_agg}<br>{n.get('permalink')}"
        )

    return {
        "data": [
            {
                "type": "scatter",
                "x": edge_x,
                "y": edge_y,
                "mode": "lines",
                "line": {"width": 1, "color": "#888"},
                "hoverinfo": "none",
                "showlegend": False,
            },
            {
                "type": "scatter",
                "x": node_x,
                "y": node_y,
                "mode": "markers+text",
                "text": [n["id"] for n in nodes],
                "textposition": "top center",
                "marker": {
                    "size": 18,
                    "color": "#2e6da4",
                    "line": {"width": 1, "color": "#1b4f72"},
                },
                "hovertext": texts,
                "hoverinfo": "text",
                "customdata": [n["id"] for n in nodes],
                "showlegend": False,
            },
        ],
        "layout": {
            "title": "Analysis pipeline",
            "xaxis": {"visible": False},
            "yaxis": {"visible": False},
            "margin": {"l": 40, "r": 40, "t": 50, "b": 20},
            "height": 420,
            "plot_bgcolor": "rgba(0,0,0,0)",
            "paper_bgcolor": "rgba(0,0,0,0)",
        },
    }


def pipeline_stage_params_md(
    manifest: Mapping[str, Any],
    stage_id: str | None,
    *,
    values: Mapping[str, Any] | None = None,
) -> str:
    """Markdown table of knobs for *stage_id* (cost class + eligibility)."""
    if not stage_id:
        return "_Select a stage to list its multiverse-relevant parameters._"
    node = next(
        (n for n in manifest.get("nodes") or [] if n["id"] == stage_id),
        None,
    )
    if not node:
        return f"_Unknown stage `{stage_id}`._"
    knobs = node.get("parameters") or []
    if not knobs:
        return f"_No declared parameters on `{stage_id}`._"
    values = values or {}
    lines = [
        f"**{node.get('title') or stage_id}** (`{node.get('permalink')}`)",
        "",
        "| Parameter | Cost | Multiverse | Value |",
        "| --- | --- | --- | --- |",
    ]
    for k in knobs:
        key = k["key"]
        val = values.get(key, "—")
        if isinstance(val, (list, dict)):
            val = json.dumps(val, sort_keys=True)
        elig = "yes" if k.get("multiverse_eligible") else "no"
        lines.append(
            f"| `{key}` | {k.get('cost_class')} | {elig} | {val} |"
        )
    return "\n".join(lines)
