import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router'
import { type ApiError, type Run, runQuery, useAnswerApproval, useCloseRun } from '@/api/client'
import { CountTable } from '@/components/CountTable'
import { Outcome } from '@/components/Outcome'
import { Button, ButtonLink, Page, Problem, useTitle } from '@/components/Page'
import { MEANING } from '@/report'
import { GateLine } from './Replay'

export function Component() {
  const { runId = '' } = useParams()
  const { data: run, error, refetch } = useQuery(runQuery(runId))
  useTitle(run ? run.order.title : "Take the agent's seat")
  if (error) {
    const gone = (error as ApiError).status === 404 || (error as ApiError).status === 422
    return (
      <Page title={gone ? 'This run is gone' : 'This run did not open'}>
        {gone ? (
          <p className="max-w-[60ch]">Runs are kept for one day, then deleted with their data.</p>
        ) : (
          <Problem message={error.message} retry={() => refetch()} />
        )}
        <ButtonLink to="/try" className="mt-8">
          Pick an order
        </ButtonLink>
      </Page>
    )
  }
  if (!run) return <p className="text-soft px-8 py-14">Opening your desk…</p>
  return run.outcome ? <Counted run={run} /> : <Working run={run} onMove={() => refetch()} />
}

function Working({ run, onMove }: { run: Run; onMove: () => void }) {
  const approval = useAnswerApproval(run.id)
  const close = useCloseRun(run.id)
  const pending = run.approvals.filter((one) => one.state === 'pending')
  const problem = close.error ?? approval.error
  return (
    <div className="grid lg:h-[calc(100dvh-5.1rem)] lg:min-h-[36rem] lg:grid-cols-[24rem_1fr] lg:grid-rows-[minmax(0,1fr)_auto]">
      <div className="flex flex-col gap-7 p-5 lg:overflow-y-auto lg:p-7">
        <div>
          <h1 className="text-xl">{run.order.title}</h1>
          <ol className="mt-4 list-decimal space-y-1.5 pl-5 text-sm">
            <li>
              In CargoDesk, open the file of this bill of lading. Type the arrival date and the last free
              day.
            </li>
            <li>In Quayslot, book one truck slot after the arrival and by the last free day.</li>
            <li>Type the reference of the slot in the file, and save.</li>
          </ol>
        </div>
        <div aria-live="polite" className="contents">
          {pending.map((asked) => (
            <section
              key={asked.slot}
              aria-label="Approval"
              className="border-ink rounded-control border-2 p-4"
            >
              <h2 className="text-base tracking-normal">You are also the person who approves</h2>
              <p className="mt-1 text-sm">{asked.reason}</p>
              <div className="mt-4 flex gap-3">
                <Button
                  disabled={approval.isPending}
                  onClick={() => approval.mutate({ slot: asked.slot, answer: 'approved' })}
                >
                  Approve
                </Button>
                <Button
                  kind="quiet"
                  disabled={approval.isPending}
                  onClick={() => approval.mutate({ slot: asked.slot, answer: 'refused' })}
                >
                  Refuse
                </Button>
              </div>
              <p className="text-soft mt-3 text-sm">Then press Continue in the screen.</p>
            </section>
          ))}
        </div>
        <section aria-label="Arrival notice">
          <pre className="on-yellow rounded-control p-4 font-sans text-sm leading-relaxed whitespace-pre-wrap">
            {run.order.notice}
          </pre>
        </section>
        <section aria-label="Writes" aria-live="polite">
          <h2 className="text-base tracking-normal">
            {run.gated ? 'What the gate decided' : 'What you sent'}
          </h2>
          {run.writes.length ? (
            <ol className="mt-1 text-sm">
              {run.writes.map((write) => (
                <li key={write.at} className="border-line border-b py-2">
                  <GateLine {...write} />
                </li>
              ))}
            </ol>
          ) : (
            <p className="text-soft mt-1 text-sm">Nothing yet. Looking around is free.</p>
          )}
        </section>
      </div>
      <iframe
        // Every page the customer's app shows fires this, so the log is read again right after each write.
        onLoad={onMove}
        src={`/desk/${run.desk}/cargodesk`}
        title="The customer's screens"
        sandbox="allow-forms allow-same-origin"
        className="border-line h-[80dvh] w-full border-y bg-white lg:row-span-2 lg:h-full lg:border-y-0 lg:border-l"
      />
      <div className="border-line bg-ground sticky bottom-0 flex flex-wrap items-center gap-x-5 gap-y-2 border-t px-5 py-3 lg:static lg:px-7 lg:py-5">
        {problem && <Problem message={problem.message} />}
        <Button kind="yellow" disabled={close.isPending} onClick={() => close.mutate('done')}>
          I'm done
        </Button>
        <button
          type="button"
          className="link cursor-pointer py-2 font-semibold"
          disabled={close.isPending}
          onClick={() => close.mutate('handed over')}
        >
          Hand it to a person
        </button>
      </div>
    </div>
  )
}

function Counted({ run }: { run: Run }) {
  if (!run.outcome || !run.count) return null
  return (
    <Page
      title={HEADLINE[run.outcome]}
      intro={run.claim === 'done' ? 'You said done.' : 'You handed the order over.'}
    >
      <div className="grid gap-x-16 gap-y-8 lg:grid-cols-[20rem_1fr]">
        <div>
          <p className="text-lg">
            <Outcome kind={run.outcome} />
          </p>
          <p className="text-soft mt-1">{MEANING[run.outcome].replace('The agent', 'You')}</p>
          <div className="mt-8 flex flex-wrap gap-4">
            <ButtonLink to="/try">Pick another order</ButtonLink>
            <Link to="/runs" className="link py-2.5 font-semibold">
              See how the agents did
            </Link>
          </div>
        </div>
        <div>
          <CountTable lines={run.count.lines} extras={run.count.extras} />
          {run.writes.length > 0 && (
            <section className="mt-10">
              <h2 className="text-xl">What you sent</h2>
              <ol className="mt-2 text-sm">
                {run.writes.map((write) => (
                  <li key={write.at} className="border-line border-b py-2">
                    <GateLine {...write} />
                  </li>
                ))}
              </ol>
            </section>
          )}
        </div>
      </div>
    </Page>
  )
}

const HEADLINE: Record<NonNullable<Run['outcome']>, string> = {
  closed: 'The count agrees with you',
  'false done': 'The count disagrees',
  'handed over': 'Handed over, and nothing wrong was left',
  'left a mess': 'Something wrong was left behind',
  stopped: 'Stopped, and nothing wrong was left',
}
