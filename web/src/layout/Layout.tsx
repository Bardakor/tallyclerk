import { useEffect, useRef } from 'react'
import { Link, NavLink, Outlet, ScrollRestoration, useLocation } from 'react-router'
import { Mark } from '@/components/Tally'

export const REPO = 'https://github.com/Bardakor/tallyclerk'

const PAGES = [
  { to: '/runs', label: 'Runs' },
  { to: '/try', label: 'Try it' },
  { to: '/how', label: 'How it works' },
]

export function Layout() {
  const { pathname } = useLocation()
  const main = useRef<HTMLElement>(null)
  const first = useRef(true)
  const seat = /^\/try\/./.test(pathname)

  // A new page starts at its content, for people who use a screen reader or a keyboard.
  useEffect(() => {
    if (first.current) first.current = false
    else main.current?.focus({ preventScroll: true })
  }, [pathname])

  return (
    <div className="flex min-h-dvh flex-col">
      <ScrollRestoration />
      <a
        href="#main"
        className="bg-ink text-ground sr-only z-10 rounded-control px-4 py-2 focus:not-sr-only focus:absolute focus:top-3 focus:left-3"
      >
        Skip to content
      </a>
      {/* One bar on every page: opaque, so nothing reads through it, and sticky only where it fits on one line. */}
      <header className="border-line bg-ground z-20 border-b sm:sticky sm:top-0">
        <div className="mx-auto flex min-h-14 max-w-7xl flex-wrap items-center gap-x-8 px-5 sm:px-8">
          <Link
            to="/"
            className="mr-auto flex items-center gap-2.5 py-2 text-lg font-bold font-stretch-[112%]"
          >
            <span className="on-yellow rounded-control p-1">
              <Mark className="size-6" />
            </span>
            Tallyclerk
          </Link>
          <nav aria-label="Main" className="flex gap-x-5 sm:gap-x-7">
            {PAGES.map((page) => (
              <NavLink
                key={page.to}
                to={page.to}
                className="py-2 font-semibold decoration-2 underline-offset-[6px] hover:underline aria-[current=page]:underline aria-[current=page]:decoration-4"
              >
                {page.label}
              </NavLink>
            ))}
            <a
              href={REPO}
              className="hidden py-2 font-semibold decoration-2 underline-offset-[6px] hover:underline sm:block"
            >
              GitHub
            </a>
          </nav>
        </div>
      </header>
      <main id="main" ref={main} tabIndex={-1} className="flex-1 outline-none">
        <Outlet />
      </main>
      {!seat && (
        <footer className="border-line text-soft border-t text-sm">
          <div className="mx-auto flex max-w-7xl flex-wrap gap-x-10 gap-y-3 px-5 py-8 sm:px-8">
            <p className="max-w-[62ch]">
              An experiment by Liam Abourousse. Corvane Freight, its files and its terminal are made up. Not
              affiliated with H Company, whose Holo models do the work in the recorded runs.
            </p>
            <p className="flex gap-6 sm:ml-auto">
              <a className="link" href={REPO}>
                Code
              </a>
              <a className="link" href="https://bardakor.github.io">
                Portfolio
              </a>
            </p>
          </div>
        </footer>
      )}
    </div>
  )
}
