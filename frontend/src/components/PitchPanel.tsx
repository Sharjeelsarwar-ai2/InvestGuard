interface Props {
  pitch: string
  highlight: string | null
  open: boolean
  onToggle: () => void
}

export function PitchPanel({ pitch, highlight, open, onToggle }: Props) {
  const at = highlight ? pitch.indexOf(highlight) : -1
  return (
    <section aria-label="Your pasted pitch" className="mt-6">
      <button
        type="button"
        aria-expanded={open}
        onClick={onToggle}
        className="min-h-11 text-sm font-semibold text-muted underline-offset-4 hover:underline"
      >
        {open ? 'Hide your pasted pitch' : 'Show your pasted pitch'}
      </button>
      {open && (
        <div className="mt-2 rounded-[14px] bg-panel p-5">
          <p className="font-mono text-sm leading-[1.6] whitespace-pre-wrap">
            {at === -1 || !highlight ? (
              pitch
            ) : (
              <>
                {pitch.slice(0, at)}
                <mark className="bg-gold/25 text-ink underline decoration-gold decoration-2 underline-offset-4">
                  {pitch.slice(at, at + highlight.length)}
                </mark>
                {pitch.slice(at + highlight.length)}
              </>
            )}
          </p>
          {highlight && at === -1 && (
            <p className="mt-3 text-sm text-faint">
              This finding came from a live check, so there is no matching
              line in your paste — the quote above the finding is the
              receipt.
            </p>
          )}
        </div>
      )}
    </section>
  )
}
