#!/usr/bin/env python3
"""Find or create a git worktree for a branch, with the repo's untracked files carried over.

Usage:
  worktree.py -n <branch> [-C <repo>] [-b <base>] [-p <parent>] [-c <item>...] [-s <item>...]
  worktree.py --write-config [-C <repo>] [-p <parent>] [-c <item>...] [-s <item>...]

Every relative path resolves against the main checkout of the repo, even when run from a
worktree or a subfolder. Progress goes to stderr; stdout gets only the worktree's absolute path.

-n finds or creates, in this order:
  1. A worktree already holds the branch: print its path and change nothing.
  2. The branch exists locally, or on a remote (origin first): check it out in a new worktree.
  3. Otherwise create the branch from -b (default HEAD).
The new worktree goes to <parent>/<branch> (default parent .worktrees, added to the shared
info/exclude). Then:
  - Each -c item is copied and each -s item symlinked to the same relative path, parents created.
    Items come from .the-broken-skills/worktree.json ("copy", "symlink") plus the flags; -p
    overrides its "parent". Items may be comma-separated and the flags repeated.
  - .the-broken-skills/: when git tracks none of it (stealth), the whole folder is symlinked;
    when git tracks it (normal), only its journal-log/ is symlinked, since git ignores the log.

--write-config saves the -c, -s, and -p values as .the-broken-skills/worktree.json, replacing it.
When the folder did not exist, it is created and hidden from git through the shared info/exclude.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

FOLDER = ".the-broken-skills"
CONFIG = Path(FOLDER) / "worktree.json"
JOURNAL = Path(FOLDER) / "journal-log"
DEFAULT_PARENT = ".worktrees"


class Fail(Exception):
    pass


def log(msg):
    print(msg, file=sys.stderr)


def git(cwd, *args, check=True):
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise Fail(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r


def worktrees(cwd):
    """Each worktree as a dict of its porcelain fields; the first is the main checkout."""
    entries = []
    for line in git(cwd, "worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            entries.append({"path": line[len("worktree "):]})
        elif line and entries:
            key, _, value = line.partition(" ")
            entries[-1][key] = value
    return entries


def main_checkout(start):
    if git(start, "rev-parse", "--is-inside-work-tree", check=False).returncode != 0:
        raise Fail(f"not inside a git work tree: {start}")
    main = worktrees(start)[0]
    if "bare" in main:
        raise Fail("bare repositories are not supported")
    return Path(main["path"])


def exclude(root, entry):
    path = Path(git(root, "rev-parse", "--git-path", "info/exclude").stdout.strip())
    if not path.is_absolute():
        path = root / path
    lines = path.read_text().splitlines() if path.exists() else []
    if entry in (l.strip() for l in lines):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join([*lines, entry]) + "\n")
    log(f"Added {entry} to {path}")


def split(values):
    return [i.strip() for v in values or [] for i in v.split(",") if i.strip()]


def relative_item(item):
    p = Path(item)
    if p.is_absolute() or ".." in p.parts:
        raise Fail(f"'{item}' must be a path relative to the repo root, without '..'")
    return p


def read_config(root):
    path = root / CONFIG
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        raise Fail(f"{path} is not valid JSON: {e}")
    if not isinstance(data, dict):
        raise Fail(f"{path} must hold a JSON object")
    for key in ("copy", "symlink"):
        if not isinstance(data.get(key, []), list) or not all(isinstance(i, str) for i in data.get(key, [])):
            raise Fail(f"'{key}' in {path} must be a list of paths")
    if not isinstance(data.get("parent", DEFAULT_PARENT), str):
        raise Fail(f"'parent' in {path} must be a path")
    return data


def write_config(root, args):
    for item in split(args.copy) + split(args.symlink):
        relative_item(item)
    folder = root / FOLDER
    if not folder.exists():
        folder.mkdir()
        exclude(root, f"/{FOLDER}/")
    data = {"parent": args.path or DEFAULT_PARENT, "copy": split(args.copy), "symlink": split(args.symlink)}
    (root / CONFIG).write_text(json.dumps(data, indent=2) + "\n")
    log(f"Wrote {root / CONFIG}")


def remote_branch(root, branch):
    refs = git(root, "for-each-ref", "--format=%(refname:short)", f"refs/remotes/*/{branch}").stdout.split()
    return next((r for r in refs if r.startswith("origin/")), refs[0] if refs else None)


def add_worktree(root, path, branch, base):
    if git(root, "show-ref", "--verify", "--quiet", f"refs/heads/{branch}", check=False).returncode == 0:
        log(f"Checking out existing branch '{branch}' in {path}")
        git(root, "worktree", "add", str(path), branch)
    elif remote := remote_branch(root, branch):
        log(f"Checking out '{remote}' as branch '{branch}' in {path}")
        git(root, "worktree", "add", "--track", "-b", branch, str(path), remote)
    else:
        log(f"Creating branch '{branch}' from '{base}' in {path}")
        git(root, "worktree", "add", "-b", branch, str(path), base)
        return
    if base != "HEAD":
        log(f"Note: '{branch}' already exists, so -b {base} was ignored")


def ignored(cwd, item):
    return git(cwd, "check-ignore", "-q", str(item), check=False).returncode == 0


def place(root, wt, item, how):
    src, dst = root / item, wt / item
    if not src.exists() and not src.is_symlink():
        log(f"Warning: '{item}' does not exist in {root}, skipping")
        return
    if dst.exists() or dst.is_symlink():
        log(f"Warning: '{item}' already exists in the worktree, skipping")
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if how == "copy":
        if src.is_dir() and not src.is_symlink():
            shutil.copytree(src, dst, symlinks=True)
        else:
            shutil.copy2(src, dst, follow_symlinks=False)
        log(f"Copied {item}")
    else:
        os.symlink(src, dst)
        log(f"Symlinked {item}")
    # A link to an ignored folder can show up as untracked: "dir/" patterns match only folders.
    if ignored(root, item) and not ignored(wt, item):
        exclude(root, f"/{item.as_posix()}")


def link_tbs(root, wt):
    if not (root / FOLDER).is_dir():
        return
    if git(root, "ls-files", "--", FOLDER).stdout.strip():
        if (root / JOURNAL).is_dir():
            place(root, wt, JOURNAL, "symlink")
            exclude(root, f"/{JOURNAL.as_posix()}")
    else:
        place(root, wt, Path(FOLDER), "symlink")
        exclude(root, f"/{FOLDER}")


def create(root, args):
    branch = args.name
    if git(root, "check-ref-format", "--branch", branch, check=False).returncode != 0:
        raise Fail(f"'{branch}' is not a valid branch name")

    for entry in worktrees(root):
        if entry.get("branch") == f"refs/heads/{branch}":
            log(f"Reusing the worktree that already holds '{branch}'")
            return Path(entry["path"])

    config = read_config(root)
    parent = Path(args.path or config.get("parent", DEFAULT_PARENT))
    parent = parent if parent.is_absolute() else root / parent
    path = parent / branch
    if path.exists():
        raise Fail(f"'{path}' already exists and holds no worktree for '{branch}'")

    parent.mkdir(parents=True, exist_ok=True)
    if parent.resolve().is_relative_to(root.resolve()) and parent.resolve() != root.resolve():
        exclude(root, f"/{parent.resolve().relative_to(root.resolve()).as_posix()}/")
    add_worktree(root, path, branch, args.base)

    for how, items in (("copy", config.get("copy", []) + split(args.copy)),
                       ("symlink", config.get("symlink", []) + split(args.symlink))):
        for item in dict.fromkeys(items):
            place(root, path, relative_item(item), how)
    link_tbs(root, path)
    return path.resolve()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-n", "--name", help="branch name, also the worktree folder name")
    p.add_argument("-C", "--repo", default=".", help="run against this repo instead of the current folder")
    p.add_argument("-b", "--base", default="HEAD", help="ref a new branch starts from (default HEAD)")
    p.add_argument("-p", "--path", help=f"parent folder for worktrees (default {DEFAULT_PARENT})")
    p.add_argument("-c", "--copy", action="append", help="file or folder to copy (repeatable, comma-separated)")
    p.add_argument("-s", "--symlink", action="append", help="file or folder to symlink (repeatable, comma-separated)")
    p.add_argument("--write-config", action="store_true", help=f"save -c, -s, -p as {CONFIG} and exit")
    args = p.parse_args(argv)
    try:
        root = main_checkout(Path(args.repo).expanduser().resolve())
        if args.write_config:
            write_config(root, args)
            return 0
        if not args.name:
            p.error("-n/--name is required")
        print(create(root, args))
        return 0
    except (Fail, OSError) as e:
        log(f"Error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
