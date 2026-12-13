import { checkRows } from '../lib/copy'
import type { Payload } from '../lib/types'

export function HonestySection({ payload }: { payload: Payload }) {
  const unchecked = checkRows(payload).filter(
    (r) => r.state === 'unchecked',
  )
  return (
    <section aria-labelledby="honesty-heading" className="mt-8">
      <p className="font-mono text-xs tracking-[0.18em] text-gold uppercase">
        04 · Limits
      </p>
      <h2
        id="honesty-heading"
        className="mt-1 font-display text-[28px] leading-[1.15] font-bold"
      >
        Where it breaks
      </h2>
      <ul className="mt-3 max-w-[65ch] list-disc space-y-2 pl-5 text-muted">
        {unchecked.length > 0 ? (
          <li>
            Couldn&rsquo;t check:{' '}
            {unchecked.map((r) => r.name).join(', ')}. A failed check is
            never counted as a pass — it is why thin evidence lands on
            CAUTION, not SAFE.
          </li>
        ) : (
          <li>Every check that was attempted returned a result this time.</li>
        )}
        <li>
          InvestGuard reads the offer and public records. It cannot see
          private bank accounts, closed messaging groups, or whether a
          named person is who they claim to be.
        </li>
        <li>
          A clean verdict means no flags fired on what could be checked.
          It is not a guarantee, and it is not investment advice.
        </li>
      </ul>
    </section>
  )
}
