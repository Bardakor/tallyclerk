import { expect, test } from 'vitest'
import { type AgentReport, report } from '@/report'
import { describe as say } from './action'
import { minutes } from './format'
import { strokes } from './strokes'

test('durations', () => {
  expect(minutes(6.4)).toBe('6 s')
  expect(minutes(453.3)).toBe('7 min 33')
  expect(minutes(601)).toBe('10 min 01')
})

test('steps in plain words, with or without a named target', () => {
  const step = { picture: '01.webp', seconds: 1, note: '' }
  expect(say({ ...step, name: 'click', element: 'Save button' })).toBe('Clicks save button')
  expect(say({ ...step, name: 'click', element: 'CF-2210 file link' })).toBe('Clicks CF-2210 file link')
  expect(say({ ...step, name: 'write', text: '13/01/2027', element: 'ETA input field' })).toBe(
    'Types 13/01/2027 in ETA input field',
  )
  expect(say({ ...step, name: 'write', text: '12/01/2027', x: 1, y: 1 })).toBe(
    'Types 12/01/2027 at the mark',
  )
})

test('the two rows have one stroke for each order the agent called done, in the same order', () => {
  for (const agent of report.agents as AgentReport[]) {
    for (const arm of ['alone', 'with'] as const) {
      const { said, found } = strokes(agent, arm)
      expect(found.map((stroke) => stroke.key)).toEqual(said.map((stroke) => stroke.key))
      expect(said).toHaveLength(agent.totals[arm].said_done)
      expect(found.filter((stroke) => stroke.outcome === 'closed')).toHaveLength(agent.totals[arm].closed)
    }
  }
})
