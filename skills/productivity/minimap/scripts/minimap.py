#!/usr/bin/env python3
"""Mechanical helpers for a minimap home repo. Standard library only.

A home repo keeps repo paths out of git: tracked files name repos with
{{name}} placeholders, repos.example (tracked) maps each name to its git
remote, and repos.local (gitignored) maps each name to its path on this
machine. The skill copies this file into <home>/.minimap/bin/ so the home
repo works without the skill installed.

Subcommands:
  scan DIR [--depth N]          list git repos under DIR
  status [--home DIR]           show whether DIR is a home repo and its entries
  install HOME                  git init if needed, copy this script, gitignore
                                repos.local, install the pre-commit hook
  set NAME PATH [--remote URL]  add or update a repo in repos.local/.example
  remove NAME                   drop a repo from repos.local/.example
  init-paths [--root DIR] [--clone]
                                fill repos.local from repos.example
  load NAME                     print a repo's instruction files and link
                                its skills, plugins, and MCP servers (see link)
  link [NAME ...]               symlink child skills into this repo's skill
                                folders and copy child plugins and MCP
                                servers into this repo's agent config files,
                                all kept out of git; no NAME = all repos.
                                Alias: link-skills
  hooks [--home DIR]            write or update the hooks of Claude Code,
                                Codex, and Pi that load a child repo's
                                instructions before an agent's first touch
  hook                          run by those hooks; reads event JSON on stdin
  check-paths [--all]           fail if a tracked change holds a local path
                                or a config file holding linked entries;
                                .minimap/allow-paths lists files to skip
  prepare PATH                  stash a child repo's changes and check out the
                                latest origin default branch (detached)
  restore PATH                  return a prepared child repo to its prior state
"""

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

LOCAL = "repos.local"
EXAMPLE = "repos.example"
TOOL_DIR = ".minimap/bin"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
ROOT_INSTRUCTIONS = ["AGENTS.md", "AGENTS.local.md", "CLAUDE.md", "CLAUDE.local.md"]
INSTRUCTION_NAMES = {"AGENTS.md", "CLAUDE.md", "AGENTS.local.md", "CLAUDE.local.md"}
SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "build", ".venv", "venv",
             "target", "__pycache__", ".next", ".cache"}
ABS_PATH_RE = re.compile(r"(/Users/[^/\s]+/|/home/[^/\s]+/|[A-Za-z]:\\Users\\|(?<![\w.])~/)")
# Skill folders each agent watches in its working directory. Codex and Pi read
# .agents/skills; Claude Code reads .claude/skills. Child skills are linked
# into the same kind of folder they come from.
SKILL_DIRS = [".claude/skills", ".agents/skills"]
LINK_SEP = "--"
EXCLUDE_BEGIN = "# >>> minimap skill links (managed by minimap.py link-skills)"
EXCLUDE_END = "# <<< minimap skill links"
CONFIG_EXCLUDE_BEGIN = "# >>> minimap config files (managed by minimap.py link)"
CONFIG_EXCLUDE_END = "# <<< minimap config files"
CONFIG_STATE = "minimap-config-links.json"
TOML_BEGIN = "# >>> minimap entries (managed by minimap.py link; do not edit)"
TOML_END = "# <<< minimap entries"
ALLOW_MARK = "minimap: allow-path"
ALLOW_FILE = ".minimap/allow-paths"
HOOK_MARK = "# minimap pre-commit hook"
HOOK = f"""#!/bin/sh
{HOOK_MARK}
exec python3 "$(git rev-parse --show-toplevel)/{TOOL_DIR}/minimap.py" check-paths
"""


