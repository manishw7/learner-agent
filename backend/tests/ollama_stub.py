#!/usr/bin/env python3
"""Deterministic Ollama-compatible stub for end-to-end UI tests.

It is a TEST DOUBLE, not a model: it returns canned, schema-shaped JSON so the
UI and orchestration can be tested quickly and repeatably. Teaching quality is
measured separately by backend/evals against the real Qwen model.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

MODELS = ["qwen3.5:9b", "embeddinggemma:latest"]
TOKEN_DELAY = 0.01


def embed(texts: list[str]) -> list[list[float]]:
    vectors = []
    for text in texts:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        vectors.append([((digest[index % len(digest)] / 255.0) - 0.5) for index in range(768)])
    return vectors


def _keys(schema: Any) -> set[str]:
    if isinstance(schema, dict):
        return set((schema.get("properties") or {}).keys())
    return set()


def _module_item_keys(schema: Any) -> set[str]:
    if not isinstance(schema, dict):
        return set()
    try:
        return set(schema["properties"]["modules"]["items"]["properties"].keys())
    except (KeyError, TypeError):
        return set()


def _module_titles(prompt: str) -> list[str]:
    titles = []
    for line in prompt.splitlines():
        match = re.match(r"^- (.+?):", line.strip())
        if match:
            titles.append(match.group(1).strip())
    return titles or ["Stub Module 1: Foundations", "Stub Module 2: Practice"]


def structured_response(schema: Any, prompt: str) -> dict[str, Any]:
    keys = _keys(schema)
    module_keys = _module_item_keys(schema)
    if {"content", "key_takeaways"} <= keys:
        return {
            "content": (
                "# Stub lesson\n\nThis lesson was written by the deterministic test stub, not by a model.\n\n"
                "## Core idea\n\nGerman main clauses put the conjugated verb in second position.\n\n"
                "## Check yourself\n\nWhere is the verb in *Heute lernt die Klasse*?\n\nAnswer: *lernt* is second.\n\n"
                "## Practice task\n\nWrite three main clauses and underline the verb."
            ),
            "key_takeaways": ["Verb second in main clauses", "The first element can be anything"],
            "flashcard_suggestions": [{"front": "German main-clause verb position?", "back": "Second position"}],
        }
    if "items" in keys:
        return {"items": [
            {"question": f"Stub diagnostic question {index + 1} about German cases?", "expected_answer": f"Stub expected answer {index + 1}", "difficulty": ["easy", "medium", "hard"][index % 3]}
            for index in range(3)
        ]}
    if {"prompt", "expected_answer", "verification"} <= keys:
        return {
            "prompt": "Stub exercise: Which dative article precedes the masculine noun 'Mann'?",
            "expected_answer": "dem",
            "rubric": "Full credit for 'dem' with a short example.",
            "verification": {"type": "none", "value": "", "tolerance": "", "tests": "", "starter_code": ""},
            "concepts": ["dative", "articles"],
        }
    if {"title", "briefing", "hidden_outcome"} <= keys:
        return {
            "title": "Stub café decision",
            "setting": "A café in Berlin.",
            "briefing": "You want coffee and cake. The waiter is impatient.",
            "decision_prompt": "What do you say, what do you expect, what could go wrong?",
            "hidden_outcome": "The waiter understood and brought both, but the cake was sold out.",
            "evaluation_criteria": ["Uses polite German", "Confirms the order", "Considers a fallback"],
            "basis": "fictional",
        }
    if {"score", "feedback", "error_category"} <= keys:
        return {
            "score": 0.5, "feedback": "Stub grader: partially correct; revise the case ending.",
            "error_category": "conceptual", "misconception": "Nominative used instead of dative",
            "concepts": ["dative"],
        }
    if {"score", "feedback"} <= keys:
        return {"score": 0.6, "feedback": "Stub coach: your decision was reasonable but you missed one risk."}
    if {"feedback", "misconception", "error_category"} <= keys:
        return {
            "feedback": "Stub feedback: you mentioned the article but missed the case ending.",
            "misconception": "Confusing nominative and dative",
            "error_category": "conceptual",
        }
    if {"summary", "key_learnings", "unresolved", "next_step"} <= keys:
        return {
            "summary": "We practised German word order. The learner reasoned carefully.",
            "key_learnings": ["Verb second in main clauses"],
            "unresolved": ["Subordinate clauses"],
            "next_step": "Practise subordinate clauses.",
        }
    if {"summary", "weaknesses", "strengths"} <= keys:
        return {
            "summary": "Stub diagnostic summary: solid basics, with gaps in German case endings.",
            "weaknesses": ["Dative case endings", "Two-way prepositions"],
            "strengths": ["Verb-second word order"],
        }
    if "hint" in keys:
        return {"hint": "Undo the addition first; think about what operation isolates x."}
    if "cards" in keys:
        return {"cards": [{"front": "Stub card question?", "back": "Stub card answer."}]}
    if "modules" in keys:
        if "lessons" in module_keys:
            return {"modules": [
                {"title": title, "lessons": [
                    {"title": f"{title} · core lesson", "summary": "Stub lesson outline.", "kind": "lesson", "objectives": ["Understand the basics"]},
                    {"title": f"{title} · practice", "summary": "Stub practice outline.", "kind": "practice", "objectives": ["Apply the basics"]},
                    {"title": f"{title} · check", "summary": "Stub assessment outline.", "kind": "assessment", "objectives": ["Verify understanding"]},
                ]}
                for title in _module_titles(prompt)
            ]}
        return {
            "title": "Stub German roadmap",
            "summary": "A deterministic roadmap generated by the E2E stub.",
            "rationale": "Two modules covering foundations and practice.",
            "modules": [
                {"title": "Stub Module 1: Foundations", "description": "Core German sentence structure.", "objectives": ["Recognise verb-second", "Use articles"], "prerequisites": []},
                {"title": "Stub Module 2: Practice", "description": "Apply the rules in conversation.", "objectives": ["Build main clauses", "Ask questions"], "prerequisites": ["Verb-second"]},
            ],
        }
    return {"result": "stub"}


def tool_intent(messages: list[dict[str, Any]]) -> str | None:
    last_user = ""
    for message in reversed(messages):
        if message.get("role") == "user":
            last_user = (message.get("content") or "").lower()
            break
    if "17*23" in last_user or "compute" in last_user or "calculat" in last_user:
        return "calculate"
    if "due" in last_user and ("card" in last_user or "review" in last_user):
        return "get_due_reviews"
    if "next lesson" in last_user or "next task" in last_user:
        return "get_next_learning_task"
    return None


def tool_arguments(name: str, messages: list[dict[str, Any]]) -> dict[str, Any]:
    if name == "calculate":
        joined = " ".join(str(message.get("content") or "") for message in messages)
        match = re.search(r"\(17\s*\*\s*23\)\s*\+\s*5", joined)
        return {"expression": "(17*23)+5" if match else "6*7"}
    if name == "get_due_reviews":
        return {}
    if name == "get_next_learning_task":
        return {}
    return {}


def final_after_tool(messages: list[dict[str, Any]]) -> str:
    tool_contents = [str(message.get("content") or "") for message in messages if message.get("role") == "tool"]
    joined = "\n".join(tool_contents)
    if "392" in joined or "396" in joined or "42" in joined:
        return "I used the calculator tool. The result is 396. (The tool output above is the source of truth.)"
    if "due" in joined.lower():
        return "I checked your review queue with the tool. The counts are in the tool output above."
    return "I used the requested tool and summarised its output above. What would you like to do with it?"


def chat_response(payload: dict[str, Any]) -> dict[str, Any]:
    messages = payload.get("messages") or []
    tools = payload.get("tools") or []
    fmt = payload.get("format")
    last_user = ""
    for message in reversed(messages):
        if message.get("role") == "user":
            last_user = message.get("content") or ""
            break
    has_tool_result = any(message.get("role") == "tool" for message in messages)

    if tools:
        intent = tool_intent(messages)
        if intent and not has_tool_result:
            return {
                "role": "assistant",
                "content": "",
                "tool_calls": [{"function": {"name": intent, "arguments": tool_arguments(intent, messages)}}],
            }
        if intent and has_tool_result:
            return {"role": "assistant", "content": final_after_tool(messages), "tool_calls": []}

    if fmt is not None:
        data = structured_response(fmt, last_user)
        return {"role": "assistant", "content": json.dumps(data), "tool_calls": []}

    return {
        "role": "assistant",
        "content": (
            "Let's take one step at a time. In a German main clause the conjugated verb sits in second position.\n\n"
            "Quick check: in *Heute gehe ich ins Kino*, which word is the conjugated verb?"
        ),
        "tool_calls": [],
    }


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args: Any) -> None:  # silence
        return

    def _json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path.startswith("/api/tags"):
            self._json({"models": [
                {"name": name, "size": 1000, "modified_at": "2026-01-01T00:00:00Z", "digest": hash(name) & 0xFFFF}
                for name in MODELS
            ]})
        elif self.path.startswith("/api/version"):
            self._json({"version": "stub"})
        else:
            self._json({"error": "not found"}, status=404)

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._json({"error": "invalid json"}, status=400)
            return

        if self.path.startswith("/api/embed"):
            inputs = payload.get("input") or []
            if isinstance(inputs, str):
                inputs = [inputs]
            self._json({"model": payload.get("model"), "embeddings": embed(inputs)})
            return

        if self.path.startswith("/api/chat"):
            message = chat_response(payload)
            if payload.get("stream"):
                self._stream(message)
            else:
                self._json({
                    "model": payload.get("model"),
                    "message": message,
                    "done": True,
                    "done_reason": "stop",
                    "eval_count": 10,
                    "eval_duration": 0,
                    "total_duration": 0,
                })
            return
        self._json({"error": "not found"}, status=404)

    def _stream(self, message: dict[str, Any]) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        content = message.get("content") or ""
        pieces = re.findall(r"\S+\s*", content)
        try:
            for piece in pieces:
                chunk = {"model": "stub", "message": {"role": "assistant", "content": piece}, "done": False}
                self.wfile.write((json.dumps(chunk) + "\n").encode("utf-8"))
                self.wfile.flush()
                time.sleep(TOKEN_DELAY)
            final = {
                "model": "stub",
                "message": {"role": "assistant", "content": "", "tool_calls": message.get("tool_calls") or []},
                "done": True,
                "done_reason": "stop",
                "eval_count": len(pieces),
            }
            self.wfile.write((json.dumps(final) + "\n").encode("utf-8"))
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            # Expected when a test cancels a stream.
            pass
        self.close_connection = True


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=11500)
    parser.add_argument("--delay", type=float, default=0.01, help="Seconds between streamed tokens")
    args = parser.parse_args()
    global TOKEN_DELAY
    TOKEN_DELAY = args.delay
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Ollama stub listening on 127.0.0.1:{args.port} (test double, not a model)", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
