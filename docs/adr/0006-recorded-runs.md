# 6. The public site replays recorded runs

**Status:** accepted, December 2026

## Context

A public button that starts a model needs a key, a budget and a way to stop abuse. It would also give a different
result each time.

## Decision

The evaluation runs a model on a developer's machine and writes each step, picture and decision to files. The site
shows those files. The live part of the site lets the *visitor* work in the agent's place, through the same gate and the
same count.

## Consequences

- There is no key on the server and nothing to spend.
- What a visitor sees is what was measured, step by step.
- The site cannot show how the agent does on an order the visitor writes. The README explains how to run one locally.