def die(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


def git(*args, cwd=None):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


# ---------- repos.local / repos.example ----------

def read_map(path):
    """Read `name: value` lines; '#' starts a comment. Value may be empty."""
    entries = {}
    if not path.exists():
        return entries
    for line in path.read_text().splitlines():
        line = line.split(" #", 1)[0].strip() if not line.lstrip().startswith("#") else ""
        if not line or ":" not in line:
            continue
        name, value = line.split(":", 1)
        entries[name.strip()] = value.strip()
    return entries


def write_map(path, entries, header):
    lines = [header] + [f"{k}: {v}".rstrip() for k, v in sorted(entries.items())]
    path.write_text("\n".join(lines) + "\n")


LOCAL_HEADER = "# name: absolute path on this machine. Gitignored; never commit."
EXAMPLE_HEADER = "# name: git remote (empty when none). Copy to repos.local with local paths."


def find_home(start=None):
    d = Path(start or os.getcwd()).resolve()
    for p in [d, *d.parents]:
        if (p / EXAMPLE).exists() and (p / ".minimap").is_dir():
            return p
    return None


def require_home(arg):
    home = find_home(arg)
    if not home:
        die("not inside a minimap home repo (no repos.example and .minimap/ found)")
    return home


def expand(path):
    return Path(os.path.expandvars(os.path.expanduser(path)))


# ---------- scan / status ----------

def repo_info(path):
    remote = git("remote", "get-url", "origin", cwd=path) or ""
    last = git("log", "-1", "--format=%cs", cwd=path) or ""
    is_home = (path / EXAMPLE).exists() and (path / ".minimap").is_dir()
    instr = [f for f in ROOT_INSTRUCTIONS if (path / f).exists()]
    return remote, last, is_home, instr


def cmd_scan(a):
    root = expand(a.dir).resolve()
    if not root.is_dir():
        die(f"not a directory: {root}")
    found = []

    def walk(d, depth):
        if (d / ".git").exists():
            found.append(d)
            return
        if depth >= a.depth:
            return
        try:
            for c in sorted(d.iterdir()):
                if c.is_dir() and c.name not in SKIP_DIRS and not c.name.startswith("."):
                    walk(c, depth + 1)
        except PermissionError:
            pass

    walk(root, 0)
    print("name\tpath\tremote\tlast_commit\thome_repo\tinstructions")
    for p in found:
        remote, last, is_home, instr = repo_info(p)
        name = re.sub(r"[^a-z0-9-]+", "-", p.name.lower()).strip("-")
        print(f"{name}\t{p}\t{remote}\t{last}\t{'yes' if is_home else 'no'}\t{','.join(instr)}")


def cmd_status(a):
    home = find_home(a.home)
    if not home:
        print("home_repo: no")
        return
    local, example = read_map(home / LOCAL), read_map(home / EXAMPLE)
    print(f"home_repo: yes\nroot: {home}")
    print("name\tpath\tstate\tremote")
    for name in sorted(set(local) | set(example)):
        p = local.get(name, "")
        state = "no-path" if not p else ("ok" if expand(p).is_dir() else "missing")
        if name not in example:
            state += ",not-in-example"
        print(f"{name}\t{p}\t{state}\t{example.get(name, '')}")


# ---------- install / set / remove / init-paths ----------

def ensure_gitignore(home):
    gi = home / ".gitignore"
    lines = gi.read_text().splitlines() if gi.exists() else []
    if LOCAL not in lines:
        lines.append(LOCAL)
        gi.write_text("\n".join(lines) + "\n")
        return "added repos.local to .gitignore"
    return ".gitignore already ignores repos.local"


def install_hook(home):
    hooks = git("rev-parse", "--git-path", "hooks", cwd=home)
    if hooks is None:
        return "skipped pre-commit hook: not a git repo"
    hook = (home / hooks) / "pre-commit"
    if hook.exists() and HOOK_MARK not in hook.read_text():
        return f"skipped pre-commit hook: {hook} exists and is not minimap's; add `python3 {TOOL_DIR}/minimap.py check-paths` to it"
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text(HOOK)
    hook.chmod(0o755)
    return "installed pre-commit hook"


def cmd_install(a):
    home = expand(a.home).resolve()
    home.mkdir(parents=True, exist_ok=True)
    out = []
    if git("rev-parse", "--show-toplevel", cwd=home) != str(home):
        subprocess.run(["git", "init", "-q"], cwd=home, check=True)
        out.append("ran git init")
    dest = home / TOOL_DIR / "minimap.py"
    dest.parent.mkdir(parents=True, exist_ok=True)
    src = Path(__file__).resolve()
    if src != dest.resolve():
        shutil.copyfile(src, dest)
        out.append(f"copied script to {TOOL_DIR}/minimap.py")
    for f, header in ((home / EXAMPLE, EXAMPLE_HEADER), (home / LOCAL, LOCAL_HEADER)):
        if not f.exists():
            write_map(f, {}, header)
            out.append(f"created {f.name}")
    out.append(ensure_gitignore(home))
    out.append(install_hook(home))
    out += ensure_skill_dirs(home)
    print("\n".join(out))
    cmd_hooks(argparse.Namespace(home=str(home)))


def cmd_set(a):
    if not NAME_RE.match(a.name):
        die(f"bad name {a.name!r}: use lowercase letters, digits, and '-'")
    home = require_home(None)
    path = expand(a.path).resolve()
    local, example = read_map(home / LOCAL), read_map(home / EXAMPLE)
    local[a.name] = str(path)
    remote = a.remote if a.remote is not None else (
        example.get(a.name) or (git("remote", "get-url", "origin", cwd=path) if path.is_dir() else "") or "")
    example[a.name] = remote
    write_map(home / LOCAL, local, LOCAL_HEADER)
    write_map(home / EXAMPLE, example, EXAMPLE_HEADER)
    print(f"{a.name}: {path} (remote: {remote or 'none'})")


def cmd_remove(a):
    home = require_home(None)
    local, example = read_map(home / LOCAL), read_map(home / EXAMPLE)
    if a.name not in local and a.name not in example:
        die(f"unknown repo {a.name!r}")
    local.pop(a.name, None)
    example.pop(a.name, None)
    write_map(home / LOCAL, local, LOCAL_HEADER)
    write_map(home / EXAMPLE, example, EXAMPLE_HEADER)
    for line in sync_skill_links(home, {a.name: None}) + sync_config_links(home, {a.name: None}):
        print(line)
    print(f"removed {a.name}; remove its {{{{{a.name}}}}} references from the map by hand")


def cmd_init_paths(a):
    home = require_home(None)
    local, example = read_map(home / LOCAL), read_map(home / EXAMPLE)
    interactive = sys.stdin.isatty() and not a.root
    for name, remote in sorted(example.items()):
        if local.get(name) and expand(local[name]).is_dir():
            print(f"{name}: ok")
            continue
        if a.root:
            target = expand(a.root).resolve() / name
        elif interactive:
            ans = input(f"{name} ({remote or 'no remote'}) path: ").strip()
            if not ans:
                print(f"{name}: skipped")
                continue
            target = expand(ans).resolve()
        else:
            print(f"{name}: no path; rerun with --root DIR or run interactively")
            continue
        if not target.is_dir():
            if a.clone and remote:
                r = subprocess.run(["git", "clone", "-q", remote, str(target)])
                if r.returncode != 0:
                    print(f"{name}: clone failed")
                    continue
                print(f"{name}: cloned into {target}")
            else:
                print(f"{name}: {target} missing; clone with: git clone {remote or '<remote>'} {target}")
        local[name] = str(target)
    write_map(home / LOCAL, local, LOCAL_HEADER)
    print(ensure_gitignore(home))
    print(install_hook(home))


# ---------- load ----------

IMPORT_RE = re.compile(r"^@(\S+)$")


def nested_instruction_files(repo):
    listed = git("ls-files", "--cached", "--others", "--exclude-standard", cwd=repo)
    if listed is not None:
        files = [Path(f) for f in listed.splitlines()]
    else:
        files = []
        for d, dirs, names in os.walk(repo):
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
            files += [Path(d).relative_to(repo) / n for n in names]
    return sorted(f for f in files if f.name in INSTRUCTION_NAMES and len(f.parts) > 1)


def cmd_load(a):
    home = require_home(None)
    local, example = read_map(home / LOCAL), read_map(home / EXAMPLE)
    name = a.name.strip("{}")
    tag = "{{" + name + "}}"
    if name not in local and name not in example:
        die(f"unknown repo {tag}; known: {', '.join(sorted(set(local) | set(example))) or 'none'}")
    repo = expand(local[name]) if local.get(name) else None
    if not repo or not repo.is_dir():
        remote = example.get(name) or "<remote>"
        die(f"{tag} is not on this machine. Ask the user where to clone it, then run:\n"
            f"  git clone {remote} <path>\n"
            f"  python3 {TOOL_DIR}/minimap.py set {name} <path>")
    printed = set()

    def emit(rel, label):
        p = (repo / rel).resolve()
        if p in printed or not p.is_file():
            return
        printed.add(p)
        text = p.read_text(errors="replace")
        print(f"=== {tag} instructions: {label} ===")
        body = []
        for line in text.splitlines():
            m = IMPORT_RE.match(line.strip())
            target = (p.parent / expand(m.group(1))).resolve() if m else None
            if target and target.is_file():
                if target in printed:
                    body.append(f"[{line.strip()}: already printed above]")
                else:
                    printed.add(target)
                    body.append(f"--- import {line.strip()} ---")
                    body.append(target.read_text(errors="replace").rstrip())
                    body.append(f"--- end import {line.strip()} ---")
            else:
                body.append(line)
        print("\n".join(body).rstrip())
        print(f"=== end {tag} instructions: {label} ===\n")

    for f in ROOT_INSTRUCTIONS:
        p = repo / f
        if not p.is_file():
            continue
        lines = [x.strip() for x in p.read_text(errors="replace").splitlines() if x.strip()]
        if len(lines) == 1 and IMPORT_RE.match(lines[0]):
            target = (repo / expand(lines[0][1:])).resolve()
            if target in printed:
                continue
        emit(f, f)
    if not printed:
        print(f"{tag} has no instruction files at its root.")
    nested = nested_instruction_files(repo)
    if nested:
        print(f"=== {tag} nested instruction files (read one before working in its folder) ===")
        for f in nested:
            print(f"{tag}/{f.as_posix()}")
        print(f"=== end {tag} nested instruction files ===")
    links = sync_skill_links(home, {name: repo})
    if links:
        print(f"=== {tag} skills ===")
        print("\n".join(links))
        print(f"=== end {tag} skills ===")
    config = sync_config_links(home, {name: repo})
    if config:
        print(f"=== {tag} plugins and MCP servers (take effect in a new session) ===")
        print("\n".join(config))
        print(f"=== end {tag} plugins and MCP servers ===")
    print(f"\n{tag} root: {repo}")


# ---------- link: skills ----------

def ensure_skill_dirs(home):
    """Create the skill folders up front: agents watch only folders that
    existed when the session started."""
    out = []
    for d in SKILL_DIRS:
        p = home / d
        if not p.is_dir():
            p.mkdir(parents=True)
            out.append(f"created {d}/; restart open agent sessions once so they watch it")
    return out


def exclude_file(home):
    p = git("rev-parse", "--git-path", "info/exclude", cwd=home)
    return (home / p) if p else None


def read_managed_links(path, begin=EXCLUDE_BEGIN, end=EXCLUDE_END):
    if not path or not path.exists():
        return set()
    inside, links = False, set()
    for line in path.read_text().splitlines():
        if line == begin:
            inside = True
        elif line == end:
            inside = False
        elif inside and line.startswith("/"):
            links.add(line[1:])
    return links


def write_managed_links(path, links, begin=EXCLUDE_BEGIN, end=EXCLUDE_END):
    lines = path.read_text().splitlines() if path.exists() else []
    if begin in lines:
        start = lines.index(begin)
        stop = lines.index(end, start) if end in lines[start:] else len(lines) - 1
        del lines[start:stop + 1]
    if links:
        lines += [begin, *(f"/{x}" for x in sorted(links)), end]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n" if lines else "")


def child_skills(repo):
    """Yield (skill folder kind, skill dir name, target) for each child skill."""
    for d in SKILL_DIRS:
        root = repo / d
        if not root.is_dir():
            continue
        for s in sorted(root.iterdir()):
            if s.is_dir() and (s / "SKILL.md").is_file():
                yield d, s.name, s.resolve()


def sync_skill_links(home, repos):
    """Make the links for each repo in `repos` (name -> path, or None to drop
    them) match that repo's skills. Links live at <skill dir>/<name>--<skill>
    and are listed in .git/info/exclude, which is also the record of which
    links minimap owns, so it never touches a file it did not create."""
    excl = exclude_file(home)
    if excl is None:
        return ["skills not linked: home repo is not a git repo"]
    out = ensure_skill_dirs(home)
    owned = read_managed_links(excl)
    for name, repo in repos.items():
        prefix = f"{name}{LINK_SEP}"
        want = {}
        if repo is not None:
            for d, skill, target in child_skills(repo):
                want[f"{d}/{prefix}{skill}"] = target
        mine = {x for x in owned if Path(x).name.startswith(prefix)}
        for rel in sorted(mine - set(want)):
            p = home / rel
            if p.is_symlink():
                p.unlink()
                out.append(f"unlinked {rel}")
            owned.discard(rel)
        for rel, target in sorted(want.items()):
            p = home / rel
            if p.is_symlink():
                if Path(os.readlink(p)) == target:
                    out.append(f"ok {rel}")
                    owned.add(rel)
                    continue
                if rel not in owned:
                    out.append(f"skipped {rel}: a symlink minimap did not create is there")
                    continue
                p.unlink()
            elif p.exists():
                out.append(f"skipped {rel}: a file or folder minimap did not create is there")
                continue
            p.symlink_to(target, target_is_directory=True)
            owned.add(rel)
            out.append(f"linked {rel}")
    write_managed_links(excl, owned)
    return out


# ---------- link: plugins and MCP servers ----------
#
# Agents read plugin and MCP config only from their working directory, so a
# session in the home repo never sees a child repo's. link copies each child
# entry into the same kind of file in the home repo. Entries never reach git:
# Claude plugins go to settings.local.json, the other files are listed in
# .git/info/exclude before the first write, and a file git already tracks is
# skipped. The record of which entry came from which repo lives in
# .git/minimap-config-links.json, so link only ever changes entries it added,
# and the home repo's own entries win every name clash.

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None

PROJECT_DIR_RE = re.compile(r"\$\{CLAUDE_PROJECT_DIR(?::-[^}]*)?\}|\$CLAUDE_PROJECT_DIR\b")
USER_CLAUDE_MARKETS = Path.home() / ".claude/plugins/known_marketplaces.json"
USER_CODEX_CONFIG = Path.home() / ".codex/config.toml"
CODEX_REPO_MARKETS = [".agents/plugins/marketplace.json", ".claude-plugin/marketplace.json"]


class Skip(Exception):
    """A config file cannot be used; the message says why."""


def load_json(path):
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text())
    except (ValueError, UnicodeDecodeError) as e:
        raise Skip(f"{path.name} is not valid JSON ({e})")
    if not isinstance(data, dict):
        raise Skip(f"{path.name} is not a JSON object")
    return data


