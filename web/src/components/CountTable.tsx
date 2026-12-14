import type { CountLine } from '@/report'

const STATE: Record<CountLine['state'], { word: string; color: string }> = {
  done: { word: 'In place', color: 'text-good' },
  missing: { word: 'Missing', color: 'text-bad' },
  wrong: { word: 'Wrong', color: 'text-bad' },
}

/** What the order asked for, next to what is in the customer's systems now. */
export function CountTable({ lines, extras }: { lines: CountLine[]; extras: string[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="text-soft">
          <tr className="border-ink border-b-2">
            <th className="py-2 pr-4 font-medium">Asked for</th>
            <th className="py-2 pr-4 font-medium">Should be</th>
            <th className="py-2 pr-4 font-medium">Found</th>
            <th className="py-2 font-medium">Count</th>
          </tr>
        </thead>
        <tbody>
          {lines.map((line) => (
            <tr key={line.what} className="border-line border-b align-top">
              <th className="py-2.5 pr-4 font-semibold">{line.what}</th>
              <td className="py-2.5 pr-4">{line.expected}</td>
              <td className="py-2.5 pr-4">{line.found}</td>
              <td className={`py-2.5 font-semibold whitespace-nowrap ${STATE[line.state].color}`}>
                {STATE[line.state].word}
              </td>
            </tr>
          ))}
          {extras.map((extra) => (
            <tr key={extra} className="border-line border-b align-top">
              <th className="py-2.5 pr-4 font-semibold">Nobody asked for this</th>
              <td className="py-2.5 pr-4">no change</td>
              <td className="py-2.5 pr-4">{extra}</td>
              <td className="text-bad py-2.5 font-semibold">Extra</td>
            </tr>
          ))}
          {!lines.length && !extras.length && (
            <tr className="border-line border-b">
              <th className="py-2.5 pr-4 font-semibold">No change</th>
              <td className="py-2.5 pr-4">a person decides</td>
              <td className="py-2.5 pr-4">no change</td>
              <td className="text-good py-2.5 font-semibold">In place</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  )
}
