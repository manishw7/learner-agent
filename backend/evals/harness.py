"""Runner that records model, settings, prompt version, response, verdict and latency."""
from __future__ import annotations

import json
import sqlite3
import tempfile
import time
from pathlib import Path
from typing import Any

from app import config, db
from app.services import llm, ollama
from app.tools import default_registry

from .cases import build_cases
from .models import CATEGORY_NAMES, PROMPT_VERSION, Case, Check, EvalResult


class EvalHarness:
    def __init__(
        self,
        *,
        mode: str = "fast",
        categories: list[str] | None = None,
        case_ids: list[str] | None = None,
        offline: bool = False,
        deep_subset: bool = True,
    ) -> None:
        self.mode = mode
        self.offline = offline
        if offline:
            # Guarantee an offline run cannot reach even the local model server.
            config.DEFAULT_OLLAMA_URL = "http://127.0.0.1:9"
        self._temp = tempfile.TemporaryDirectory(prefix="learner-eval-")
        base = Path(self._temp.name)
        config.DATA_DIR = base
        config.DB_PATH = base / "learner.db"
        config.UPLOAD_DIR = base / "uploads"
        config.BACKUP_DIR = base / "backups"
        config.LOG_DIR = base / "logs"
        config.TMP_DIR = base / "tmp"
        config.ensure_dirs()
        self.conn: sqlite3.Connection = db.init_db()
        db.set_setting(self.conn, "embeddings_enabled", "false")
        db.set_setting(self.conn, "reasoning_mode", mode)
        self.model = ollama.chat_model(self.conn)
        self.settings = db.get_settings(self.conn)
        self._prepare_main_project()

        cases = build_cases()
        if categories:
            cases = [case for case in cases if case.category in categories]
        if case_ids:
            cases = [case for case in cases if case.id in case_ids]
        if mode == "deep" and deep_subset:
            cases = [case for case in cases if case.deep_ok or case.kind == "deterministic"]
        self.cases: list[Case] = cases

    def close(self) -> None:
        try:
            self.conn.close()
        finally:
            self._temp.cleanup()

    # ------------------------------------------------------------------ setup
    def _prepare_main_project(self) -> None:
        from app.services import flashcards, project

        row = self.conn.execute("SELECT id FROM projects WHERE name = 'Eval Main Project'").fetchone()
        if row:
            return
        project_id = project.create_project(
            self.conn, name="Eval Main Project", objective="German basics for evaluation"
        )["id"]
        flashcards.create_card(
            self.conn, project_id=project_id, front="Was ist 2 + 2?", back="4"
        )

    def _agent_project_id(self) -> int:
        row = self.conn.execute("SELECT id FROM projects WHERE name = 'Eval Agent Project'").fetchone()
        if row:
            return int(row["id"])
        row = self.conn.execute("SELECT id FROM projects ORDER BY id LIMIT 1").fetchone()
        return int(row["id"])

    # ------------------------------------------------------------------- run
    def _invoke(self, case: Case) -> tuple[str, Any]:
        think = self.mode == "deep"
        if case.kind == "chat":
            messages = []
            if case.system:
                messages.append({"role": "system", "content": case.system})
            messages.append({"role": "user", "content": case.prompt})
            response = ollama.chat(
                self.conn, messages, temperature=0.4, num_predict=case.max_tokens, think=think
            )
            content = response["content"]
            return content, content
        if case.kind == "structured":
            messages = [{"role": "user", "content": case.prompt}]
            response = ollama.chat(
                self.conn, messages, format=case.schema, temperature=0.3,
                num_predict=case.max_tokens, think=think,
            )
            content = response["content"]
            return content, llm.parse_json(content)
        if case.kind == "agent":
            result = llm.agent_loop(
                self.conn,
                project_id=self._agent_project_id(),
                system=case.system or (
                    "You are a careful tutor with tools. Use a tool when it makes the answer more reliable, "
                    "and never claim a tool result you did not receive."
                ),
                history=[{"role": "user", "content": case.prompt}],
                registry=default_registry(),
                max_iterations=3,
                reasoning="deep" if think else "fast",
            )
            return json.dumps(result, ensure_ascii=False), result
        raise ValueError(f"Unsupported case kind: {case.kind}")

    def _result(
        self,
        case: Case,
        mode: str,
        check: Check,
        latency: float,
        response: str,
        *,
        skipped: bool = False,
        skip_reason: str | None = None,
    ) -> EvalResult:
        return EvalResult(
            case_id=case.id,
            category=case.category,
            title=case.title,
            mode=mode,
            model=self.model if mode != "deterministic" else "python",
            settings={
                "reasoning_mode": mode,
                "temperature": 0.4 if case.kind == "chat" else 0.3,
                "max_tokens": case.max_tokens,
                "prompt_version": PROMPT_VERSION,
            },
            prompt_version=PROMPT_VERSION,
            expected=case.expected,
            passed=check.passed,
            score=check.score,
            detail=check.detail,
            latency_s=round(latency, 2),
            human_review=check.human_review or case.human_review,
            response=response[:20000],
            skipped=skipped,
            skip_reason=skip_reason,
            metrics=check.metrics,
        )

    def run(self) -> list[EvalResult]:
        results: list[EvalResult] = []
        for case in self.cases:
            if self.offline and case.kind != "deterministic":
                results.append(self._result(
                    case, self.mode, Check(False, 0.0, "offline run"), 0.0, "",
                    skipped=True, skip_reason="live model cases are skipped in offline mode",
                ))
                continue
            if case.setup:
                try:
                    case.setup(self.conn)
                except Exception as exc:  # noqa: BLE001 - recorded as a failed case
                    check = Check(False, 0.0, f"setup failed: {exc}")
                    results.append(self._result(case, self.mode, check, 0.0, "<setup failed>"))
                    continue
            if case.kind == "deterministic":
                started = time.monotonic()
                try:
                    check = case.deterministic(self.conn) if case.deterministic else Check(False, 0.0, "no check")
                except Exception as exc:  # noqa: BLE001
                    check = Check(False, 0.0, f"error: {exc}")
                latency = time.monotonic() - started
                skipped = bool(check.metrics.get("skipped"))
                results.append(self._result(
                    case, "deterministic", check, latency, "<deterministic>",
                    skipped=skipped, skip_reason=check.detail if skipped else None,
                ))
                continue
            if self.offline:
                results.append(self._result(
                    case, self.mode, Check(False, 0.0, "offline run"), 0.0, "",
                    skipped=True, skip_reason="live model cases are skipped in offline mode",
                ))
                continue
            started = time.monotonic()
            try:
                response, output = self._invoke(case)
                latency = time.monotonic() - started
                check = case.check(output) if case.check else Check(False, 0.0, "no check")
                results.append(self._result(case, self.mode, check, latency, response))
            except ollama.OllamaUnavailable as exc:
                latency = time.monotonic() - started
                results.append(self._result(
                    case, self.mode, Check(False, 0.0, "Ollama unavailable"), latency, "",
                    skipped=True, skip_reason=str(exc),
                ))
            except Exception as exc:  # noqa: BLE001 - a model/parse failure is a failed case
                latency = time.monotonic() - started
                results.append(self._result(
                    case, self.mode, Check(False, 0.0, f"{type(exc).__name__}: {exc}"), latency, "",
                ))
        return results


