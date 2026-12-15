# 1. Record architecture decisions

Date: 2026-12-15
Status: Accepted

## Context
cartkit is built in the open with Claude Code. Decisions made in chat are lost; decisions made silently in code are hard to review or explain later.

## Options considered
1. **ADRs in the repo**, reviewed in pull requests like code.
2. **Decisions in PR descriptions only.** No extra files, but scattered once merged.
3. **A single design doc kept up to date.** One place to read, but the history of changed minds is lost.

## Decision
Option 1, the same way as token-keeper (its ADR 0001): a short ADR in `docs/adr/` for every decision that would be expensive to reverse, written as `Accepted` in the PR that adds it. A merged ADR is not rewritten; a new ADR supersedes it.

## Consequences
- Reviewers and later sessions can see why the project looks the way it does.
- A small cost per decision; trivial choices need none.
