import { QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter } from 'react-router'
import { RouterProvider } from 'react-router/dom'
import { queryClient } from './api/client'
import { Layout } from './layout/Layout'
import { Crashed, NotFound } from './pages/NotFound'
import './index.css'

const router = createBrowserRouter([
  {
    element: <Layout />,
    errorElement: <Crashed />,
    HydrateFallback: () => null,
    children: [
      { path: '/', lazy: () => import('./pages/Home') },
      { path: '/runs', lazy: () => import('./pages/Runs') },
      { path: '/runs/:agent/:order/:arm', lazy: () => import('./pages/Replay') },
      { path: '/try', lazy: () => import('./pages/Queue') },
      { path: '/try/:runId', lazy: () => import('./pages/Seat') },
      { path: '/how', lazy: () => import('./pages/How') },
      { path: '*', element: <NotFound /> },
    ],
  },
])

const root = document.getElementById('root')
if (!root) throw new Error('index.html has no #root')
createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
)
