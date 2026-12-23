---
name: writing-doc-principles
description: Principles for writing a repo's docs, such as a README, design notes, or a file under docs/. Use when creating or editing a doc that is not a code file. Not for files another skill writes in its own format, such as journal logs, research findings, specs, or tickets, and not for docs whose rules the repo's instructions already set.
---

# Writing Doc Principles

A doc earns its place only when it tells the reader something the repo cannot already tell them. Apply every rule below to every doc you create or edit. When the repo's instructions set rules for a kind of doc, or another skill sets the format of the file it writes, follow those instead.

## Rules

- **Not in the code**: record only what the code and git history do not show, such as architecture choices, why a library was picked, gotchas, and constraints. Leave signatures, class structure, exports, and config values to the source, where they stay current.
- **One home per topic**: before you create a doc, look for one that already covers the topic and update it instead. Create a new doc only when no existing doc covers the topic.
- **English**: write docs in English, whatever language the conversation is in.
- **References**: name things and point to sources as [PUBLIC-REFERENCES.md](../commit-changes/PUBLIC-REFERENCES.md) says.

Done when every line you wrote or kept passes every rule.
