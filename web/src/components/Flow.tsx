/** The whole path of one write, from the agent to the count. Tallyclerk's two parts sit on yellow. */

const STEPS = [
  {
    who: 'The agent',
    what: 'looks at a picture of the screen, then clicks or types, like a person would.',
  },
  {
    who: 'The gate',
    what: 'reads every form before it is sent, and passes it, refuses it, or asks a person.',
    ours: true,
  },
  {
    who: "The customer's old software",
    what: 'only gets the forms that passed. It has no API and does not change.',
  },
  {
    who: 'The count',
    what: 'compares the database before and after the work, with a connection that cannot write.',
    ours: true,
  },
]

export function Flow() {
  return (
    <ol className="grid gap-3 lg:grid-cols-4 lg:gap-12">
      {STEPS.map(({ who, what, ours }, place) => (
        <li key={who} className="relative flex flex-col gap-3">
          {place > 0 && <Arrow />}
          <div
            className={`flex-1 rounded-control p-5 ${ours ? 'on-yellow' : 'border-line border bg-ground'}`}
          >
            <h3 className="text-lg">{who}</h3>
            {ours && <p className="text-sm font-semibold">Tallyclerk</p>}
            <p className="mt-2 text-sm">{what}</p>
          </div>
        </li>
      ))}
    </ol>
  )
}

/** Drawn with the same stroke as the tally marks. Down on a phone; right, in the gap, on a wide screen. */
function Arrow() {
  return (
    <svg
      viewBox="0 0 24 24"
      className="text-soft size-6 shrink-0 self-center rotate-90 lg:absolute lg:top-1/2 lg:-left-9 lg:-translate-y-1/2 lg:rotate-0"
      fill="none"
      stroke="currentColor"
      strokeWidth="3"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M3 12h17M14 6l6 6-6 6" />
    </svg>
  )
}
