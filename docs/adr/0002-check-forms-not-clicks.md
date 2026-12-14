# 2. Check the form that is sent, not the click

**Status:** accepted, December 2026

## Context

A dangerous action has to be stopped before it happens. Judging a click means guessing from a picture what a button
does. A renamed or moved button changes the guess.

## Decision

The agent reaches the customer's applications through a reverse proxy. Reading passes. Every POST is parsed into a path
and a form, and checked against what this order may do. What the gate does not know is refused.

## Consequences

- The check does not depend on how the screen looks, or on which agent, script or person is working.
- The list of allowed writes has to be written for each kind of order, with someone who knows the job.
- It works for web applications. A desktop application would need the same check elsewhere, for instance on the database
  user the application connects with.
