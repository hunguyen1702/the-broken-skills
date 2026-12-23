#!/usr/bin/env python3
"""Self-check for council.py against a fake gateway. Run: python3 skills/productivity/council/scripts/test_council.py"""

import contextlib
import http.server
import io
import json
import os
import re
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import council  # noqa: E402

FAIL = set()  # models the fake gateway answers with HTTP 410
SEEN = []  # request bodies the fake gateway received


class Gateway(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append(body)
        assert self.path == "/v1/chat/completions"
        assert self.headers["Authorization"] == "Bearer k"
        assert body["stream"] is False
        if body["model"] in FAIL:
            self.send_response(410)
            self.end_headers()
            self.wfile.write(b'{"error":"retired"}')
            return
        system = body["messages"][0]["content"]
        if system == council.REVIEW_PROMPT:
            letters = re.findall(r"^Response ([A-Z]):", body["messages"][1]["content"], re.M)
            text = "fine\n\nFINAL RANKING:\n" + "\n".join(f"{i}. Response {l}" for i, l in enumerate(letters, 1))
        elif system == council.CHAIR_PROMPT:
            text = "chair verdict"
        else:
            text = f"answer from {body['model']}"
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"choices": [{"message": {"content": text}}]}).encode())


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = council.main(list(argv))
    return code, out.getvalue()


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Gateway)
threading.Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_port}/v1"

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    os.environ["XDG_CONFIG_HOME"] = str(root / "cfg")
    council.open_in_editor = lambda path: True
    (root / "repo" / ".git").mkdir(parents=True)
    os.chdir(root / "repo")

    # config: the template is created private and reported as not ready
    assert run("check")[0] == 1
    assert run("config")[0] == 0
    path = council.config_path()
    assert oct(path.stat().st_mode & 0o777) == "0o600"
    code, out = run("check")
    assert code == 1 and "base_url is not set" in out and "unset entries" in out

    cfg = {"base_url": base, "api_key": "k", "models": ["a", "b", "c"], "chairman_model": "a", "timeout": 10}
    path.write_text(json.dumps(cfg))
    assert run("check") == (0, f"ready: {path}\n")

    # new: the run folder ignores itself
    code, out = run("new", "--slug", "Pick a DB!")
    run_dir = Path(out.split("run: ")[1].splitlines()[0])
    assert run_dir.parent == root / "repo" / council.RUNS_DIR and run_dir.name.endswith("-pick-a-db")
    assert (run_dir.parent / ".gitignore").read_text() == "*\n"
    try:
        run("run", "--run", str(run_dir))
        raise AssertionError("run without question.md must stop")
    except SystemExit:
        pass
    (run_dir / "question.md").write_text("Postgres or SQLite?")

    # answer stage: a failing member stops the run before review
    FAIL.add("c")
    code, out = run("run", "--run", str(run_dir))
    assert code == 2 and "stopped after answer" in out and "m3 (c): HTTP 410" in out
    assert not any(b["messages"][0]["content"] == council.REVIEW_PROMPT for b in SEEN)

    # fixing the model in the config resends only the failed member
    cfg["models"][2] = "d"
    path.write_text(json.dumps(cfg))
    SEEN.clear()
    code, out = run("run", "--run", str(run_dir))
    assert code == 0, out
    answers = [b["model"] for b in SEEN if b["messages"][0]["content"] == council.MEMBER_PROMPT]
    assert answers == ["d"]
    state = json.loads((run_dir / "run.json").read_text())
    assert state["members"]["m3"]["model"] == "d"
    # every reviewer ranked all three; the fake ranks in shown order, so ranks average out per shuffle
    assert all(sorted(r["ranking"]) == ["m1", "m2", "m3"] for r in state["reviews"].values())
    result = (run_dir / "result.md").read_text()
    assert "chair verdict" in result and "| m3 | d |" in result

    # a finished run sends nothing more
    SEEN.clear()
    assert run("run", "--run", str(run_dir))[0] == 0 and SEEN == []

    # drop: the reviews are redone for the remaining members and the chairman runs again
    assert run("drop", "--run", str(run_dir), "--member", "m3")[0] == 0
    code, out = run("run", "--run", str(run_dir))
    assert code == 0 and "m3" not in out
    state = json.loads((run_dir / "run.json").read_text())
    assert set(state["reviews"]) == {"m1", "m2"}
    assert all(sorted(r["ranking"]) == ["m1", "m2"] for r in state["reviews"].values())
    assert "Dropped: m3 (d)" in (run_dir / "result.md").read_text()

    # fewer than 2 answers: nothing to review
    (run_dir.parent / "solo").mkdir()
    (run_dir.parent / "solo" / "question.md").write_text("q")
    FAIL.update({"b", "d"})
    assert run("run", "--run", str(run_dir.parent / "solo"))[0] == 2
    assert run("drop", "--run", str(run_dir.parent / "solo"), "--member", "m2")[0] == 0
    assert run("drop", "--run", str(run_dir.parent / "solo"), "--member", "m3")[0] == 0
    code, out = run("run", "--run", str(run_dir.parent / "solo"))
    assert code == 2 and "fewer than 2 answers" in out

    assert council.parse_ranking("x\nFINAL RANKING:\n1. Response B\n2. Response B\n3. Response A\n4. Response Z", 2) == ["B", "A"]

server.shutdown()
print("ok")
