import { strokes } from '@/lib/strokes'
import type { AgentReport, Arm } from '@/report'
import { Tally } from './Tally'

/** The whole idea in two rows. The strokes sit on top of each other, so a gap in the second row is a
 *  "done" that was not. */
export function SaidAndFound({ agent, arm, delay = 0 }: { agent: AgentReport; arm: Arm; delay?: number }) {
  const { said, found } = strokes(agent, arm)
  const { said_done, closed } = agent.totals[arm]
  return (
    <dl className="grid w-fit grid-cols-[auto_1fr] items-center gap-x-5 gap-y-5 sm:grid-cols-[auto_auto_1fr] sm:gap-x-8">
      <Row label="The agent said done" value={said_done}>
        <Tally strokes={said} delay={delay} label={`${said_done} strokes, one for each order`} />
      </Row>
      <Row label="The count found done" value={closed}>
        <Tally
          strokes={found}
          delay={delay + said.length * 70 + 300}
          label={`${closed} whole strokes out of ${said_done}. Each one opens its run.`}
        />
      </Row>
    </dl>
  )
}

function Row({ label, value, children }: { label: string; value: number; children: React.ReactNode }) {
  return (
    <>
      <dt className="col-span-2 -mb-3 font-semibold sm:col-span-1 sm:mb-0 sm:w-auto">{label}</dt>
      <dd className="text-2xl font-extrabold font-stretch-[118%] tabular-nums sm:order-none">{value}</dd>
      <dd className="min-w-0">{children}</dd>
    </>
  )
}
