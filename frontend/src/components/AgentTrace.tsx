import { useState } from 'react'
import type { TraceEvent } from '../lib/types'

export function AgentTrace({ events }: { events: TraceEvent[] }) {
  const [open, setOpen] = useState(
    () => typeof window !== 'undefined' && window.innerWidth >= 1024,
  )
  const agents = ['Extractor', 'Verifier', 'Drafter'].filter((name) =>
    events.some((e) => e.type === 'agent_start' && e.agent === name),
  )
  const tools = events.filter((e) => e.type === 'tool_result').length
  const first = events[0]?.t
  const last = events[events.length - 1]?.t
  const total =
    first !== undefined && last !== undefined
      ? `${(last - first).toFixed(1)}s`
      : ''

  return (
    <section aria-label="Agent trace" className="mt-8">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="min-h-11 text-left text-sm font-semibold text-muted underline-offset-4 hover:underline"
      >
        Agent trace — {agents.join(' ✓ ')}
        {agents.length > 0 ? ' ✓' : ''} · {tools} tool
        {tools === 1 ? '' : 's'} · {total} {open ? '(hide)' : '(show)'}
      </button>
      {open && (
        <ul className="mt-2 space-y-1 rounded-[14px] border border-line bg-surface p-4 font-mono text-[13px] leading-[1.5]">
          {events
            .filter((e) => e.type !== 'payload')
            .map((event, i) => (
              <li key={i} className="break-words">
                <span className="text-faint">{event.agent}</span>{' '}
                {event.type === 'agent_start' && (
                  <span className="text-muted">started</span>
                )}
                {event.type === 'tool_call' && (
                  <span className="text-muted">
                    → <span className="text-cyan">{event.tool}</span>(
                    {Object.values(event.args ?? {})
                      .map((v) => JSON.stringify(v))
                      .join(', ')}
                    )
                  </span>
                )}
                {event.type === 'tool_result' && (
                  <span>
                    ← <span className="text-cyan">{event.tool}</span>{' '}
                    {typeof event.result === 'object' &&
                    event.result !== null &&
                    'detail' in event.result
                      ? String(
                          (event.result as { detail?: string }).detail ?? '',
                        )
                      : ''}
                    {event.duration_ms !== null &&
                    event.duration_ms !== undefined ? (
                      <span className="tnum text-faint">
                        {' '}
                        · {(event.duration_ms / 1000).toFixed(1)}s
                      </span>
                    ) : null}
                  </span>
                )}
                {event.type === 'agent_text' && (
                  <span className="text-muted">
                    reported ({(event.text ?? '').length} chars)
                  </span>
                )}
                {event.type === 'note' && (
                  <span className="text-gold">{event.text}</span>
                )}
                {event.type === 'result' && (
                  <span className="text-muted">
                    verdict ready{event.verdict ? `: ${event.verdict}` : ''}
                  </span>
                )}
              </li>
            ))}
        </ul>
      )}
    </section>
  )
}
