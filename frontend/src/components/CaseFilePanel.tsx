import type { TraceEvent } from '../lib/types'

const TIERS = [
  {
    word: 'SAFE',
    color: 'text-verdict-green',
    definition: 'No flags, and live checks confirm a real footprint.',
  },
  {
    word: 'CAUTION',
    color: 'text-verdict-amber',
    definition: 'Couldn\u2019t fully verify. Ask the named questions first.',
  },
  {
    word: 'DO NOT INVEST',
    color: 'text-verdict-red',
    definition: 'High-severity flags fired. Do not send money.',
  },
]

const CHECKS_PROMISED = [
  'Rules R1–R9 on the pitch\u2019s own words',
  'SEC registry (EDGAR) lookup',
  'Domain age (RDAP)',
  'Web search for complaints and warnings',
]

function toolState(
  events: TraceEvent[],
  tool: string,
): 'done' | 'running' | 'waiting' {
  if (events.some((e) => e.type === 'tool_result' && e.tool === tool))
    return 'done'
  if (events.some((e) => e.type === 'tool_call' && e.tool === tool))
    return 'running'
  return 'waiting'
}

export function CaseFilePanel({
  mode,
  events = [],
}: {
  mode: 'empty' | 'assembling'
  events?: TraceEvent[]
}) {
  return (
    <aside
      aria-label="Your case file"
      className="glow-panel hud-corners rounded-[14px] p-5"
    >
      <h2 className="text-xs font-semibold tracking-[0.08em] text-muted uppercase">
        Your case file
      </h2>

      {mode === 'empty' ? (
        <>
          <ul className="mt-4 space-y-2">
            {TIERS.map((tier) => (
              <li
                key={tier.word}
                className={`rounded-[10px] border border-line bg-panel/70 py-2.5 pr-3 pl-4 ${
                  tier.word === 'SAFE'
                    ? 'spine-glow-green border-l-4 border-l-verdict-green'
                    : tier.word === 'CAUTION'
                      ? 'spine-glow-amber border-l-4 border-l-verdict-amber'
                      : 'spine-glow-red border-l-4 border-l-verdict-red'
                }`}
              >
                <span
                  className={`font-display text-base font-bold ${tier.color}`}
                >
                  {tier.word}
                </span>
                <span className="text-muted"> — {tier.definition}</span>
              </li>
            ))}
          </ul>

          <div className="mt-6 rounded-[10px] border border-line bg-panel p-4 opacity-80">
            <p className="text-xs font-semibold tracking-[0.08em] text-faint uppercase">
              Example shape
            </p>
            <p className="mt-2 font-display text-2xl font-bold text-verdict-red/85">
              DO NOT INVEST
            </p>
            <p className="tnum text-sm text-muted">5 red flags</p>
            <p className="mt-2 font-mono text-sm text-muted">
              &ldquo;guaranteed 3% daily returns, completely
              risk-free&rdquo;
            </p>
          </div>

          <h3 className="mt-6 text-xs font-semibold tracking-[0.08em] text-muted uppercase">
            What will be checked
          </h3>
          <ul className="mt-2 space-y-1 text-sm text-muted">
            {CHECKS_PROMISED.map((check) => (
              <li key={check}>{check}</li>
            ))}
          </ul>
          <p className="mt-4 text-sm text-faint">
            Rules decide. The model only extracts and drafts.
          </p>
        </>
      ) : (
        <>
          <p className="mt-3 text-sm text-muted">
            The case file is assembling. Slots fill only with real values.
          </p>
          <ul className="mt-4 space-y-2 text-sm">
            {[
              ['Extractor', 'Extractor'],
              ['check_edgar', 'SEC registry (EDGAR)'],
              ['check_domain_age', 'Domain age (RDAP)'],
              ['run_rules', 'Rules R1–R9'],
              ['search_web', 'Web search'],
              ['Drafter', 'Drafts for your signature'],
            ].map(([key, label]) => {
              const state =
                key === 'Extractor' || key === 'Drafter'
                  ? events.some(
                      (e) => e.type === 'agent_text' && e.agent === key,
                    )
                    ? 'done'
                    : events.some(
                          (e) => e.type === 'agent_start' && e.agent === key,
                        )
                      ? 'running'
                      : 'waiting'
                  : toolState(events, key)
              return (
                <li key={key} className="flex items-center gap-2">
                  <span
                    aria-hidden="true"
                    className={
                      state === 'done'
                        ? 'text-verdict-green'
                        : state === 'running'
                          ? 'text-gold'
                          : 'text-faint'
                    }
                  >
                    {state === 'done' ? '✓' : state === 'running' ? '●' : '○'}
                  </span>
                  <span
                    className={
                      state === 'waiting' ? 'text-faint' : 'text-ink'
                    }
                  >
                    {label}
                  </span>
                  <span className="ml-auto text-xs text-faint">
                    {state === 'done'
                      ? 'done'
                      : state === 'running'
                        ? 'checking…'
                        : 'waiting'}
                  </span>
                </li>
              )
            })}
          </ul>
        </>
      )}
    </aside>
  )
}
