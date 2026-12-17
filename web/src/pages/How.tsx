import { Page } from '@/components/Page'
import { REPO } from '@/layout/Layout'

const PATH = [
  { who: 'The agent', what: 'sees a picture of the screen and asks for a click or some text.' },
  {
    who: 'The gate',
    what: 'lets reading pass. It reads every form before it is sent, and answers pass, refuse or ask a person.',
  },
  {
    who: "The customer's systems",
    what: 'get the writes that passed. They have no API and do not know Tallyclerk exists.',
  },
  {
    who: 'The count',
    what: 'compares the database before and after, with a connection that cannot write.',
  },
]

const CHOICES = [
  {
    title: 'No model checks another model',
    text: 'The gate and the count are plain code. The arrival notice is read a second time by code too, so a wrong date is caught even when the agent is sure of it. The same two snapshots always give the same count.',
  },
  {
    title: 'A write nobody planned is refused',
    text: 'The gate lists what this order may do: save one file, book one slot for one container. Everything else is refused by default, including an order hidden in the notice.',
  },
  {
    title: 'The agent is told what is off, never the answer',
    text: 'A refusal says "the arrival date you typed is not the one in the notice". If it gave the right date, the agent would only copy it, and nobody would know whether it can read.',
  },
  {
    title: 'The agent gets one address, and only that',
    text: "The address opens the customer's screens for one order. It cannot approve a fee, read what the count expects, or open another order.",
  },
  {
    title: 'Refusals are pages, not error codes',
    text: 'An agent that works on screens can only read a screen. So the gate answers with a page it can look at, and a button that leads back.',
  },
]

const LIMITS = [
  'The customer, its files and its screens are made up. Real systems are slower, stranger and have more of them.',
  'The rules are written for one kind of order. Another order needs its own list of allowed writes and its own count. That is the work to do on site with the people who know the job.',
  "The count needs to read the customer's data. Where no database can be read, it would have to use an export or a second pair of eyes on the screens, which proves less.",
  'The gate sees forms sent over HTTP. A desktop application would need another way to stop a write.',
  'Each order was run once per arm. That shows what can go wrong. It does not give a reliable rate.',
  "The runs shown first use H's largest model with one change to H's guide: its reasoning is kept as its note. Without that change it forgets what it read. The runs made exactly as the guide says are published too, and so are those of a small model in 8 bits on a laptop.",
]

export function Component() {
  return (
    <Page
      title="How it works"
      intro="An agent that uses a computer ends with a sentence about its own work. H Company's documentation calls that sentence a self-assessment and advises to validate it when the stakes are high. This is one way to do it."
    >
      <ol className="border-ink border-t-2 max-w-4xl">
        {PATH.map(({ who, what }) => (
          <li key={who} className="border-line grid gap-x-8 gap-y-1 border-b py-5 sm:grid-cols-[15rem_1fr]">
            <h2 className="text-lg">{who}</h2>
            <p>{what}</p>
          </li>
        ))}
      </ol>

      <h2 className="mt-20 text-2xl">Choices</h2>
      <div className="mt-8 grid max-w-5xl gap-x-16 gap-y-10 md:grid-cols-2">
        {CHOICES.map(({ title, text }) => (
          <section key={title}>
            <h3 className="text-lg">{title}</h3>
            <p className="mt-2 max-w-[56ch]">{text}</p>
          </section>
        ))}
      </div>

      <h2 className="mt-20 text-2xl">How the runs were made</h2>
      <div className="mt-6 max-w-[68ch] space-y-4">
        <p>
          Fourteen orders, two ways. On its own, the agent's writes go straight through and its first "done"
          ends the run. With Tallyclerk, writes are checked and a "done" the count does not confirm is sent
          back, twice at most. The model, the instructions, the screens and the number of steps are the
          same.
        </p>
        <p>
          The model only gets screenshots. Two scripts do the same orders as a control: one that checks
          every screen, and one that repeats its gestures and says done when it gets to the end. In the
          recorded runs nobody sits at the approval screen: with Tallyclerk a fee is always approved, and on
          its own the agent has nobody to ask.
        </p>
      </div>

      <h2 className="mt-20 text-2xl">Where this stops</h2>
      <ul className="mt-6 max-w-[68ch] list-disc space-y-3 pl-5">
        {LIMITS.map((limit) => (
          <li key={limit}>{limit}</li>
        ))}
      </ul>

      <p className="mt-14 flex flex-wrap gap-x-8 gap-y-2 font-semibold">
        <a className="link" href={REPO}>
          Read the code
        </a>
        <a className="link" href={`${REPO}/blob/main/ARCHITECTURE.md`}>
          Architecture
        </a>
        <a className="link" href="/api/docs">
          API
        </a>
      </p>
    </Page>
  )
}
