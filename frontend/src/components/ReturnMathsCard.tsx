import type { ReturnMaths } from '../lib/types'

/** Return-maths reality check: the pitch's own claimed rate,
 * compounded. Rendered only when a rate was actually claimed. */
export function ReturnMathsCard({ maths }: { maths: ReturnMaths }) {
  if (maths.status !== 'computed') return null
  return (
    <section
      aria-label="Return maths reality check"
      className="anim-rise glow-panel relative mt-6 overflow-hidden rounded-[14px] p-5"
    >
      <div className="border-l-4 border-l-gold pl-4">
        <p className="font-mono text-xs tracking-[0.18em] text-gold uppercase">
          The maths on their own claim
        </p>
        <p className="tnum mt-2 font-display text-[clamp(1.5rem,4vw,2.25rem)] leading-[1.15] font-bold break-words">
          $1,000 at {maths.claimed_rate_pct}% {maths.period} →{' '}
          <span className="text-verdict-red">{maths.after_1y_display}</span>{' '}
          in one year
        </p>
        <blockquote className="mt-3 font-mono text-sm leading-[1.5] break-words">
          &ldquo;{maths.quote}&rdquo;
        </blockquote>
        <p className="mt-3 max-w-[65ch] text-muted">{maths.detail}</p>
        <p className="tnum mt-2 font-mono text-[13px] break-words text-faint">
          {maths.formula} = {maths.multiple_1y_display} your money
          {maths.derived_from
            ? ` · rate derived from their "${maths.derived_from}" claim`
            : ''}
        </p>
      </div>
    </section>
  )
}
