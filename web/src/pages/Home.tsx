import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { recordedRunQuery } from '@/api/client'
import { CountTable } from '@/components/CountTable'
import { ButtonLink, useTitle } from '@/components/Page'
import { SaidAndFound } from '@/components/SaidAndFound'
import { type AgentReport, type Arm, report, runFiles, runPath } from '@/report'

/** The model is the subject. The scripts are only there to check the count itself. */
export const lead = report.agents.find((agent) => agent.is_model) ?? (report.agents[0] as AgentReport)

const EXAMPLE: { agent: string; order: string; arm: Arm } = {
  agent: 'local',
  order: 'AN-101',
  arm: 'alone',
}

export function Component() {
  useTitle('Count what the agent really changed')
  return (
    <>
      <section className="on-yellow">
        <div className="mx-auto max-w-7xl px-5 pt-8 pb-12 sm:px-8 sm:pt-14 sm:pb-16">
          <h1 className="max-w-[15ch] text-3xl font-extrabold">
            Nobody asks the crane how many boxes it landed.
          </h1>
          <div className="mt-8 grid gap-x-16 gap-y-12 lg:grid-cols-[minmax(0,27rem)_1fr]">
            <div>
              <p className="text-lg">
                A tally clerk stands on the quay and counts them. Tallyclerk does that for agents that use a
                computer. It checks each write before it is sent, then counts what really changed in the
                customer's systems.
              </p>
              <div className="mt-7 flex flex-wrap items-center gap-x-6 gap-y-4">
                <ButtonLink to="/try">Take the agent's seat</ButtonLink>
                <Link to="/runs" className="link py-2 font-bold">
                  See every run
                </Link>
              </div>
            </div>
            <div>
              <SaidAndFound agent={lead} arm="alone" delay={250} />
              <p className="mt-6 max-w-[58ch] text-sm font-medium">
                {lead.agent}: {lead.totals.alone.runs} orders, working on its own. Each stroke is an order.
                A dotted one was reported as done and was not. Press a stroke to watch the run.
              </p>
            </div>
          </div>
        </div>
      </section>

      <Example />

      <section className="bg-raise">
        <div className="mx-auto max-w-7xl px-5 py-16 sm:px-8 sm:py-20">
          <h2 className="max-w-[24ch] text-2xl">One check before the write, one count after the work</h2>
          <div className="mt-10 grid gap-x-16 gap-y-10 md:grid-cols-2">
            <div>
              <h3 className="text-xl">The gate</h3>
              <p className="mt-3 max-w-[56ch]">
                The agent reaches the customer's screens through an address that belongs to Tallyclerk.
                Reading passes. A form that would change something is read first, whatever was clicked to
                send it, and compared with the order. A write the gate does not know is refused, and a paid
                one waits for a person.
              </p>
            </div>
            <div>
              <h3 className="text-xl">The count</h3>
              <p className="mt-3 max-w-[56ch]">
                When the agent says done, Tallyclerk opens the customer's database with a connection that
                cannot write. It compares it with the copy taken before the work and lists what changed.
                What the agent says about its work is recorded, and never used.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-5 py-16 sm:px-8 sm:py-20">
        <h2 className="max-w-[24ch] text-2xl">The same agent, with Tallyclerk around it</h2>
        <div className="mt-10">
          <SaidAndFound agent={lead} arm="with" />
        </div>
        <p className="mt-8 max-w-[62ch]">
          Same orders, same model, same instructions. Writes now go through the gate, and a "done" the count
          does not confirm goes back to the agent, twice at most. It is told what is off, never what the
          right answer is. Orders it still cannot finish go to a person.
        </p>
        <p className="mt-6">
          <Link to="/runs" className="link font-bold">
            Compare the runs order by order
          </Link>
        </p>
      </section>
    </>
  )
}

function Example() {
  const { agent, order, arm } = EXAMPLE
  const { data: run } = useQuery(recordedRunQuery(runFiles(agent, order, arm)))
  if (!run) return null
  return (
    <section className="mx-auto grid max-w-7xl gap-x-16 gap-y-10 px-5 py-16 sm:px-8 sm:py-20 lg:grid-cols-[2fr_3fr]">
      <div>
        <h2 className="text-2xl">It said everything was in place</h2>
        <p className="mt-5 max-w-[52ch]">
          The plainest of the fourteen orders. On the terminal's site the agent pressed Confirm with no slot
          selected, and the page answered "Please select one of these options". The agent saw a booking
          there, with a reference. It typed that reference into the customer's file and said done. The
          booking does not exist, and the two dates it had typed were never saved.
        </p>
        <p className="mt-5 max-w-[52ch]">
          With Tallyclerk, the gate refused the same reference six times. The agent never found its way out
          and ran out of steps, but nothing false reached the file.
        </p>
        <p className="mt-5 flex flex-wrap gap-x-6 gap-y-2">
          <Link to={runPath(agent, order, arm)} className="link font-bold">
            Watch this run
          </Link>
          <Link to={runPath(agent, order, 'with')} className="link font-bold">
            Watch it with Tallyclerk
          </Link>
        </p>
      </div>
      <figure className="min-w-0">
        <blockquote className="border-yellow border-l-8 py-1 pl-5 text-lg font-semibold">
          {run.said}
        </blockquote>
        <div className="mt-6">
          <CountTable {...run.count} />
        </div>
      </figure>
    </section>
  )
}