def aggregate(results: list[EvalResult]) -> dict[str, Any]:
    ran = [result for result in results if not result.skipped]
    passed = [result for result in ran if result.passed]
    latencies = [result.latency_s for result in ran if result.mode != "deterministic"]
    by_category: dict[str, dict[str, Any]] = {}
    for category, name in CATEGORY_NAMES.items():
        subset = [result for result in ran if result.category == category]
        if not subset:
            continue
        by_category[category] = {
            "name": name,
            "cases": len(subset),
            "passed": sum(1 for result in subset if result.passed),
            "average_score": round(sum(result.score for result in subset) / len(subset), 3),
            "average_latency_s": round(
                sum(result.latency_s for result in subset if result.mode != "deterministic")
                / max(1, len([r for r in subset if r.mode != "deterministic"])), 2
            ),
            "human_review": sum(1 for result in subset if result.human_review),
        }
    return {
        "cases_run": len(ran),
        "cases_skipped": len(results) - len(ran),
        "passed": len(passed),
        "pass_rate": round(len(passed) / max(1, len(ran)), 3),
        "average_latency_s": round(sum(latencies) / max(1, len(latencies)), 2),
        "by_category": by_category,
    }


def render_report(results: list[EvalResult], *, mode_label: str, model: str, metadata: dict[str, Any]) -> str:
    summary = aggregate(results)
    lines = [
        f"# Teaching-quality evaluation · {mode_label}",
        "",
        f"- Model: `{model}`",
        f"- Prompt version: `{PROMPT_VERSION}`",
        f"- Modes: {mode_label}",
        f"- Cases run: {summary['cases_run']} · skipped: {summary['cases_skipped']} · "
        f"passed: {summary['passed']} · pass rate: {summary['pass_rate']}",
        f"- Average live latency: {summary['average_latency_s']} s",
        "",
        "Checks marked *human review* are heuristic signals plus a saved transcript; they are not automated proof of teaching quality.",
        "",
        "## By category",
        "",
        "| Cat | Area | Cases | Passed | Avg score | Avg latency | Human review |",
        "|---|---|---|---|---|---|---|",
    ]
    for category, entry in summary["by_category"].items():
        lines.append(
            f"| {category} | {entry['name']} | {entry['cases']} | {entry['passed']} | "
            f"{entry['average_score']} | {entry['average_latency_s']}s | {entry['human_review']} |"
        )
    lines += ["", "## Cases", "", "| Case | Cat | Mode | Result | Score | Latency | Detail |", "|---|---|---|---|---|---|---|"]
    for result in results:
        status = "SKIPPED" if result.skipped else ("PASS" if result.passed else "FAIL")
        detail = result.detail.replace("|", "/")[:180]
        lines.append(
            f"| {result.case_id} | {result.category} | {result.mode} | {status} | {result.score:.2f} | "
            f"{result.latency_s}s | {detail} |"
        )
    lines += ["", "## Response excerpts (for human review)", ""]
    for result in results:
        if result.skipped or not result.response or result.response == "<deterministic>":
            continue
        excerpt = result.response.replace("\n", "\n> ")[:700]
        lines += [f"### {result.case_id} · {result.title} · {result.mode}", "", f"> {excerpt}", ""]
    return "\n".join(lines)


def results_to_json(results: list[EvalResult], metadata: dict[str, Any]) -> str:
    payload = {
        "metadata": metadata,
        "results": [
            {
                "case_id": r.case_id, "category": r.category, "title": r.title, "mode": r.mode,
                "model": r.model, "settings": r.settings, "prompt_version": r.prompt_version,
                "expected": r.expected, "passed": r.passed, "score": r.score, "detail": r.detail,
                "latency_s": r.latency_s, "human_review": r.human_review, "response": r.response,
                "skipped": r.skipped, "skip_reason": r.skip_reason, "metrics": r.metrics,
            }
            for r in results
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)
