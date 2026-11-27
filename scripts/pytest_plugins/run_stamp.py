#!/usr/bin/env python3
"""Pytest plugin: stamp the time a run starts, so a gate can tell a report this run wrote from one an earlier run left.

The stamp is written at session start, before collection, so a run that later
crashes or is killed has still stamped; ``scripts/gates/testing/check_fresh_reports.py``
then refuses every report older than it. At session finish the stamp also holds
the CPU the session spent (``cpu``), this process's CPU time plus its reaped
children's from session start, which ``scripts/gates/testing/check_suite_time.py``
judges against its bar.

Loaded by ``-p run_stamp`` with ``scripts/pytest_plugins`` on ``PYTHONPATH``.
"""

from __future__ import annotations

import contextlib
import json
import os
import resource
import threading
import time
from pathlib import Path

import pytest

#: pytest finds the hooks below by name, never by reference; naming them here is
#: what tells a static dead-code sweep they are live.
__all__ = ["pytest_sessionfinish", "pytest_sessionstart"]

#: The stamp, in the run's root directory.
STAMP_NAME = ".pytest-run.json"

#: Where the kernel lists this process's threads: one directory per thread id,
#: each holding that thread's ``schedstat``.
TASKS = Path("/proc/self/task")

#: The main thread's native id and its CPU-wait at session start, set by the start hook.
_MAIN: list[tuple[int, float]] = []

#: Where a session keeps the process's CPU time at its start, on its own config, so a
#: session started inside this process afterwards leaves it alone.
CPU_AT_START = pytest.StashKey[float]()


#: More bytes than a ``schedstat`` holds: three decimal counters on one line.
SCHEDSTAT_BYTES = 128


def _schedstat_wait(schedstat: str | Path) -> float:
    """Return the CPU-wait in ``schedstat``, in seconds; the kernel keeps it in nanoseconds as the second field.

    Read with one raw ``os.read``, since the idle probe reads every thread's
    file several times per test.
    """
    descriptor = os.open(schedstat, os.O_RDONLY)
    try:
        fields = os.read(descriptor, SCHEDSTAT_BYTES).split()
    finally:
        os.close(descriptor)
    return int(fields[1]) / 1e9


def cpu_wait(thread: int) -> float:
    """Return the seconds ``thread`` of this process has sat ready to run but waiting for a CPU.

    Where there is no such file the reading is zero, and the run is judged on
    its wall time alone.
    """
    schedstat = TASKS / str(thread) / "schedstat"
    if not schedstat.is_file():
        return 0.0
    return _schedstat_wait(schedstat)


def cpu_waits(tasks: Path) -> dict[int, float]:
    """Return the seconds each thread listed in ``tasks`` has waited for a CPU, by thread id.

    ``tasks`` is laid out like ``TASKS``. Where there is no such directory no
    thread is listed. A thread that exits between being listed and being read
    leaves no file, or one the kernel refuses to read, and is left out.
    """
    waits: dict[int, float] = {}
    if not tasks.is_dir():
        return waits
    with os.scandir(tasks) as listing:
        for task in listing:
            with contextlib.suppress(FileNotFoundError, ProcessLookupError):
                waits[int(task.name)] = _schedstat_wait(f"{task.path}/schedstat")
    return waits


def main_thread_wait() -> float:
    """Return the seconds the main thread has waited for a CPU since session start; zero before it."""
    if not _MAIN:
        return 0.0
    thread, at_start = _MAIN[0]
    return cpu_wait(thread) - at_start


def cpu_seconds() -> float:
    """Return this process's CPU time plus its reaped children's, in seconds."""
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time() + children.ru_utime + children.ru_stime


def pytest_sessionstart(session: pytest.Session) -> None:
    """Write the stamp: the run's start, in seconds since the epoch."""
    thread = threading.get_native_id()
    _MAIN[:] = [(thread, cpu_wait(thread))]
    session.config.stash[CPU_AT_START] = cpu_seconds()
    stamp = session.config.rootpath / STAMP_NAME
    stamp.write_text(json.dumps({"start": time.time()}) + "\n", encoding="utf-8")


def pytest_sessionfinish(session: pytest.Session) -> None:
    """Add the CPU the session spent to the stamp."""
    stamp = session.config.rootpath / STAMP_NAME
    recorded = json.loads(stamp.read_text(encoding="utf-8"))
    recorded["cpu"] = cpu_seconds() - session.config.stash[CPU_AT_START]
    stamp.write_text(json.dumps(recorded) + "\n", encoding="utf-8")
