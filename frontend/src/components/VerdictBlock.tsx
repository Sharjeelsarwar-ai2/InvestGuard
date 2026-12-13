import {
  checksRun,
  conclusion,
  couldNotCheck,
  domainAgeDays,
  formatDomainAge,
  plainLine,
  sortFlags,
  verdictWord,
} from '../lib/copy'
import type { Payload } from '../lib/types'

const VERDICT_STYLE = {
  SAFE: {
    text: 'text-verdict-green verdict-glow-green',
    edge: 'border-l-verdict-green verdict-halo-green',
  },
  CAUTION: {
    text: 'text-verdict-amber verdict-glow-amber',
    edge: 'border-l-verdict-amber verdict-halo-amber',
  },
  DO_NOT_INVEST: {
    text: 'text-verdict-red verdict-glow-red',
    edge: 'border-l-verdict-red verdict-halo-red',
  },
} as const

export function VerdictBlock({
  payload,
  onChipSelect,
}: {
  payload: Payload
  onChipSelect: (flagId: string) => void
}) {
  const verdict = payload.verdict!
  const style = VERDICT_STYLE[verdict]
  const flags = sortFlags(payload.flags)
  const checkedAt = new Date().toLocaleString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })

  const numbers: { label: string; value: string; muted?: boolean }[] = [
    { label: 'Flags fired', value: String(payload.flags.length) },
    { label: 'Checks run', value: String(checksRun(payload)) },
    {
      label: 'Couldn\u2019t check',
      value: String(couldNotCheck(payload)),
      muted: true,
    },
    { label: 'Domain age', value: formatDomainAge(domainAgeDays(payload)) },
  ]

  return (
    <section
      aria-labelledby="verdict-heading"
      className={`anim-verdict hud-corners rounded-[18px] border border-line border-l-4 bg-surface/95 p-6 sm:p-8 ${style.edge}`}
    >
      <div className="grid gap-8 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <h2
            id="verdict-heading"
            tabIndex={-1}
            className={`font-display text-[clamp(2.5rem,7vw,5rem)] leading-none font-bold tracking-tight ${style.text}`}
          >
            {verdictWord(verdict)}
          </h2>
          <div
            aria-hidden="true"
            className={`verdict-beam mt-4 max-w-md ${
              verdict === 'DO_NOT_INVEST'
                ? 'beam-red'
                : verdict === 'CAUTION'
                  ? 'beam-amber'
                  : 'beam-green'
            }`}
          />
          <p className="tnum mt-3 text-lg font-semibold">
            {payload.flags.length}{' '}
            {payload.flags.length === 1 ? 'flag' : 'flags'}
            {payload.flags.some((f) => f.severity === 'high')
              ? ` · ${payload.flags.filter((f) => f.severity === 'high').length} high severity`
              : ''}
          </p>
          <p className="mt-2 max-w-[65ch] text-xl leading-[1.4]">
            {plainLine(payload)}
          </p>
          <p className="mt-3 max-w-[65ch] text-muted">
            {conclusion(payload)}
          </p>
          {flags.length > 0 && (
            <div className="mt-4 flex flex-wrap gap-2">
              {flags.map((flag) => (
                <button
                  key={flag.id}
                  type="button"
                  onClick={() => onChipSelect(flag.id)}
                  className="min-h-11 rounded-full border border-gold px-3 py-1 font-mono text-[13px] text-gold transition-colors hover:bg-raised"
                >
                  {flag.rule} {flag.name}
                </button>
              ))}
            </div>
          )}
          {payload.degraded && (
            <p className="mt-4 rounded-[10px] border border-line bg-panel p-3 text-sm text-muted">
              AI extraction was rate-limited, so this verdict comes
              from the deterministic rules engine and live checks
              directly — not the full AI review. The trace below
              says exactly what happened. Wait about a minute and
              run it again for the complete check.
            </p>
          )}
        </div>

        <div className="lg:col-span-5">
          <div className="rounded-[14px] bg-panel p-5">
            <dl className="grid grid-cols-2 gap-4">
              {numbers.map((n) => (
                <div key={n.label}>
                  <dt className="text-xs font-semibold tracking-[0.08em] text-muted uppercase">
                    {n.label}
                  </dt>
                  <dd
                    className={`tnum number-glow font-display leading-[1.15] font-bold ${
                      n.value.length > 6 ? 'text-xl' : 'text-[38px]'
                    } ${n.muted ? 'text-muted' : 'text-ink'}`}
                  >
                    {n.value}
                  </dd>
                </div>
              ))}
            </dl>
            <p className="tnum mt-4 font-mono text-[13px] text-muted">
              Checked {checkedAt}
              <br />
              Rules R1–R9 · EDGAR · RDAP · OFAC · Wayback · Safe Browsing
            </p>
            <p className="mt-3 text-sm text-muted">
              Rules decide. The model only extracts and drafts.
            </p>
          </div>
        </div>
      </div>
    </section>
  )
}
