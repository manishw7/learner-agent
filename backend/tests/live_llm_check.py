"""Live integration check against the local Ollama models.

This is NOT part of the offline unit suite (it needs qwen3.5:9b running).
Run manually:  LEARNER_DATA_DIR=/tmp/live PYTHONPATH=backend ./.venv/bin/python backend/tests/live_llm_check.py
"""
from __future__ import annotations

import time

from app import db
from app.services import curriculum, diagnostic, ollama, practice, project, simulations, teaching


def timed(label, fn):
    started = time.time()
    result = fn()
    print(f"[{label}] {time.time() - started:.1f}s", flush=True)
    return result


def main() -> None:
    conn = db.init_db()
    print("STATUS", ollama.status(conn), flush=True)
    p = project.create_project(
        conn,
        name="Live German",
        objective="Learn basic German sentence structure and everyday conversation",
        start_level="A0",
        target_level="A2",
        deadline="2027-06-01",
        weekly_minutes=300,
    )
    cur = timed("curriculum", lambda: curriculum.generate_curriculum(conn, p["id"]))
    print("MODULES:", [m["title"] for m in cur["modules"]], flush=True)
    lesson = cur["modules"][0]["lessons"][0]
    lesson_result = timed("lesson", lambda: curriculum.generate_lesson(conn, lesson["id"]))
    print("LESSON CHARS:", len(lesson_result["content"]), flush=True)
    run = timed("diagnostic", lambda: diagnostic.start_run(conn, p["id"], 3))
    item = run["items"][0]
    answer = timed("answer", lambda: diagnostic.answer_item(conn, item["id"], answer="Ich habe keine Ahnung", confidence=0.2))
    print("DIAGNOSTIC OUTCOME:", answer["outcome"], "|", answer["feedback"][:200], flush=True)
    session = teaching.create_session(conn, p["id"], mode="socratic")
    message = timed("teach", lambda: teaching.send_message(conn, session["id"], "Teach me German word order. Ask me one question.", hint_level=0))
    print("TEACH REPLY:", message["message"]["content"][:600], flush=True)
    print("TOOL CALLS:", message["tool_calls"], flush=True)
    exercise = timed("exercise", lambda: practice.generate_exercise(conn, p["id"], kind="quiz", topic="German word order"))
    print("EXERCISE:", exercise["prompt"][:300], flush=True)
    simulation = timed("simulation", lambda: simulations.generate_simulation(conn, p["id"], topic="ordering food in Berlin"))
    print("SIMULATION:", simulation["title"], flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
