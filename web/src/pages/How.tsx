import { Flow } from '@/components/Flow'
import { Page } from '@/components/Page'
import { Shot } from '@/components/Shot'
import { REPO } from '@/layout/Layout'

/** A real refusal from a recorded run: the small model typed the wrong arrival date. */
const REFUSAL = '/evals/local/AN-103-with/06.webp'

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
      <h2 className="text-2xl">The path of one write</h2>
      <div className="mt-8">
        <Flow />
      </div>

      <h2 className="mt-20 text-2xl">Choices</h2>
      <div className="mt-8 grid gap-x-16 gap-y-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,30rem)]">
        <div className="grid max-w-[60ch] gap-y-8">
          {CHOICES.map(({ title, text }) => (
            <section key={title}>
              <h3 className="text-lg">{title}</h3>
              <p className="mt-2">{text}</p>
            </section>
          ))}
        </div>
        <div className="self-start lg:sticky lg:top-24">
          <Shot
            src={REFUSAL}
            crop={{ x: 340, y: 300, w: 600, h: 190 }}
            alt="A page titled Not sent: the arrival date you typed is not the one in the notice. Read it again. A Go back link."
            caption="What the agent saw when it typed the wrong arrival date. The page says what is off, not what the right date is, and leads back to the form."
          />
        </div>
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
