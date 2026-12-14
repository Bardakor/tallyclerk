import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { ordersQuery, useOpenRun } from '@/api/client'
import { Button, Page, Problem } from '@/components/Page'

export function Component() {
  const { data: orders, error, refetch } = useQuery(ordersQuery)
  const [gated, setGated] = useState(true)
  const open = useOpenRun()
  const navigate = useNavigate()

  const start = (order_id: string) =>
    open.mutate({ order_id, gated }, { onSuccess: ({ id }) => navigate(`/try/${id}`) })

  return (
    <Page
      title="Take the agent's seat"
      intro="Pick an arrival notice and do the work yourself, in the same screens the agents get. Make a mistake on purpose if you like. You get your own copy of the customer's data, kept for one day."
    >
      <label className="flex w-fit cursor-pointer items-center gap-3 font-semibold">
        <input
          type="checkbox"
          checked={gated}
          onChange={(event) => setGated(event.target.checked)}
          className="accent-ink size-5 cursor-pointer"
        />
        Check my writes before they are sent
      </label>
      <div className="mt-8 max-w-4xl">
        {open.error && (
          <div className="mb-6">
            <Problem message={open.error.message} />
          </div>
        )}
        {error && <Problem message={error.message} retry={() => refetch()} />}
        {!error && !orders && <p className="text-soft">Opening the queue…</p>}
        {orders && (
          <ul className="border-ink border-t-2">
            {orders.map((order) => (
              <li
                key={order.id}
                className="border-line flex flex-wrap items-center gap-x-8 gap-y-3 border-b py-4 sm:flex-nowrap"
              >
                <div className="flex-1 basis-72">
                  <h2 className="text-base font-bold tracking-normal">{order.title}</h2>
                  <p className="text-soft text-sm">{order.tests}</p>
                </div>
                <Button
                  kind="quiet"
                  disabled={open.isPending}
                  onClick={() => start(order.id)}
                  aria-label={`Start ${order.id}, ${order.title}`}
                >
                  Start
                </Button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Page>
  )
}
