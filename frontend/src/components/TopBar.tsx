export function TopBar({ status }: { status: string }) {
  return (
    <header className="border-b border-line bg-paper/60 shadow-[0_1px_24px_rgba(227,167,47,0.12)] backdrop-blur">
      <div className="mx-auto flex min-h-14 max-w-[1280px] flex-wrap items-center gap-x-6 gap-y-1 px-4 py-2 sm:px-6">
        <p className="brand-card hud-corners flex w-full items-center gap-3 rounded-[14px] px-4 py-3 font-display text-xl font-bold tracking-tight sm:w-auto sm:px-5 sm:text-2xl">
          <svg
            viewBox="0 0 24 24"
            className="shield-pulse h-7 w-7 shrink-0"
            role="img"
            aria-label="InvestGuard shield"
            fill="none"
            stroke="#ffd97a"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" />
            <path d="m9 12 2 2 4-4" />
          </svg>
          <span className="text-[#ffd97a] [text-shadow:0_1px_10px_rgba(0,0,0,0.65),0_0_22px_rgba(227,167,47,0.55)]">InvestGuard</span>{' '}
          <span className="hidden text-lg font-semibold text-ink sm:inline">
            — Is this investment real?
          </span>
        </p>
        <p className="ml-auto flex items-center gap-2 text-sm text-muted">
          <span
            aria-hidden="true"
            className="inline-block h-2 w-2 rounded-full bg-gold"
          />
          {status}
        </p>
      </div>
      <div aria-hidden="true" className="topbar-line" />
      <div className="mx-auto max-w-[1280px] px-4 pt-2 pb-2 sm:px-6">
        <p className="text-sm text-faint">
          Session-only · nothing you paste is stored · InvestGuard never
          sends anything
        </p>
      </div>
    </header>
  )
}
