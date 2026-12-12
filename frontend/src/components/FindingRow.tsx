import { EVIDENCE_STRENGTH, WHY_IT_MATTERS } from '../lib/copy'
import type { Flag } from '../lib/types'

interface Props {
  flag: Flag
  index: number
  highlighted: boolean
  pitchOpen: boolean
  onTogglePitch: (flag: Flag) => void
}

export function FindingRow({
  flag,
  index,
  highlighted,
  pitchOpen,
  onTogglePitch,
}: Props) {
  const high = flag.severity === 'high'
  return (
    <article
      id={`finding-${flag.id}`}
      className={`anim-rise glow-panel relative overflow-hidden rounded-[14px] p-5 ${
        highlighted ? 'pulse-glow' : ''
      }`}
      style={{ animationDelay: `${index * 120}ms` }}
    >
      <span
        aria-hidden="true"
        className="pointer-events-none absolute -top-3 right-3 font-display text-[72px] leading-none font-bold text-ink/5 select-none"
      >
        {flag.id}
      </span>
      <div
        className={`relative border-l-4 pl-4 ${high ? 'spine-glow-red border-l-verdict-red' : 'spine-glow-amber border-l-verdict-amber'}`}
      >
        <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <span className="tnum font-mono text-sm text-faint">{flag.id}</span>
          <h3 className="text-base font-semibold">
            {flag.rule} · {flag.name}
          </h3>
          <span
            className={`text-xs font-semibold tracking-[0.08em] uppercase ${
              high ? 'text-verdict-red' : 'text-verdict-amber'
            }`}
          >
            {high ? 'High severity' : 'Medium severity'}
          </span>
          <span className="text-xs tracking-[0.08em] text-faint uppercase">
            {EVIDENCE_STRENGTH[flag.rule] ?? 'Evidence'}
          </span>
        </div>

        <blockquote className="mt-3 font-mono text-sm leading-[1.5] text-ink">
          &ldquo;{flag.quote}&rdquo;
        </blockquote>

        <p className="mt-3 max-w-[65ch] text-muted">
          {WHY_IT_MATTERS[flag.rule]}
        </p>
        <p className="mt-2 text-sm text-faint">Source: {flag.source}</p>

        <button
          type="button"
          aria-pressed={pitchOpen}
          onClick={() => onTogglePitch(flag)}
          className="mt-3 min-h-11 rounded-[10px] border border-line-strong px-4 py-2 text-sm font-medium transition-colors hover:bg-raised"
        >
          {pitchOpen ? 'Hide in pitch' : 'Show in pitch'}
        </button>
      </div>
    </article>
  )
}
