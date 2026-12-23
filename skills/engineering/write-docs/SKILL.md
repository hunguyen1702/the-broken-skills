---
name: write-docs
description: Rules for writing any doc in a repo that is not code, such as a README, design notes, or a file under docs/. Use when creating or editing such a doc, on your own or when another skill writes one. Not for code comments.
---

# Write Docs

A doc earns its place only when it tells the reader something the repo cannot already tell them. Apply every rule below to every doc you create or edit. When the repo's agent instructions or docs set a different rule for a kind of doc, follow the repo's rule for that kind.

## Rules

- **Not in the code**: record only what the code and git history do not show, such as architecture choices, why a library was picked, gotchas, and constraints. Leave signatures, class structure, exports, and config values to the source, where they stay current.
- **One home per topic**: before you create a doc, look for one that already covers the topic and update it instead. Create a new doc only when no existing doc covers the topic.
- **English**: write docs in English, whatever language the conversation is in.
- **References**: name things and point to sources as [PUBLIC-REFERENCES.md](../commit-changes/PUBLIC-REFERENCES.md) says.

Done when every line you wrote or kept passes every rule.
