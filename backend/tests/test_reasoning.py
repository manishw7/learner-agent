from conftest import make_project


def test_fast_and_deep_modes_change_payload(client, conn):
    from app.db import set_setting
    from app.services.ollama import _chat_payload

    def payload(think):
        return _chat_payload(
            conn, [{"role": "user", "content": "hi"}], tools=None, format=None, model=None,
            temperature=0.4, num_ctx=8192, num_predict=1000, think=think, stream=False,
        )

    fast = payload(False)
    deep = payload(True)
    assert fast["think"] is False
    assert deep["think"] is True
    assert deep["options"]["num_predict"] > fast["options"]["num_predict"]

    set_setting(conn, "reasoning_mode", "deep")
    automatic = payload(None)
    assert automatic["think"] is True
    set_setting(conn, "reasoning_mode", "fast")
    assert payload(None)["think"] is False


def test_teaching_message_records_reasoning_mode(client):
    project = make_project(client, "Reasoning")
    session = client.post(f"/api/projects/{project['id']}/sessions", json={"mode": "socratic"}).json()["session"]
    # The stub/unreachable model is not part of this test; only the API contract is.
    response = client.post(
        f"/api/sessions/{session['id']}/messages",
        json={"content": "hello", "hint_level": 0, "reasoning_mode": "turbo"},
    )
    assert response.status_code == 422
