"""Capability layer: complete learning workflows above individual tools.

A tool is one operation the model may request. A capability owns a whole task:
it declares its input, required context, stages, tools, output, persistence,
permissions and reasoning requirement, and Python executes it deterministically
through the existing services.

Inspired by DeepTutor's capability manifests (see docs/DEEPTUTOR_ARCHITECTURE_REVIEW.md);
independently implemented for Learner Agent.
"""
from __future__ import annotations

from ..errors import NotFoundError

import json
import sqlite3
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from pydantic import BaseModel, Field, ValidationError

from ..db import now_iso
from . import project


def _safe_json(value: Any, limit: int = 200_000) -> str:
    try:
        text = json.dumps(value, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        text = json.dumps(str(value))
    return text[:limit]


class CapabilityError(ValueError):
    pass


@dataclass(frozen=True)
class CapabilitySpec:
    name: str
    label: str
    description: str
    purpose: str
    input_model: type[BaseModel]
    handler: Callable[["CapabilityContext", BaseModel], dict[str, Any]]
    required_context: tuple[str, ...] = ("project",)
    tools: tuple[str, ...] = ()
    stages: tuple[str, ...] = ()
    output_schema: dict[str, Any] = field(default_factory=dict)
    persistence: str = "capability_runs"
    error_recovery: str = "The run is marked failed with the error; partial data written by tools is kept."
    permissions: tuple[str, ...] = ("read",)
    reasoning: str = "either"  # fast | deep | either

    def public(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "label": self.label,
            "description": self.description,
            "purpose": self.purpose,
            "required_context": list(self.required_context),
            "tools": list(self.tools),
            "stages": list(self.stages),
            "input_schema": self.input_model.model_json_schema(),
            "output_schema": self.output_schema,
            "persistence": self.persistence,
            "error_recovery": self.error_recovery,
            "permissions": list(self.permissions),
            "reasoning": self.reasoning,
        }


@dataclass
class CapabilityContext:
    conn: sqlite3.Connection
    project_id: int
    spec: CapabilitySpec
    stages: list[str] = field(default_factory=list)

    def stage(self, name: str) -> None:
        self.stages.append(name)


class CapabilityRegistry:
    def __init__(self) -> None:
        self._specs: dict[str, CapabilitySpec] = {}

    def register(self, spec: CapabilitySpec) -> None:
        if spec.name in self._specs:
            raise ValueError(f"Capability already registered: {spec.name}")
        self._specs[spec.name] = spec

    def get(self, name: str) -> CapabilitySpec | None:
        return self._specs.get(name)

    def names(self) -> list[str]:
        return sorted(self._specs)

    def catalog(self) -> list[dict[str, Any]]:
        return [self._specs[name].public() for name in self.names()]

    def run(
        self, conn: sqlite3.Connection, project_id: int, name: str, raw_input: dict[str, Any] | None
    ) -> dict[str, Any]:
        spec = self._specs.get(name)
        if not spec:
            raise CapabilityError(f"Unknown capability: {name}")
        project.get_project(conn, project_id)
        try:
            args = spec.input_model.model_validate(raw_input or {})
        except ValidationError as exc:
            raise CapabilityError(f"Invalid input for {name}: {exc.errors(include_url=False)}") from exc

        cursor = conn.execute(
            "INSERT INTO capability_runs(project_id, capability, status, input, created_at) VALUES(?,?,?,?,?)",
            (project_id, name, "running", _safe_json(args.model_dump()), now_iso()),
        )
        run_id = int(cursor.lastrowid)
        conn.commit()
        context = CapabilityContext(conn=conn, project_id=project_id, spec=spec)
        started = time.monotonic()
        try:
            output = spec.handler(context, args)
        except Exception as exc:  # noqa: BLE001 - recorded then re-raised
            duration = int((time.monotonic() - started) * 1000)
            conn.execute(
                "UPDATE capability_runs SET status = 'failed', error = ?, stages = ?, duration_ms = ?, completed_at = ? WHERE id = ?",
                (f"{type(exc).__name__}: {exc}"[:2000], _safe_json(context.stages), duration, now_iso(), run_id),
            )
            conn.commit()
            raise
        duration = int((time.monotonic() - started) * 1000)
        conn.execute(
            "UPDATE capability_runs SET status = 'completed', output = ?, stages = ?, duration_ms = ?, completed_at = ? WHERE id = ?",
            (_safe_json(output), _safe_json(context.stages), duration, now_iso(), run_id),
        )
        conn.commit()
        return {
            "run_id": run_id,
            "capability": name,
            "output": output,
            "stages": context.stages,
            "duration_ms": duration,
        }


def get_run(conn: sqlite3.Connection, run_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM capability_runs WHERE id = ?", (run_id,)).fetchone()
    if not row:
        raise NotFoundError("Capability run not found")
    data = dict(row)
    for key in ("input", "output", "stages"):
        try:
            data[key] = json.loads(data[key] or ("[]" if key == "stages" else "{}"))
        except json.JSONDecodeError:
            pass
    return data


def list_runs(conn: sqlite3.Connection, project_id: int, limit: int = 50) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, capability, status, stages, duration_ms, error, created_at, completed_at "
        "FROM capability_runs WHERE project_id = ? ORDER BY id DESC LIMIT ?",
        (project_id, limit),
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        try:
            item["stages"] = json.loads(item["stages"] or "[]")
        except json.JSONDecodeError:
            item["stages"] = []
        result.append(item)
    return result


# --------------------------------------------------------------------------- #
# Input schemas
# --------------------------------------------------------------------------- #

class ChatInput(BaseModel):
    message: str = Field(..., min_length=1, max_length=20000)
    session_id: int | None = None
    mode: str = "socratic"
    hint_level: int = Field(0, ge=0, le=4)
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")


class AskQuestionsInput(BaseModel):
    topic: str = Field("", max_length=500)
    session_id: int | None = None
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")


class QuizInput(BaseModel):
    kind: str = "quiz"
    difficulty: str = "medium"
    topic: str = Field("", max_length=500)


class MasteryPathInput(BaseModel):
    objective: str = Field("", max_length=3000)
    node_limit: int = Field(24, ge=5, le=40)
    extra_instructions: str = Field("", max_length=2000)
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")


class ImmersiveReadingInput(BaseModel):
    document_id: int
    page: int | None = None
    selection: str = Field("", max_length=6000)
    question: str = Field(..., min_length=1, max_length=4000)
    session_id: int | None = None


class SolveInput(BaseModel):
    problem: str = Field(..., min_length=3, max_length=10000)
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")


class ResearchInput(BaseModel):
    question: str = Field(..., min_length=5, max_length=2000)
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")


class VisualizeInput(BaseModel):
    request: str = Field(..., min_length=3, max_length=4000)
    preferred_type: str = Field("", max_length=30)
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")


class CourseStudyInput(BaseModel):
    document_ids: list[int] = Field(..., min_length=1, max_length=20)
    title: str = Field("", max_length=200)
    extra_instructions: str = Field("", max_length=2000)
    reasoning_mode: str | None = Field(None, pattern="^(fast|deep)$")


class PracticeInput(BaseModel):
    kind: str = Field("quiz", max_length=40)
    difficulty: str = Field("medium", max_length=20)
    topic: str = Field("", max_length=500)


class ExamInput(BaseModel):
    question_count: int = Field(5, ge=1, le=30)
    minutes: int = Field(20, ge=1, le=180)
    topic: str = Field("", max_length=200)


class ExamSubmitInput(BaseModel):
    answers: list[dict[str, Any]] = Field(..., max_length=30)


# --------------------------------------------------------------------------- #
# Handlers (all reuse existing services; no duplicate orchestration)
# --------------------------------------------------------------------------- #

def _run_chat(ctx: CapabilityContext, args: ChatInput) -> dict[str, Any]:
    from . import teaching

    ctx.stage("resolve_session")
    if args.session_id:
        session = teaching.get_session(ctx.conn, args.session_id)
        if session["project_id"] != ctx.project_id:
            raise CapabilityError("That session belongs to another project")
        session_id = session["id"]
    else:
        session = teaching.create_session(ctx.conn, ctx.project_id, mode=args.mode)
        session_id = session["id"]
    ctx.stage("teach")
    result = teaching.send_message(
        ctx.conn, session_id, args.message,
        hint_level=args.hint_level, reasoning_mode=args.reasoning_mode,
    )
    return {
        "session_id": session_id,
        "message": result["message"],
        "tool_calls": result["tool_calls"],
    }


def _run_ask_questions(ctx: CapabilityContext, args: AskQuestionsInput) -> dict[str, Any]:
    from . import teaching

    ctx.stage("resolve_session")
    if args.session_id:
        session = teaching.get_session(ctx.conn, args.session_id)
        if session["project_id"] != ctx.project_id:
            raise CapabilityError("That session belongs to another project")
        session_id = session["id"]
        message = f"Continue asking me one question at a time. Focus: {args.topic or 'the current weak spots'}."
    else:
        session = teaching.create_session(ctx.conn, ctx.project_id, mode="socratic", title="Question-driven study")
        session_id = session["id"]
        message = (
            f"Teach me {args.topic or 'this project'} by asking questions only. "
            "Start with one diagnostic question and wait for my answer."
        )
    ctx.stage("ask")
    result = teaching.send_message(
        ctx.conn, session_id, message, hint_level=0, reasoning_mode=args.reasoning_mode
    )
    return {"session_id": session_id, "message": result["message"]}


def _run_quiz(ctx: CapabilityContext, args: QuizInput) -> dict[str, Any]:
    from . import practice

    ctx.stage("generate_exercise")
    exercise = practice.generate_exercise(
        ctx.conn, ctx.project_id, kind=args.kind, difficulty=args.difficulty, topic=args.topic
    )
    ctx.stage("persist")
    return {"exercise": exercise}


def _run_mastery_path(ctx: CapabilityContext, args: MasteryPathInput) -> dict[str, Any]:
    from . import mastery

    ctx.stage("retrieve_context")
    ctx.stage("generate_outline")
    path = mastery.generate_path(
        ctx.conn, ctx.project_id, objective=args.objective, node_limit=args.node_limit,
        extra_instructions=args.extra_instructions, reasoning=args.reasoning_mode,
    )
    ctx.stage("persist_graph")
    return {"path": path}


def _run_immersive_reading(ctx: CapabilityContext, args: ImmersiveReadingInput) -> dict[str, Any]:
    from . import teaching

    document = ctx.conn.execute(
        "SELECT id, title FROM documents WHERE id = ? AND project_id = ?",
        (args.document_id, ctx.project_id),
    ).fetchone()
    if not document:
        raise CapabilityError("Document not found in this project")
    ctx.stage("prepare_reading_context")
    context = {
        "document_id": args.document_id,
        "page": args.page,
        "selection": args.selection,
    }
    if args.session_id:
        session = teaching.get_session(ctx.conn, args.session_id)
        if session["project_id"] != ctx.project_id:
            raise CapabilityError("That session belongs to another project")
        session_id = session["id"]
    else:
        session = teaching.create_session(
            ctx.conn, ctx.project_id, mode="research",
            title=f"Reading: {document['title']}", context=context,
        )
        session_id = session["id"]
    ctx.stage("little_tutor")
    result = teaching.send_message(ctx.conn, session_id, args.question, hint_level=0)
    return {"session_id": session_id, "message": result["message"], "document": dict(document)}


def _register_core(registry: CapabilityRegistry) -> None:
    registry.register(CapabilitySpec(
        name="chat", label="Chat", description="A normal teaching turn in a project session.",
        purpose="Talk with the persistent teacher in the project's own context.",
        input_model=ChatInput, handler=_run_chat,
        required_context=("project", "session(optional)"),
        tools=("get_project_context", "search_memory", "search_documents", "save_memory", "save_mistake", "calculate"),
        stages=("resolve_session", "teach"),
        output_schema={"session_id": "int", "message": "Message", "tool_calls": "ToolCall[]"},
        permissions=("read", "write:chat", "write:memory"),
        reasoning="either",
    ))
    registry.register(CapabilitySpec(
        name="ask_questions", label="Ask Questions",
        description="Teach through one question at a time, evaluating each answer.",
        purpose="Question-driven study instead of immediate exposition.",
        input_model=AskQuestionsInput, handler=_run_ask_questions,
        tools=("get_project_context", "search_memory", "save_mistake"),
        stages=("resolve_session", "ask"),
        output_schema={"session_id": "int", "message": "Message"},
        permissions=("read", "write:chat", "write:memory"), reasoning="either",
    ))
    registry.register(CapabilitySpec(
        name="quiz", label="Quiz", description="Generate one graded exercise.",
        purpose="Quick retrieval and application with deterministic or rubric grading.",
        input_model=QuizInput, handler=_run_quiz,
        tools=("get_project_context", "search_documents"),
        stages=("generate_exercise", "persist"),
        output_schema={"exercise": "Exercise"},
        permissions=("read", "write:exercise"), reasoning="either",
    ))
    registry.register(CapabilitySpec(
        name="mastery_path", label="Mastery Path",
        description="Build an editable prerequisite graph of knowledge points.",
        purpose="Mastery-based, non-linear learning with evidence and reviews.",
        input_model=MasteryPathInput, handler=_run_mastery_path,
        tools=("get_project_context", "search_memory", "search_documents"),
        stages=("retrieve_context", "generate_outline", "persist_graph"),
        output_schema={"path": "MasteryPath"},
        permissions=("read", "write:mastery"), reasoning="deep",
    ))
    registry.register(CapabilitySpec(
        name="immersive_reading", label="Immersive Reading",
        description="Ask the tutor about a selected passage while reading.",
        purpose="Keep the source visible and ground the answer in the exact selection.",
        input_model=ImmersiveReadingInput, handler=_run_immersive_reading,
        tools=("read_document_section", "search_documents", "save_memory"),
        stages=("prepare_reading_context", "little_tutor"),
        output_schema={"session_id": "int", "message": "Message", "document": "Document"},
        permissions=("read", "write:chat"), reasoning="either",
    ))


def _run_solve(ctx: CapabilityContext, args: SolveInput) -> dict[str, Any]:
    from . import solve

    ctx.stage("understand")
    result = solve.solve(ctx.conn, ctx.project_id, args.problem, args.reasoning_mode)
    ctx.stage("verify")
    return result


def _run_research(ctx: CapabilityContext, args: ResearchInput) -> dict[str, Any]:
    from . import research

    ctx.stage("decompose")
    report = research.research(ctx.conn, ctx.project_id, args.question, args.reasoning_mode)
    ctx.stage("synthesize")
    return report


def _run_visualize(ctx: CapabilityContext, args: VisualizeInput) -> dict[str, Any]:
    from . import visualize

    ctx.stage("design")
    spec = visualize.visualize(ctx.conn, ctx.project_id, args.request, args.preferred_type, args.reasoning_mode)
    ctx.stage("validate")
    return spec


def _run_course_study(ctx: CapabilityContext, args: CourseStudyInput) -> dict[str, Any]:
    from . import books

    ctx.stage("outline_book")
    book = books.create_book(
        ctx.conn, ctx.project_id, document_ids=args.document_ids, title=args.title,
        extra_instructions=args.extra_instructions, reasoning=args.reasoning_mode,
    )
    ctx.stage("persist_book")
    return {"book": book}


def _run_practice(ctx: CapabilityContext, args: PracticeInput) -> dict[str, Any]:
    from . import practice

    ctx.stage("generate_exercise")
    exercise = practice.generate_exercise(
        ctx.conn, ctx.project_id, kind=args.kind, difficulty=args.difficulty, topic=args.topic
    )
    return {"exercise": exercise}


def _run_exam(ctx: CapabilityContext, args: ExamInput) -> dict[str, Any]:
    from . import question_bank

    ctx.stage("select_questions")
    questions = question_bank.list_questions(ctx.conn, ctx.project_id, topic=args.topic, limit=200)
    questions.sort(key=lambda item: (item["attempt_count"], -item["id"]))
    selected = questions[: args.question_count]
    if not selected:
        raise CapabilityError(
            "The Question Bank is empty for this project. Create or generate questions first."
        )
    ctx.stage("assemble_exam")
    return {
        "question_ids": [item["id"] for item in selected],
        "questions": [
            {
                "id": item["id"], "question": item["question"], "question_type": item["question_type"],
                "difficulty": item["difficulty"], "topic": item["topic"],
            }
            for item in selected
        ],
        "minutes": args.minutes,
        "started_at": now_iso(),
        "awaiting_submission": True,
        "requested": args.question_count,
        "selected": len(selected),
    }


def submit_exam(conn: sqlite3.Connection, run_id: int, answers: list[dict[str, Any]]) -> dict[str, Any]:
    from . import question_bank

    run = get_run(conn, run_id)
    if run["capability"] != "exam":
        raise CapabilityError("This run is not an exam")
    output = dict(run["output"] or {})
    if not output.get("awaiting_submission"):
        raise CapabilityError("This exam was already submitted")
    allowed = set(int(item) for item in output.get("question_ids") or [])
    results = []
    for entry in answers:
        try:
            question_id = int(entry.get("question_id"))
        except (TypeError, ValueError):
            continue
        if question_id not in allowed:
            raise CapabilityError(f"Question {question_id} is not part of this exam")
        answer = str(entry.get("answer") or "").strip()
        if not answer:
            continue
        graded = question_bank.record_attempt(conn, question_id, answer=answer)
        results.append({
            "question_id": question_id,
            "score": graded["attempt"]["score"],
            "feedback": graded["attempt"]["feedback"][:400],
            "review_status": graded["review_status"],
        })
    output.update({
        "awaiting_submission": False,
        "submitted_at": now_iso(),
        "results": results,
        "average_score": round(sum(item["score"] for item in results) / max(1, len(results)), 3),
    })
    conn.execute(
        "UPDATE capability_runs SET output = ? WHERE id = ?", (_safe_json(output), run_id)
    )
    conn.commit()
    return output


def _register_advanced(registry: CapabilityRegistry) -> None:
    registry.register(CapabilitySpec(
        name="solve", label="Solve", description="Structured multi-step solution with Python verification.",
        purpose="Work a problem explicitly: understand, plan, solve, verify, then give a follow-up.",
        input_model=SolveInput, handler=_run_solve,
        tools=("calculate", "verify_numeric_answer", "search_documents"),
        stages=("understand", "verify"),
        output_schema={"understanding": "str", "steps": "Step[]", "final_answer": "str", "verification": "dict", "follow_up_problem": "str"},
        permissions=("read",), reasoning="deep",
    ))
    registry.register(CapabilitySpec(
        name="research_local", label="Local Research", description="Multi-stage research over the local library.",
        purpose="Answer a research question with traceable local citations, disagreements and gaps.",
        input_model=ResearchInput, handler=_run_research,
        tools=("search_documents", "read_document_section"),
        stages=("decompose", "synthesize"),
        output_schema={"title": "str", "findings": "Finding[]", "sources": "Source[]", "gaps": "str[]"},
        permissions=("read",), reasoning="deep",
    ))
    registry.register(CapabilitySpec(
        name="visualize", label="Visualize", description="Safe structured diagrams, tables, timelines and charts.",
        purpose="Explain relationships visually without executing generated code.",
        input_model=VisualizeInput, handler=_run_visualize,
        tools=("search_documents", "search_memory"),
        stages=("design", "validate"),
        output_schema={"type": "str", "mermaid": "str", "table": "Table", "timeline": "str[]", "chart": "Chart"},
        permissions=("read",), reasoning="either",
    ))
    registry.register(CapabilitySpec(
        name="course_study", label="Course Study",
        description="Turn local documents into a structured interactive book.",
        purpose="Study the learner's own material as an organised course.",
        input_model=CourseStudyInput, handler=_run_course_study,
        tools=("search_documents", "read_document_section"),
        stages=("outline_book", "persist_book"),
        output_schema={"book": "Book"},
        permissions=("read", "write:book"), reasoning="deep",
    ))
    registry.register(CapabilitySpec(
        name="practice", label="Practice", description="Generate one exercise of a chosen kind.",
        purpose="Deliberate practice with deterministic or rubric grading.",
        input_model=PracticeInput, handler=_run_practice,
        tools=("get_project_context", "search_documents"),
        stages=("generate_exercise",),
        output_schema={"exercise": "Exercise"},
        permissions=("read", "write:exercise"), reasoning="either",
    ))
    registry.register(CapabilitySpec(
        name="exam", label="Exam", description="Assemble a timed exam from the Question Bank.",
        purpose="Assess under exam conditions with a fixed question set and time limit.",
        input_model=ExamInput, handler=_run_exam,
        tools=(),
        stages=("select_questions", "assemble_exam"),
        output_schema={"question_ids": "int[]", "questions": "Question[]", "minutes": "int", "awaiting_submission": "bool"},
        persistence="capability_runs + question_attempts on submission",
        error_recovery="An exam with no available questions fails with instructions; answers are graded one by one.",
        permissions=("read", "write:question_attempts"), reasoning="either",
    ))


def default_capabilities() -> CapabilityRegistry:
    registry = CapabilityRegistry()
    _register_core(registry)
    _register_advanced(registry)
    return registry