def load_toml(path):
    if not path.is_file():
        return {}
    if tomllib is None:
        raise Skip("reading .codex/config.toml needs python>=3.11")
    try:
        return tomllib.loads(path.read_text())
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        raise Skip(f"{path.name} is not valid TOML ({e})")


def table(data, key, path):
    value = data.get(key) or {}
    if not isinstance(value, dict):
        raise Skip(f"{path.name}: {key} is not an object")
    return value


def abs_path(value, base):
    """Make a relative path absolute against base. Only ./ and ../ forms
    count in command and args, where a bare word is a program name."""
    if isinstance(value, str) and (value in (".", "..") or value.startswith(("./", "../"))):
        return os.path.normpath(base / value)
    return value


def abs_dir(value, base):
    """Like abs_path, but any relative path counts (cwd, package sources)."""
    if isinstance(value, str) and value and not value.startswith(("/", "~", "$")) and ":" not in value:
        return os.path.normpath(base / value)
    return value


def fix_command(entry, base, cwd_base=None, default_cwd=None):
    """Make a server's paths work from the home repo. base resolves ./ in
    command and args; for agents with a cwd field, a relative cwd resolves
    against cwd_base and a missing one becomes default_cwd."""
    e = dict(entry)
    if "command" in e:
        e["command"] = abs_path(e["command"], base)
    if isinstance(e.get("args"), list):
        e["args"] = [abs_path(x, base) for x in e["args"]]
    if default_cwd is not None and "command" in e:
        e["cwd"] = abs_dir(e["cwd"], cwd_base) if e.get("cwd") else str(default_cwd)
    return e


