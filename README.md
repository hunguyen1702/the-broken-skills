# the-broken-skills

An adaptive set of agent skills for software engineering. It plans a request of any size under your control, from a one-line fix to a multi-phase roadmap, and then builds it in the mode you pick: manual, where you drive each step, or auto, where the agent builds, reviews, and opens the PR on its own. Built for Claude Code, Codex, and Pi; other agents may load the skills, but are not tested.

## Why it exists

Most skill sets give you separate commands and leave you to decide which one fits the request. Here one entrypoint, `shape`, frames the request and picks the plan size for you. The plan then flows into tickets that a manual or an auto skill builds, so you choose how much control to keep at each step, not which skill to start with.

The skills are built from pieces of ideas taken from other repos and great minds in applied AI, and they deserve the credit:

| Skill set | The great mind behind it | What I learned from it |
| --- | --- | --- |
| [pstack](https://github.com/cursor/plugins/tree/main/pstack) | Lauren Tan ([@poteto](https://github.com/poteto)) | Understand first, verify for real, ship with care. |
| [caveman](https://github.com/JuliusBrussee/caveman) | Julius Brussee ([@JuliusBrussee](https://github.com/JuliusBrussee)) | Fewer tokens often do the trick. |
| [skills](https://github.com/mattpocock/skills) | Matt Pocock ([@mattpocock](https://github.com/mattpocock)) | Practical skills for real engineers, taught clearly. |
| [ponytail](https://github.com/DietrichGebert/ponytail) | Dietrich Gebert ([@DietrichGebert](https://github.com/DietrichGebert)) | Solve the whole problem with the least new code. |
| [developer-kit](https://github.com/giuseppe-trisciuoglio/developer-kit) | Giuseppe Trisciuoglio ([@giuseppe-trisciuoglio](https://github.com/giuseppe-trisciuoglio)) | Review findings as inline PR comments, checked against the diff. |
| [The Home Repo Pattern](https://www.aihero.dev/the-home-repo-pattern) | Matt Pocock ([@mattpocock](https://github.com/mattpocock)) | One repo to start every session from. |

Thank you for sharing your thinking so openly.

## Install

All three agents install straight from the GitHub repo. Claude Code and Codex first add the repo as a marketplace, then install the plugin from it.

Claude Code:

```bash
claude plugin marketplace add https://github.com/hunguyen1702/the-broken-skills
claude plugin install the-broken-skills@the-broken-skills
```

Codex (trust the plugin hooks in `/hooks` after installing):

```bash
codex plugin marketplace add https://github.com/hunguyen1702/the-broken-skills
codex plugin add the-broken-skills@the-broken-skills
```

Pi:

```bash
pi install https://github.com/hunguyen1702/the-broken-skills
```

To update:

- Claude Code: run `claude plugin marketplace update the-broken-skills`, then `claude plugin update the-broken-skills@the-broken-skills`.
- Codex: run `codex plugin marketplace upgrade`, then reinstall with `codex plugin add the-broken-skills@the-broken-skills`.
- Pi: run `pi update https://github.com/hunguyen1702/the-broken-skills`.

To work on the skills, install from a local clone instead: pass the clone's absolute path in place of the GitHub URL in each command above. To update a local install, pull the clone, then run `claude plugin update the-broken-skills@the-broken-skills` on Claude Code, reinstall with `codex plugin add` on Codex, or run `/reload` on Pi.

Then run `setup-the-broken-skills` once in each repo you work in. It records the repo's issue tracker, labels, and domain doc rules in a hidden `.the-broken-skills/` folder, the repo's state that travels with the skills.

## The main workflow

Commands below use the Claude Code form `/<skill>`; Codex and Pi call skills their own way.

### Plan, then build

```mermaid
flowchart LR
    shape["/shape"] -->|fits one spec| spec["spec published and reviewed"]
    shape -->|too large| roadmap["phase tickets"]
    roadmap -->|"/shape each phase"| spec
    spec --> tickets["/to-tickets"]
    tickets --> build["implement or auto-implement"]
    build --> retro["/retro"]
```

1. **`/shape <request>`**: the one entrypoint for a request of any size. The agent interviews you in rounds until the request is clear, then picks the plan size:
   - Work that fits one spec: the agent settles the design with you, publishes the spec to the tracker (`to-spec`), and reviews it against the session (`review-spec`).
   - Work too large for one spec: the agent splits it into phase tickets, and you run `/shape <phase ticket>` on each phase.

   When a question needs research or a prototype, the agent offers `scout` or `probe` in a separate session. To move the plan to another person or machine, save it with `/checkpoint`.
2. **`/to-tickets <spec>`**: break the spec into tickets with blocking edges.
3. **Build** in the mode that fits how much control you want:

   | | One ticket | Whole spec |
   | --- | --- | --- |
   | **Manual**: you review and open the PR | `/implement` | `/implement-spec` |
   | **Auto**: review loop and PR on its own | `/auto-implement` | `/auto-implement-spec` |

   In manual mode, review with `code-review`, fix what it finds with `handle-code-review-findings`, and review a teammate's PR with `/review-pr`. Auto mode runs the same review loop for you and stops to ask only when a fix would change a settled decision.
4. **`/retro`**: run it from time to time. It reads past sessions and opens a ticket of changes that let the agent wait on you less.

### Small change

**`/quick-change <request>`**: for a change too small for a spec or ticket. The agent turns the request into done criteria, builds it on a new branch, runs the review loop, and opens a PR.

## All skills

Skills live in `skills/<category>/<skill>/`, in four categories:

- **agent**: build, edit, and evaluate skills, and write agent instructions.
- **engineering**: research, plan, build, review, and ship code changes.
- **productivity**: how sessions talk, log, hand off, and find your other repos.
- **tooling**: wrappers around specific CLIs and services.

[The main workflow](docs/the-main-workflow.md) lists the skills you call in the workflow above. [Behind the curtain](docs/behind-the-curtain.md) lists the rest, by category: the skills other skills load, and the side tools you call now and then.
