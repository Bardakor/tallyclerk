# 5. One write at a time, held in the database

**Status:** accepted, December 2026

## Context

The gate looks at the bookings, then lets the booking through. Two clicks in the same instant would both see "no booking
yet", and both would book. The service runs on several machines that share nothing but the database.

## Decision

A run holds a mark, `busy_until`, while a write is checked and sent, and while the final count is made. It is set by one
`UPDATE ... WHERE busy_until IS NULL OR busy_until < now`. Others wait up to five seconds, then get a 409. The mark
expires after twenty seconds in case a machine dies with it.

## Consequences

- A test sends six bookings at once and finds exactly one.
- It works the same on SQLite and Postgres, with no lock held while the customer's application answers.
- A customer's application slower than twenty seconds would need a longer mark.
