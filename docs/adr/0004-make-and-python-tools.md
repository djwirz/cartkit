# 4. Makefile for the build, Python for the tools

Date: 2026-12-15
Status: Accepted

## Context
The loop needs `rom`, `run`, `test`, `watch` and `clean`. Assets need a converter, and tests need a runner. Dan prefers Python for tooling and uses uv. make is already on this machine (and on CI).

## Options considered
1. **Makefile plus Python scripts.** The cc65 community's usual shape; make handles "rebuild only what changed"; Python does what make is bad at (images, tests).
2. **A Python-only runner (one `build.py`).** More Python, but it re-creates dependency tracking.
3. **just or task.** Nicer recipes, one more thing to install locally and in CI.
4. **A NES framework (neslib, a library of macros).** Hides exactly what is being learned.

## Decision
Option 1. `make` drives ca65, ld65 and the Python tools through `uv run`. A hand-written `cfg/nrom.cfg` is the linker config.

## Why
Smallest thing that gives fast incremental builds and keeps Python where Python is good. Frameworks are out because the project's value is understanding the machine.

## Consequences
- Contributors need cc65, make and uv. The README says so.
- `make watch` needs a file-watching tool; chosen in slice 4.
- Make syntax is a mild tax, kept small by keeping the Makefile short.