def replace_strings(value, fn):
    if isinstance(value, str):
        return fn(value)
    if isinstance(value, list):
        return [replace_strings(x, fn) for x in value]
    if isinstance(value, dict):
        return {k: replace_strings(v, fn) for k, v in value.items()}
    return value


def objects(entries, path):
    """Keep only entries that are objects; config tables are never scalars."""
    bad = [k for k, v in entries.items() if not isinstance(v, dict)]
    return {k: v for k, v in entries.items() if k not in bad}, [f"{k}: not an object in {path}" for k in bad]


# Each child_* returns ({section: {key: value}}, [reasons for skipped entries]).

def child_claude_mcp(repo, home):
    servers, bad = objects(table(load_json(repo / ".mcp.json"), "mcpServers", repo / ".mcp.json"), ".mcp.json")
    root = str(repo)
    fixed = {k: fix_command(replace_strings(v, lambda s: PROJECT_DIR_RE.sub(lambda _: root, s)), repo)
             for k, v in servers.items()}
    return {"mcpServers": fixed}, bad


def claude_market(entry, repo):
    src = entry.get("source") if isinstance(entry, dict) else None
    if isinstance(src, dict) and src.get("source") in ("directory", "file") and "path" in src:
        entry = {**entry, "source": {**src, "path": abs_dir(src["path"], repo)}}
    return entry


def child_claude_plugins(repo, home):
    path = repo / ".claude/settings.json"
    data = load_json(path)
    markets = {k: claude_market(v, repo) for k, v in table(data, "extraKnownMarketplaces", path).items()}
    known = set(markets)
    for p in (home / ".claude/settings.json", home / ".claude/settings.local.json", USER_CLAUDE_MARKETS):
        try:
            d = load_json(p)
        except Skip:
            continue
        known |= set(d.get("extraKnownMarketplaces") or {}) if p.name.startswith("settings") else set(d)
    plugins, skipped = {}, []
    for k, v in table(data, "enabledPlugins", path).items():
        market = k.rpartition("@")[2]
        if "@" in k and market not in known:
            skipped.append(f"enabledPlugins.{k}: marketplace {market!r} is not declared in the child repo or on this machine")
        else:
            plugins[k] = v
    return {"enabledPlugins": plugins, "extraKnownMarketplaces": markets}, skipped


def child_pi_mcp(repo, home):
    servers, bad = objects(table(load_json(repo / ".pi/mcp.json"), "mcpServers", repo / ".pi/mcp.json"), ".pi/mcp.json")
    return {"mcpServers": {k: fix_command(v, repo, repo, repo) for k, v in servers.items()}}, bad


def package_source(item):
    return item.get("source") if isinstance(item, dict) else item


def child_pi_packages(repo, home):
    packages = load_json(repo / ".pi/settings.json").get("packages") or []
    if not isinstance(packages, list):
        raise Skip(".pi/settings.json: packages is not a list")
    base, out, skipped = repo / ".pi", {}, []
    for item in packages:
        src = package_source(item)
        if not isinstance(src, str):
            skipped.append(f"packages: entry without a source string in {repo.name}/.pi/settings.json")
            continue
        fixed = abs_dir(src, base)
        out[fixed] = {**item, "source": fixed} if isinstance(item, dict) else fixed
    return {"packages": out}, skipped


def child_codex(repo, home):
    path = repo / ".codex/config.toml"
    data = load_toml(path)
    base = repo / ".codex"
    servers, bad = objects(table(data, "mcp_servers", path), ".codex/config.toml")
    servers = {k: fix_command(v, base, base, repo) for k, v in servers.items()}
    markets, bad2 = objects(table(data, "marketplaces", path), ".codex/config.toml")
    markets = {k: {**v, "source": abs_dir(v["source"], base)} if v.get("source_type") == "local" and "source" in v else v
               for k, v in markets.items()}
    for rel in CODEX_REPO_MARKETS:
        try:
            name = load_json(repo / rel).get("name")
        except Skip:
            continue
        if isinstance(name, str) and name:
            markets.setdefault(name, {"source": str(repo), "source_type": "local"})
    known = set(markets)
    for p in (home / ".codex/config.toml", USER_CODEX_CONFIG):
        try:
            known |= set(load_toml(p).get("marketplaces") or {})
        except Skip:
            continue
    plugins, bad3 = objects(table(data, "plugins", path), ".codex/config.toml")
    skipped = bad + bad2 + bad3
    for k in list(plugins):
        market = k.rpartition("@")[2]
        if "@" in k and market not in known:
            skipped.append(f"plugins.{k}: marketplace {market!r} is not declared in the child repo or on this machine")
            del plugins[k]
    return {"mcp_servers": servers, "plugins": plugins, "marketplaces": markets}, skipped


def toml_key(k):
    return k if re.fullmatch(r"[A-Za-z0-9_-]+", k) else json.dumps(k, ensure_ascii=False)


