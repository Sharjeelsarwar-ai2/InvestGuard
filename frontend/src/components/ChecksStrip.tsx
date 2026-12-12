import { checkRows } from '../lib/copy'
import type { Payload } from '../lib/types'

const SYMBOL = {
  ok: { mark: '✓', color: 'text-verdict-green' },
  flag: { mark: '✕', color: 'text-verdict-red' },
  unchecked: { mark: '?', color: 'text-muted' },
  pending: { mark: '○', color: 'text-faint' },
  running: { mark: '●', color: 'text-gold' },
} as const

export function ChecksStrip({ payload }: { payload: Payload }) {
  const rows = checkRows(payload)
  return (
    <section aria-label="Checks run" className="mt-6">
      <ul className="flex flex-wrap gap-2">
        {rows.map((row) => (
          <li
            key={row.name}
            className="chip-glow flex min-h-11 items-center gap-2 rounded-full border border-line bg-surface/80 px-4 py-2 text-sm backdrop-blur"
          >
            <span aria-hidden="true" className={SYMBOL[row.state].color}>
              {SYMBOL[row.state].mark}
            </span>
            <span className="font-medium">{row.name}:</span>
            <span className={row.state === 'unchecked' ? 'text-muted' : ''}>
              {row.result}
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}
