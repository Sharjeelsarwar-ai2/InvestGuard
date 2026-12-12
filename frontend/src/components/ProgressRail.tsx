import type { Phase } from '../lib/types'

const PHASES = ['Paste', 'Verify', 'Verdict', 'Sign'] as const

export function ProgressRail({ phase }: { phase: Phase }) {
  return (
    <nav aria-label="Progress" className="lg:sticky lg:top-6">
      <ol className="rail-track grid grid-cols-4 gap-1 sm:flex sm:gap-2 lg:flex-col lg:gap-1">
        {PHASES.map((label, i) => {
          const step = (i + 1) as Phase
          const current = step === phase
          const done = step < phase
          return (
            <li
              key={label}
              aria-current={current ? 'step' : undefined}
              className={`flex items-center justify-center gap-1 rounded-lg px-1 py-2 text-[12px] sm:justify-start sm:gap-2 sm:px-3 sm:text-sm ${
                current
                  ? 'rail-current bg-surface font-semibold text-gold'
                  : done
                    ? 'text-muted'
                    : 'text-faint'
              }`}
            >
              <span
                aria-hidden="true"
                className={`tnum flex h-6 w-6 shrink-0 items-center justify-center rounded-full border text-xs ${
                  current
                    ? 'border-gold text-gold'
                    : done
                      ? 'border-line-strong text-muted'
                      : 'border-line text-faint'
                }`}
              >
                {done ? '✓' : step}
              </span>
              {label}
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
