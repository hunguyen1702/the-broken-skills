---
name: council
description: "Put a question that needs a decision to a council of different models through an OpenAI-compatible gateway: each answers on its own, they rank each other's answers anonymously, and a chairman model writes the final answer."
argument-hint: "[question]"
disable-model-invocation: true
---

# Council

Models from one family share blind spots, so a council gets its spread of views from different models behind one gateway, not from subagents of the agent running this skill. Each member answers alone, ranks every answer with names hidden, and a chairman model synthesises. Your job is the parts the models cannot do: a neutral brief going in, and a faithful report coming out.

`<council>` below means the folder containing this file. `<script>` means `python3 <council>/scripts/council.py`; run it from the repo root. Each command prints what it did and what comes next; `<script> --help` lists them.

## 1. Make sure the config is ready

Run `<script> check`. When it does not print `ready`, run `<script> config`: it creates the config from a template with placeholders, opens it, and prints its path. Tell the user that path and ask them to fill it in from another terminal window, then tell you when they are done:

- `base_url`: the gateway's OpenAI-compatible base URL, ending in `/v1`.
- `api_key`: the gateway key. The key stays in the file; never ask for it in chat, so it never lands in the transcript.
- `models`: one model id per member, at least 2. A model listed twice sits on the council twice. `GET <base_url>/models` lists the ids, though a listed model may no longer answer.
- `chairman_model`: the model that writes the final answer.
- `timeout`: seconds per request.

Done when `<script> check` prints `ready`.

## 2. Write the brief

The question comes from the skill's argument, or from the conversation when the argument is empty; when neither names a decision to make, ask the user for it. Run `<script> new --slug <short-english-slug>` and write the brief to `question.md` in the run folder it prints.

Members see only the brief: no repo, no tools, no conversation. Put in everything a decision rests on: the problem, the context, the code involved quoted verbatim, the constraints, and the options already on the table. Keep it neutral, because members anchor on the framing: give every option the same depth, and leave out which option you or the user lean towards. Done when an expert with nothing but the brief could answer it, and nothing in it hints at a preferred answer.

Show the user the brief and its path, and wait for approval before sending it: a council costs one request per member per stage plus the chairman. Apply their edits and show it again until they approve.

## 3. Run the council

Run `<script> run --run <run folder>`. It answers, reviews, then asks the chairman, and stops after any stage where a request failed. On a stop, show the user each failed member with its model and error, and let them choose:

- Retry the failed requests as they are, for a passing error such as a rate limit or timeout: rerun `run`.
- Change the model: the user edits the config, then you rerun `run`. A failed member takes the model at its index in the current config.
- Go on without the member: `<script> drop --run <run folder> --member <id>`, then rerun `run`. Offer this only while at least 2 answers remain.

A rerun resends only what has not succeeded. Done when `run` prints `done`.

## 4. Report

Read `result.md` in the run folder, then reply with:

1. The chairman's conclusion.
2. A table with each member's model, its stance in one line, and its average rank from the review stage.
3. Each minority view the chairman did not adopt, with the reason it lost.
4. Your own view, labelled as yours and kept apart from the council's.
5. The path to `result.md`, which holds every answer and review in full.