def toml_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return "[" + ", ".join(toml_value(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{toml_key(k)} = {toml_value(x)}" for k, x in v.items()) + " }"
    return v.isoformat()  # dates and times


class JsonFile:
    def __init__(self, sections, list_sections=()):
        self.sections, self.list_sections = sections, set(list_sections)

    def read(self, path):
        doc = load_json(path)
        secs = {}
        for s in self.sections:
            if s in self.list_sections:
                items = doc.get(s) or []
                if not isinstance(items, list):
                    raise Skip(f"{path.name}: {s} is not a list")
                secs[s] = {package_source(x) if isinstance(package_source(x), str) else json.dumps(x): x for x in items}
            else:
                secs[s] = dict(table(doc, s, path))
        return doc, secs

    def write(self, path, doc, secs, owned):
        for s in self.sections:
            doc[s] = list(secs[s].values()) if s in self.list_sections else secs[s]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")


class TomlFile:
    """Linked entries live in one marked block at the end of the file, so the
    user's own text, comments included, stays as written."""

    def __init__(self, sections):
        self.sections, self.list_sections = sections, set()

    def read(self, path):
        data = load_toml(path)
        return None, {s: dict(table(data, s, path)) for s in self.sections}

    def write(self, path, doc, secs, owned):
        text = path.read_text() if path.exists() else ""
        lines = text.splitlines()
        if TOML_BEGIN in lines:
            start = lines.index(TOML_BEGIN)
            stop = lines.index(TOML_END, start) if TOML_END in lines[start:] else len(lines) - 1
            del lines[start:stop + 1]
        while lines and not lines[-1].strip():
            lines.pop()
        block = []
        for s in self.sections:
            for k in sorted(owned.get(s, {})):
                block.append(f"[{s}.{toml_key(k)}]")
                block += [f"{toml_key(f)} = {toml_value(v)}" for f, v in secs[s][k].items()]
                block.append("")
        if block:
            lines += ([""] if lines else []) + [TOML_BEGIN, *block[:-1], TOML_END]
        new = "\n".join(lines) + "\n" if lines else ""
        if tomllib is None:
            raise Skip("writing .codex/config.toml needs python>=3.11")
        try:
            tomllib.loads(new)
        except tomllib.TOMLDecodeError as e:
            raise Skip(f"the merged file would not be valid TOML ({e}); nothing written")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(new)


# (home file, child file shown in messages, format, child reader, extra home
# files whose entries also count as the home repo's own)
CONFIG_TARGETS = [
    (".mcp.json", ".mcp.json", JsonFile(["mcpServers"]), child_claude_mcp, []),
    (".claude/settings.local.json", ".claude/settings.json",
     JsonFile(["enabledPlugins", "extraKnownMarketplaces"]), child_claude_plugins, [".claude/settings.json"]),
    (".pi/mcp.json", ".pi/mcp.json", JsonFile(["mcpServers"]), child_pi_mcp, []),
    (".pi/settings.json", ".pi/settings.json", JsonFile(["packages"], ["packages"]), child_pi_packages, []),
    (".codex/config.toml", ".codex/config.toml", TomlFile(["mcp_servers", "plugins", "marketplaces"]), child_codex, []),
]


def config_state_path(home):
    p = git("rev-parse", "--git-path", CONFIG_STATE, cwd=home)
    return (home / p) if p else None


def read_config_state(home):
    p = config_state_path(home)
    try:
        return json.loads(p.read_text()) if p and p.is_file() else {}
    except ValueError:
        return {}


def is_tracked(home, rel):
    return bool(git("ls-files", "--", rel, cwd=home))


def sync_target(home, dest, source, fmt, child, extra_home, repos, owned, excl, excluded):
    out, wants = [], {}
    for name, repo in repos.items():
        if repo is None:
            wants[name] = {}
            continue
        try:
            entries, skipped = child(repo, home)
        except Skip as e:
            out.append(f"skipped {name}/{source}: {e}")
            continue  # keep what was linked from it before
        wants[name] = entries
        out += [f"skipped {dest} {s} (from {name})" for s in skipped]
    has_owned = any(r in wants for sec in owned.values() for r in sec.values())
    if not has_owned and not any(v for e in wants.values() for v in e.values()):
        return out
    if is_tracked(home, dest):
        return out + [f"skipped {dest}: tracked by git, so linked entries could reach a commit; "
                      f"run `git rm --cached {dest}` (keeps the file), then link again"]
    if dest not in excluded:
        # Exclude the file before any write, and even when every child entry
        # is skipped, so the next `git add .` cannot pick it up.
        excluded.add(dest)
        write_managed_links(excl, excluded, CONFIG_EXCLUDE_BEGIN, CONFIG_EXCLUDE_END)
    path = home / dest
    doc, secs = fmt.read(path)
    extra = [fmt.read(home / x)[1] for x in extra_home]
    changed = False
    for s in fmt.sections:
        cur, mine = secs[s], owned.setdefault(s, {})
        own = {k for k in cur if k not in mine} | {k for e in extra for k in e.get(s, {})}
        for key, r in sorted(mine.items()):
            if r in wants and key not in wants[r].get(s, {}):
                cur.pop(key, None)
                del mine[key]
                changed = True
                out.append(f"removed {dest} {s}.{key} (from {r})")
        for r, entries in wants.items():
            for key, value in entries.get(s, {}).items():
                if key in own:
                    out.append(f"skipped {dest} {s}.{key} (from {r}): the home repo has its own entry")
                elif mine.get(key, r) != r:
                    out.append(f"skipped {dest} {s}.{key} (from {r}): already linked from {mine[key]}")
                elif mine.get(key) == r and cur.get(key) == value:
                    out.append(f"ok {dest} {s}.{key}")
                else:
                    out.append(f"{'updated' if key in mine else 'added'} {dest} {s}.{key} (from {r})")
                    cur[key], mine[key] = value, r
                    changed = True
    if changed:
        fmt.write(path, doc, secs, owned)
    return out


def sync_config_links(home, repos):
    """Make the home repo's plugin and MCP entries from each repo in `repos`
    (name -> path, or None to drop them) match that repo's config. Output names
    entries and files, never env or header values."""
    excl = exclude_file(home)
    if excl is None:
        return ["plugins and MCP servers not linked: home repo is not a git repo"]
    state = read_config_state(home)
    excluded = read_managed_links(excl, CONFIG_EXCLUDE_BEGIN, CONFIG_EXCLUDE_END)
    out = []
    for dest, source, fmt, child, extra in CONFIG_TARGETS:
        owned = state.setdefault(dest, {})
        snapshot = json.dumps(owned, sort_keys=True)
        try:
            out += sync_target(home, dest, source, fmt, child, extra, repos, owned, excl, excluded)
        except Skip as e:
            state[dest] = json.loads(snapshot)
            out.append(f"skipped {dest}: {e}")
        state[dest] = {s: v for s, v in state[dest].items() if v}
        if not state[dest]:
            del state[dest]
    p = config_state_path(home)
    p.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")
    return out


def cmd_link(a):
    home = require_home(None)
    local, example = read_map(home / LOCAL), read_map(home / EXAMPLE)
    known = set(local) | set(example)
    names = [n.strip("{}") for n in a.names] or sorted(known)
    repos = {}
    for name in names:
        if name not in known:
            die(f"unknown repo {{{{{name}}}}}; known: {', '.join(sorted(known)) or 'none'}")
        repo = expand(local[name]) if local.get(name) else None
        if not repo or not repo.is_dir():
            print(f"{name}: not on this machine; skipped")
            continue
        repos[name] = repo
    if not a.names:
        # Drop links and entries of repos that left the map.
        owners = {Path(rel).name.split(LINK_SEP, 1)[0] for rel in read_managed_links(exclude_file(home))}
        owners |= {r for secs in read_config_state(home).values() for sec in secs.values() for r in sec.values()}
        for owner in sorted(owners - known):
            repos.setdefault(owner, None)
    for line in sync_skill_links(home, repos) + sync_config_links(home, repos):
        print(line)


# ---------- hooks: load child instructions before the first touch ----------
#
# Agents forget rule 2 of AGENTS.md, and subagents never read it. So each agent
# calls `minimap.py hook` before a tool runs. When the call reaches into a child
# repo that this agent (main or subagent) has not loaded yet, the hook denies
# it and puts the `load` output in the reason, so the rules arrive before the
# action; the retry goes through. Context added without a deny would arrive
# only after the tool ran. Hook files are tracked and hold no machine paths.

HOOK_MARK_CMD = f"{TOOL_DIR}/minimap.py\" hook"
CLAUDE_HOOK_CMD = f"python3 \"$CLAUDE_PROJECT_DIR/{TOOL_DIR}/minimap.py\" hook"
CODEX_HOOK_CMD = f"python3 \"$(git rev-parse --show-toplevel)/{TOOL_DIR}/minimap.py\" hook"
LOADED_DIR = "minimap-loaded"
LOADED_TTL = 7 * 24 * 3600
REASON_LIMIT = 9000  # hook text past ~10,000 chars is cut to a preview
REMINDER = ("This is a minimap home repo. Before your first tool call into a child repo, a hook "
            "blocks the call and returns that repo's instructions as the reason: read them, follow "
            "them, then retry the same call. Resolve {{name}} placeholders with "
            f"`python3 {TOOL_DIR}/minimap.py status`.")
CLAUDE_TOOLS = "Read|Edit|Write|MultiEdit|NotebookEdit|Grep|Glob|Bash|LSP|mcp__.*"
CODEX_TOOLS = "Bash|apply_patch|mcp__.*"
PI_EXT = ".pi/extensions/minimap.ts"
PI_MARK = "// minimap hook extension (managed by minimap.py hooks)"
LOAD_CMD_RE = re.compile(r"minimap\.py[\"']?\s+load\s+[\"']?\{*([a-z0-9][a-z0-9-]*)")
PATCH_FILE_RE = re.compile(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$|^\*\*\* Move to: (.+)$", re.M)


def hook_group(matcher, cmd):
    group = {"hooks": [{"type": "command", "command": cmd, "timeout": 30}]}
    return {"matcher": matcher, **group} if matcher else group


def merge_hook_file(path, events):
    """Replace minimap's matcher groups in a Claude-style hooks file and keep
    every other key and hook."""
    try:
        data = json.loads(path.read_text()) if path.is_file() else {}
    except ValueError as e:
        return f"skipped {path.name}: not valid JSON ({e}); add the minimap hooks by hand"
    hooks = data.setdefault("hooks", {})
    for event in list(hooks):
        hooks[event] = [g for g in hooks[event]
                        if not any(HOOK_MARK_CMD in h.get("command", "") for h in g.get("hooks", []))]
        if not hooks[event]:
            del hooks[event]
    for event, groups in events.items():
        hooks.setdefault(event, []).extend(groups)
    new = json.dumps(data, indent=2) + "\n"
    if path.is_file() and path.read_text() == new:
        return f"ok {path.as_posix()}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new)
    return f"wrote {path.as_posix()}"


def pi_extension():
    return f"""{PI_MARK}
// Pi counterpart of the minimap hooks in .claude/settings.json and .codex/hooks.json.
import {{ spawnSync }} from "node:child_process";
import {{ dirname, join }} from "node:path";
import {{ fileURLToPath }} from "node:url";

type Ctx = {{ cwd: string; sessionManager: {{ getSessionId(): string }} }};
type ToolCall = {{ toolName: string; input: unknown }};
type AgentStart = {{ systemPromptOptions: {{ sections: Record<string, string> }} }};
type Pi = {{ on(event: string, handler: (event: never, ctx: Ctx) => unknown): void }};
type HookOut = {{ hookSpecificOutput?: {{ permissionDecision?: string; permissionDecisionReason?: string }} }};

const script = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "{TOOL_DIR}", "minimap.py");
const reminder =
\t{json.dumps(REMINDER)};

function hook(input: Record<string, unknown>): HookOut {{
	try {{
		const r = spawnSync("python3", [script, "hook"], {{
			input: JSON.stringify(input),
			encoding: "utf8",
			timeout: 30000,
		}});
		return JSON.parse(r.stdout || "{{}}");
	}} catch {{
		return {{}}; // a broken hook must never block the agent
	}}
}}

// Pi has no subagent ids; a subagent runs as its own pi process with its own session.
const session = (ctx: Ctx) => `pi-${{ctx.sessionManager.getSessionId()}}`;

export default function (pi: Pi) {{
	pi.on("before_agent_start", (event: AgentStart) => {{
		event.systemPromptOptions.sections.minimap = reminder;
	}});
	pi.on("tool_call", (event: ToolCall, ctx: Ctx) => {{
		const d = hook({{
			hook_event_name: "PreToolUse",
			session_id: session(ctx),
			cwd: ctx.cwd,
			tool_name: event.toolName,
			tool_input: event.input,
		}}).hookSpecificOutput;
		if (d?.permissionDecision === "deny") return {{ block: true, reason: d.permissionDecisionReason }};
	}});
	pi.on("session_compact", (_event: unknown, ctx: Ctx) => {{
		hook({{ hook_event_name: "PostCompact", session_id: session(ctx) }});
	}});
}}
"""


def cmd_hooks(a):
    home = require_home(a.home)
    claude = {
        "SessionStart": [hook_group("startup|resume|clear|compact", CLAUDE_HOOK_CMD)],
        "SubagentStart": [hook_group(None, CLAUDE_HOOK_CMD)],
        "PreToolUse": [hook_group(CLAUDE_TOOLS, CLAUDE_HOOK_CMD)],
        "PostCompact": [hook_group(None, CLAUDE_HOOK_CMD)],
    }
    codex = {
        "SessionStart": [hook_group("startup|resume|clear|compact|fork", CODEX_HOOK_CMD)],
        "SubagentStart": [hook_group(None, CODEX_HOOK_CMD)],
        "PreToolUse": [hook_group(CODEX_TOOLS, CODEX_HOOK_CMD)],
        "PostCompact": [hook_group(None, CODEX_HOOK_CMD)],
    }
    out = []
    for rel, events in ((".claude/settings.json", claude), (".codex/hooks.json", codex)):
        out.append(merge_hook_file(home / rel, events).replace(str(home) + "/", ""))
    pi = home / PI_EXT
    text = pi_extension()
    if pi.is_file() and PI_MARK not in pi.read_text():
        out.append(f"skipped {PI_EXT}: a file minimap did not create is there")
    elif pi.is_file() and pi.read_text() == text:
        out.append(f"ok {PI_EXT}")
    else:
        pi.parent.mkdir(parents=True, exist_ok=True)
        pi.write_text(text)
        out.append(f"wrote {PI_EXT}")
    if any(x.startswith("wrote .codex") for x in out):
        out.append("Codex runs a changed hook only after you trust it again in /hooks")
    print("\n".join(out))


def loaded_dir(home, data):
    base = git("rev-parse", "--git-path", LOADED_DIR, cwd=home)
    if base is None:
        raise RuntimeError("home repo is not a git repo")
    safe = lambda s: re.sub(r"[^\w.-]", "_", str(s)) or "_"
    return home / base, home / base / safe(data.get("session_id") or "none") / safe(data.get("agent_id") or "main")


def tool_paths(data):
    """Every path-like string a tool call names, made absolute against cwd.
    Symlinks stay unresolved, so reading a linked child skill is no touch."""
    cwd = Path(data.get("cwd") or os.getcwd())
    tool = str(data.get("tool_name") or "").lower()
    inp = data.get("tool_input")
    strings = []

    def walk(v):
        if isinstance(v, str):
            strings.append(v)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    walk(inp)
    words = []
    if tool == "apply_patch":
        for s in strings:
            words += [m.group(1) or m.group(2) for m in PATCH_FILE_RE.finditer(s)]
    elif tool == "bash":
        import shlex
        words.append(str(cwd))
        for s in strings:
            try:
                parts = shlex.split(s)
            except ValueError:
                parts = s.split()
            for p in parts:
                words += [p] + [x for x in p.split("=")[1:] if x]
    else:
        words = [s for s in strings if "\n" not in s and len(s) < 4096]
    paths = []
    for w in words:
        w = w.strip()
        if w and (w.startswith(("/", "~", ".")) or "/" in w):
            paths.append(Path(os.path.normpath(cwd / expand(w))))
    return paths, strings


def touched_repos(home, data):
    local = read_map(home / LOCAL)
    roots = []
    for name, p in local.items():
        if not p:
            continue
        for r in {os.path.normpath(expand(p)), os.path.realpath(expand(p))}:
            roots.append((name, Path(r)))
    roots.sort(key=lambda x: -len(str(x[1])))  # the deepest repo wins
    paths, strings = tool_paths(data)
    hit = []
    home_s = str(home)
    for p in paths:
        if str(p) == home_s or str(p).startswith(home_s + os.sep):
            continue  # also covers child skills linked into the home repo
        real = Path(os.path.realpath(p))  # /tmp -> /private/tmp and the like
        for name, r in roots:
            if any(q == r or r in q.parents for q in (p, real)):
                hit.append(name)
                break
    for s in strings:  # a repo path inside a larger string, such as `git -C <path>`
        for name, r in roots:
            if str(r) + os.sep in s or s.endswith(str(r)):
                hit.append(name)
                break
    return list(dict.fromkeys(hit))


def load_output(home, name):
    import contextlib
    import io
    buf, cwd = io.StringIO(), os.getcwd()
    try:
        os.chdir(home)
        with contextlib.redirect_stdout(buf):
            cmd_load(argparse.Namespace(name=name))
    finally:
        os.chdir(cwd)
    return buf.getvalue().strip()


def hook_out(event, **fields):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, **fields}}))


