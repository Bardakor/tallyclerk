import { QueryClient, queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'
import createClient from 'openapi-fetch'
import type { FullRun } from '@/report'
import type { components, paths } from './schema'

export type Run = components['schemas']['Run']
export type Order = components['schemas']['Order']

const client = createClient<paths>({ baseUrl: '/' })

export const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
})

/** A problem the page can explain. `status` is 0 when the server could not be reached. */
export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function unwrap<T>(request: Promise<{ data?: T; error?: unknown; response: Response }>): Promise<T> {
  const answer = await request.catch(() => {
    throw new ApiError(0, 'The server could not be reached. Check your connection and try again.')
  })
  if (answer.data !== undefined) return answer.data
  const detail = (answer.error as { detail?: unknown } | undefined)?.detail
  throw new ApiError(
    answer.response.status,
    typeof detail === 'string' ? detail : 'The server did not answer as expected. Try again in a minute.',
  )
}

export const ordersQuery = queryOptions({
  queryKey: ['orders'],
  queryFn: () => unwrap(client.GET('/api/orders')),
  staleTime: Number.POSITIVE_INFINITY,
})

export const runQuery = (id: string) =>
  queryOptions({
    queryKey: ['run', id],
    queryFn: () => unwrap(client.GET('/api/runs/{run_id}', { params: { path: { run_id: id } } })),
  })

/** A recorded run is a plain file next to the page. It never changes. */
export const recordedRunQuery = (folder: string) =>
  queryOptions({
    queryKey: ['recorded', folder],
    queryFn: async (): Promise<FullRun> => {
      const answer = await fetch(`${folder}/run.json`)
      if (!answer.ok || !answer.headers.get('content-type')?.includes('json'))
        throw new ApiError(404, 'There is no recorded run at this address.')
      return answer.json()
    },
    staleTime: Number.POSITIVE_INFINITY,
  })

export function useOpenRun() {
  return useMutation({
    mutationFn: (body: { order_id: string; gated: boolean }) => unwrap(client.POST('/api/runs', { body })),
  })
}

export function useAnswerApproval(id: string) {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: (body: { slot: string; answer: 'approved' | 'refused' }) =>
      unwrap(client.POST('/api/runs/{run_id}/approvals', { params: { path: { run_id: id } }, body })),
    onSuccess: (run) => queries.setQueryData(runQuery(id).queryKey, run),
  })
}

export function useCloseRun(id: string) {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: (claim: 'done' | 'handed over') =>
      unwrap(
        client.POST('/api/runs/{run_id}/close', {
          params: { path: { run_id: id } },
          body: { claim, said: '' },
        }),
      ),
    onSuccess: (run) => queries.setQueryData(runQuery(id).queryKey, run),
  })
}
