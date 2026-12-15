"""Controlled Python execution for educational exercises.

Isolation layers (macOS):
- separate process in a fresh temporary working directory
- Seatbelt profile: network denied; the learner's home tree, shared temp
  directories and mounted volumes are read/write denied; only the per-run
  workdir is allowed. System libraries and the Python installation stay readable.
- minimal environment (no inherited secrets)
- CPU / file-size / open-file rlimits, best-effort memory rlimit, plus a resident
  memory watchdog that kills the process group when it grows too large
- wall-clock timeout and process-group kill
- stdout/stderr written to capped files, never unbounded pipes

This is defence in depth, not a certified multi-tenant jail. macOS sandboxing is
deprecated by Apple. The app therefore treats model-generated execution as
available only when the OS sandbox is active.
"""
from __future__ import annotations

import os
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from .. import config

MAX_OUTPUT_CHARS = 20_000
SANDBOX_EXEC = shutil.which("sandbox-exec") if sys.platform == "darwin" else None
RESOLVED_PYTHON = str(Path(sys.executable).resolve())


def isolation_mode() -> str:
    """'seatbelt' when an OS sandbox is active, otherwise 'limited'."""
    return "seatbelt" if SANDBOX_EXEC else "limited"


def _limits() -> None:  # runs in the child process
    def apply(resource_id: int, soft: int, hard: int | None = None) -> bool:
        try:
            current_soft, current_hard = resource.getrlimit(resource_id)
            if current_hard != resource.RLIM_INFINITY:
                soft = min(soft, current_hard)
                hard = min(hard or soft, current_hard)
            resource.setrlimit(resource_id, (soft, hard if hard is not None else soft))
            return True
        except (ValueError, OSError):
            return False

    cpu = config.SANDBOX_TIMEOUT_SECONDS
    apply(resource.RLIMIT_CPU, cpu, cpu + 1)
    memory = config.SANDBOX_MEMORY_MB * 1024 * 1024
    if not apply(resource.RLIMIT_AS, memory):
        apply(resource.RLIMIT_DATA, memory)
    apply(resource.RLIMIT_FSIZE, 1024 * 1024)
    apply(resource.RLIMIT_NOFILE, 64)
    apply(resource.RLIMIT_CORE, 0)


def _quote(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def seatbelt_profile(workdir: Path) -> str:
    """Deny personal files and the network; allow only the run's workdir."""
    work = _quote(str(workdir))
    denied_read = [
        '"/Users"', '"/private/var/folders"', '"/private/tmp"', '"/tmp"', '"/Volumes"',
    ]
    denied_write = denied_read
    return "\n".join([
        "(version 1)",
        "(allow default)",
        "(deny network*)",
        f"(deny file-read* {' '.join(f'(subpath {path})' for path in denied_read)})",
        f"(allow file-read* (subpath \"{work}\"))",
        f"(deny file-write* {' '.join(f'(subpath {path})' for path in denied_write)})",
        f"(allow file-write* (subpath \"{work}\"))",
        "",
    ])


def _rss_kb(pid: int) -> int:
    try:
        output = subprocess.run(
            ["ps", "-o", "rss=", "-p", str(pid)],
            capture_output=True, text=True, timeout=2, check=False,
        ).stdout.strip()
        return int(output) if output else 0
    except (subprocess.SubprocessError, ValueError):
        return 0


def _watch_memory(pid: int, limit_mb: int, stop: threading.Event) -> None:
    limit_kb = limit_mb * 1024
    while not stop.wait(0.15):
        rss = _rss_kb(pid)
        if rss > limit_kb:
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            return


def run_python(code: str, tests: str | None = None, timeout: int | None = None) -> dict[str, Any]:
    timeout = timeout or config.SANDBOX_TIMEOUT_SECONDS
    config.ensure_dirs()
    workdir = Path(tempfile.mkdtemp(prefix=f"sandbox-{uuid.uuid4().hex[:8]}-", dir=config.TMP_DIR))
    script = workdir / "runner.py"
    program = code or ""
    if tests:
        program += "\n\n# ---- exercise checks ----\n" + tests + "\n"
    script.write_text(program, encoding="utf-8")

    isolation = "seatbelt" if SANDBOX_EXEC else "limited"
    command = [RESOLVED_PYTHON, "-I", str(script)]
    if SANDBOX_EXEC:
        profile = seatbelt_profile(workdir)
        command = [SANDBOX_EXEC, "-p", profile, *command]

    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(workdir),
        "TMPDIR": str(workdir),
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "NO_COLOR": "1",
    }

    stdout_file = tempfile.TemporaryFile(dir=config.TMP_DIR)
    stderr_file = tempfile.TemporaryFile(dir=config.TMP_DIR)
    started = time.monotonic()
    timed_out = False
    watchdog_stop = threading.Event()
    watchdog: threading.Thread | None = None
    try:
        process = subprocess.Popen(
            command,
            cwd=workdir,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=stdout_file,
            stderr=stderr_file,
            start_new_session=True,
            preexec_fn=_limits,
        )
        watchdog = threading.Thread(
            target=_watch_memory,
            args=(process.pid, config.SANDBOX_MEMORY_MB, watchdog_stop),
            daemon=True,
        )
        watchdog.start()
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        exit_code = process.returncode
    except Exception as exc:  # noqa: BLE001 - reported as a failed run
        return {
            "ok": False, "stdout": "", "stderr": f"Could not start sandbox: {exc}", "exit_code": None,
            "timed_out": False, "duration_ms": int((time.monotonic() - started) * 1000),
            "network_isolated": bool(SANDBOX_EXEC), "filesystem_isolated": bool(SANDBOX_EXEC),
            "isolation": isolation,
        }
    finally:
        watchdog_stop.set()
        if watchdog:
            watchdog.join(timeout=1)
        shutil.rmtree(workdir, ignore_errors=True)

    duration_ms = int((time.monotonic() - started) * 1000)
    stdout_file.seek(0)
    stderr_file.seek(0)
    out = stdout_file.read(MAX_OUTPUT_CHARS).decode("utf-8", errors="replace")
    err = stderr_file.read(MAX_OUTPUT_CHARS).decode("utf-8", errors="replace")
    stdout_file.close()
    stderr_file.close()
    memory_killed = exit_code == -signal.SIGKILL and not timed_out
    return {
        "ok": exit_code == 0 and not timed_out and not memory_killed,
        "stdout": out,
        "stderr": err,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "memory_killed": memory_killed,
        "duration_ms": duration_ms,
        "network_isolated": bool(SANDBOX_EXEC),
        "filesystem_isolated": bool(SANDBOX_EXEC),
        "isolation": isolation,
    }
