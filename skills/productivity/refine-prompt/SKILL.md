---
name: refine-prompt
description: "Rewrite your rough prompt into a clear, precise one that says only what you said, show it for your approval, then carry it out as the task."
disable-model-invocation: true
---

# Refine Prompt

The prompt to refine is the text the user gave with this skill: the arguments after the skill name, or, when the skill was mentioned inside a message, that whole message minus the mention. When there is no such text, ask the user for the prompt.

## 1. Refine the prompt

Rewrite the prompt so it says exactly what the user meant, in fewer and more precise words. Done when every rule below holds:

- Grammar, spelling, and punctuation are correct.
- Repeated phrases and filler are gone.
- A vague word becomes the precise term when the prompt, the conversation, or the project makes the meaning clear: "make it remember stuff" becomes "persist the session state to disk" only when the code shows that is what remembering means. Where the meaning is unclear, the wording stays as open as the user left it.
- The goal comes first, then context, constraints, and the expected result, as far as the prompt holds each of them. A one-line request stays one line.
- Every requirement traces to something the user wrote. The refined prompt carries no added requirements, suggestions, success criteria, or questions, because they steer the work toward your reading instead of the user's.
- It stays in the language the user wrote in.
- Skill and command mentions (`/name`, `$name`, `/skill:name`), code, paths, identifiers, and quoted text appear exactly as written, in the same place.

## 2. Ask for approval

Show the refined prompt in a fenced code block so the user can copy it, then ask whether to proceed with it. Show nothing else: no list of changes, no commentary.

Wait for the reply. A correction is not approval: apply it, show the new version the same way, and ask again. Done when the user approves a version.

## 3. Carry it out

Do the approved prompt as the task, as if the user had typed it. For each skill it mentions, load that skill. When a skill cannot be loaded because only the user can invoke it, name it and ask the user to invoke it, rather than doing the work without it.
