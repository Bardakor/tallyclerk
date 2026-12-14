import { Link } from 'react-router'
import type { Outcome } from '@/report'

/** One order is one stroke, and the fifth crosses the four before it. */

const GAP = 15
const GROUP = 5 * GAP + 14
const HEIGHT = 64

// Small, fixed irregularities, so that the strokes look drawn and never move between two visits.
const wobble = (index: number, spread: number) => (((index * 37 + 11) % 17) / 17 - 0.5) * spread

function shape(index: number): string {
  const place = index % 5
  const left = Math.floor(index / 5) * GROUP + 10
  if (place === 4)
    return `M${left - 6} ${46 + wobble(index, 5)}L${left + 4 * GAP - 8} ${16 + wobble(index, 5)}`
  const x = left + place * GAP
  return `M${x + wobble(index, 3)} ${9 + wobble(index + 3, 5)}L${x + wobble(index + 5, 3)} ${55 + wobble(index + 7, 5)}`
}

export interface Stroke {
  key: string
  outcome: Outcome | 'said'
  label: string
  to?: string
}

const LOOK: Record<Stroke['outcome'], { className: string; dash?: string }> = {
  said: { className: 'stroke-current' },
  closed: { className: 'stroke-current' },
  'false done': { className: 'stroke-bad', dash: '1 9' },
  'left a mess': { className: 'stroke-bad', dash: '1 9' },
  'handed over': { className: 'stroke-current opacity-30' },
  stopped: { className: 'stroke-current opacity-30' },
}

export function Tally({ strokes, label, delay = 0 }: { strokes: Stroke[]; label: string; delay?: number }) {
  const groups = Math.ceil(strokes.length / 5)
  const width = groups * GROUP - (groups * 5 - strokes.length > 1 ? GAP : 0)
  return (
    <svg
      viewBox={`0 0 ${Math.max(width, GROUP)} ${HEIGHT}`}
      className="h-16 w-auto max-w-full overflow-visible sm:h-20"
      role={strokes.some((stroke) => stroke.to) ? 'group' : 'img'}
      aria-label={label}
    >
      {strokes.map((stroke, index) => {
        const look = LOOK[stroke.outcome]
        const d = shape(index)
        const lines = (
          <>
            <title>{stroke.label}</title>
            {/* A wide invisible line, so that a thin stroke is easy to press. */}
            <path d={d} strokeWidth={GAP - 1} className="stroke-transparent" />
            <path
              d={d}
              strokeWidth={look.dash ? 5 : 5.5}
              strokeLinecap="round"
              pathLength={look.dash ? undefined : 1}
              strokeDasharray={look.dash ?? 1}
              className={`${look.className} transition-[stroke-width] group-hover:stroke-[8] group-focus-visible:stroke-[8]`}
              style={{
                animation: `${look.dash ? 'appear' : 'stroke'} 160ms ${delay + index * 70}ms both ease-out`,
              }}
            />
          </>
        )
        return stroke.to ? (
          <Link key={stroke.key} to={stroke.to} className="group" aria-label={stroke.label}>
            {lines}
          </Link>
        ) : (
          <g key={stroke.key}>{lines}</g>
        )
      })}
    </svg>
  )
}

export function Mark({ className = 'size-8' }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <g stroke="currentColor" strokeWidth="3" strokeLinecap="round">
        <path d="M7 6 6.6 26M13 5.5 13.2 26.5M19 6 18.7 26M25 5.5 25.3 26.3" />
        <path d="M2.5 22.5 29.5 9.5" />
      </g>
    </svg>
  )
}
