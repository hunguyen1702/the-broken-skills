#!/usr/bin/env python3
"""Run an LLM council through any OpenAI-compatible gateway (9router, OpenRouter, LiteLLM, ...).

Commands (run from the repo root):
  config                 create the config from a template if missing, open it, print its path
  check                  report whether the config is filled in
  new --slug SLUG        create a run folder and print its path; the agent writes question.md there
  run --run DIR          run every pending stage (answer, review, chair); stop after a stage with failures
  drop --run DIR --member ID   leave a failed member out, so the run can go on without it

Stages: each model in `models` is one member and answers question.md on its own; each member then
ranks every answer, anonymised and shuffled per reviewer; `chairman_model` writes the final answer.
State lives in <DIR>/run.json, so `run` resends only the requests that have not succeeded. A failed
member takes the model at its index in the current config, so editing the config fixes it on rerun.
"""

import argparse
import concurrent.futures
import datetime
import json
import os
import random
import re
import shutil
import string
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

RUNS_DIR = ".the-broken-skills/council"
PLACEHOLDER = re.compile(r"^<.*>$")
TEMPLATE = {
    "base_url": "<gateway base URL ending in /v1, e.g. http://127.0.0.1:20128/v1 or https://openrouter.ai/api/v1>",
    "api_key": "<API key for the gateway>",
    "models": ["<model id>", "<model id>", "<model id>"],
    "chairman_model": "<model id>",
    "timeout": 300,
}

MEMBER_PROMPT = """You are one member of a council of independent models. Several models receive the same question, \
answer it separately, then review each other's answers.

Give your own judgement:
- Work independently; do not guess what the other members will say.
- Answer the question that was asked, and state your recommendation plainly before the reasoning.
- When you disagree with an assumption in the question, say so and explain why.
- Say how confident you are and what would change your mind.
- Write in the language of the question."""

REVIEW_PROMPT = """You are one member of a council of independent models. Below are a question and the anonymised \
answers the members gave. One of them may be your own; judge every answer on its merits alone.

For each answer, name its strongest point and its most serious flaw or omission. Then rank the answers from best \
to worst. End with this block and nothing after it:

FINAL RANKING:
1. Response X
2. Response Y
...

Write in the language of the question."""

CHAIR_PROMPT = """You are the chairman of a council of independent models. You receive a question, each member's \
answer, and each member's review and ranking of the anonymised answers.

Write the council's final answer:
- Start with the conclusion the evidence supports best, not a vote count.
- Say where the members agreed and where they split, and why you sided as you did.
- Keep any minority view you did not adopt, with the reason it lost, when it could still matter.
- Write in the language of the question."""


# ---- config ----

def config_path():
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "the-broken-skills" / "council" / "config.json"


def problems(cfg):
    """List what keeps the config from being usable; empty means ready."""
    out = []
    for key in ("base_url", "api_key", "chairman_model"):
        value = cfg.get(key)
        if not isinstance(value, str) or not value.strip() or PLACEHOLDER.match(value.strip()):
            out.append(f"{key} is not set")
    models = cfg.get("models")
    if not isinstance(models, list) or not models:
        out.append("models must be a non-empty list")
    else:
        unset = [i for i, m in enumerate(models) if not isinstance(m, str) or not m.strip() or PLACEHOLDER.match(m)]
        if unset:
            out.append(f"models has unset entries at index {unset}")
        elif len(models) < 2:
            out.append("models needs at least 2 entries, one per member")
    timeout = cfg.get("timeout", 300)
    if not isinstance(timeout, (int, float)) or timeout <= 0:
        out.append("timeout must be a positive number of seconds")
    return out


def load_config():
    path = config_path()
    if not path.exists():
        raise SystemExit(f"no config at {path}; run `config` first")
    try:
        cfg = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        raise SystemExit(f"config {path} is not valid JSON: {e}")
    issues = problems(cfg)
    if issues:
        raise SystemExit(f"config {path} is not ready: " + "; ".join(issues))
    return cfg


def open_in_editor(path):
    opener = "open" if sys.platform == "darwin" else "xdg-open" if shutil.which("xdg-open") else None
    if not opener:
        return False
    args = [opener, "-t", str(path)] if opener == "open" else [opener, str(path)]
    try:
        return subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except OSError:
        return False


def cmd_config(_args):
    path = config_path()
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(TEMPLATE, indent=2) + "\n")
        print(f"created {path}")
    os.chmod(path, 0o600)
    opened = open_in_editor(path)
    print(f"config: {path}" + ("" if opened else " (could not open an editor; open it by hand)"))
    return 0


def cmd_check(_args):
    path = config_path()
    if not path.exists():
        print(f"missing: {path}")
        return 1
    try:
        issues = problems(json.loads(path.read_text()))
    except json.JSONDecodeError as e:
        issues = [f"not valid JSON: {e}"]
    if issues:
        print(f"not ready: {path}")
        for issue in issues:
            print(f"- {issue}")
        return 1
    print(f"ready: {path}")
    return 0


