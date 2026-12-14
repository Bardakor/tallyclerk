import type { Outcome as Kind } from '@/report'

const COLOR: Record<Kind, string> = {
  closed: 'text-good',
  'false done': 'text-bad',
  'left a mess': 'text-bad',
  'handed over': 'text-ink',
  stopped: 'text-soft',
}

/** The same strokes as the tally, small enough to sit next to a word. */
const GLYPH: Record<Kind, React.ReactNode> = {
  closed: <path d="M6 2v12" />,
  'false done': <path d="M6 2v12" strokeDasharray=".1 4" />,
  'left a mess': <path d="M2 3l8 10M10 3 2 13" />,
  'handed over': <path d="M2 8h8M7 4.5 10.5 8 7 11.5" strokeWidth="2" />,
  stopped: <path d="M3 8h6" />,
}

export function Outcome({ kind }: { kind: Kind }) {
  return (
    <span className={`inline-flex items-center gap-1.5 font-semibold whitespace-nowrap ${COLOR[kind]}`}>
      <svg
        viewBox="0 0 12 16"
        className="h-4 w-3 shrink-0"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.6"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        {GLYPH[kind]}
      </svg>
      {kind.charAt(0).toUpperCase() + kind.slice(1)}
    </span>
  )
}
