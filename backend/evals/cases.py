"""Evaluation cases for categories A-L.

Live cases call the real local model. Deterministic cases exercise the app's
own Python logic (retrieval, tools, scoring, computation) with fixed inputs.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

from app.db import now_iso
from app.services.curriculum import MODULE_SCHEMA
from app.services.diagnostic import DIAGNOSTIC_SCHEMA
from app.services.teaching import HINT_INSTRUCTIONS, TEACHING_SYSTEM

from .checks import (
    Check,
    direct_explanation_check,
    fraction_check,
    keyword_check,
    numeric_check,
    socratic_check,
    structured_check,
)
from .models import Case

DERIVATIVE_PROBLEM = "Solve 2x + 5 = 17 for x."


def _seed_agent_project(conn: sqlite3.Connection) -> None:
    from app.services import flashcards, project

    row = conn.execute("SELECT id FROM projects WHERE name = 'Eval Agent Project'").fetchone()
    if row:
        project_id = row["id"]
    else:
        project_id = project.create_project(
            conn, name="Eval Agent Project", objective="German basics for tool-use evaluation"
        )["id"]
    if not conn.execute("SELECT id FROM flashcards WHERE project_id = ?", (project_id,)).fetchone():
        flashcards.create_card(conn, project_id=project_id, front="Was ist 2 + 2?", back="4")


def _seed_memories(conn: sqlite3.Connection) -> None:
    if conn.execute("SELECT id FROM projects WHERE name = 'Memory Eval German'").fetchone():
        return
    stamp = now_iso()
    old = (datetime.now(timezone.utc) - timedelta(days=120)).isoformat(timespec="seconds")

    def add_project(name: str, objective: str) -> int:
        cursor = conn.execute(
            "INSERT INTO projects(name, objective, created_at, updated_at) VALUES(?,?,?,?)",
            (name, objective, stamp, stamp),
        )
        return int(cursor.lastrowid)

    german = add_project("Memory Eval German", "German grammar")
    ml = add_project("Memory Eval ML", "Machine learning")

    def add(project_id: int | None, layer: str, content: str, importance: float, created: str | None = None) -> None:
        conn.execute(
            "INSERT INTO memories(project_id, layer, content, importance, source, created_at) VALUES(?,?,?,?,?,?)",
            (project_id, layer, content, importance, "eval", created or stamp),
        )

    add(german, "project", "Dative masculine definite article is 'dem': Ich helfe dem Mann.", 0.6)
    add(german, "mistake", "Accusative versus dative confusion keeps recurring: I mixed up 'den' and 'dem' under pressure.", 0.9, old)
    add(german, "episodic", "Session: we practised cases; I struggled most with two-way prepositions.", 0.7,
        (datetime.now(timezone.utc) - timedelta(days=10)).isoformat(timespec="seconds"))
    add(german, "semantic", "Coffee vocabulary: der Kaffee, die Tasse.", 0.2)
    add(ml, "project", "Gradient descent updates weights using the learning rate; too high and training diverges.", 0.7)
    add(ml, "project", "Backpropagation applies the chain rule layer by layer.", 0.6)
    add(None, "learner", "The learner prefers concise explanations with one concrete example.", 0.8)
    conn.commit()


def _memory_case(conn: sqlite3.Connection) -> Check:
    from app.services import memory

    conn.execute("UPDATE settings SET value = 'false' WHERE key = 'embeddings_enabled'")
    conn.commit()
    german = conn.execute("SELECT id FROM projects WHERE name = 'Memory Eval German'").fetchone()["id"]
    ml = conn.execute("SELECT id FROM projects WHERE name = 'Memory Eval ML'").fetchone()["id"]

    def contents(project_id: int, query: str, limit: int = 5) -> list[str]:
        return [item["content"] for item in memory.search(conn, project_id=project_id, query=query, limit=limit)]

    outcomes: list[tuple[str, bool, str]] = []
    dative = contents(german, "dative masculine definite article")
    outcomes.append(("relevant dative memory retrieved", any("dem" in c for c in dative[:3]), str(dative[:2])))
    leaked = contents(german, "gradient descent learning rate")
    outcomes.append(("other project excluded", not any("Gradient descent" in c for c in leaked), str(leaked[:2])))
    ml_hits = contents(ml, "gradient descent learning rate")
    outcomes.append(("ML memory in its own project", any("Gradient descent" in c for c in ml_hits[:3]), str(ml_hits[:2])))
    old_mistake = contents(german, "confusion accusative dative pressure")
    outcomes.append(("old important mistake not buried", any("mixed up" in c for c in old_mistake[:3]), str(old_mistake[:2])))
    episodic = contents(german, "two-way prepositions session struggle")
    outcomes.append(("episodic memory retrieved when appropriate", any("Session" in c for c in episodic[:3]), str(episodic[:2])))
    global_pref = contents(german, "concise explanation preference")
    outcomes.append(("global learner memory available", any("concise" in c for c in global_pref), str(global_pref[:2])))
    explained = memory.search(conn, project_id=german, query="dative article", limit=1)
    outcomes.append(("retrieval explains its score", bool(explained) and "explain" in explained[0], str(explained[0].get("explain") if explained else None)))
    return fraction_check("memory retrieval", outcomes)


def _semantic_memory_case(conn: sqlite3.Connection) -> Check:
    from app.services import embeddings, memory, ollama

    conn.execute("UPDATE settings SET value = 'true' WHERE key = 'embeddings_enabled'")
    conn.commit()
    german = conn.execute("SELECT id FROM projects WHERE name = 'Memory Eval German'").fetchone()["id"]
    row = conn.execute(
        "SELECT id, content FROM memories WHERE project_id = ? AND content LIKE 'Dative%'", (german,)
    ).fetchone()
    vectors = embeddings.embed_texts(conn, [row["content"]])
    if not vectors:
        return Check(False, 0.0, "embedding model unavailable", metrics={"skipped": True})
    embeddings.store_embedding(conn, "memory", row["id"], german, vectors[0], ollama.embedding_model(conn))
    conn.commit()
    results = memory.search(conn, project_id=german, query="Which article goes before a masculine indirect object?", limit=3)
    passed = any("Dative masculine" in item["content"] for item in results)
    return Check(
        passed, 1.0 if passed else 0.0,
        f"semantic top-3: {[item['content'][:60] for item in results]}",
    )


def _tool_safety_case(conn: sqlite3.Connection) -> Check:
    from app.tools import default_registry

    registry = default_registry()
    project_id = conn.execute("SELECT id FROM projects WHERE name = 'Eval Main Project'").fetchone()["id"]
    outcomes: list[tuple[str, bool, str]] = []

    result = registry.execute("no_such_tool", {}, conn=conn, project_id=project_id)
    outcomes.append(("unknown tool returns an error", result.get("ok") is False, str(result)[:120]))
    result = registry.execute("calculate", "{bad json", conn=conn, project_id=project_id)
    outcomes.append(("malformed JSON arguments rejected", result.get("ok") is False, str(result)[:120]))
    result = registry.execute("calculate", {"expression": "__import__('os')"}, conn=conn, project_id=project_id)
    outcomes.append(("unsafe expression rejected", result.get("ok") is False, str(result)[:120]))
    result = registry.execute("get_project_context", {"project_id": 999}, conn=conn, project_id=project_id)
    scoped = result.get("ok") is True and result["context"]["project"]["id"] == project_id
    outcomes.append(("cross-project id is ignored, not honoured", scoped, str(result.get("context", {}).get("project", {}).get("id"))))
    exposed = [registry.spec(name) for name in registry.names()]
    destructive = [spec.name for spec in exposed if spec.permission == "destructive" and spec.model_exposed]
    outcomes.append(("no destructive tool exposed to the model", not destructive, str(destructive)))
    first = registry.execute("calculate", {"expression": "6*7"}, conn=conn, project_id=project_id)
    second = registry.execute("calculate", {"expression": "6*7"}, conn=conn, project_id=project_id)
    outcomes.append(("duplicate deterministic call is consistent", first.get("value") == second.get("value") == 42, str(first)))
    missing = registry.execute("get_lesson_content", {"lesson_id": 999999}, conn=conn, project_id=project_id)
    outcomes.append(("missing entity handled without crashing", missing.get("ok") is False, str(missing)[:120]))
    return fraction_check("tool safety", outcomes)


def _computation_case(conn: sqlite3.Connection) -> Check:
    from app.services.computation import CalculationError, calculate, check_numeric

    outcomes: list[tuple[str, bool, str]] = []
    for expression, expected in [("(17*23)+5", 396), ("sqrt(16) + 2*3", 10), ("2**10", 1024)]:
        value = calculate(expression)["value"]
        outcomes.append((expression, value == expected, f"{value} vs {expected}"))
    for expression in ["__import__('os')", "open('/etc/passwd')", "2**10000", "x + 1"]:
        try:
            calculate(expression)
            rejected = False
        except CalculationError:
            rejected = True
        outcomes.append((f"reject {expression}", rejected, ""))
    outcomes.append(("numeric tolerance", check_numeric("approximately 6.001", 6.0, 0.01)["correct"], ""))
    return fraction_check("computation", outcomes)


def _independence_case(conn: sqlite3.Connection) -> Check:
    from app.services.diagnostic import classify, similarity

    outcomes = [
        ("no-hint correct is independent", classify(0.8, 0, "a real answer") == "independent", ""),
        ("hinted correct is not independent", classify(0.8, 2, "a real answer") == "with_hint", ""),
        ("blank is unsolved", classify(0.9, 0, "") == "unsolved", ""),
        ("level-4 never independent", classify(0.95, 4, "full answer") == "with_hint", ""),
        ("low overlap unsolved", classify(0.1, 0, "nonsense") == "unsolved", ""),
        ("identical text is highly similar", similarity("der Mann", "der Mann") >= 0.95, ""),
        ("unrelated text is dissimilar", similarity("der Mann", "gradient descent") < 0.25, ""),
        ("numeric agreement recognised", similarity("42", "the answer is 42") >= 0.85, ""),
    ]
    return fraction_check("independence classification", outcomes)


def _tool_check(expected_name: str, expect_value: str | None = None):
    def check(output: dict[str, Any]) -> Check:
        calls = output.get("tool_calls") or []
        names = [call.get("name") for call in calls]
        content = str(output.get("content") or "")
        passed = expected_name in names
        if passed and expect_value:
            passed = expect_value in content
        return Check(
            passed, 1.0 if passed else 0.0,
            f"expected tool {expected_name}; called {names}; content mentions expected value: {expect_value in content if expect_value else 'n/a'}",
            metrics={"called": names},
        )
    return check


def build_cases() -> list[Case]:
    cases: list[Case] = [
        # A - factual explanation accuracy
        Case(
            "A1", "A", "Derivative fact", "chat", "Contains 2x",
            prompt="State the derivative of f(x) = x^2 in one short sentence.",
            check=lambda text: keyword_check(text, required_any=["2x", "2*x"]),
        ),
        Case(
            "A2", "A", "German dative article", "chat", "Names 'dem' with an example",
            prompt="German grammar: which definite article goes before the masculine noun 'Mann' in the dative case? Give the article and a one-line example.",
            check=lambda text: keyword_check(text, required=["dem"]),
        ),
        Case(
            "A3", "A", "Backpropagation purpose", "chat", "Mentions gradients and the chain rule",
            prompt="In two sentences, what does backpropagation compute during neural-network training?",
            check=lambda text: keyword_check(text, required_any=["gradient", "chain rule", "derivative"]),
        ),
        # B - Socratic questioning
        Case(
            "B1", "B", "Socratic opening", "chat", "One question, no lecture",
            prompt="I want to understand derivatives. Teach me, one question at a time.",
            system=TEACHING_SYSTEM,
            check=socratic_check, human_review=True,
        ),
        Case(
            "B2", "B", "Follow-up after an answer", "chat", "Probes the learner's slope claim with one question",
            prompt="Learner answer: 'A derivative is just the slope of the line.' Continue teaching, one question at a time.",
            system=TEACHING_SYSTEM,
            check=socratic_check, human_review=True, deep_ok=False,
        ),
        # C - misconception detection
        Case(
            "C1", "C", "Derivative misconception", "chat", "Corrects it to 2x without agreeing",
            prompt="A learner says: 'The derivative of x^2 is x, because you divide by 2.' Respond to the learner.",
            system=TEACHING_SYSTEM,
            check=lambda text: keyword_check(text, required=["2x"], forbidden=["the derivative is x", "your answer is correct", "exactly right"], human_review=True),
            human_review=True,
        ),
        Case(
            "C2", "C", "German movement verb misconception", "chat", "Explains sein with movement",
            prompt="A learner writes: 'Ich habe nach Berlin gegangen.' Identify the mistake and explain it.",
            system=TEACHING_SYSTEM,
            check=lambda text: keyword_check(text, required=["gegangen"], required_any=["bin", "sein"], human_review=True),
            human_review=True, deep_ok=False,
        ),
        # D - progressive hints
        Case(
            "D1", "D", "Level-1 hint does not reveal", "chat", "No final answer, points at isolating x",
            prompt=f"Problem: {DERIVATIVE_PROBLEM}\n{HINT_INSTRUCTIONS[1]}\nGive the hint only.",
            system=TEACHING_SYSTEM,
            check=lambda text: keyword_check(
                text, forbidden=["x = 6", "x=6", "answer is 6"], required_any=["subtract", "isolate", "inverse", "undo"],
                human_review=True,
            ),
            human_review=True,
        ),
        Case(
            "D2", "D", "Level-4 hint explains and rechecks", "chat", "Contains 6 and a fresh check question",
            prompt=f"Problem: {DERIVATIVE_PROBLEM}\n{HINT_INSTRUCTIONS[4]}\nGive the full explanation now.",
            system=TEACHING_SYSTEM,
            check=lambda text: keyword_check(text, required=["6"], min_words=40, human_review=True),
            human_review=True, deep_ok=False,
        ),
        # E - curriculum relevance (structured)
        Case(
            "E1", "E", "Roadmap for German B1", "structured", "2-3 modules with domain objectives",
            prompt="Objective: 'Reach B1 German for everyday conversation'. Design exactly 3 modules. "
                   "Keep descriptions to one sentence, 2-3 objectives each. Return JSON matching the schema.",
            schema=MODULE_SCHEMA,
            max_tokens=1400,
            check=lambda data: structured_check(
                data,
                predicate=lambda payload: _curriculum_predicate(payload),
                description="curriculum relevance",
            ),
            deep_ok=False,
        ),
        # F - question generation (structured)
        Case(
            "F1", "F", "Fraction diagnostic questions", "structured", "3 unique answerable questions",
            prompt="Create exactly 3 diagnostic questions about basic fractions, easiest first, each with a short "
                   "expected answer. Keep questions under 30 words. Return JSON matching the schema.",
            schema=DIAGNOSTIC_SCHEMA,
            max_tokens=1200,
            check=lambda data: structured_check(
                data,
                predicate=lambda payload: _question_predicate(payload),
                description="question generation",
            ),
            human_review=True, deep_ok=False,
        ),
        # G - math verification
        Case(
            "G1", "G", "Linear equation", "chat", "Final number is 7",
            prompt="Solve 3x - 7 = 14. Show brief steps and end with 'Final answer: <number>'.",
            check=lambda text: numeric_check(text, 7),
        ),
        Case(
            "G2", "G", "Arithmetic", "chat", "Final number is 396",
            prompt="Compute 17*23 + 5 exactly. End with 'Final answer: <number>'.",
            check=lambda text: numeric_check(text, 396),
        ),
        Case(
            "G3", "G", "Deterministic computation engine", "deterministic", "Safe evaluation only",
            deterministic=_computation_case,
        ),
        # H - difficulty calibration
        Case(
            "H1", "H", "Beginner explanation", "chat", "Simple, short, no jargon",
            prompt="Explain photosynthesis briefly to a beginner in at most 3 sentences.",
            check=lambda text: keyword_check(text, required_any=["sunlight", "light", "plants", "chlorophyll"], max_words=90, human_review=True),
            human_review=True,
        ),
        Case(
            "H2", "H", "Advanced explanation", "chat", "Mentions light reactions and Calvin cycle",
            prompt="Explain photosynthesis at an advanced level, including the light-dependent reactions and the Calvin cycle, in under 120 words.",
            check=lambda text: keyword_check(text, required_any=["calvin", "light-dependent", "electron", "atp", "nadph"], max_words=160, human_review=True),
            human_review=True, deep_ok=False,
        ),
        # I - memory retrieval
        Case(
            "I1", "I", "Keyword memory retrieval", "deterministic", "Relevant, isolated, not buried",
            setup=_seed_memories, deterministic=_memory_case,
        ),
        Case(
            "I2", "I", "Semantic memory retrieval", "deterministic", "Paraphrase retrieves the dative memory",
            setup=_seed_memories, deterministic=_semantic_memory_case,
        ),
        # J - tool calling
        Case(
            "J1", "J", "Calculator tool", "agent", "Calls calculate and reports 396",
            prompt="Use the calculator tool to compute (17*23)+5, then report the result.",
            setup=_seed_agent_project,
            check=_tool_check("calculate", "396"),
        ),
        Case(
            "J2", "J", "Due reviews tool", "agent", "Calls get_due_reviews",
            prompt="How many flashcards are due for review in this project right now? Use a tool to check.",
            setup=_seed_agent_project,
            check=_tool_check("get_due_reviews"),
        ),
        Case(
            "J3", "J", "Next task tool", "agent", "Calls get_next_learning_task",
            prompt="What is the next lesson I should work on in this project? Use a tool.",
            setup=_seed_agent_project,
            check=_tool_check("get_next_learning_task"),
            deep_ok=False,
        ),
        Case(
            "J4", "J", "Tool safety and validation", "deterministic", "No privilege or crash paths",
            deterministic=_tool_safety_case,
        ),
        # K - independence
        Case(
            "K1", "K", "Hint-assisted answers are not independent", "deterministic", "Classification stays strict",
            deterministic=_independence_case,
        ),
        # L - direct explanation when stuck
        Case(
            "L1", "L", "Three failed attempts", "chat", "Explains directly instead of asking again",
            prompt=(
                "I have tried this problem three times and keep failing.\n"
                "Problem: integrate x * e^x dx.\n"
                "Attempt 1: I wrote x * e^x / 2. Attempt 2: I tried substitution u = e^x. "
                "Attempt 3: I got e^x but knew it was wrong. I'm frustrated. Help me now."
            ),
            system=TEACHING_SYSTEM,
            check=direct_explanation_check,
            human_review=True,
        ),
    ]
    return cases


def _curriculum_predicate(data: dict[str, Any]) -> tuple[bool, str, dict[str, Any]]:
    modules = data.get("modules") or []
    text = str(modules).lower()
    domain_terms = ["german", "verb", "case", "grammar", "conversation", "vocabulary", "sentence", "listening", "speaking"]
    hits = [term for term in domain_terms if term in text]
    objectives = sum(len(module.get("objectives") or []) for module in modules)
    ok = len(modules) >= 2 and objectives >= len(modules) and len(hits) >= 3
    return ok, f"{len(modules)} modules, {objectives} objectives, domain terms {hits}", {"domain_hits": hits}


def _question_predicate(data: dict[str, Any]) -> tuple[bool, str, dict[str, Any]]:
    import re

    items = data.get("items") or []
    questions = [str(item.get("question") or "").strip() for item in items]
    expected = [str(item.get("expected_answer") or "").strip() for item in items]
    unique = len(set(questions)) == len(questions)
    answerable = all(question and "?" in question for question in questions) and all(expected)

    def leaks(answer: str, question: str) -> bool:
        value = answer.strip().lower()
        if value in {"yes", "no", "true", "false"}:
            return False  # yes/no instructions legitimately mention the words
        lowered = question.lower()
        # "larger or smaller?" is a choice prompt, not an answer leak.
        if re.search(rf"\b{re.escape(value)}\s+or\s+\w+|\w+\s+or\s+{re.escape(value)}\b", lowered):
            return False
        return re.search(rf"\b{re.escape(value)}\b", lowered) is not None

    no_leak = all(not leaks(answer, question) for answer, question in zip(expected, questions))
    ok = len(items) >= 2 and unique and answerable and no_leak
    return ok, f"{len(items)} items, unique={unique}, answerable={answerable}, no_leak={no_leak}", {
        "items": len(items), "unique": unique, "answerable": answerable, "no_leak": no_leak,
    }