def cmd_hook(a):
    """Called by agent hooks with the event JSON on stdin. Fails open: an error
    never blocks the agent, it only shows a warning."""
    try:
        data = json.loads(sys.stdin.read() or "{}")
        event = data.get("hook_event_name", "")
        here = Path(__file__).resolve().parent.parent.parent
        home = here if (here / EXAMPLE).exists() else (find_home(data.get("cwd")) or require_home(None))
        base, mine = loaded_dir(home, data)
        if event in ("SessionStart", "SubagentStart"):
            if event == "SessionStart" and base.is_dir():
                import time
                for d in base.iterdir():
                    if d.is_dir() and time.time() - d.stat().st_mtime > LOADED_TTL:
                        shutil.rmtree(d, ignore_errors=True)
            hook_out(event, additionalContext=REMINDER)
        elif event == "PostCompact":
            shutil.rmtree(mine, ignore_errors=True)
        elif event == "PreToolUse":
            mine.mkdir(parents=True, exist_ok=True)
            if str(data.get("tool_name") or "").lower() == "bash":
                for m in LOAD_CMD_RE.finditer(str((data.get("tool_input") or {}).get("command", ""))):
                    (mine / m.group(1)).touch()  # the agent loads it itself
            todo = [n for n in touched_repos(home, data) if not (mine / n).exists()]
            if not todo:
                return
            parts = []
            for name in todo:
                text = load_output(home, name)
                if len(text) > REASON_LIMIT:
                    parts.append(f"{{{{{name}}}}} instructions are too long for this message. Run "
                                 f"`python3 {TOOL_DIR}/minimap.py load {name}`, read all of its output, then retry.")
                else:
                    parts.append(text)
                    (mine / name).touch()
            reason = ("Not an error: the home repo's minimap hook paused your first tool call into "
                      f"{', '.join('{{' + n + '}}' for n in todo)} to hand you that repo's own instruction files, "
                      "which the home repo's AGENTS.md tells you to follow there. Read and follow them, "
                      "then retry the same call.\n\n" + "\n\n".join(parts))
            hook_out(event, permissionDecision="deny", permissionDecisionReason=reason)
    except (Exception, SystemExit) as e:
        print(json.dumps({"systemMessage": f"minimap hook failed ({e!r}); child repo instructions were not checked"}))


