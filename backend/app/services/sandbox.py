"""Controlled Python execution for educational exercises.

Isolation layers:
- separate process, isolated interpreter (-I), temp working directory
- CPU / address-space / file-size / open-file rlimits
- hard wall-clock timeout, process-group kill
- network denied with macOS sandbox-exec when available

If sandbox-exec is unavailable, the run is still resource-limited but network
isolation is reported honestly as unavailable.
"""
from __future__ import annotations

import os
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

from .. import config

MAX_OUTPUT_CHARS = 20_000
SANDBOX_EXEC = shutil.which("sandbox-exec")


def _limits() -> None:  # runs in the child process
    import sys as _sys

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
    # Address-space limits are not reliably settable on macOS; try, but never
    # let the sandbox fail to launch because of it (the wall clock and CPU
    # limits still bound the child, and output/file sizes are capped).
    memory = config.SANDBOX_MEMORY_MB * 1024 * 1024
    if not apply(resource.RLIMIT_AS, memory):
        apply(resource.RLIMIT_DATA, memory)
    apply(resource.RLIMIT_FSIZE, 1024 * 1024)
    apply(resource.RLIMIT_NOFILE, 64)
    apply(resource.RLIMIT_CORE, 0)


def run_python(code: str, tests: str | None = None, timeout: int | None = None) -> dict[str, Any]:
    timeout = timeout or config.SANDBOX_TIMEOUT_SECONDS
    config.ensure_dirs()
    workdir = Path(tempfile.mkdtemp(prefix=f"sandbox-{uuid.uuid4().hex[:8]}-", dir=config.TMP_DIR))
    script = workdir / "runner.py"
    program = code or ""
    if tests:
        program += "\n\n# ---- exercise checks ----\n" + tests + "\n"
    script.write_text(program, encoding="utf-8")

    command = [sys.executable, "-I", str(script)]
    network_isolated = False
    if SANDBOX_EXEC:
        profile = "(version 1)(allow default)(deny network*)"
        command = [SANDBOX_EXEC, "-p", profile, *command]
        network_isolated = True

    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(workdir),
        "TMPDIR": str(workdir),
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "NO_COLOR": "1",
    }
    started = time.monotonic()
    timed_out = False
    try:
        process = subprocess.Popen(
            command,
            cwd=workdir,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
            preexec_fn=_limits,
        )
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            stdout, stderr = process.communicate()
        exit_code = process.returncode
    except Exception as exc:  # noqa: BLE001 - reported as a failed run
        return {
            "ok": False, "stdout": "", "stderr": f"Could not start sandbox: {exc}", "exit_code": None,
            "timed_out": False, "duration_ms": int((time.monotonic() - started) * 1000),
            "network_isolated": network_isolated,
        }
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    duration_ms = int((time.monotonic() - started) * 1000)
    out = stdout.decode("utf-8", errors="replace")[:MAX_OUTPUT_CHARS]
    err = stderr.decode("utf-8", errors="replace")[:MAX_OUTPUT_CHARS]
    return {
        "ok": exit_code == 0 and not timed_out,
        "stdout": out,
        "stderr": err,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_ms": duration_ms,
        "network_isolated": network_isolated,
    }
