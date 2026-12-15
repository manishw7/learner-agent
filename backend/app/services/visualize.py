"""Safe, structured visual explanations.

The model returns a specification (Mermaid text, table rows, timeline entries,
chart values or concept-map edges). Python validates it; the frontend renders it
with allow-listed components. No generated HTML or JavaScript is ever executed.
"""
from __future__ import annotations

import sqlite3
from typing import Any

from . import llm, memory, project, retrieval

VISUAL_TYPES = ("mermaid", "table", "timeline", "chart", "concept_map")
MERMAID_PREFIXES = (
    "graph", "flowchart", "sequencediagram", "timeline", "mindmap", "journey",
    "gantt", "classdiagram", "statediagram", "erdiagram", "pie", "quadrantchart",
)
DANGEROUS = ("<script", "javascript:", "onerror=", "onclick=", "<iframe")

VISUAL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "type": {"type": "string", "enum": list(VISUAL_TYPES)},
        "title": {"type": "string"},
        "explanation": {"type": "string"},
        "mermaid": {"type": "string"},
        "table_columns": {"type": "array", "items": {"type": "string"}},
        "table_rows": {"type": "array", "items": {"type": "string"}},
        "timeline": {"type": "array", "items": {"type": "string"}},
        "chart_labels": {"type": "array", "items": {"type": "string"}},
        "chart_values": {"type": "array", "items": {"type": "number"}},
        "concept_nodes": {"type": "array", "items": {"type": "string"}},
        "concept_edges": {"type": "array", "items": {"type": "string"}},
        "chart_type": {"type": "string"},
    },
    "required": [
        "type", "title", "explanation", "mermaid", "table_columns", "table_rows",
        "timeline", "chart_labels", "chart_values", "concept_nodes", "concept_edges", "chart_type",
    ],
}

VISUAL_SYSTEM = (
    "You design visual explanations for a learner. Prefer Mermaid for relationships and processes, "
    "tables for comparisons, timelines for history, and charts only for real numbers. "
    "Never output HTML or JavaScript. Keep diagrams small enough to read. Return only the requested JSON."
)


def _clean(text: str, limit: int = 8000) -> str:
    return str(text or "")[:limit]


def _safe(text: str) -> bool:
    lowered = str(text or "").lower()
    return not any(token in lowered for token in DANGEROUS)


def visualize(conn: sqlite3.Connection, project_id: int, request: str, preferred_type: str = "", reasoning: str | None = None) -> dict[str, Any]:
    request = (request or "").strip()
    if len(request) < 3:
        raise ValueError("Describe what you want to visualise")
    proj = project.get_project(conn, project_id)
    memory_context = memory.context_for_prompt(conn, project_id=project_id, query=request, limit=4)
    library_context = retrieval.context_for_prompt(conn, project_id=project_id, query=request, limit=3, max_chars=2500)
    prompt = "\n\n".join(part for part in [
        project.snapshot_for_prompt(conn, project_id),
        memory_context,
        library_context,
        f"Visualisation request: {request}",
        f"Preferred type: {preferred_type}" if preferred_type in VISUAL_TYPES else "Choose the most useful type.",
        "Fill only the fields for the chosen type; leave the others as empty arrays/strings.",
        "mermaid must start with a valid diagram keyword (graph, flowchart, sequenceDiagram, timeline, mindmap, ...).",
        "table_rows: cells joined with ' | '. timeline: 'date | label | detail'. "
        "concept_nodes: 'id | label | group'. concept_edges: 'from -> to | label'.",
        "Return JSON matching the schema.",
    ] if part)
    data = llm.chat_json(
        conn, prompt, system=VISUAL_SYSTEM, schema=VISUAL_SCHEMA,
        temperature=0.4, num_predict=2200, reasoning=reasoning,
    )
    visual_type = data.get("type") if data.get("type") in VISUAL_TYPES else "mermaid"
    mermaid = _clean(data.get("mermaid"), 6000).strip()
    warnings: list[str] = []

    if visual_type == "mermaid":
        if not _safe(mermaid):
            raise llm.LLMError("The model produced unsafe diagram content")
        if mermaid and not mermaid.lower().lstrip().startswith(MERMAID_PREFIXES):
            warnings.append("The diagram did not start with a known Mermaid keyword; it was kept for review only.")
    if visual_type == "chart":
        labels = [str(item)[:80] for item in (data.get("chart_labels") or [])][:30]
        values = [float(item) for item in (data.get("chart_values") or [])][:30]
        if len(labels) != len(values) or not labels:
            warnings.append("Chart labels and values did not match; the chart was dropped.")
            labels, values = [], []

    table_rows = [str(row)[:600] for row in (data.get("table_rows") or [])][:40]
    timeline = [str(item)[:500] for item in (data.get("timeline") or [])][:40]
    nodes = [str(item)[:200] for item in (data.get("concept_nodes") or [])][:40]
    node_ids = {item.split("|")[0].strip() for item in nodes}
    edges = []
    for raw in (data.get("concept_edges") or [])[:80]:
        edge = str(raw)
        source = edge.split("->")[0].strip() if "->" in edge else ""
        if source in node_ids:
            edges.append(edge[:300])
        else:
            warnings.append("An edge referenced an unknown concept and was dropped.")
    return {
        "type": visual_type,
        "title": str(data.get("title") or "Visual explanation")[:200],
        "explanation": str(data.get("explanation") or "")[:3000],
        "mermaid": mermaid,
        "table": {"columns": [str(c)[:100] for c in (data.get("table_columns") or [])][:10], "rows": table_rows},
        "timeline": timeline,
        "chart": {"chart_type": str(data.get("chart_type") or "bar")[:30], "labels": labels if visual_type == "chart" else [], "values": values if visual_type == "chart" else []},
        "concept_map": {"nodes": nodes, "edges": edges},
        "warnings": warnings,
        "render_note": "Rendered by allow-listed frontend components. No generated HTML or JavaScript runs.",
        "project": proj["name"],
    }
