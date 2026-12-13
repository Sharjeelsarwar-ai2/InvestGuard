import { useState } from 'react'
import {
  buildReceipt,
  buildReportSummary,
  routedRegulators,
} from '../lib/receipt'
import type { Payload } from '../lib/types'

async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    return false
  }
}

function CopyButton({
  label,
  text,
}: {
  label: string
  text: string
}) {
  const [state, setState] = useState<'idle' | 'copied' | 'failed'>('idle')
  return (
    <button
      type="button"
      onClick={async () => {
        setState((await copyText(text)) ? 'copied' : 'failed')
        window.setTimeout(() => setState('idle'), 2500)
      }}
      className="min-h-11 rounded-[10px] border border-line-strong px-4 py-2 text-sm font-medium transition-colors hover:bg-raised"
    >
      {state === 'copied'
        ? 'Copied'
        : state === 'failed'
          ? 'Copy failed — select the text manually'
          : label}
    </button>
  )
}

/** Verdict receipt (copy / print-PDF) + report-to-regulator routing.
 * No regulator form accepts prefill: the copyable summary beside the
 * official link is the honest feature. InvestGuard never submits. */
export function ReceiptPanel({
  payload,
  pitch,
}: {
  payload: Payload
  pitch: string
}) {
  const receipt = buildReceipt(payload)
  const summary = buildReportSummary(payload)
  const regulators = routedRegulators(payload, pitch)
  const showRegulators = payload.verdict !== 'SAFE'

  return (
    <section aria-label="Receipt and reporting" className="mt-12">
      <p className="font-mono text-xs tracking-[0.18em] text-gold uppercase">
        03 · Receipt &amp; reporting
      </p>
      <h2 className="mt-1 font-display text-[28px] leading-[1.15] font-bold">
        Take the receipt with you
      </h2>
      <p className="mt-2 max-w-[65ch] text-muted">
        Copy the verdict receipt to forward to family, or print it as a
        PDF. It names every flag, every check, and everything that
        could not be checked.
      </p>

      <div className="glow-panel mt-4 rounded-[14px] p-5">
        <pre className="max-h-80 overflow-auto rounded-[10px] bg-panel p-4 font-mono text-[13px] leading-[1.6] break-words whitespace-pre-wrap">
          {receipt}
        </pre>
        <div className="mt-4 flex flex-wrap gap-3">
          <CopyButton label="Copy receipt" text={receipt} />
          <button
            type="button"
            onClick={() => window.print()}
            className="min-h-11 rounded-[10px] bg-gold px-4 py-2 text-sm font-semibold text-[#06080f] transition-colors hover:bg-[#f0b73f]"
          >
            Print / save as PDF
          </button>
        </div>
      </div>

      {showRegulators && (
        <>
          <h3 className="mt-8 font-display text-xl font-bold">
            Report it — official routes
          </h3>
          <p className="mt-2 max-w-[65ch] text-muted">
            Ordered for this offer. No regulator form accepts prefilled
            text, so copy the summary and paste it into the form.
            InvestGuard never submits anything for you.
          </p>
          <div className="mt-4">
            <CopyButton label="Copy report summary" text={summary} />
          </div>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            {regulators.map((reg, i) => (
              <article
                key={reg.id}
                className="glow-panel rounded-[14px] p-5"
              >
                {i === 0 && (
                  <span className="mb-2 inline-block rounded-full border border-gold px-3 py-1 text-xs font-semibold tracking-[0.08em] text-gold uppercase">
                    Start here for this offer
                  </span>
                )}
                <h4 className="font-display text-base font-bold">
                  {reg.name}
                </h4>
                <p className="mt-2 text-sm text-muted">{reg.who}</p>
                <p className="mt-2 text-sm text-faint">{reg.after}</p>
                <a
                  href={reg.url}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-3 inline-flex min-h-11 items-center rounded-[10px] border border-line-strong px-4 py-2 text-sm font-medium transition-colors hover:bg-raised"
                >
                  Open official report page
                </a>
              </article>
            ))}
          </div>
        </>
      )}
    </section>
  )
}
