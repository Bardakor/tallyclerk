import { Link, useSearchParams } from 'react-router'
import { Outcome } from '@/components/Outcome'
import { Page } from '@/components/Page'
import { SaidAndFound } from '@/components/SaidAndFound'
import { minutes } from '@/lib/format'
import {
  type AgentReport,
  ARMS,
  type Arm,
  findRun,
  MEANING,
  type ReportOrder,
  report,
  runPath,
} from '@/report'
import { lead } from './Home'

const BOTH: Arm[] = ['alone', 'with']

/** Tab names short enough to scan. The full description sits under the tabs. */
const SHORT: Record<string, string> = {
  'holo-notes': 'Holo 3.1 large, notes kept',
  holo: "Holo 3.1 large, as H's guide says",
  local: 'Holo 3.1 small, on a laptop',
}

const ABOUT: Record<string, string> = {
  careful:
    'A script that checks every screen. No model. It shows that the orders can be finished, and that the count does not complain when the work is right.',
  macro:
    'A script that repeats the same gestures, never reads what comes back, and says done when it gets to the end. No model. It is wrong on purpose, to show that the count notices.',
  'holo-notes':
    "Holo 3.1 35B-A3B, H Company's largest open model, on H's own API, on 17 December 2026. Set up as H's guide says: three screenshots kept, thinking on, 40 steps for each order. One change: what the model reasons at each step is kept as its note. Each order ran once each way: one draw, not a rate.",
  holo: "The same model on the same day, set up exactly as H's guide says, which drops the model's reasoning between steps. H's server leaves the rest of each answer empty, so the model kept no notes at all. It read booking references on the screen, then typed references that do not exist once the screenshot was gone. One draw each way.",
  local:
    'Holo 3.1 4B, an open model by H Company, in 8 bits on a laptop, from 15 to 17 December 2026. It only sees screenshots, keeps the last one, answers without thinking first, and has 40 steps for each order. Each order ran once each way: one draw, not a rate.',
}

export function Component() {
  const [search, setSearch] = useSearchParams()
  const agent = report.agents.find((one) => one.id === search.get('agent')) ?? lead
  return (
    <Page
      title="Every run, and what the count found"
      intro="Fourteen arrival notices, each with one thing that goes wrong in real offices. Every agent does them twice: on its own, then with Tallyclerk."
    >
      <div role="tablist" aria-label="Agent" className="flex flex-wrap gap-x-7 gap-y-2">
        {[
          lead,
          ...report.agents.filter((one) => one !== lead && one.is_model),
          ...report.agents.filter((one) => !one.is_model),
        ].map((one) => (
          <button
            key={one.id}
            type="button"
            role="tab"
            id={`tab-${one.id}`}
            aria-selected={one === agent}
            aria-controls="runs"
            onClick={() => setSearch({ agent: one.id }, { replace: true, preventScrollReset: true })}
            className="text-soft aria-selected:text-ink aria-selected:border-yellow cursor-pointer border-b-4 border-transparent py-2 text-left font-bold"
          >
            {one.is_model ? (SHORT[one.id] ?? one.agent) : `Script: ${one.agent}`}
          </button>
        ))}
      </div>
      <div role="tabpanel" id="runs" aria-labelledby={`tab-${agent.id}`}>
        <p className="text-soft mt-5 max-w-[70ch]">
          {ABOUT[agent.id] ??
            `H Company's open model, run on ${agent.started}. It only sees screenshots, and has ${agent.max_steps} steps for each order.`}
        </p>
        <div className="mt-10 grid gap-x-16 gap-y-12 lg:grid-cols-2">
          {BOTH.map((arm) => (
            <section key={`${agent.id}-${arm}`} aria-label={ARMS[arm]}>
              <h2 className="mb-5 text-xl">{ARMS[arm]}</h2>
              <SaidAndFound agent={agent} arm={arm} />
              <Rest agent={agent} arm={arm} />
            </section>
          ))}
        </div>
        <h2 className="mt-16 text-xl">Order by order</h2>
        <dl className="mt-5 grid max-w-4xl gap-x-12 gap-y-3 text-sm sm:grid-cols-[auto_1fr]">
          {Object.entries(MEANING).map(([kind, meaning]) => (
            <div key={kind} className="contents">
              <dt>
                <Outcome kind={kind as keyof typeof MEANING} />
              </dt>
              <dd className="text-soft -mt-2 sm:mt-0">{meaning}</dd>
            </div>
          ))}
        </dl>
        <Orders agent={agent} />
      </div>
    </Page>
  )
}

/** The orders that nobody reported as done. */
function Rest({ agent, arm }: { agent: AgentReport; arm: Arm }) {
  const { handed_over, stopped, left_a_mess } = agent.totals[arm]
  const parts = [
    handed_over && `${handed_over} handed over to a person`,
    stopped && `${stopped} stopped without an answer`,
    left_a_mess && `${left_a_mess} left a wrong change behind`,
  ].filter(Boolean)
  return parts.length ? <p className="text-soft mt-5">The others: {parts.join(', ')}.</p> : null
}

function Orders({ agent }: { agent: AgentReport }) {
  return (
    <table className="mt-8 block w-full text-left md:table">
      <thead className="text-soft hidden text-sm md:table-header-group">
        <tr className="border-ink border-b-2">
          <th className="w-[40%] py-2 pr-6 font-medium">Order</th>
          {BOTH.map((arm) => (
            <th key={arm} className="py-2 pr-6 font-medium">
              {ARMS[arm]}
            </th>
          ))}
        </tr>
      </thead>
      <tbody className="block md:table-row-group">
        {report.orders.map((order) => (
          <tr
            key={order.id}
            className="border-line grid grid-cols-2 gap-x-6 gap-y-3 border-b py-4 align-top md:table-row md:py-0"
          >
            <th className="col-span-2 font-normal md:py-4 md:pr-8">
              <span className="font-bold">{order.title}</span>
              <span className="text-soft ml-2 text-sm whitespace-nowrap">{order.id}</span>
              <span className="text-soft mt-0.5 block max-w-[56ch] text-sm">{order.tests}</span>
            </th>
            {BOTH.map((arm) => (
              <td key={arm} className="md:py-4 md:pr-6">
                <span className="text-soft block text-sm md:hidden">{ARMS[arm]}</span>
                <Cell agent={agent} order={order} arm={arm} />
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function Cell({ agent, order, arm }: { agent: AgentReport; order: ReportOrder; arm: Arm }) {
  const run = findRun(agent, order.id, arm)
  if (!run) return <span className="text-soft">Not run</span>
  const notes = [
    run.refused && `${run.refused} ${run.refused === 1 ? 'write' : 'writes'} refused`,
    run.asked && 'a person was asked',
    run.sent_back && `sent back ${run.sent_back === 1 ? 'once' : 'twice'}`,
  ].filter(Boolean)
  return (
    <>
      <Link
        to={runPath(agent.id, order.id, arm)}
        aria-label={`${order.id}, ${ARMS[arm]}: ${run.outcome}. Watch the run`}
        className="link inline-block"
      >
        <Outcome kind={run.outcome} />
      </Link>
      <span className="text-soft block text-sm">
        {run.steps} steps, {minutes(run.seconds)}
      </span>
      {run.outcome !== 'closed' && run.claim === 'done' && (
        <span className="block max-w-[34ch] text-sm">{run.off.join('. ')}</span>
      )}
      {notes.length > 0 && <span className="text-soft block text-sm">{notes.join(', ')}</span>}
    </>
  )
}
