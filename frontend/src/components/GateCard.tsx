import { useState } from 'react'
import type { Draft } from '../lib/types'

export interface Resolution {
  kind: 'approved' | 'discarded'
  at: string
  reason?: string
  edited?: boolean
}

interface Props {
  title: string
  draft: Draft
  resolution: Resolution | null
  onApprove: (editedBody: string | null) => void
  onDiscard: (reason: string) => void
}

export function GateCard({
  title,
  draft,
  resolution,
  onApprove,
  onDiscard,
}: Props) {
  const [mode, setMode] = useState<'view' | 'edit' | 'discard'>('view')
  const [body, setBody] = useState(draft.body)
  const [reason, setReason] = useState('')
  const edited = body !== draft.body

  return (
    <article className="glow-panel rounded-[14px] p-5 sm:p-6">
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="font-display text-xl font-bold">{title}</h3>
        {!resolution && (
          <span className="rounded-full border border-gold px-3 py-1 text-xs font-semibold tracking-[0.08em] text-gold uppercase">
            Needs your confirmation
          </span>
        )}
        {edited && !resolution && (
          <span className="text-xs font-semibold tracking-[0.08em] text-muted uppercase">
            Edited by you
          </span>
        )}
      </div>

      <div className="mt-4 rounded-[10px] bg-panel p-4">
        <p className="font-semibold">{draft.subject}</p>
        {mode === 'edit' ? (
          <>
            <p className="mt-2 text-sm font-semibold text-gold">
              Editing — Save keeps your version, Cancel restores the draft.
            </p>
            <textarea
              aria-label={`${title} body`}
              value={body}
              onChange={(e) => setBody(e.target.value)}
              rows={10}
              className="mt-2 w-full rounded-[10px] border border-line-strong bg-surface p-3 text-base"
            />
          </>
        ) : (
          <p className="mt-2 leading-[1.6] whitespace-pre-wrap">{body}</p>
        )}
      </div>

      <p className="mt-3 text-sm text-faint">
        Nothing is sent by InvestGuard. No decision = nothing sent.
      </p>

      {resolution ? (
        <p
          className={`mt-4 inline-block rounded-[10px] border px-4 py-2 font-semibold ${
            resolution.kind === 'approved'
              ? 'border-verdict-green text-verdict-green'
              : 'border-line-strong text-muted'
          }`}
          role="status"
        >
          {resolution.kind === 'approved'
            ? `Approved ${resolution.at} — recorded only, nothing sent${resolution.edited ? ' · edited by you' : ''}`
            : `Discarded ${resolution.at}${resolution.reason ? ` — ${resolution.reason}` : ''}`}
        </p>
      ) : mode === 'discard' ? (
        <div className="mt-4">
          <label
            htmlFor={`discard-${title}`}
            className="text-sm font-semibold"
          >
            Why are you discarding this draft?
          </label>
          <input
            id={`discard-${title}`}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="e.g. Already reported through my bank"
            className="mt-2 min-h-11 w-full rounded-[10px] border border-line-strong bg-panel px-3 py-2 text-base"
          />
          <div className="mt-3 flex flex-wrap gap-3">
            <button
              type="button"
              disabled={reason.trim().length === 0}
              onClick={() => onDiscard(reason.trim())}
              className="min-h-11 rounded-[10px] border border-line-strong px-5 py-2 font-semibold transition-colors hover:bg-raised disabled:cursor-not-allowed disabled:text-faint"
            >
              Discard draft
            </button>
            <button
              type="button"
              onClick={() => setMode('view')}
              className="min-h-11 px-3 py-2 font-medium text-muted underline-offset-4 hover:underline"
            >
              Keep it
            </button>
          </div>
        </div>
      ) : (
        <div className="mt-4 flex flex-wrap items-center gap-3">
          {mode === 'edit' ? (
            <>
              <button
                type="button"
                onClick={() => setMode('view')}
                className="min-h-12 rounded-[10px] bg-gold px-6 py-2 font-semibold text-paper transition-colors hover:bg-[#f0b73f]"
              >
                Save edit
              </button>
              <button
                type="button"
                onClick={() => {
                  setBody(draft.body)
                  setMode('view')
                }}
                className="min-h-12 rounded-[10px] border border-line-strong px-5 py-2 font-medium transition-colors hover:bg-raised"
              >
                Cancel
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                onClick={() => onApprove(edited ? body : null)}
                className="cta-sheen min-h-12 rounded-[10px] bg-gold px-6 py-2 font-semibold text-paper transition-colors hover:bg-[#f0b73f]"
              >
                Approve
              </button>
              <button
                type="button"
                onClick={() => setMode('edit')}
                className="min-h-12 rounded-[10px] border border-line-strong px-5 py-2 font-medium transition-colors hover:bg-raised"
              >
                Edit
              </button>
              <button
                type="button"
                onClick={() => setMode('discard')}
                className="ml-auto min-h-12 px-3 py-2 font-medium text-muted underline-offset-4 hover:underline"
              >
                Discard
              </button>
            </>
          )}
        </div>
      )}
    </article>
  )
}
