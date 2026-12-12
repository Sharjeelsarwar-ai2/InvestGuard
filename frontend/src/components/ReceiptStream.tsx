import type { TraceEvent } from '../lib/types'

function resultSummary(event: TraceEvent): string {
  const result = event.result as
    | { detail?: string; verdict?: string; flags?: unknown[] }
    | undefined
  if (!result) return ''
  if (event.tool === 'run_rules' && result.verdict) {
    return `${result.verdict} · ${result.flags?.length ?? 0} flags`
  }
  return result.detail ?? ''
}

export function ReceiptStream({ events }: { events: TraceEvent[] }) {
  const rows = events.filter(
    (e) => e.type === 'tool_call' || e.type === 'tool_result' || e.type === 'note',
  )
  return (
    <section aria-label="Check receipts" className="mt-6">
      <h3 className="text-xs font-semibold tracking-[0.08em] text-muted uppercase">
        Receipts
      </h3>
      {rows.length === 0 ? (
        <p className="mt-2 text-sm text-faint">
          The crew is starting. Tool receipts will appear here as checks run.
        </p>
      ) : (
        <ul className="mt-2 space-y-1 font-mono text-[13px] leading-[1.5]">
          {rows.map((event, i) => (
            <li key={i} className="anim-row break-words">
              <span aria-hidden="true" className="receipt-dot" />
              {event.type === 'note' ? (
                <span className="text-gold">{event.text}</span>
              ) : event.type === 'tool_call' ? (
                <span className="text-muted">
                  <span className="text-cyan">{event.tool}</span>(
                  {Object.values(event.args ?? {})
                    .map((v) => JSON.stringify(v))
                    .join(', ')}
                  ) …
                </span>
              ) : (
                <span className="text-ink">
                  <span className="text-cyan">{event.tool}</span> →{' '}
                  {resultSummary(event)}
                  {event.duration_ms !== null &&
                  event.duration_ms !== undefined ? (
                    <span className="tnum text-faint">
                      {' '}
                      · {(event.duration_ms / 1000).toFixed(1)}s
                    </span>
                  ) : null}
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
