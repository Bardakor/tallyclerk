import { useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router'
import { type ApiError, recordedRunQuery } from '@/api/client'
import { CountTable } from '@/components/CountTable'
import { Outcome } from '@/components/Outcome'
import { Button, Page, Problem } from '@/components/Page'
import { describe } from '@/lib/action'
import { minutes } from '@/lib/format'
import { ARMS, type Arm, type FullRun, MEANING, report, runFiles, runPath, type Step } from '@/report'
import { NotFound } from './NotFound'

const WIDTH = 1280
const HEIGHT = 800
const PACE = 1600

export function Component() {
  const { agent = '', order = '', arm = '' } = useParams()
  const known = report.agents.find((one) => one.id === agent)
  const details = report.orders.find((one) => one.id === order)
  if (!known || !details || !(arm in ARMS)) return <NotFound />
  return (
    <Recorded
      key={`${agent}${order}${arm}`}
      agent={known.agent}
      id={agent}
      order={details}
      arm={arm as Arm}
    />
  )
}

function Recorded(props: {
  agent: string
  id: string
  order: { id: string; title: string; tests: string }
  arm: Arm
}) {
  const { agent, id, order, arm } = props
  const folder = runFiles(id, order.id, arm)
  const { data: run, error, refetch } = useQuery(recordedRunQuery(folder))
  const other: Arm = arm === 'alone' ? 'with' : 'alone'
  return (
    <Page title={order.title} intro={order.tests}>
      <p className="-mt-4 mb-8 flex flex-wrap gap-x-6 gap-y-1">
        <span>
          {order.id}, {agent}, {ARMS[arm].charAt(0).toLowerCase() + ARMS[arm].slice(1)}
        </span>
        <Link className="link font-semibold" to={runPath(id, order.id, other)}>
          {other === 'with' ? 'See it with Tallyclerk' : 'See it on its own'}
        </Link>
        <Link className="link font-semibold" to={`/runs?agent=${id}`}>
          All runs
        </Link>
      </p>
      {error && <Problem message={(error as ApiError).message} retry={() => refetch()} />}
      {run && <Player run={run} folder={folder} />}
    </Page>
  )
}

function Player({ run, folder }: { run: FullRun; folder: string }) {
  const [index, setIndex] = useState(0)
  const [playing, setPlaying] = useState(false)
  const last = run.steps.length - 1
  const step = run.steps[index]
  const list = useRef<HTMLOListElement>(null)

  useEffect(() => {
    if (!playing) return
    const next = setTimeout(() => {
      setIndex(index + 1)
      if (index + 1 >= last) setPlaying(false)
    }, PACE)
    return () => clearTimeout(next)
  }, [playing, index, last])

  // The list follows the player, without moving the page.
  useEffect(() => {
    const item = list.current?.children[index] as HTMLElement | undefined
    if (item && list.current) list.current.scrollTop = item.offsetTop - list.current.clientHeight / 3
  }, [index])

  const go = (to: number) => {
    setPlaying(false)
    setIndex(Math.max(0, Math.min(last, to)))
  }

  return (
    <>
      {step ? (
        <div className="grid gap-x-8 gap-y-6 lg:grid-cols-[minmax(0,1fr)_23rem]">
          <div className="min-w-0">
            <Picture
              step={step}
              src={`${folder}/${step.picture}`}
              next={run.steps[index + 1]}
              folder={folder}
            />
            <div className="mt-4 flex flex-wrap items-center gap-4">
              <Button
                kind="yellow"
                className="w-28"
                onClick={() => {
                  if (index === last) setIndex(0)
                  setPlaying(!playing)
                }}
              >
                {playing ? 'Pause' : 'Play'}
              </Button>
              <input
                type="range"
                min={0}
                max={last}
                value={index}
                onChange={(event) => go(Number(event.target.value))}
                aria-label="Step"
                aria-valuetext={`Step ${index + 1} of ${last + 1}: ${describe(step)}`}
                className="accent-ink h-11 min-w-40 flex-1 cursor-pointer"
              />
              <span className="text-soft tabular-nums">
                {index + 1} of {last + 1}
              </span>
            </div>
            {step.note && <p className="mt-4 max-w-[75ch] whitespace-pre-line">{step.note}</p>}
          </div>
          <ol
            ref={list}
            aria-label="Steps"
            className="border-line relative max-h-80 overflow-y-auto border-y lg:max-h-[38rem]"
          >
            {run.steps.map((one, place) => (
              <li key={one.picture} className="border-line border-b last:border-0">
                <button
                  type="button"
                  aria-current={place === index ? 'step' : undefined}
                  onClick={() => go(place)}
                  className="hover:bg-raise aria-[current=step]:bg-raise aria-[current=step]:border-yellow w-full cursor-pointer border-l-4 border-transparent px-3 py-2.5 text-left text-sm break-words"
                >
                  {describe(one)}
                  {one.writes?.map((write) => (
                    <GateLine key={`${write.what}${write.verdict}`} {...write} />
                  ))}
                  {one.sent_back && (
                    <span className="text-bad mt-1 block font-semibold">
                      Sent back by the count. {one.sent_back.join(' ')}
                    </span>
                  )}
                </button>
              </li>
            ))}
          </ol>
        </div>
      ) : (
        <p>The agent failed before its first step. It said: {run.said}</p>
      )}

      <section className="mt-14 grid gap-x-16 gap-y-6 lg:grid-cols-[20rem_1fr]">
        <div>
          <h2 className="text-xl">What the count found</h2>
          <p className="mt-4 text-lg">
            <Outcome kind={run.outcome} />
          </p>
          <p className="text-soft mt-1">{MEANING[run.outcome]}</p>
          <p className="text-soft mt-4 text-sm">
            {run.steps.length} steps in {minutes(run.seconds)}
            {run.usage.model_calls > 0 &&
              `, ${(run.usage.tokens_in + run.usage.tokens_out).toLocaleString('en')} tokens`}
          </p>
        </div>
        <CountTable {...run.count} />
      </section>
    </>
  )
}

function Picture({
  step,
  src,
  next,
  folder,
}: {
  step: Step
  src: string
  next: Step | undefined
  folder: string
}) {
  return (
    <div className="border-ink relative overflow-hidden rounded-control border-2">
      <img
        src={src}
        width={WIDTH}
        height={HEIGHT}
        alt={`The customer's screen. The agent then ${describe(step).charAt(0).toLowerCase()}${describe(step).slice(1)}`}
        className="block h-auto w-full"
      />
      {next && <link rel="prefetch" as="image" href={`${folder}/${next.picture}`} />}
      {step.x !== undefined && step.y !== undefined && (
        <span
          aria-hidden="true"
          className="border-on-yellow absolute size-9 -translate-x-1/2 -translate-y-1/2 rounded-full border-3 bg-yellow/55 transition-[left,top] duration-500 ease-settle"
          style={{ left: `${(step.x / WIDTH) * 100}%`, top: `${(step.y / HEIGHT) * 100}%` }}
        />
      )}
    </div>
  )
}

const VERDICT = { pass: 'Sent', refuse: 'Not sent', ask: 'Waiting for a person' }

export function GateLine({
  what,
  verdict,
  reason,
}: {
  what: string
  verdict: keyof typeof VERDICT
  reason: string
}) {
  return (
    <span className="mt-1 block">
      <span
        className={`font-semibold ${verdict === 'refuse' ? 'text-bad' : verdict === 'pass' ? 'text-good' : ''}`}
      >
        {VERDICT[verdict]}:
      </span>{' '}
      {what}
      {reason && <span className="text-soft block">{reason}</span>}
    </span>
  )
}
