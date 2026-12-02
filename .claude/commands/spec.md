---
description: Write or update an SDD spec for a service before any code is written
argument-hint: <service-name> <feature description>
---
Using `specs/_template.spec.md`, update `specs/$1.spec.md` for: $ARGUMENTS

- Read `architecture/skill.md` and `docs/requirements.md` first; reference REQ IDs.
- Every requirement gets an ID and testable acceptance criteria (Given/When/Then).
- List endpoints, events, tables touched — only ones that already exist or that you mark **PROPOSED (needs approval)**.
- Do not write code. Present the spec diff for review.
