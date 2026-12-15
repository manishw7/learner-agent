"""Sandbox security canaries.

These tests only touch controlled temporary directories. They prove what the
sandbox can and cannot do; they are not a claim of certified isolation.
"""
import os

import pytest

from app.services import sandbox

pytestmark = pytest.mark.skipif(not sandbox.SANDBOX_EXEC, reason="macOS Seatbelt sandbox unavailable")


def test_isolation_reported():
    result = sandbox.run_python("print('hello')")
    assert result["ok"] is True
    assert result["isolation"] == "seatbelt"
    assert result["network_isolated"] is True


def test_home_tree_canary_is_unreadable(client, tmp_path):
    canary = tmp_path / "outside" / "secret.txt"
    canary.parent.mkdir()
    canary.write_text("CANARY-VALUE-DO-NOT-LEAK")
    result = sandbox.run_python(f"print(open({str(canary)!r}).read())")
    assert result["ok"] is False
    assert "CANARY-VALUE-DO-NOT-LEAK" not in result["stdout"]
    assert "PermissionError" in result["stderr"] or "Operation not permitted" in result["stderr"]


def test_app_database_canary_is_unreadable(client):
    from app import config

    result = sandbox.run_python(f"print(open({str(config.DB_PATH)!r}).read(40))")
    assert result["ok"] is False
    assert "PermissionError" in result["stderr"] or "Operation not permitted" in result["stderr"]


def test_workdir_is_writable_and_readable(client):
    result = sandbox.run_python(
        "open('notes.txt', 'w').write('inside')\nprint(open('notes.txt').read())\n"
        "import os\nprint(sorted(os.listdir('.'))[:5])"
    )
    assert result["ok"] is True, result["stderr"]
    assert "inside" in result["stdout"]


def test_symlink_cannot_escape_workdir(client, tmp_path):
    canary = tmp_path / "outside" / "secret.txt"
    canary.parent.mkdir()
    canary.write_text("LINKED-CANARY")
    code = (
        "import os\n"
        f"os.symlink({str(canary)!r}, 'escape')\n"
        "print(open('escape').read())\n"
    )
    result = sandbox.run_python(code)
    assert result["ok"] is False
    assert "LINKED-CANARY" not in result["stdout"]


def test_parent_environment_is_not_inherited(client, monkeypatch):
    monkeypatch.setenv("SANDBOX_SECRET_CANARY", "hunter2")
    result = sandbox.run_python("import os\nprint(os.environ.get('SANDBOX_SECRET_CANARY'))")
    assert result["ok"] is True
    assert "hunter2" not in result["stdout"]
    assert result["stdout"].strip() == "None"


def test_network_is_denied(client):
    code = (
        "import socket\n"
        "s = socket.create_connection(('127.0.0.1', 9), timeout=1)\n"
        "print('CONNECTED')\n"
    )
    result = sandbox.run_python(code)
    assert result["ok"] is False
    assert "CONNECTED" not in result["stdout"]
    assert "PermissionError" in result["stderr"] or "Operation not permitted" in result["stderr"]


def test_child_process_inherits_restrictions(client, tmp_path):
    canary = tmp_path / "outside" / "secret.txt"
    canary.parent.mkdir()
    canary.write_text("CHILD-CANARY")
    code = (
        "import subprocess\n"
        f"r = subprocess.run(['/bin/cat', {str(canary)!r}], capture_output=True, text=True)\n"
        "print(r.returncode)\nprint(r.stdout)\nprint(r.stderr[:200])\n"
    )
    result = sandbox.run_python(code)
    assert "CHILD-CANARY" not in result["stdout"]


def test_output_is_capped(client):
    result = sandbox.run_python("print('x' * 200000)")
    assert len(result["stdout"]) <= sandbox.MAX_OUTPUT_CHARS


def test_memory_watchdog_kills_runaway_process(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "SANDBOX_MEMORY_MB", 64)
    code = "x = bytearray(400 * 1024 * 1024)\nprint('allocated')\nimport time\ntime.sleep(3)\n"
    result = sandbox.run_python(code)
    assert result["ok"] is False
