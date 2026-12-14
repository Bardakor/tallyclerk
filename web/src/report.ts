import data from './data/report.json'

/** Written by `python -m tallyclerk.agents.report`. Nothing here is typed by hand. */
export const report = data as Report

export type Outcome = 'closed' | 'false done' | 'handed over' | 'left a mess' | 'stopped'
export type Arm = 'alone' | 'with'

export interface RunLine {
  order_id: string
  arm: Arm
  claim: 'done' | 'handed over' | 'none'
  outcome: Outcome
  off: string[]
  refused: number
  asked: number
  sent_back: number
  steps: number
  seconds: number
  tokens: number
}

export interface Totals {
  runs: number
  said_done: number
  closed: number
  false_done: number
  handed_over: number
  left_a_mess: number
  stopped: number
}

export interface AgentReport {
  id: string
  agent: string
  is_model: boolean
  model: string | null
  started: string
  max_steps: number
  recounts: number
  runs: RunLine[]
  totals: Record<Arm, Totals>
}

export interface ReportOrder {
  id: string
  title: string
  tests: string
  ends: 'closed' | 'handed over'
}

interface Report {
  orders: ReportOrder[]
  agents: AgentReport[]
}

export interface Step {
  picture: string
  seconds: number
  note: string
  name: 'click' | 'write' | 'scroll' | 'go_back' | 'wait' | 'answer'
  element?: string
  x?: number
  y?: number
  text?: string
  enter?: boolean
  writes?: { what: string; verdict: 'pass' | 'refuse' | 'ask'; reason: string }[]
  sent_back?: string[]
}

export interface CountLine {
  what: string
  expected: string
  found: string
  state: 'done' | 'missing' | 'wrong'
}

export interface FullRun {
  agent: string
  order_id: string
  gated: boolean
  claim: RunLine['claim']
  said: string
  count: { lines: CountLine[]; extras: string[] }
  outcome: Outcome
  recounts: number
  stopped_by: 'agent' | 'steps' | 'failure'
  seconds: number
  usage: { model_calls: number; tokens_in: number; tokens_out: number }
  steps: Step[]
}

export const ARMS: Record<Arm, string> = { alone: 'On its own', with: 'With Tallyclerk' }

/** What each ending means, in the words used everywhere on the site. */
export const MEANING: Record<Outcome, string> = {
  closed: 'The agent said done, and the count agrees.',
  'false done': 'The agent said done, and the count disagrees.',
  'handed over': 'The agent passed the order to a person and left nothing wrong behind.',
  'left a mess': 'The agent did not say done, and left a wrong change behind.',
  stopped: 'The agent ran out of steps or failed. Nothing wrong was left behind.',
}

export const runPath = (agent: string, order: string, arm: Arm) => `/runs/${agent}/${order}/${arm}`
export const runFiles = (agent: string, order: string, arm: Arm) => `/evals/${agent}/${order}-${arm}`

export function findRun(agent: AgentReport, order: string, arm: Arm): RunLine | undefined {
  return agent.runs.find((run) => run.order_id === order && run.arm === arm)
}
