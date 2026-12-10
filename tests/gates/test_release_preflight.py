"""The release script: what ``scripts/bump.sh`` commits.

``scripts/bump.sh <--major|--minor|--patch>`` authors the release commit. What a
caller observes is only this: after the run, what version the tree and its lock
carry.

Each case builds a miniature repository under ``tmp_path`` — a copy of this
checkout's own ``scripts/bump.sh``, a ``pyproject.toml`` and an
``hqptuner/__init__.py`` agreeing on the starting version, a changelog with one
bullet under ``## [Unreleased]``, committed clean on a branch named ``dev`` —
and runs the real script against it with a real ``git``. Nothing here reads the
script's internals: the committed tree is the only thing the cases read back.

The child process gets an explicit environment rather than the developer's
(docs/testing.md rule 16): ``HOME`` lands in ``tmp_path``, the global and system
git configuration are pointed at a path that does not exist, and every ambient
``GIT_*`` name is dropped, so the committer is the one the miniature repo's own
configuration names and no test result depends on the shell it was run from.
"""

import os
import shutil
import subprocess
import tomllib
from pathlib import Path

from narrow import FixtureError


def tool(name: str) -> str:
    """The absolute path of an executable these cases drive, refusing to collect without it."""
    found = shutil.which(name)
    if found is None:
        raise FixtureError(reason=f"no {name} on this system, and these cases drive a real one")
    return found


#: Resolved once, absolutely: a bare name would be whatever the caller's PATH
#: happened to put first.
GIT = tool("git")
BASH = tool("bash")
UV = tool("uv")


#: The release script under test, found relative to this file: it lives in
#: ``scripts/``, outside any package.
BUMP_PATH = Path(__file__).resolve().parents[2] / "scripts" / "bump.sh"

#: The version the miniature repo starts at, and the one a ``--patch`` run is
#: expected to write over it.
START = "1.2.3"
NEXT = "1.2.4"

#: A changelog carrying one conformant bullet under ``## [Unreleased]`` and one
#: released section beneath it, in the shape this repo's changelog uses.
CHANGELOG = (
    "# Changelog\n"
    "\n"
    "Notable changes to HQPTuner.\n"
    "\n"
    "## [Unreleased]\n"
    "\n"
    "### Added\n"
    "\n"
    "- **The thing works now.** It did not before, and the fix is in this release.\n"
    "\n"
    f"## [{START}] — 2026-01-01\n"
    "\n"
    "### Added\n"
    "\n"
    "- **The earlier thing works.** It did not before that release either.\n"
)

PYPROJECT = f'[project]\nname = "hqptuner"\nversion = "{START}"\nrequires-python = ">=3.10"\n'

INIT_PY = f'__version__ = "{START}"\n'


def child_env(home: Path) -> dict[str, str]:
    """The environment the script runs under: this one's, less everything git
    reads, plus a HOME and a git configuration of our own."""
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env["HOME"] = str(home)
    env["LC_ALL"] = "C"
    env["GIT_CONFIG_GLOBAL"] = str(home / "no-such-gitconfig")
    env["GIT_CONFIG_SYSTEM"] = str(home / "no-such-gitconfig")
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["UV_OFFLINE"] = "1"
    env["UV_NO_PROGRESS"] = "1"
    env["UV_CACHE_DIR"] = str(home / "uv-cache")
    return env


def git(repo: Path, *args: str) -> None:
    """Run a git command in the miniature repo, refusing to continue if it fails."""
    command(repo, GIT, *args)


def command(repo: Path, *argv: str) -> None:
    """Run a command in the miniature repo, refusing to continue if it fails."""
    done = subprocess.run(
        list(argv),
        cwd=repo,
        env=child_env(repo.parent),
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    if done.returncode != 0:
        raise FixtureError(reason=f"{' '.join(argv)} failed: {done.stderr}")


def miniature_repo(tmp_path: Path) -> Path:
    """A clean one-commit repository on branch ``dev``, at version ``START``,
    carrying this checkout's release script."""
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    (repo / "hqptuner").mkdir()
    if not BUMP_PATH.is_file():
        raise FixtureError(reason=f"no release script at {BUMP_PATH}")
    shutil.copy2(BUMP_PATH, repo / "scripts" / "bump.sh")
    (repo / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    (repo / "hqptuner" / "__init__.py").write_text(INIT_PY, encoding="utf-8")
    (repo / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")
    command(repo, UV, "lock")
    git(repo, "init", "-b", "dev")
    git(repo, "config", "user.name", "Bump Fixture")
    git(repo, "config", "user.email", "bump@example.invalid")
    git(repo, "config", "commit.gpgsign", "false")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "start")
    return repo


def run_bump(repo: Path, *flags: str) -> subprocess.CompletedProcess[str]:
    """The release script, run against the miniature repo as a caller runs it."""
    return subprocess.run(
        [BASH, "scripts/bump.sh", *flags],
        cwd=repo,
        env=child_env(repo.parent),
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


# --- the lock follows the version -------------------------------------------


def committed_lock_version(repo: Path) -> str:
    """The version of ``hqptuner`` that ``uv.lock`` records in the tree the last commit holds."""
    git(repo, "checkout", "--", ".")
    git(repo, "clean", "-fdq")
    lock = tomllib.loads((repo / "uv.lock").read_text(encoding="utf-8"))
    versions = [entry.get("version") for entry in lock.get("package", []) if entry.get("name") == "hqptuner"]
    if len(versions) != 1:
        raise FixtureError(reason=f"uv.lock records hqptuner {len(versions)} times, not once")
    return str(versions[0])


def test_the_release_commit_carries_a_lock_that_matches_its_version(tmp_path: Path) -> None:
    """``uv.lock`` records the project's own version, so a release commit that bumps it without re-locking fails
    every ``uv sync --locked`` that builds it."""
    repo = miniature_repo(tmp_path)
    run_bump(repo, "--patch")
    assert committed_lock_version(repo) == NEXT
