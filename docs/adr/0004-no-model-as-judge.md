# 4. No model judges another model

**Status:** accepted, December 2026

## Context

A second model could look at the final screens and say whether the work is done. It would need no rules.

## Decision

The gate, the second reading of the notice and the count are ordinary code.

## Consequences

- The same two snapshots always give the same count, so a result can be explained and tested.
- The orders where an agent gets it wrong are the confusing ones. A model that looks at the same pictures is likely to be
  confused by the same thing.
- It costs nothing to run and adds no delay that a person would notice.
- Code cannot read a notice it has never seen the shape of. It then says so, and a person reads it.
