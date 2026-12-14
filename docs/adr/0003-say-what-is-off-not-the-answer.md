# 3. Say what is off, never the right answer

**Status:** accepted, December 2026

## Context

When the gate refuses a date, it knows the right one. Telling the agent would finish more orders.

## Decision

A refusal and a "not finished" name the line and what is there now. They never give the expected value.

## Consequences

- The agent has to read the notice again. If it cannot, the order goes to a person, which is the right ending.
- Two independent readings have to agree before a date is written. If the gate gave its own, only one would be left, and a
  mistake in `notice.py` would be copied without anyone noticing.
- Fewer orders are closed than with a hint.
