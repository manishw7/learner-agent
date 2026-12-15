"""Real-world decision simulations with prediction before revelation."""
from __future__ import annotations

import sqlite3
from typing import Any

from ..db import json_dumps, json_loads, now_iso
from . import llm, memory, project, retrieval, xp

SIMULATION_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "setting": {"type": "string"},
        "briefing": {"type": "string"},
        "decision_prompt": {"type": "string"},
        "hidden_outcome": {"type": "string"},
        "evaluation_criteria": {"type": "array", "items": {"type": "string"}},
        "basis": {"type": "string", "enum": ["fictional", "source"]},
    },
    "required": ["title", "setting", "briefing", "decision_prompt", "hidden_outcome", "evaluation_criteria", "basis"],
}


class SimulationError(ValueError):
    pass


def generate_simulation(
    conn: sqlite3.Connection,
    project_id: int,
    *,
    topic: str = "",
    difficulty: str = "medium",
) -> dict[str, Any]:
    proj = project.get_project(conn, project_id)
    query = topic or proj["objective"] or proj["name"]
    library_context = retrieval.context_for_prompt(
        conn, project_id=project_id, query=query, limit=5, max_chars=4000
    )
    prompt = "\n\n".join(part for part in [
        project.snapshot_for_prompt(conn, project_id),
        memory.context_for_prompt(conn, project_id=project_id, query=f"simulation {query}", limit=4),
        library_context,
        f"Design ONE realistic decision simulation ({difficulty}) for this learner"
        + (f" about: {topic}" if topic else "") + ".\n"
        "Withhold important information in the briefing, exactly as a real decision-maker would face it. "
        "The decision_prompt asks what they would do, what outcome they expect, what could go wrong and "
        "what extra information would change their mind. hidden_outcome is the actual outcome or an "
        "evidence-based resolution that is ONLY revealed after the learner commits.\n"
        "basis: use 'source' only if the library excerpts above actually support the scenario and outcome; "
        "otherwise use 'fictional' and make the hidden_outcome a plausible but clearly fictional resolution. "
        "Never invent historical facts. evaluation_criteria: 3-5 checkable criteria. "
        "Keep the briefing under 200 words and the outcome under 150 words.",
    ] if part)
    data = llm.chat_json(
        conn, prompt,
        system=(
            "You design decision simulations. Ground them in the learner's objective and library. "
            "You never fabricate citations or historical outcomes."
        ),
        schema=SIMULATION_SCHEMA, temperature=0.7, num_predict=2600,
    )
    basis = data.get("basis") if data.get("basis") in {"fictional", "source"} else "fictional"
    if basis == "source" and not library_context:
        basis = "fictional"
    criteria = [str(item)[:300] for item in (data.get("evaluation_criteria") or [])][:6]
    cursor = conn.execute(
        "INSERT INTO simulations(project_id, title, setting, briefing, decision_prompt, hidden_outcome, "
        "evaluation_criteria, basis, difficulty, created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
        (
            project_id, str(data.get("title") or "Simulation")[:200], str(data.get("setting") or "")[:3000],
            str(data.get("briefing") or "")[:6000], str(data.get("decision_prompt") or "")[:3000],
            str(data.get("hidden_outcome") or "")[:6000], json_dumps(criteria), basis, difficulty, now_iso(),
        ),
    )
    conn.commit()
    return get_simulation(conn, int(cursor.lastrowid))


def get_simulation(conn: sqlite3.Connection, simulation_id: int, include_outcome: bool = False) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM simulations WHERE id = ?", (simulation_id,)).fetchone()
    if not row:
        raise SimulationError("Simulation not found")
    data = dict(row)
    data["evaluation_criteria"] = json_loads(data["evaluation_criteria"], [])
    if not include_outcome:
        data.pop("hidden_outcome", None)
    attempts = conn.execute(
        "SELECT id, score, created_at FROM simulation_attempts WHERE simulation_id = ? ORDER BY id DESC",
        (simulation_id,),
    ).fetchall()
    data["attempts"] = [dict(attempt) for attempt in attempts]
    return data


def list_simulations(conn: sqlite3.Connection, project_id: int, limit: int = 50) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT s.id, s.title, s.setting, s.basis, s.difficulty, s.created_at, "
        "(SELECT COUNT(*) FROM simulation_attempts a WHERE a.simulation_id = s.id) AS attempt_count "
        "FROM simulations s WHERE s.project_id = ? ORDER BY s.id DESC LIMIT ?",
        (project_id, limit),
    ).fetchall()
    return [dict(row) for row in rows]


def attempt_simulation(
    conn: sqlite3.Connection,
    simulation_id: int,
    *,
    prediction: str,
    expected_outcome: str,
    risks: str,
    missing_info: str,
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM simulations WHERE id = ?", (simulation_id,)).fetchone()
    if not row:
        raise SimulationError("Simulation not found")
    prediction = (prediction or "").strip()
    if not prediction:
        raise SimulationError("Record what you would do before revealing the outcome")
    criteria = json_loads(row["evaluation_criteria"], [])
    data = llm.chat_json(
        conn,
        f"Scenario:\n{row['briefing']}\n\nDecision prompt:\n{row['decision_prompt']}\n\n"
        f"Actual outcome (for the grader only):\n{row['hidden_outcome']}\n\n"
        f"Evaluation criteria:\n" + "\n".join(f"- {item}" for item in criteria) + "\n\n"
        f"Learner's decision:\n{prediction}\n\n"
        f"Expected outcome:\n{expected_outcome}\n\nRisks considered:\n{risks}\n\n"
        f"Missing information they asked for:\n{missing_info}\n\n"
        "Grade the quality of the DECISION PROCESS, not whether they guessed the outcome. "
        "Compare their expected outcome with the actual one. score 0..1. feedback: 3-5 sentences with "
        "what they saw, what they missed and what to ask next time. "
        "Return JSON with keys score (number), feedback (string).",
        system="You are a rigorous decision coach. Be honest about hindsight bias and separate luck from judgement.",
        schema={
            "type": "object",
            "properties": {"score": {"type": "number"}, "feedback": {"type": "string"}},
            "required": ["score", "feedback"],
        },
        temperature=0.3,
        num_predict=800,
    )
    score = max(0.0, min(1.0, float(data.get("score") or 0)))
    feedback = str(data.get("feedback") or "")[:4000]
    cursor = conn.execute(
        "INSERT INTO simulation_attempts(simulation_id, project_id, prediction, expected_outcome, risks, "
        "missing_info, revealed_outcome, score, feedback, created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
        (simulation_id, row["project_id"], prediction[:5000], expected_outcome[:3000], risks[:3000],
         missing_info[:3000], row["hidden_outcome"], score, feedback, now_iso()),
    )
    if score >= 0.7:
        xp.award(conn, row["project_id"], "simulation", 8, "Completed a decision simulation")
        xp.mark_activity(conn, practice=1)
    conn.commit()
    attempt = conn.execute(
        "SELECT * FROM simulation_attempts WHERE id = ?", (cursor.lastrowid,)
    ).fetchone()
    return {
        "attempt": dict(attempt),
        "revealed_outcome": row["hidden_outcome"],
        "score": score,
        "feedback": feedback,
        "evaluation_criteria": criteria,
        "basis": row["basis"],
    }


def list_attempts(conn: sqlite3.Connection, project_id: int, limit: int = 50) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT a.*, s.title FROM simulation_attempts a JOIN simulations s ON s.id = a.simulation_id "
        "WHERE a.project_id = ? ORDER BY a.id DESC LIMIT ?",
        (project_id, limit),
    ).fetchall()
    return [dict(row) for row in rows]
