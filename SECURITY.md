# Security

Tallyclerk is an experimental demonstration. All its data is invented. Do not connect it to a real system.

To report a problem, open a [private advisory](https://github.com/Bardakor/tallyclerk/security/advisories/new).

## What is protected, and how

| Threat | What stops it | Where it is tested |
| --- | --- | --- |
| A notice contains an order to the agent | The gate only lets through what this order may change. It does not need to recognise the trap | `test_a_notice_cannot_get_another_file_cancelled` |
| The agent writes a wrong value | The notice is read a second time, by code. The two readings must agree | `test_count_and_gate.py` |
| A body reads as one form for the gate and as another for the customer | The customer gets the form that was read, written again from scratch | `test_the_customer_gets_the_form_the_gate_read` |
| The agent spends money | A person has to say yes, for that slot only | `test_a_fee_is_paid_only_after_a_yes` |
| The agent approves its own request | Its address opens the screens and nothing else | `test_the_address_of_the_desk_does_not_open_the_run` |
| Two writes at once | One write at a time, held in the database, checked again right before sending | `test_two_clicks_in_the_same_instant_book_once` |
| The count changes the data | It reads on a connection that cannot write | `test_the_count_reads_on_a_connection_that_cannot_write` |
| A visitor sees another visitor's run | Addresses are 96 random bits, and each run has its own copy of the data | `test_one_desk_never_shows_in_another` |
| A visitor types a script | Pages escape all text, and their policy allows no script | `test_text_from_a_visitor_is_shown_as_text` |
| Someone fills the database | 30 runs an hour for each visitor, 200 writes for each run, 4 KB for each form, everything deleted after a day | `test_attacks.py` |

An independent review by a second coding agent, told to break the gate, found the third and the fifth. Both worked. They are fixed, and each
has a test that failed before the fix.

## No key, no bill

The public site calls no model. The recorded runs are files, made from a laptop, with H's key in a file git ignores. The code that talks to a model is not installed on the
server, and neither is a key for one, so a visitor cannot spend anything.

## What is stored about a visitor

- The text typed in the pretend screens, for one day.
- A keyed hash of the network address, for one day, to count runs per hour. Not the address.

There are no cookies, no accounts and no analytics. The host, Vercel, keeps its own access logs.

## Known limits

- **Whoever holds a run's id controls it.** There are no accounts. In a real use, approving would need a signed-in person.
- **The gate trusts its own rules.** A wrong rule refuses good work or lets bad work through. The count is written apart from it, but uses the same second
  reading of the notice: if that reading is wrong, both are.
- **Only these two applications are covered.** A third one would need its own rules.
- **A mistake that was put right does not show in the count.** A slot booked for the wrong container, then cancelled, leaves the same data as
  before. It is in the log of writes.
- **A refusal tells the agent something.** Trying dates until one passes would work in the end, within 200 writes. The log would show it.
- **People behind one shared address share the limit** of 30 runs an hour.
