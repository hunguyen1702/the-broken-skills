# Foundation checklist

Research every area below. An area leaves the plan only with a stated reason.

## Toolchain

- **Version manager**: prefer mise when it supports the language. When the ecosystem runs on its own manager instead, pick the most widely used one there.
- **Language version**: pin the latest stable release in the version manager's config file.

## Quality gates

- **Linter and formatter**: the ecosystem standard.
- **Test runner**, proven by one sample test that runs.
- **Secret scanning**: gitleaks, unless the ecosystem has a stronger standard.
- **Pre-commit hooks** running lint, format, and secret scan; pick the hook tool the ecosystem favours (lefthook, pre-commit, husky, ...).
- **CI** on the chosen provider, running lint, format check, tests, and secret scan.

## Structure

- **Project layout**: find whether the framework or toolchain sets the source layout fully, partly, or not at all, and cite where it says so. Fully means the plan follows it; partly or not at all triggers the layout question in step 3.

## Hygiene

- `.gitignore` fitting the language and common editors.
- `.editorconfig`.

## Agent instructions

Written per the "write-agent-instructions" skill: only what a fresh session cannot infer from the repo. It must cover:

- how to activate the toolchain (version manager bootstrap on a fresh machine),
- the commands to install dependencies, run, test, lint, and format,
- what CI checks, so a session knows what must pass before a push,
- when the layout phase ran, a one-line link to the layout file, per `project-layout.md`.
