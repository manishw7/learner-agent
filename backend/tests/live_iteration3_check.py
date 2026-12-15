"""Live check of the iteration-3 model-driven features against local Qwen.

Run manually: LEARNER_DATA_DIR=/tmp/live3 PYTHONPATH=backend ./.venv/bin/python backend/tests/live_iteration3_check.py
"""
from __future__ import annotations

import time

from app import db
from app.services import books, ielts, library, mastery, project, research, solve, visualize


def timed(label, fn):
    started = time.time()
    result = fn()
    print(f"[{label}] {time.time() - started:.1f}s", flush=True)
    return result


def main() -> None:
    conn = db.init_db()
    p = project.create_project(
        conn, name="Live iteration 3", objective="Understand attention mechanisms in transformers",
    )
    path = timed("mastery_path", lambda: mastery.generate_path(conn, p["id"], node_limit=10))
    print("MASTERY NODES:", [node["name"] for node in path["nodes"]], flush=True)

    document_id, _ = library.create_document(
        conn, project_id=p["id"], filename="attention.md",
        content=(
            "# Attention\nScaled dot-product attention compares queries and keys, applies a softmax, "
            "and uses the weights to combine values. Multi-head attention runs several projections in parallel. "
            "Masking prevents positions from attending to future tokens during training."
        ).encode(),
    )
    library.process_document(conn, document_id)

    book = timed("book_outline", lambda: books.create_book(conn, p["id"], document_ids=[document_id]))
    section_id = book["chapters"][0]["sections"][0]["id"]
    section = timed("book_section", lambda: books.generate_section(conn, section_id))
    print("BOOK SECTION CHARS:", len(section["content"]), "CITATIONS:", len(section["citations"]), flush=True)

    ielts_data = timed("ielts_project", lambda: ielts.create_ielts_project(conn, target_overall=7.0))
    essay = (
        "Many people argue that universities should teach only academic subjects. In my view, both academic "
        "knowledge and practical skills matter, but their balance depends on the field of study. "
    ) * 6
    writing = timed("ielts_writing", lambda: ielts.evaluate_writing(
        conn, ielts_data["project"]["id"], task_type=2,
        prompt="Some people believe universities should focus on academic subjects, while others think practical skills are more important. Discuss both views and give your own opinion.",
        essay=essay,
    ))
    print("WRITING BANDS:", writing["bands"], "OVERALL:", writing["overall_estimated"], flush=True)

    report = timed("research", lambda: research.research(conn, p["id"], "How does attention use softmax?"))
    print("RESEARCH SOURCES:", len(report["sources"]), "FINDINGS:", len(report["findings"]), flush=True)

    solution = timed("solve", lambda: solve.solve(conn, p["id"], "Solve 2x + 5 = 17 and verify."))
    print("SOLUTION VERIFICATION:", solution["verification"], flush=True)

    visual = timed("visualize", lambda: visualize.visualize(conn, p["id"], "Explain how attention works as a concept map"))
    print("VISUAL TYPE:", visual["type"], "WARNINGS:", visual["warnings"], flush=True)
    print("LIVE3 DONE", flush=True)


if __name__ == "__main__":
    main()