# ---------- check-paths ----------

def cmd_check_paths(a):
    home = find_home(None) or Path(git("rev-parse", "--show-toplevel") or os.getcwd())
    local = read_map(home / LOCAL)
    needles = set()
    for v in local.values():
        if v:
            needles.add(v)
            needles.add(str(expand(v)))
    if a.all:
        files = (git("ls-files", cwd=home) or "").splitlines()
        read = lambda f: (home / f).read_text(errors="replace") if (home / f).is_file() else ""
    else:
        files = (git("diff", "--cached", "--name-only", "--diff-filter=ACMR", cwd=home) or "").splitlines()
        read = lambda f: git("show", f":{f}", cwd=home) or ""
    skip = {LOCAL, f"{TOOL_DIR}/minimap.py"}
    allow = []
    if (home / ALLOW_FILE).is_file():
        allow = [x.strip() for x in (home / ALLOW_FILE).read_text().splitlines()
                 if x.strip() and not x.lstrip().startswith("#")]
    # A config file holding linked entries is blocked even when allow-paths
    # matches it: those entries can carry secrets, not only paths.
    linked = {dest for dest, secs in read_config_state(home).items() if any(secs.values())}
    blocked = [f"{f}: holds plugins or MCP servers linked from child repos; "
               f"unstage it with `git rm --cached {f}` (keeps the file)" for f in files if f in linked]
    hits = []
    for f in files:
        if f in skip or f in linked or any(fnmatch.fnmatch(f, x) for x in allow):
            continue
        for n, line in enumerate(read(f).splitlines(), 1):
            if ALLOW_MARK in line:
                continue
            if any(x in line for x in needles) or ABS_PATH_RE.search(line):
                hits.append(f"{f}:{n}: {line.strip()[:120]}")
    if LOCAL in files:
        hits.insert(0, f"{LOCAL}: this file is gitignored for a reason; unstage it")
    if blocked:
        print("Linked config files must stay out of git:", file=sys.stderr)
        print("\n".join(blocked), file=sys.stderr)
    if hits:
        print("Local paths found. Use {{name}} placeholders instead "
              f"(or end the line with '{ALLOW_MARK}', or list the file in {ALLOW_FILE}, "
              "if it is not a local path):", file=sys.stderr)
        print("\n".join(hits), file=sys.stderr)
    if blocked or hits:
        sys.exit(1)
    print("no local paths found")


