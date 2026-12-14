# 1. Count in the customer's database, not on the screen

**Status:** accepted, December 2026

## Context

An agent that uses a computer ends with a sentence about its own work. Someone has to check it. There are three places
to look: what the agent says, what the screen shows at the end, or what the customer's system holds.

## Decision

Take a snapshot before the work and one after, through a connection the database itself keeps read-only. Compare both
with the order. What the agent says is stored and never used.

## Consequences

- A screen can show "saved" for a moment, show an old page, or fail after the write went through. In order AN-107 the
  terminal books the slot and then answers with an error page. Only the second snapshot shows it.
- The count also sees what the agent did *besides* the order, because it compares everything and not only the lines it
  expects.
- It needs read access to the customer's data. Asking for it is a real step in a real project. Where it is refused, an
  export at fixed times would do, with a delay.
- H Company's own completion probes look at the state of the browser at the end. This looks at another place, so the two
  would add up.
