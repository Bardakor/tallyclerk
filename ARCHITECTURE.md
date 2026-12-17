# Architecture

```mermaid
flowchart LR
  A["Agent, script or person<br/>sees pictures, sends clicks"] --> G
  subgraph T["Tallyclerk"]
    G{"Gate<br/>reads each form"}
    N["Second reading<br/>of the notice, by code"] --> G
    N --> C["Count<br/>before against after"]
    L[("Log of writes<br/>and approvals")]
  end
  G -->|pass| S["Customer's screens<br/>CargoDesk, Quayslot"]
  G -->|refuse| A
  G -->|ask| P["Person"]
  P --> G
  G --> L
  S --> D[("Customer's data")]
  D -->|read only| C
  C -->|"not finished: what is off"| A
  C --> R["Closed, false done,<br/>handed over, left a mess, stopped"]
```

## The parts

| Part | File | What it may know |
| --- | --- | --- |
| The customer | [`customer/`](backend/tallyclerk/customer) | Its own data. It does not know Tallyclerk exists. |
| The orders | [`orders.py`](backend/tallyclerk/orders.py) | The notice, the file it is about, and how the order ends when done right. |
| The second reading | [`notice.py`](backend/tallyclerk/notice.py) | The text of the notice. It stops on anything it is not sure of, such as 01/07/2027 without a date format. |
| The gate | [`gate.py`](backend/tallyclerk/gate.py) | One write, the notice, the state of the data now. A pure function. |
| The snapshot | [`snapshot.py`](backend/tallyclerk/snapshot.py) | The customer's data, through a connection that cannot write. |
| The count | [`count.py`](backend/tallyclerk/count.py) | Two snapshots and the notice. Never the claim. A pure function. |
| A run | [`runs.py`](backend/tallyclerk/runs.py) | Everything above, in order, with one write at a time. |
| The agents | [`agents/`](backend/tallyclerk/agents) | Pictures of the screen and the public API. Not installed on the server. |

## One write

```mermaid
sequenceDiagram
  participant A as Agent
  participant G as Gate
  participant D as Database
  participant C as Customer's app
  A->>G: POST /desk/{desk}/quayslot/book
  G->>D: hold the run
  G->>D: read the data as it is now
  alt allowed
    G->>G: still holding the run?
    G->>C: the form that was checked, written again
    C->>D: write
    C-->>A: the customer's page
  else not part of the order, or wrong
    G-->>A: a page that says why
  else costs money
    G->>D: ask a person
    G-->>A: a page with Continue
  end
  G->>D: log the decision, let the run go
```

The customer's application never receives the visitor's own bytes. It once did, and a body that read as one form for the gate
and as another for the application went straight through. [`test_attacks.py`](backend/tests/test_attacks.py) keeps that one and the others.

A run has two names. The agent gets the `desk`, which opens the customer's screens and nothing else. The run's own `id` can
approve a fee, read the count and close the order, so the agent never sees it.

A refusal is a page and not an error code, because an agent that works on screens can only read a page.

## How an order can end

The claim comes from the agent. The count comes from the data.

| | The count agrees | The count disagrees |
| --- | --- | --- |
| The agent said **done** | Closed | **False done** |
| The agent **handed over** | Handed over | Left a mess |
| The agent said **nothing** | Stopped | Left a mess |

For a handover, "agrees" means that nothing wrong was left behind. The work does not have to be finished.

## The agent loop

[`agents/loop.py`](backend/tallyclerk/agents/loop.py) takes a picture, asks for one action, carries it out, and
repeats, forty times at most. It follows [H's guide](https://hub.hcompany.ai/models-api/build-an-agent/function-calling):
positions in thousandths of the picture, one tool call at a time, old pictures removed. With `--keep-reasoning` the
model's reasoning is kept as the text of its answer, against the guide, because H's server leaves that text empty and the
model would otherwise forget what it read. The browser can only reach the address of the desk. Two things differ between the two ways of running:

| | On its own | With Tallyclerk |
| --- | --- | --- |
| Writes | logged and sent | checked first |
| "Done" | ends the run | ends the run if the count agrees, otherwise goes back twice at most |

The instructions, the screens, the model and the number of steps are the same.

## Deployment

One Vercel project with two [services](https://vercel.com/docs/services): the static site and the API, next to a Postgres
database in Frankfurt. `/api` and `/desk` go to the API. Everything else is a file. The customer's applications run in the same
process as the gate and are only reachable through it.

Each run works on its own copy of the customer's data, and is deleted after one day. Anyone can open thirty an hour.

## Decisions

1. [Count in the customer's database, not on the screen](docs/adr/0001-count-in-the-database.md)
2. [Check the form that is sent, not the click](docs/adr/0002-check-forms-not-clicks.md)
3. [Say what is off, never the right answer](docs/adr/0003-say-what-is-off-not-the-answer.md)
4. [No model judges another model](docs/adr/0004-no-model-as-judge.md)
5. [One write at a time, held in the database](docs/adr/0005-one-write-at-a-time.md)
6. [The public site replays recorded runs](docs/adr/0006-recorded-runs.md)
