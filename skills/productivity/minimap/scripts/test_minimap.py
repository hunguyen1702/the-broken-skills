#!/usr/bin/env python3
"""Self-check for minimap.py. Run: python3 skills/productivity/minimap/scripts/test_minimap.py"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "minimap.py"


def run(*args, cwd, ok=True, env=None):
    r = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd, capture_output=True, text=True,
                       env={**os.environ, **(env or {})})
    if ok and r.returncode != 0:
        raise AssertionError(f"{args} failed: {r.stderr}")
    return r


def git(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp).resolve()
        wallet = tmp / "code" / "wallet"
        (wallet / "svc").mkdir(parents=True)
        git("init", "-q", cwd=wallet)
        git("remote", "add", "origin", "git@example.com:acme/wallet.git", cwd=wallet)
        (wallet / "AGENTS.md").write_text("Use tabs.\n@docs/style.md\n")
        (wallet / "docs").mkdir()
        (wallet / "docs" / "style.md").write_text("Style rules here.\n")
        (wallet / "CLAUDE.md").write_text("@AGENTS.md\n")
        (wallet / "svc" / "AGENTS.md").write_text("svc rules\n")

        out = run("scan", str(tmp / "code"), cwd=tmp).stdout
        assert "wallet\t" in out and "acme/wallet.git" in out, out

        home = tmp / "home"
        out = run("install", str(home), cwd=tmp).stdout
        assert "ran git init" in out and "installed pre-commit hook" in out, out
        assert (home / ".minimap/bin/minimap.py").is_file()
        assert "repos.local" in (home / ".gitignore").read_text()
        assert run("status", cwd=home).stdout.startswith("home_repo: yes")

        run("set", "wallet", str(wallet), cwd=home)
        assert "acme/wallet.git" in (home / "repos.example").read_text()
        assert str(wallet) not in (home / "repos.example").read_text()

        out = run("load", "{{wallet}}", cwd=home).stdout
        assert "=== {{wallet}} instructions: AGENTS.md ===" in out, out
        assert "Style rules here." in out, out
        assert "instructions: CLAUDE.md" not in out, "CLAUDE.md pointer should be skipped"
        assert "{{wallet}}/svc/AGENTS.md" in out, out

        run("set", "ghost", str(tmp / "nope"), "--remote", "git@example.com:acme/ghost.git", cwd=home)
        r = run("load", "ghost", cwd=home, ok=False)
        assert r.returncode == 1 and "git clone git@example.com:acme/ghost.git" in r.stderr, r.stderr

        (home / "AGENTS.md").write_text("Wallet lives in {{wallet}}.\n")
        git("add", "AGENTS.md", "repos.example", ".gitignore", cwd=home)
        assert run("check-paths", cwd=home).returncode == 0
        (home / "notes.md").write_text(f"see {wallet}/svc\n")
        git("add", "notes.md", cwd=home)
        r = run("check-paths", cwd=home, ok=False)
        assert r.returncode == 1 and "notes.md:1" in r.stderr, r.stderr
        r = subprocess.run(["git", "commit", "-qm", "x"], cwd=home, capture_output=True, text=True)
        assert r.returncode != 0, "pre-commit hook should block the commit"

        run("remove", "ghost", cwd=home)
        assert "ghost" not in (home / "repos.example").read_text()

        check_hooks(tmp, home, wallet)
        check_link_skills(tmp)
        check_link_config(tmp)
        check_allow_paths(tmp)
        check_prepare_restore(tmp)
    print("ok")


def hook(home, **event):
    r = subprocess.run([sys.executable, str(SCRIPT), "hook"], cwd=home, input=json.dumps(event),
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout) if r.stdout.strip() else {}


def denied(res):
    return res.get("hookSpecificOutput", {}).get("permissionDecision") == "deny"


def check_hooks(tmp, home, wallet):
    # install wrote all three hook files, with no machine path in them.
    settings = json.loads((home / ".claude/settings.json").read_text())
    assert {"SessionStart", "SubagentStart", "PreToolUse", "PostCompact"} <= set(settings["hooks"]), settings
    assert (home / ".codex/hooks.json").is_file() and (home / ".pi/extensions/minimap.ts").is_file()
    for f in (".claude/settings.json", ".codex/hooks.json", ".pi/extensions/minimap.ts"):
        assert str(tmp) not in (home / f).read_text(), f

    # hooks keeps the user's own hooks and keys, and a rerun changes nothing.
    settings["hooks"]["PreToolUse"].append({"matcher": "Bash", "hooks": [{"type": "command", "command": "mine"}]})
    settings["model"] = "x"
    (home / ".claude/settings.json").write_text(json.dumps(settings))
    run("hooks", cwd=home)
    again = run("hooks", cwd=home).stdout
    assert "ok .claude/settings.json" in again and "ok .codex/hooks.json" in again, again
    settings = json.loads((home / ".claude/settings.json").read_text())
    cmds = [h["command"] for g in settings["hooks"]["PreToolUse"] for h in g["hooks"]]
    assert cmds.count("mine") == 1 and sum("minimap.py\" hook" in c for c in cmds) == 1, cmds
    assert settings["model"] == "x"
    (home / ".pi/extensions/minimap.ts").write_text("// mine\n")
    assert "skipped .pi/extensions/minimap.ts" in run("hooks", cwd=home).stdout
    (home / ".pi/extensions/minimap.ts").unlink()
    run("hooks", cwd=home)

    start = hook(home, hook_event_name="SessionStart", session_id="s1", cwd=str(home))
    assert "minimap home repo" in start["hookSpecificOutput"]["additionalContext"], start
    sub = hook(home, hook_event_name="SubagentStart", session_id="s1", agent_id="a1", cwd=str(home))
    assert "minimap home repo" in sub["hookSpecificOutput"]["additionalContext"], sub

    # The first touch is denied with the instructions; the retry goes through.
    read = dict(hook_event_name="PreToolUse", session_id="s1", cwd=str(home),
                tool_name="Read", tool_input={"file_path": str(wallet / "svc/x.go")})
    first = hook(home, **read)
    assert denied(first), first
    reason = first["hookSpecificOutput"]["permissionDecisionReason"]
    assert "first tool call into {{wallet}}" in reason and "Use tabs." in reason, reason
    assert hook(home, **read) == {}
    # Each subagent gets its own first touch.
    assert denied(hook(home, **read, agent_id="a1"))
    assert hook(home, **read, agent_id="a1") == {}
    # Compaction forgets what the agent loaded.
    hook(home, hook_event_name="PostCompact", session_id="s1", cwd=str(home))
    assert denied(hook(home, **read))

    # Bash: absolute paths, `cd` targets, and `git -C`; home repo paths are no touch.
    def bash(cmd, session, cwd=home):
        return hook(home, hook_event_name="PreToolUse", session_id=session, cwd=str(cwd),
                    tool_name="Bash", tool_input={"command": cmd})
    assert bash("ls AGENTS.md .claude/skills && cat repos.example", "s2") == {}
    assert denied(bash(f"cd {wallet} && make test", "s3"))
    assert denied(bash(f"git -C '{wallet}' log", "s4"))
    assert denied(bash("cat svc/AGENTS.md", "s5", cwd=wallet)), "a cwd inside a child repo is a touch"
    # Running load by hand marks the repo, so the agent is not blocked again.
    assert bash("python3 .minimap/bin/minimap.py load wallet", "s6") == {}
    assert bash(f"cat {wallet}/AGENTS.md", "s6") == {}
    # Codex edits go through apply_patch.
    patch = f"*** Begin Patch\n*** Update File: {wallet}/svc/x.go\n@@\n-a\n+b\n*** End Patch\n"
    assert denied(hook(home, hook_event_name="PreToolUse", session_id="s7", cwd=str(home),
                       tool_name="apply_patch", tool_input={"command": patch}))
    # A path through a symlink (macOS /tmp -> /private/tmp) still counts; a child
    # skill linked into the home repo does not.
    (tmp / "alias").symlink_to(wallet.parent)
    assert denied(hook(home, **{**read, "session_id": "s8", "tool_input": {"file_path": str(tmp / "alias/wallet/AGENTS.md")}}))
    (home / ".claude/skills/wallet--x").symlink_to(wallet / "svc")
    assert hook(home, **{**read, "session_id": "s9", "tool_input": {"file_path": str(home / ".claude/skills/wallet--x/AGENTS.md")}}) == {}
    (home / ".claude/skills/wallet--x").unlink()
    # Pi tool names are lower case and use `path`.
    assert denied(hook(home, hook_event_name="PreToolUse", session_id="pi-1", cwd=str(home),
                       tool_name="read", tool_input={"path": str(wallet / "AGENTS.md")}))

    # A broken input fails open with a warning.
    r = subprocess.run([sys.executable, str(SCRIPT), "hook"], cwd=home, input="{oops",
                       capture_output=True, text=True)
    assert r.returncode == 0 and "minimap hook failed" in json.loads(r.stdout)["systemMessage"], r.stdout


def out(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def skill(root, name):
    (root / name).mkdir(parents=True)
    (root / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: test\n---\n")


def check_link_skills(tmp):
    home = tmp / "home2"
    run("install", str(home), cwd=tmp)
    git("add", ".", cwd=home); git("commit", "-qm", "init", cwd=home)
    assert (home / ".claude/skills").is_dir() and (home / ".agents/skills").is_dir()
    own = home / ".claude/skills/home-only"
    skill(home / ".claude/skills", "home-only")

    api = tmp / "api"
    api.mkdir(); git("init", "-q", cwd=api)
    skill(api / ".claude/skills", "deploy")
    skill(api / ".agents/skills", "lint")
    (api / ".claude/skills/notes").mkdir()  # no SKILL.md: not a skill
    run("set", "api", str(api), cwd=home)
    git("add", ".", cwd=home); git("commit", "-qm", "map", cwd=home)

    o = run("load", "api", cwd=home).stdout
    assert "linked .claude/skills/api--deploy" in o and "linked .agents/skills/api--lint" in o, o
    link = home / ".claude/skills/api--deploy"
    assert link.is_symlink() and link.resolve() == (api / ".claude/skills/deploy").resolve()
    assert not (home / ".claude/skills/api--notes").exists()
    status = out("status", "--porcelain", "-uall", cwd=home)
    assert "api--" not in status, f"links must stay out of git: {status}"
    assert "home-only" in out("ls-files", cwd=home), "the home repo's own skills stay trackable"

    # Update: a new child skill links, a removed one unlinks, a rerun is idempotent.
    skill(api / ".claude/skills", "migrate")
    shutil.rmtree(api / ".agents/skills/lint")
    o = run("link-skills", cwd=home).stdout
    assert "linked .claude/skills/api--migrate" in o and "unlinked .agents/skills/api--lint" in o, o
    assert not (home / ".agents/skills/api--lint").exists()
    o = run("link-skills", "api", cwd=home).stdout
    assert "linked" not in o.replace("unlinked", "") and "ok .claude/skills/api--deploy" in o, o

    # Rebuild after links were deleted by hand (fresh clone, cleanup).
    link.unlink()
    assert "linked .claude/skills/api--deploy" in run("link-skills", cwd=home).stdout

    # Never replace something minimap did not create.
    imposter = home / ".claude/skills/api--other"
    skill(api / ".claude/skills", "other")
    imposter.mkdir()
    assert "skipped .claude/skills/api--other" in run("link-skills", cwd=home).stdout
    assert imposter.is_dir() and not imposter.is_symlink()
    imposter.rmdir()

    # Removing the repo drops its links and the exclude entries.
    run("remove", "api", cwd=home)
    assert not list((home / ".claude/skills").glob("api--*"))
    excl = (home / ".git/info/exclude").read_text()
    assert "api--" not in excl, excl


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))


def read_json(path):
    return json.loads(path.read_text())


def check_link_config(tmp):
    # HOME points at an empty folder, so the user's own marketplaces never leak in.
    env = {"HOME": str(tmp / "fakehome")}
    home = tmp / "home3"
    run("install", str(home), cwd=tmp)
    write_json(home / ".claude/settings.json", {"enabledPlugins": {"shared@home-market": True},
                                                "extraKnownMarketplaces": {"home-market": {"source": {"source": "github", "repo": "a/b"}}}})
    git("add", ".", cwd=home); git("commit", "-qm", "init", cwd=home)

    api = tmp / "api3"
    api.mkdir(); git("init", "-q", cwd=api)
    write_json(api / ".mcp.json", {"mcpServers": {
        "local": {"command": "./bin/server", "args": ["--root", "${CLAUDE_PROJECT_DIR:-.}", "../x.js", "plain"],
                  "env": {"TOKEN": "s3cret-value"}},
        "docs": {"type": "http", "url": "https://docs.example.com/mcp"},
    }})
    write_json(api / ".claude/settings.json", {
        "enabledPlugins": {"tool@api-market": True, "shared@home-market": False, "lost@nowhere": True},
        "extraKnownMarketplaces": {"api-market": {"source": {"source": "directory", "path": "./plugins"}}},
    })
    write_json(api / ".pi/mcp.json", {"mcpServers": {"pi-srv": {"command": "./run.sh", "cwd": "tools"}}})
    write_json(api / ".pi/settings.json", {"packages": ["npm:pi-thing@1", "./ext", {"source": "../shared", "skills": []}]})
    run("set", "api", str(api), cwd=home)

    o = run("load", "api", cwd=home, env=env).stdout
    assert "added .mcp.json mcpServers.local (from api)" in o, o
    assert "s3cret-value" not in o, "env values must never be printed"
    mcp = read_json(home / ".mcp.json")["mcpServers"]
    assert mcp["local"]["command"] == str(api / "bin/server"), mcp
    assert mcp["local"]["args"] == ["--root", str(api), str(tmp / "x.js"), "plain"], mcp
    assert "cwd" not in mcp["local"], "Claude entries get no cwd field"
    local = read_json(home / ".claude/settings.local.json")
    assert local["enabledPlugins"] == {"tool@api-market": True}, local
    assert local["extraKnownMarketplaces"]["api-market"]["source"]["path"] == str(api / "plugins"), local
    assert "skipped .claude/settings.local.json enabledPlugins.shared@home-market (from api): the home repo has its own entry" in o, o
    assert "enabledPlugins.lost@nowhere: marketplace 'nowhere'" in o, o
    pi = read_json(home / ".pi/mcp.json")["mcpServers"]["pi-srv"]
    assert pi == {"command": str(api / "run.sh"), "cwd": str(api / "tools")}, pi
    pkgs = read_json(home / ".pi/settings.json")["packages"]
    assert pkgs == ["npm:pi-thing@1", str(api / ".pi/ext"), {"source": str(api / "shared"), "skills": []}], pkgs
    status = out("status", "--porcelain", "-uall", cwd=home)
    assert ".mcp.json" not in status and ".pi/" not in status and "settings.local" not in status, status

    # The pre-commit hook blocks a force-added linked file, even when allow-paths lists it.
    (home / ".minimap/allow-paths").write_text(".mcp.json\n")
    git("add", "-f", ".mcp.json", cwd=home)
    r = run("check-paths", cwd=home, ok=False)
    assert r.returncode == 1 and ".mcp.json: holds plugins or MCP servers linked" in r.stderr, r.stderr
    # A tracked file is never written; the output says how to untrack it.
    git("commit", "-qm", "oops", "--no-verify", cwd=home)
    write_json(api / ".mcp.json", {"mcpServers": {"docs": {"type": "http", "url": "https://docs.example.com/mcp"}}})
    before = (home / ".mcp.json").read_text()
    o = run("link", "api", cwd=home, env=env).stdout
    assert "skipped .mcp.json: tracked by git" in o and "git rm --cached .mcp.json" in o, o
    assert (home / ".mcp.json").read_text() == before
    git("rm", "-q", "--cached", ".mcp.json", cwd=home); git("commit", "-qm", "untrack", cwd=home)
    (home / ".minimap/allow-paths").unlink()
    # A file the user untracked is excluded even when every child entry is skipped.
    h2 = tmp / "home3b"
    run("install", str(h2), cwd=tmp)
    write_json(h2 / ".mcp.json", {"mcpServers": {"docs": {"type": "http", "url": "https://home"}}})
    git("add", ".", cwd=h2); git("commit", "-qm", "init", cwd=h2)
    git("rm", "-q", "--cached", ".mcp.json", cwd=h2)
    run("set", "api", str(api), cwd=h2)
    assert "the home repo has its own entry" in run("link", cwd=h2, env=env).stdout
    assert "?? .mcp.json" not in out("status", "--porcelain", cwd=h2), out("status", "--porcelain", cwd=h2)

    # Sync: a dropped child entry is removed, a changed one updated, the home's own entry kept.
    m = read_json(home / ".mcp.json"); m["mcpServers"]["mine"] = {"command": "mine"}; write_json(home / ".mcp.json", m)
    write_json(api / ".mcp.json", {"mcpServers": {"docs": {"type": "http", "url": "https://docs.example.com/v2"}}})
    o = run("link", cwd=home, env=env).stdout
    assert "removed .mcp.json mcpServers.local (from api)" in o and "updated .mcp.json mcpServers.docs (from api)" in o, o
    assert set(read_json(home / ".mcp.json")["mcpServers"]) == {"docs", "mine"}
    assert "ok .mcp.json mcpServers.docs" in run("link", "api", cwd=home, env=env).stdout

    # A second child with the same server name loses to the first.
    web = tmp / "web3"
    web.mkdir(); git("init", "-q", cwd=web)
    write_json(web / ".mcp.json", {"mcpServers": {"docs": {"type": "http", "url": "https://other"}, "mine": {"command": "x"}}})
    run("set", "web", str(web), cwd=home)
    o = run("link", cwd=home, env=env).stdout
    assert "skipped .mcp.json mcpServers.docs (from web): already linked from api" in o, o
    assert "skipped .mcp.json mcpServers.mine (from web): the home repo has its own entry" in o, o

    # Removing the repo drops every entry linked from it, and only those.
    run("remove", "api", cwd=home, env=env)
    assert set(read_json(home / ".mcp.json")["mcpServers"]) == {"mine"}
    assert read_json(home / ".claude/settings.local.json")["enabledPlugins"] == {}
    assert read_json(home / ".pi/settings.json")["packages"] == []

    check_link_codex(tmp, env)


def check_link_codex(tmp, env):
    try:
        import tomllib
    except ImportError:
        print("skip codex checks: needs python>=3.11")
        return
    home = tmp / "home4"
    run("install", str(home), cwd=tmp)
    (home / ".codex").mkdir()
    (home / ".codex/config.toml").write_text('# my notes\n[mcp_servers.mine]\ncommand = "mine"\n')
    svc = tmp / "svc4"
    (svc / ".agents/plugins").mkdir(parents=True); git("init", "-q", cwd=svc)
    write_json(svc / ".agents/plugins/marketplace.json", {"name": "svc-local", "plugins": []})
    (svc / ".codex").mkdir()
    (svc / ".codex/config.toml").write_text(
        '[mcp_servers.svc]\ncommand = "./bin/srv"\nargs = ["a"]\nenv = { TOKEN = "s3cret" }\n'
        '[mcp_servers.mine]\ncommand = "theirs"\n'
        '[plugins."helper@svc-local"]\nenabled = true\n'
        '[plugins."ghost@nowhere"]\nenabled = true\n')
    run("set", "svc", str(svc), cwd=home)
    o = run("link", cwd=home, env=env).stdout
    assert "s3cret" not in o, o
    assert "skipped .codex/config.toml mcp_servers.mine (from svc): the home repo has its own entry" in o, o
    text = (home / ".codex/config.toml").read_text()
    assert text.startswith("# my notes\n[mcp_servers.mine]"), text
    data = tomllib.loads(text)
    assert data["mcp_servers"]["mine"] == {"command": "mine"}
    assert data["mcp_servers"]["svc"] == {"command": str(svc / ".codex/bin/srv"), "args": ["a"],
                                          "env": {"TOKEN": "s3cret"}, "cwd": str(svc)}, data
    assert data["plugins"] == {"helper@svc-local": {"enabled": True}}, data
    assert data["marketplaces"]["svc-local"] == {"source": str(svc), "source_type": "local"}, data
    run("remove", "svc", cwd=home, env=env)
    assert (home / ".codex/config.toml").read_text() == '# my notes\n[mcp_servers.mine]\ncommand = "mine"\n'


def check_allow_paths(tmp):
    home = tmp / "home5"
    run("install", str(home), cwd=tmp)
    (home / ".minimap/allow-paths").write_text("# runbooks\ndocs/plans/*\n*.xlsx\n")
    (home / "docs/plans/area").mkdir(parents=True)
    (home / "docs/plans/area/runbook.md").write_text("mkdir ~/runbook\n")  # minimap: allow-path
    (home / "sheet.xlsx").write_text("binary ~/noise\n")  # minimap: allow-path
    git("add", ".", cwd=home)
    r = run("check-paths", cwd=home, ok=False)
    assert r.returncode == 0, r.stderr
    (home / "README.md").write_text("Use ~/private\n")  # minimap: allow-path
    git("add", "README.md", cwd=home)
    r = run("check-paths", cwd=home, ok=False)
    assert r.returncode == 1 and "README.md:1" in r.stderr, r.stderr


def check_prepare_restore(tmp):
    origin = tmp / "origin.git"
    git("init", "-q", "--bare", "-b", "master", str(origin), cwd=tmp)
    seed = tmp / "seed"
    git("clone", "-q", str(origin), str(seed), cwd=tmp)
    (seed / "a.txt").write_text("v1\n")
    git("add", ".", cwd=seed); git("commit", "-qm", "v1", cwd=seed); git("push", "-q", "origin", "HEAD:master", cwd=seed)

    child = tmp / "child"
    git("clone", "-q", str(origin), str(child), cwd=tmp)
    git("checkout", "-q", "-b", "feature", cwd=child)
    (seed / "a.txt").write_text("v2\n")
    git("commit", "-qam", "v2", cwd=seed); git("push", "-q", "origin", "HEAD:master", cwd=seed)

    # Dirty repo: staged, unstaged, and untracked changes all come back as they were.
    (child / "a.txt").write_text("staged\n"); git("add", "a.txt", cwd=child)
    (child / "a.txt").write_text("unstaged\n")
    (child / "new.txt").write_text("untracked\n")
    before = out("status", "--porcelain", cwd=child)
    o = run("prepare", str(child), cwd=tmp).stdout
    assert o.startswith("prepared") and "stashed" in o, o
    assert (child / "a.txt").read_text() == "v2\n", "should survey the latest origin/master"
    assert not (child / "new.txt").exists()
    assert "minimap: stash + checkout master" in out("stash", "list", cwd=child)
    assert run("prepare", str(child), cwd=tmp).stdout.startswith("skipped"), "double prepare must skip"
    o = run("restore", str(child), cwd=tmp).stdout
    assert o.startswith("restored") and "unstashed" in o, o
    assert out("symbolic-ref", "--short", "HEAD", cwd=child) == "feature"
    assert out("status", "--porcelain", cwd=child) == before
    assert (child / "a.txt").read_text() == "unstaged\n"
    assert out("stash", "list", cwd=child) == ""
    assert not (child / ".git" / "minimap-restore").exists()

    # Clean repo on a detached HEAD returns to the same commit.
    git("stash", "push", "-q", "-u", cwd=child)
    sha = out("rev-parse", "HEAD", cwd=child)
    git("checkout", "-q", "--detach", cwd=child)
    o = run("prepare", str(child), cwd=tmp).stdout
    assert o.startswith("prepared") and "clean" in o, o
    run("restore", str(child), cwd=tmp)
    assert out("rev-parse", "HEAD", cwd=child) == sha
    assert run("restore", str(child), cwd=tmp).stdout.startswith("nothing")

    # No origin: skip and leave the repo alone.
    lone = tmp / "lone"
    lone.mkdir(); git("init", "-q", cwd=lone)
    (lone / "x").write_text("x\n"); git("add", ".", cwd=lone); git("commit", "-qm", "x", cwd=lone)
    (lone / "x").write_text("dirty\n")
    o = run("prepare", str(lone), cwd=tmp).stdout
    assert o.startswith("skipped") and "no origin" in o, o
    assert (lone / "x").read_text() == "dirty\n"


if __name__ == "__main__":
    main()
