#!/usr/bin/env python3
"""Self-check for worktree.py. Run: python3 skills/engineering/worktree/scripts/test_worktree.py"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "worktree.py"
FOLDER = ".the-broken-skills"


def run(cwd, *args, ok=True):
    r = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd, capture_output=True, text=True)
    assert (r.returncode == 0) == ok, f"exit {r.returncode}\n{r.stdout}\n{r.stderr}"
    return r.stdout.strip()


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


def commit(root, msg):
    git(root, "add", ".")
    git(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", msg)


def new_repo(base, name):
    root = base / name
    git(base, "init", "-q", "-b", "main", str(root))
    (root / ".gitignore").write_text(".env\nnode_modules/\n.claude/settings.local.json\n")
    (root / "app.txt").write_text("app\n")
    commit(root, "init")
    (root / ".env").write_text("SECRET=1\n")
    (root / "node_modules" / "pkg").mkdir(parents=True)
    (root / "node_modules" / "pkg" / "index.js").write_text("x\n")
    (root / ".claude").mkdir()
    (root / ".claude" / "settings.local.json").write_text("{}\n")
    return root


def status(root):
    return git(root, "status", "--porcelain", "--untracked-files=all")


with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp).resolve()

    # New branch: nested copy and symlink keep their path; nothing shows up in git status.
    root = new_repo(base, "plain")
    wt = Path(run(root, "-n", "feat/a", "-c", ".env,.claude/settings.local.json", "-s", "node_modules"))
    assert wt == root / ".worktrees" / "feat" / "a", wt
    assert (wt / ".env").read_text() == "SECRET=1\n" and not (wt / ".env").is_symlink()
    assert (wt / ".claude" / "settings.local.json").exists()
    assert (wt / "node_modules").is_symlink() and (wt / "node_modules").resolve() == root / "node_modules"
    assert status(root) == "", status(root)
    assert status(wt) == "", status(wt)
    assert not (wt / FOLDER).exists()

    # Same branch again, from a subfolder of the worktree: the same worktree, no change.
    assert Path(run(wt / ".claude", "-n", "feat/a")) == wt
    assert len(git(root, "worktree", "list").splitlines()) == 2

    # Existing local branch without a worktree: checked out, -b ignored.
    git(root, "branch", "old")
    assert Path(run(root, "-n", "old", "-b", "main")) == root / ".worktrees" / "old"
    assert git(root / ".worktrees" / "old", "branch", "--show-current").strip() == "old"

    # Remote branch: checked out as a tracking branch.
    clone = base / "clone"
    git(base, "clone", "-q", str(root), str(clone))
    wt_remote = Path(run(clone, "-n", "old"))
    assert git(wt_remote, "rev-parse", "--abbrev-ref", "old@{upstream}").strip() == "origin/old"

    # -C from outside the repo, with -b; a bad item path fails before anything is created.
    wt_c = Path(run(base, "-C", str(root), "-n", "from-c", "-b", "old"))
    assert git(wt_c, "rev-parse", "HEAD") == git(root, "rev-parse", "old")
    run(root, "-n", "bad", "-c", "../x", ok=False)
    run(root, "-n", "taken", "-p", "app.txt", ok=False)

    # Stealth: the untracked folder is symlinked whole and stays invisible to git.
    stealth = new_repo(base, "stealth")
    (stealth / FOLDER / "journal-log").mkdir(parents=True)
    (stealth / FOLDER / "journal-log" / ".gitignore").write_text("*\n")
    (stealth / FOLDER / "issue-tracker.md").write_text("# Issue tracker: GitHub\n")
    (stealth / ".git" / "info").mkdir(exist_ok=True)
    (stealth / ".git" / "info" / "exclude").write_text(f"/{FOLDER}/\n")
    wt = Path(run(stealth, "-n", "s1"))
    assert (wt / FOLDER).is_symlink() and (wt / FOLDER / "issue-tracker.md").exists()
    assert status(stealth) == "" and status(wt) == "", (status(stealth), status(wt))

    # Normal: tracked docs come from checkout; only journal-log/ is a link.
    normal = new_repo(base, "normal")
    (normal / FOLDER).mkdir()
    (normal / FOLDER / "issue-tracker.md").write_text("# Issue tracker: GitHub\n")
    commit(normal, "config")
    (normal / FOLDER / "journal-log").mkdir()
    (normal / FOLDER / "journal-log" / ".gitignore").write_text("*\n")
    wt = Path(run(normal, "-n", "n1"))
    assert not (wt / FOLDER).is_symlink() and (wt / FOLDER / "journal-log").is_symlink()
    assert status(normal) == "" and status(wt) == "", (status(normal), status(wt))

    # Config: --write-config in a repo without the folder hides it; later runs use the lists.
    cfg = new_repo(base, "cfg")
    run(cfg, "--write-config", "-p", "../cfg-trees", "-c", ".env", "-s", "node_modules,.claude/settings.local.json")
    assert json.loads((cfg / FOLDER / "worktree.json").read_text())["symlink"] == ["node_modules", ".claude/settings.local.json"]
    assert status(cfg) == "", status(cfg)
    wt = Path(run(cfg, "-n", "c1"))
    assert wt == base / "cfg-trees" / "c1", wt
    assert (wt / ".env").exists() and (wt / "node_modules").is_symlink() and (wt / FOLDER).is_symlink()
    assert (wt / ".claude" / "settings.local.json").is_symlink()
    assert status(cfg) == "" and status(wt) == "", (status(cfg), status(wt))

print("ok")
