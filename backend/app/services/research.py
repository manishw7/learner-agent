"""Local research over the learner's knowledge library.

Decompose → retrieve per sub-question → synthesise with validated citations →
report disagreements and gaps. No web access exists.
"""
from __future__ import annotations

import sqlite3
from typing import Any

from . import llm, memory, project, retrieval

DECOMPOSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"subquestions": {"type": "array", "items": {"type": "string"}}},
    "required": ["subquestions"],
}

REPORT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "executive_summary": {"type": "string"},
        "findings": {"type": "array", "items": {"type": "string"}},
        "disagreements": {"type": "array", "items": {"type": "string"}},
        "gaps": {"type": "array", "items": {"type": "string"}},
        "conclusion": {"type": "string"},
    },
    "required": ["title", "executive_summary", "findings", "disagreements", "gaps", "conclusion"],
}

RESEARCH_SYSTEM = (
    "You are a research assistant working ONLY from the supplied local sources. "
    "Every factual finding must cite a source marker such as [S1]. Never invent a source, "
    "page or quote. If the sources disagree, say so. If they do not cover something, list it as a gap. "
    "Return only the requested JSON."
)


def research(conn: sqlite3.Connection, project_id: int, question: str, reasoning: str | None = None) -> dict[str, Any]:
    question = (question or "").strip()
    if len(question) < 5:
        raise ValueError("Ask a real research question")
    proj = project.get_project(conn, project_id)
    memory_context = memory.context_for_prompt(conn, project_id=project_id, query=question, limit=4)

    decomposition = llm.chat_json(
        conn,
        f"Project: {proj['name']}\nResearch question: {question}\n{memory_context}\n\n"
        "Break it into 2-5 focused sub-questions that can be answered from documents. Return JSON.",
        system="You decompose research questions. Keep them searchable and non-overlapping.",
        schema=DECOMPOSE_SCHEMA, temperature=0.3, num_predict=600, reasoning=reasoning,
    )
    subquestions = [str(item)[:300] for item in (decomposition.get("subquestions") or [])][:5] or [question]

    sources: dict[str, dict[str, Any]] = {}
    excerpts: list[str] = []
    seen: set[tuple[int, int | None]] = set()
    for subquestion in subquestions:
        chunks = retrieval.search_chunks(conn, project_id=project_id, query=subquestion, limit=4)
        for chunk in chunks:
            key = (chunk["document_id"], chunk.get("page"))
            if key in seen:
                continue
            seen.add(key)
            marker = f"S{len(sources) + 1}"
            sources[marker] = {
                "marker": marker,
                "document_id": chunk["document_id"],
                "title": chunk["document_title"],
                "page": chunk.get("page"),
                "section": chunk.get("section"),
                "citation": retrieval.citation_for(chunk),
            }
            excerpts.append(f"[{marker}] {chunk['document_title']}, {sources[marker]['citation'].split(', ', 1)[-1]}\n{chunk['content'][:1400]}")
            if len(sources) >= 10:
                break
        if len(sources) >= 10:
            break

    if not excerpts:
        return {
            "question": question,
            "title": "No local sources found",
            "executive_summary": "The knowledge library has no relevant passages for this question.",
            "findings": [], "disagreements": [], "gaps": [question],
            "conclusion": "Upload or link documents covering this topic, then run the research again.",
            "sources": [], "note": "Nothing was invented.",
        }

    report = llm.chat_json(
        conn,
        "Research question: " + question + "\n\nAvailable sources:\n\n" + "\n\n".join(excerpts) +
        "\n\nWrite a structured research report. findings: 3 to 6 strings, each 'claim || S1,S3', using only "
        "the markers above and every marker must exist. disagreements: where sources conflict, naming the "
        "markers. gaps: what the sources do not cover. conclusion: what the learner should do next. "
        "Do not cite markers that are not listed. Return JSON matching the schema.",
        system=RESEARCH_SYSTEM, schema=REPORT_SCHEMA, temperature=0.3, num_predict=2600, reasoning=reasoning,
    )

    findings = []
    invalid_markers = set()
    for raw in (report.get("findings") or [])[:12]:
        claim, _, markers = str(raw).partition("||")
        cited = [marker.strip() for marker in markers.split(",") if marker.strip()]
        valid = [marker for marker in cited if marker in sources]
        invalid_markers.update(marker for marker in cited if marker not in sources)
        findings.append({
            "claim": claim.strip()[:2000],
            "sources": [sources[marker] for marker in valid],
        })
    gaps = [str(item)[:1000] for item in (report.get("gaps") or [])][:8]
    if not findings and sources:
        gaps.append(
            "The model returned no cited findings. The summary may still be useful, but the report is "
            "incomplete: rerun research or read the listed sources directly."
        )
    return {
        "question": question,
        "title": str(report.get("title") or "Research report")[:300],
        "executive_summary": str(report.get("executive_summary") or "")[:3000],
        "findings": findings,
        "disagreements": [str(item)[:1000] for item in (report.get("disagreements") or [])][:8],
        "gaps": gaps,
        "conclusion": str(report.get("conclusion") or "")[:2000],
        "sources": list(sources.values()),
        "subquestions": subquestions,
        "invalid_markers": sorted(invalid_markers),
        "note": (
            "Citations were validated against the retrieved sources."
            + (" Some model markers were dropped because they did not exist." if invalid_markers else "")
        ),
    }