# ---- gateway ----

def chat(cfg, model, system, user):
    """POST one non-streaming chat completion. Return (content, None) or (None, error)."""
    body = json.dumps({
        "model": model,
        "stream": False,  # 9router streams when the field is missing
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }).encode()
    req = urllib.request.Request(
        cfg["base_url"].rstrip("/") + "/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {cfg['api_key']}",
            "Content-Type": "application/json",
            "User-Agent": "council-skill",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=cfg.get("timeout", 300)) as resp:
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}: {e.read().decode(errors='replace')[:300]}"
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return None, f"request failed: {getattr(e, 'reason', e)}"
    except json.JSONDecodeError:
        return None, "response is not JSON"
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return None, f"unexpected response: {json.dumps(data)[:300]}"
    if not isinstance(content, str) or not content.strip():
        return None, "empty answer"
    return content, None


def fan_out(cfg, jobs):
    """Run {key: (model, system, user)} in parallel; return {key: (content, error)}."""
    if not jobs:
        return {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        futures = {key: pool.submit(chat, cfg, *job) for key, job in jobs.items()}
        return {key: f.result() for key, f in futures.items()}


# ---- run state ----

def repo_root(start):
    path = Path(start).resolve()
    for p in (path, *path.parents):
        if (p / ".git").exists():
            return p
    return path


def cmd_new(args):
    slug = re.sub(r"[^a-z0-9-]+", "-", args.slug.lower()).strip("-") or "question"
    base = repo_root(Path.cwd()) / RUNS_DIR
    base.mkdir(parents=True, exist_ok=True)
    ignore = base / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n")
    run = base / f"{datetime.datetime.now():%Y%m%d-%H%M%S}-{slug}"
    run.mkdir()
    print(f"run: {run}")
    print(f"write the question to {run / 'question.md'}")
    return 0


def load_state(run):
    path = run / "run.json"
    if path.exists():
        return json.loads(path.read_text())
    return {"members": {}, "reviews": {}, "chair": None}


def save_state(run, state):
    path = run / "run.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def member_id(index):
    return f"m{index + 1}"


def active(state):
    """Members that answered and were not dropped, in id order."""
    items = state["members"].items()
    return sorted((mid for mid, m in items if m.get("answer") and not m.get("dropped")), key=lambda k: int(k[1:]))


def stage_answer(cfg, state, question):
    for i, model in enumerate(cfg["models"]):
        state["members"].setdefault(member_id(i), {"model": model})
    pending = {mid: m for mid, m in state["members"].items() if not m.get("answer") and not m.get("dropped")}
    for mid, m in pending.items():
        m["model"] = cfg["models"][int(mid[1:]) - 1]  # pick up a model fixed in the config
    results = fan_out(cfg, {mid: (m["model"], MEMBER_PROMPT, question) for mid, m in pending.items()})
    for mid, (content, error) in results.items():
        state["members"][mid].update(answer=content, error=error)
    return [mid for mid, (_, error) in results.items() if error]


def review_prompt(question, order, state):
    letters = string.ascii_uppercase
    blocks = [f"Response {letters[i]}:\n{state['members'][mid]['answer']}" for i, mid in enumerate(order)]
    return f"Question:\n{question}\n\n" + "\n\n".join(blocks)


def parse_ranking(text, n):
    """Read the letters after FINAL RANKING:, in order, without repeats."""
    tail = text.rsplit("FINAL RANKING:", 1)
    if len(tail) < 2:
        return []
    letters = string.ascii_uppercase[:n]
    seen = []
    for letter in re.findall(r"Response\s+([A-Z])\b", tail[1]):
        if letter in letters and letter not in seen:
            seen.append(letter)
    return seen


def stage_review(cfg, state, question):
    members = active(state)
    jobs = {}
    for mid in members:
        review = state["reviews"].get(mid)
        if review and review.get("text") and review.get("members") == members:
            continue
        order = members[:]
        random.shuffle(order)
        state["reviews"][mid] = {"order": order, "members": members}
        jobs[mid] = (state["members"][mid]["model"], REVIEW_PROMPT, review_prompt(question, order, state))
    for mid in list(state["reviews"]):
        if mid not in members:
            del state["reviews"][mid]
    results = fan_out(cfg, jobs)
    failed = []
    for mid, (content, error) in results.items():
        review = state["reviews"][mid]
        review.update(text=content, error=error)
        if error:
            failed.append(mid)
            continue
        letters = parse_ranking(content, len(review["order"]))
        review["ranking"] = [review["order"][string.ascii_uppercase.index(l)] for l in letters]
    return failed


def average_ranks(state):
    """Mean rank per member over the reviews that ranked it; unranked members are left out."""
    totals = {}
    for review in state["reviews"].values():
        for place, mid in enumerate(review.get("ranking") or [], start=1):
            totals.setdefault(mid, []).append(place)
    return {mid: sum(p) / len(p) for mid, p in totals.items()}


def stage_chair(cfg, state, question):
    members = active(state)
    parts = [f"Question:\n{question}"]
    for mid in members:
        parts.append(f"Answer from {mid} ({state['members'][mid]['model']}):\n{state['members'][mid]['answer']}")
    letters = string.ascii_uppercase
    for mid in members:
        review = state["reviews"][mid]
        key = ", ".join(f"Response {letters[i]} = {who}" for i, who in enumerate(review["order"]))
        parts.append(f"Review by {mid} (key: {key}):\n{review['text']}")
    content, error = chat(cfg, cfg["chairman_model"], CHAIR_PROMPT, "\n\n".join(parts))
    state["chair"] = {"model": cfg["chairman_model"], "text": content, "error": error}
    return ["chairman"] if error else []


def write_result(run, state, question):
    ranks = average_ranks(state)
    lines = [f"# Council result\n\n## Question\n\n{question.strip()}\n", "## Chairman\n", state["chair"]["text"].strip(), ""]
    lines += ["## Members\n", "| Member | Model | Average rank |", "|---|---|---|"]
    for mid in active(state):
        rank = f"{ranks[mid]:.2f}" if mid in ranks else "unranked"
        lines.append(f"| {mid} | {state['members'][mid]['model']} | {rank} |")
    dropped = [mid for mid, m in state["members"].items() if m.get("dropped")]
    if dropped:
        lines.append("\nDropped: " + ", ".join(f"{mid} ({state['members'][mid]['model']})" for mid in dropped))
    for mid in active(state):
        lines += ["", f"## Answer from {mid} ({state['members'][mid]['model']})\n", state["members"][mid]["answer"].strip()]
    for mid in active(state):
        lines += ["", f"## Review by {mid}\n", state["reviews"][mid]["text"].strip()]
    (run / "result.md").write_text("\n".join(lines) + "\n")


def report_failures(stage, failed, state):
    print(f"stopped after {stage}: {len(failed)} request(s) failed")
    for key in failed:
        if key == "chairman":
            print(f"- chairman ({state['chair']['model']}): {state['chair']['error']}")
            continue
        entry = state["members"][key] if stage == "answer" else state["reviews"][key]
        print(f"- {key} ({state['members'][key]['model']}): {entry['error']}")
    print("rerun `run` to retry the failed requests, edit the config first to change a model, or `drop` a member")


def cmd_run(args):
    run = Path(args.run)
    question_file = run / "question.md"
    if not question_file.exists() or not question_file.read_text().strip():
        raise SystemExit(f"write the question to {question_file} first")
    question = question_file.read_text()
    cfg = load_config()
    state = load_state(run)
    try:
        if state["chair"] and state["chair"].get("text") and len(active(state)) == len(state["reviews"]):
            print(f"done: {run / 'result.md'}")
            return 0
        failed = stage_answer(cfg, state, question)
        if failed:
            report_failures("answer", failed, state)
            return 2
        if len(active(state)) < 2:
            print("stopped: fewer than 2 answers, so nothing to review")
            return 2
        failed = stage_review(cfg, state, question)
        if failed:
            report_failures("review", failed, state)
            return 2
        failed = stage_chair(cfg, state, question)
        if failed:
            report_failures("chairman", failed, state)
            return 2
    finally:
        save_state(run, state)
    write_result(run, state, question)
    ranks = average_ranks(state)
    print(f"done: {run / 'result.md'}")
    for mid in active(state):
        rank = f"{ranks[mid]:.2f}" if mid in ranks else "unranked"
        print(f"- {mid} ({state['members'][mid]['model']}): average rank {rank}")
    return 0


def cmd_drop(args):
    run = Path(args.run)
    state = load_state(run)
    member = state["members"].get(args.member)
    if not member:
        raise SystemExit(f"no member {args.member} in {run / 'run.json'}")
    member["dropped"] = True
    state["chair"] = None  # the chairman must see the final member set
    save_state(run, state)
    print(f"dropped {args.member} ({member['model']}); {len(active(state))} answer(s) remain")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("config")
    sub.add_parser("check")
    p = sub.add_parser("new")
    p.add_argument("--slug", required=True)
    p = sub.add_parser("run")
    p.add_argument("--run", required=True)
    p = sub.add_parser("drop")
    p.add_argument("--run", required=True)
    p.add_argument("--member", required=True)
    args = parser.parse_args(argv)
    return {"config": cmd_config, "check": cmd_check, "new": cmd_new, "run": cmd_run, "drop": cmd_drop}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
