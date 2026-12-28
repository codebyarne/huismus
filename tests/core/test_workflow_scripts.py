# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The two scripts that keep a session short: scripts/poort.sh, which runs
the gate once for the same content, and scripts/lees.py, which finds the
parts of a large document about one subject."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _run(folder: Path, *command: str, **env: str) -> subprocess.CompletedProcess[str]:
    clean = {
        key: value
        for key, value in os.environ.items()
        if key not in ("HUISMUS_SHARD", "PYTEST_ADDOPTS") and not key.startswith("GIT_")
    }
    return subprocess.run(
        command, cwd=folder, capture_output=True, text=True, env={**clean, **env}, check=False
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A small repository with the real poort.sh, a `uv` that always says yes
    and a gate that counts its runs and is red while a file `kapot` exists."""
    (tmp_path / "scripts").mkdir()
    shutil.copy(ROOT / "scripts" / "poort.sh", tmp_path / "scripts")
    gate = tmp_path / "scripts" / "verify.sh"
    gate.write_text(
        "#!/usr/bin/env bash\n"
        "echo x >> .git/runs\n"
        "if [ -f kapot ]; then echo '  FOUT: pytest'; exit 1; fi\n"
    )
    gate.chmod(0o755)
    # poort.sh puts $HOME/.local/bin first on PATH.
    uv = tmp_path / ".git-home" / ".local" / "bin" / "uv"
    uv.parent.mkdir(parents=True)
    uv.write_text("#!/usr/bin/env bash\nexit 0\n")
    uv.chmod(0o755)
    (tmp_path / ".gitignore").write_text(".git-home/\n")
    _run(tmp_path, "git", "init", "-q")
    _commit(tmp_path)
    return tmp_path


def _commit(repo: Path) -> None:
    _run(repo, "git", "add", "-A")
    name = ("-c", "user.name=Test", "-c", "user.email=test@example.com")
    done = _run(repo, "git", *name, "-c", "commit.gpgsign=false", "commit", "-qm", "x")
    assert done.returncode == 0, done.stderr


def _gate(repo: Path, *options: str, **env: str) -> tuple[int, int, str]:
    """The exit code, how often the gate ran so far, and what was printed."""
    done = _run(repo, "./scripts/poort.sh", *options, HOME=str(repo / ".git-home"), **env)
    runs = repo / ".git" / "runs"
    return done.returncode, len(runs.read_text()) // 2 if runs.exists() else 0, done.stdout


def test_the_same_content_is_checked_once_also_after_a_commit(repo: Path):
    (repo / "nieuw.txt").write_text("een")
    assert _gate(repo)[:2] == (0, 1)
    _commit(repo)
    code, runs, output = _gate(repo)
    assert (code, runs) == (0, 1)
    assert "was al groen" in output
    assert _gate(repo, "--opnieuw")[:2] == (0, 2)


def test_every_change_is_checked_again(repo: Path):
    assert _gate(repo)[1] == 1
    (repo / "nieuw.txt").write_text("een")  # not in git yet
    assert _gate(repo)[1] == 2
    (repo / "nieuw.txt").write_text("twee")
    assert _gate(repo)[1] == 3
    assert _run(repo, "git", "diff", "--cached", "--name-only").stdout == ""  # staged nothing


def test_red_stays_red_and_says_why(repo: Path):
    (repo / "kapot").write_text("")
    for run in (1, 2):
        code, runs, output = _gate(repo)
        assert (code, runs) == (1, run)
        assert "POORT ROOD" in output and "FOUT: pytest" in output


def test_a_part_of_the_tests_says_nothing_about_the_whole(repo: Path):
    assert _gate(repo, HUISMUS_SHARD="1/4")[:2] == (0, 1)
    assert _gate(repo)[1] == 2


def test_the_quick_check_is_not_the_gate(repo: Path):
    """--snel tests the apps the branch changed, and never counts as green."""
    _run(repo, "git", "update-ref", "refs/remotes/origin/main", "HEAD")
    for name in ("huismus/hours/models.py", "tests/hours/test_a.py", "tests/bank/test_b.py"):
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text("")
    code, runs, output = _gate(repo, "--snel")
    assert (code, runs) == (0, 0)
    assert output.split("Getest: ")[1].split() == [
        "tests/bank/test_b.py",
        "tests/hours",
        "tests/hours/test_a.py",
    ]
    assert _gate(repo)[:2] == (0, 1)


def _lees(*arguments: str) -> subprocess.CompletedProcess[str]:
    return _run(ROOT, sys.executable, "scripts/lees.py", *arguments)


def test_lees_finds_a_part_of_the_spec_and_shows_it_whole():
    found = _lees("spec", "gap-free", "numbering").stdout
    line = next(row for row in found.splitlines() if "5. Invariants" in row).split()[0]
    shown = _lees("spec", "--toon", line)
    assert shown.returncode == 0
    assert shown.stdout.startswith("## 5. Invariants")
    assert "Gap-free numbering" in shown.stdout
    assert "## 6. Milestones" not in shown.stdout


def test_lees_says_so_when_there_is_nothing():
    assert "Niets gevonden" in _lees("spec", "bestaatnietinhuismus").stdout
    assert _lees("spec", "--toon", "1").returncode == 1  # not a heading of a part
