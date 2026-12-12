import { useEffect, useState } from 'react'
import type { TraceEvent } from '../lib/types'

const AGENTS = [
  { name: 'Extractor', job: 'Extracts the claims' },
  { name: 'Verifier', job: 'Checks records, runs rules' },
  { name: 'Drafter', job: 'Writes drafts for approval' },
]

function agentState(events: TraceEvent[], name: string) {
  const started = events.find(
    (e) => e.type === 'agent_start' && e.agent === name,
  )
  const finished = events.find(
    (e) => e.type === 'agent_text' && e.agent === name,
  )
  return { started, finished }
}

export function AgentPipeline({
  events,
  startedAt,
}: {
  events: TraceEvent[]
  startedAt: number | null
}) {
  const [now, setNow] = useState(Date.now())
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 250)
    return () => clearInterval(id)
  }, [])
  const elapsed = startedAt ? ((now - startedAt) / 1000).toFixed(1) : '0.0'

  return (
    <section aria-labelledby="pipeline-heading">
      <div className="flex flex-wrap items-baseline gap-x-4">
        <h2
          id="pipeline-heading"
          tabIndex={-1}
          className="font-display text-[25px] leading-[1.15] font-bold"
        >
          Live examination
        </h2>
        <p className="tnum text-sm text-muted" aria-live="off">
          {elapsed}s elapsed
        </p>
      </div>
      <ol className="mt-4 grid gap-3 sm:grid-cols-3">
        {AGENTS.map((agent, i) => {
          const { started, finished } = agentState(events, agent.name)
          // Optimistic: before the first SSE event lands, the Extractor
          // is already running server-side; don't show a dead pipeline.
          const optimistic = events.length === 0 && i === 0
          const state = finished
            ? 'Done'
            : started || optimistic
              ? 'Running'
              : 'Waiting'
          const duration =
            started && finished
              ? `${(finished.t - started.t).toFixed(1)}s`
              : null
          return (
            <li
              key={agent.name}
              className={`glow-panel rounded-[14px] p-4 ${
                state === 'Running' ? 'scan-card pulse-glow' : ''
              }`}
            >
              <p className="font-display text-base font-bold">{agent.name}</p>
              <p className="text-sm text-muted">{agent.job}</p>
              <p
                className={`tnum mt-2 text-sm font-semibold ${
                  state === 'Done'
                    ? 'text-verdict-green'
                    : state === 'Running'
                      ? 'text-gold'
                      : 'text-faint'
                }`}
              >
                {state}
                {duration ? ` · ${duration}` : ''}
              </p>
            </li>
          )
        })}
      </ol>
    </section>
  )
}
