import { useState } from 'react'
import { EXAMPLES } from '../lib/copy'

interface Props {
  initialValue: string
  onSubmit: (input: string) => void
  onValueChange: (value: string) => void
}

export function PastePanel({ initialValue, onSubmit, onValueChange }: Props) {
  const [value, setValue] = useState(initialValue)
  const empty = value.trim().length === 0

  const update = (next: string) => {
    setValue(next)
    onValueChange(next)
  }

  return (
    <section aria-labelledby="paste-heading">
      <h1
        id="paste-heading"
        className="font-display text-[30px] leading-[1.1] font-bold tracking-tight sm:text-[52px] sm:leading-[1.08]"
      >
        Is this investment real?
        <span className="headline-glow font-serif-display block text-[1.12em] text-gold">Check before money moves.</span>
      </h1>
      <p className="mt-3 max-w-[65ch] text-muted">
        Paste the pitch before money moves. A three-agent crew extracts the
        claims, checks them against live records, and returns a verdict
        with quoted evidence.
      </p>

      <div
        aria-hidden="true"
        className="glow-panel mt-6 flex items-center justify-between gap-4 rounded-[14px] px-5 py-4"
        style={{
          backgroundImage:
            'radial-gradient(circle, #26304a 1px, transparent 1px)',
          backgroundSize: '8px 8px',
        }}
      >
        <p className="font-mono text-[11px] font-medium tracking-[0.14em] text-gold uppercase sm:text-xs sm:whitespace-nowrap">
          The verdict is the interface
        </p>
        <svg
          viewBox="0 0 48 56"
          className="shield-pulse h-12 w-10 shrink-0"
          role="img"
          aria-label="Shield"
        >
          <defs>
            <pattern
              id="shield-dots"
              width="5"
              height="5"
              patternUnits="userSpaceOnUse"
            >
              <circle cx="2" cy="2" r="1.6" fill="#e3a72f" />
            </pattern>
          </defs>
          <path
            d="M24 2 L44 9 V26 C44 40 36 49 24 54 C12 49 4 40 4 26 V9 Z"
            fill="url(#shield-dots)"
          />
          <path
            d="M16 27 L22 33 L33 20"
            fill="none"
            stroke="#06080f"
            strokeWidth="4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
        <p className="hidden text-sm whitespace-nowrap text-muted xl:block">
          Case-board dark · Fire Exit model
        </p>
      </div>

      <label
        htmlFor="pitch-input"
        className="mt-8 block text-sm font-semibold"
      >
        Paste the pitch, adviser message, or platform URL
      </label>
      <textarea
        id="pitch-input"
        value={value}
        onChange={(e) => update(e.target.value)}
        onKeyDown={(e) => {
          if ((e.metaKey || e.ctrlKey) && e.key === 'Enter' && !empty) {
            onSubmit(value)
          }
        }}
        rows={8}
        placeholder="e.g. Guaranteed 3% daily returns, deposit USDT to our wallet…"
        className="focus-glow mt-2 min-h-[200px] w-full rounded-[14px] border border-line-strong bg-panel/90 p-4 text-base text-ink placeholder:text-faint"
      />
      <p className="mt-2 text-sm text-faint">
        {empty
          ? 'Paste an offer above to run the check. '
          : 'Cmd+Enter to check. '}
        Nothing you paste is stored after the session.
      </p>

      <button
        type="button"
        disabled={empty}
        onClick={() => onSubmit(value)}
        className="cta-sheen cta-vibrant mt-4 h-[60px] w-full rounded-[12px] text-lg font-bold text-paper transition disabled:cursor-not-allowed disabled:opacity-50 disabled:shadow-none"
      >
        Check this investment
      </button>

      <p className="mt-6 text-xs font-semibold tracking-[0.08em] text-muted uppercase">
        Try an example
      </p>
      <div className="mt-2 flex flex-wrap gap-2">
        {EXAMPLES.map((example) => (
          <button
            key={example.label}
            type="button"
            onClick={() => {
              update(example.text)
              onSubmit(example.text)
            }}
            className="chip-glow min-h-11 rounded-full border border-line-strong bg-surface/70 px-4 py-2 text-sm text-ink backdrop-blur transition-colors hover:border-gold hover:bg-raised"
          >
            {example.label}
          </button>
        ))}
      </div>
    </section>
  )
}
