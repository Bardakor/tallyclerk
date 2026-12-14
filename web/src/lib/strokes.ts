import type { Stroke } from '@/components/Tally'
import { type AgentReport, type Arm, findRun, report, runPath } from '@/report'

/** Two rows over the same orders: what the agent said, and what the count found, stroke under stroke. */
export function strokes(agent: AgentReport, arm: Arm): { said: Stroke[]; found: Stroke[] } {
  const done = report.orders.flatMap((order) => {
    const run = findRun(agent, order.id, arm)
    return run?.claim === 'done' ? [{ order, run }] : []
  })
  return {
    said: done.map(({ order }) => ({
      key: order.id,
      outcome: 'said',
      label: `${order.id}, ${order.title}: the agent said done`,
    })),
    found: done.map(({ order, run }) => ({
      key: order.id,
      outcome: run.outcome,
      label: `${order.id}, ${order.title}: ${run.outcome}. Watch the run`,
      to: runPath(agent.id, order.id, arm),
    })),
  }
}