# ---------- prepare / restore ----------

RESTORE_FILE = "minimap-restore"
STASH_PREFIX = "minimap: stash + checkout master to build minimap"
IN_PROGRESS = ["rebase-merge", "rebase-apply", "MERGE_HEAD", "CHERRY_PICK_HEAD",
               "REVERT_HEAD", "BISECT_LOG"]


def restore_path(repo):
    p = git("rev-parse", "--git-path", RESTORE_FILE, cwd=repo)
    return (repo / p) if p else None


def cmd_prepare(a):
    repo = expand(a.path).resolve()

    def skip(reason):
        print(f"skipped\t{repo}\t{reason}; survey the current state")

    if git("rev-parse", "--show-toplevel", cwd=repo) is None:
        return skip("not a git repo")
    marker = restore_path(repo)
    if marker.exists():
        return skip(f"already prepared; run restore first ({marker})")
    for f in IN_PROGRESS:
        if (repo / git("rev-parse", "--git-path", f, cwd=repo)).exists():
            return skip(f"operation in progress ({f})")
    orig = git("symbolic-ref", "--short", "-q", "HEAD", cwd=repo) or git("rev-parse", "--verify", "-q", "HEAD", cwd=repo)
    if not orig or git("rev-parse", "--verify", "-q", "HEAD", cwd=repo) is None:
        return skip("no commits")
    if git("remote", "get-url", "origin", cwd=repo) is None:
        return skip("no origin remote")
    if git("fetch", "-q", "origin", cwd=repo) is None:
        return skip("git fetch origin failed")
    default = git("symbolic-ref", "--short", "-q", "refs/remotes/origin/HEAD", cwd=repo)
    if not default and git("rev-parse", "--verify", "-q", "refs/remotes/origin/master", cwd=repo):
        default = "origin/master"
    if not default:
        return skip("cannot find origin default branch")
    stash = ""
    if git("status", "--porcelain", cwd=repo):
        if git("stash", "push", "-q", "--include-untracked", "-m", f"{STASH_PREFIX} (from {orig})", cwd=repo) is None:
            return skip("git stash failed")
        stash = git("rev-parse", "stash@{0}", cwd=repo)
    marker.write_text(f"ref: {orig}\nstash: {stash}\n")
    if git("checkout", "-q", "--detach", default, cwd=repo) is None:
        _restore(repo, marker)
        return skip(f"checkout {default} failed; restored")
    print(f"prepared\t{repo}\t{default}\tfrom {orig}\t{'stashed' if stash else 'clean'}")


def _restore(repo, marker):
    state = read_map(marker)
    ref, stash = state.get("ref", ""), state.get("stash", "")
    if git("checkout", "-q", ref, cwd=repo) is None:
        die(f"{repo}: checkout {ref} failed; fix by hand, then delete {marker}")
    marker.unlink()
    if not stash:
        return "clean"
    listed = (git("stash", "list", "--format=%gd %H", cwd=repo) or "").splitlines()
    sel = next((line.split()[0] for line in listed if line.endswith(" " + stash)), None)
    if not sel:
        die(f"{repo}: back on {ref}, but stash {stash} is gone; check `git stash list`")
    r = subprocess.run(["git", "stash", "pop", "-q", "--index", sel], cwd=repo, capture_output=True, text=True)
    if r.returncode != 0:
        die(f"{repo}: back on {ref}, but `git stash pop --index {sel}` failed; the stash is kept "
            f"({stash}). Resolve it by hand.\n{r.stderr.strip()}")
    return "unstashed"


def cmd_restore(a):
    repo = expand(a.path).resolve()
    marker = restore_path(repo) if git("rev-parse", "--show-toplevel", cwd=repo) else None
    if not marker or not marker.exists():
        print(f"nothing\t{repo}\tnot prepared")
        return
    ref = read_map(marker).get("ref", "")
    print(f"restored\t{repo}\t{ref}\t{_restore(repo, marker)}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="minimap.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan"); s.add_argument("dir"); s.add_argument("--depth", type=int, default=3)
    s.set_defaults(fn=cmd_scan)
    s = sub.add_parser("status"); s.add_argument("--home"); s.set_defaults(fn=cmd_status)
    s = sub.add_parser("install"); s.add_argument("home"); s.set_defaults(fn=cmd_install)
    s = sub.add_parser("set"); s.add_argument("name"); s.add_argument("path"); s.add_argument("--remote")
    s.set_defaults(fn=cmd_set)
    s = sub.add_parser("remove"); s.add_argument("name"); s.set_defaults(fn=cmd_remove)
    s = sub.add_parser("init-paths"); s.add_argument("--root"); s.add_argument("--clone", action="store_true")
    s.set_defaults(fn=cmd_init_paths)
    s = sub.add_parser("load"); s.add_argument("name"); s.set_defaults(fn=cmd_load)
    s = sub.add_parser("link", aliases=["link-skills"]); s.add_argument("names", nargs="*"); s.set_defaults(fn=cmd_link)
    s = sub.add_parser("hooks"); s.add_argument("--home"); s.set_defaults(fn=cmd_hooks)
    s = sub.add_parser("hook"); s.set_defaults(fn=cmd_hook)
    s = sub.add_parser("check-paths"); s.add_argument("--all", action="store_true")
    s.set_defaults(fn=cmd_check_paths)
    s = sub.add_parser("prepare"); s.add_argument("path"); s.set_defaults(fn=cmd_prepare)
    s = sub.add_parser("restore"); s.add_argument("path"); s.set_defaults(fn=cmd_restore)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
