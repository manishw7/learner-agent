"""Validation tests for Solve, Local Research and Visualize.

Generation is mocked; the deterministic validation around it is real.
"""
from conftest import make_project


def test_solve_verifies_numeric_answer(client, conn, monkeypatch):
    from app.services import llm, solve

    project = make_project(client, "Solve project")

    def fake(conn_arg, prompt, *, schema=None, **kwargs):
        return {
            "understanding": "Solve 2x + 5 = 17.",
            "knowns": ["2x + 5 = 17"], "unknowns": ["x"], "plan": ["subtract", "divide"],
            "steps": ["Subtract 5 :: 2x = 12", "Divide :: x = 6"],
            "final_answer": "x = 6", "verification_expression": "(17-5)/2",
            "follow_up_problem": "Solve 3x = 21.", "follow_up_answer": "x = 7",
        }

    monkeypatch.setattr(solve.llm, "chat_json", fake)
    result = solve.solve(conn, project["id"], "2x + 5 = 17")
    assert result["steps"][0]["title"] == "Subtract 5"
    assert result["verification"]["status"] == "verified"
    assert result["verification"]["value"] == 6

    def wrong(conn_arg, prompt, *, schema=None, **kwargs):
        return {
            "understanding": "", "knowns": [], "unknowns": [], "plan": [], "steps": [],
            "final_answer": "x = 9", "verification_expression": "2*6 + 5",
            "follow_up_problem": "", "follow_up_answer": "",
        }

    monkeypatch.setattr(solve.llm, "chat_json", wrong)
    result = solve.solve(conn, project["id"], "2x + 5 = 17")
    assert result["verification"]["status"] == "mismatch"


def test_visualize_rejects_unsafe_and_normalises_spec(client, conn, monkeypatch):
    import pytest

    from app.services import llm, visualize

    project = make_project(client, "Visual project")

    def unsafe(conn_arg, prompt, *, schema=None, **kwargs):
        return {
            "type": "mermaid", "title": "Bad", "explanation": "",
            "mermaid": "graph TD; A-->B; click A javascript:alert(1)", "table_columns": [], "table_rows": [],
            "timeline": [], "chart_labels": [], "chart_values": [], "concept_nodes": [],
            "concept_edges": [], "chart_type": "",
        }

    monkeypatch.setattr(visualize.llm, "chat_json", unsafe)
    with pytest.raises(llm.LLMError):
        visualize.visualize(conn, project["id"], "draw the process")

    def good(conn_arg, prompt, *, schema=None, **kwargs):
        return {
            "type": "concept_map", "title": "Attention", "explanation": "How attention relates.",
            "mermaid": "graph TD; Q-->Scores; Scores-->Softmax", "table_columns": [], "table_rows": [],
            "timeline": [], "chart_labels": [], "chart_values": [],
            "concept_nodes": ["q | Query | input", "s | Scores | attention"],
            "concept_edges": ["q -> s | dot product", "ghost -> s | invalid"], "chart_type": "",
        }

    monkeypatch.setattr(visualize.llm, "chat_json", good)
    spec = visualize.visualize(conn, project["id"], "explain attention")
    assert spec["type"] == "concept_map"
    assert spec["concept_map"]["edges"] == ["q -> s | dot product"]
    assert any("unknown concept" in warning for warning in spec["warnings"])


def test_research_validates_citations(client, conn, monkeypatch):
    from app.services import research

    project = make_project(client, "Research project")
    client.post(
        f"/api/projects/{project['id']}/documents",
        files={"file": ("research.md", b"# Transformers\nAttention weighs tokens. Softmax normalises scores.", "text/markdown")},
    )

    def fake(conn_arg, prompt, *, schema=None, **kwargs):
        if schema is research.DECOMPOSE_SCHEMA:
            return {"subquestions": ["How does attention weigh tokens?"]}
        return {
            "title": "Attention report",
            "executive_summary": "Attention weighs tokens.",
            "findings": ["Attention uses softmax to normalise || S1,S9", "Unsupported claim || S9"],
            "disagreements": [], "gaps": ["No details on multi-head attention."],
            "conclusion": "Study the softmax step next.",
        }

    monkeypatch.setattr(research.llm, "chat_json", fake)
    report = research.research(conn, project["id"], "How does attention work?")
    assert report["sources"]
    marker = report["sources"][0]["marker"]
    assert report["findings"][0]["sources"][0]["marker"] == marker
    assert report["findings"][1]["sources"] == []
    assert "S9" in report["invalid_markers"]
    assert report["gaps"]

    empty_project = make_project(client, "Empty research")
    report = research.research(conn, empty_project["id"], "What is not in the library?")
    assert report["findings"] == []
    assert report["sources"] == []
