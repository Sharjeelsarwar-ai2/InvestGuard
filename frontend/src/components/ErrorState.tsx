import type { CheckError } from '../hooks/useCheck'

export function ErrorState({ error }: { error: CheckError }) {
  return (
    <div
      role="alert"
      className="mb-6 rounded-[14px] border border-gold bg-surface p-5"
    >
      <p className="font-semibold">
        {error.kind === 'not_an_offer'
          ? 'Nothing to verify'
          : error.kind === 'rate_limited'
            ? 'Rate limit reached'
            : error.kind === 'timeout'
              ? 'Check timed out'
              : error.kind === 'cancelled'
                ? 'Cancelled'
                : 'Check failed'}
      </p>
      <p className="mt-1 max-w-[65ch] text-muted">{error.message}</p>
    </div>
  )
}
