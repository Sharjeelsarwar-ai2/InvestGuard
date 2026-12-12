import type { CheckRow, Flag, Payload, TraceEvent, Verdict } from './types'

export const EXAMPLES: { label: string; text: string }[] = [
  {
    label: 'WhatsApp "guaranteed 3% daily"',
    text: 'Assalam o alaikum brother, I am Ahmed from NovaYield Capital. Our VIP crypto platform gives guaranteed 3% daily returns, completely risk-free. We are fully registered - I can send you our SEC registration certificate as proof. Just deposit USDT to our wallet address and profits start tomorrow. Slots are limited, deposit now to lock your place. Details at novayield-vip.com - message me here on WhatsApp only, do not tell anyone about this opportunity.',
  },
  {
    label: 'Registered fund page',
    text: 'The Vanguard Total Stock Market Index Fund seeks to track the performance of a benchmark index that measures the investment return of the overall stock market. The fund invests in stocks across all market capitalisations. Past performance is not a guarantee of future results; investing involves risk, including possible loss of principal. The prospectus, available at vanguard.com, contains investment objectives, risks, charges and expenses. Vanguard, 100 Vanguard Boulevard, Malvern, PA.',
  },
  {
    label: 'Thin-evidence pitch',
    text: 'Hi, I am Sara from BrightPath Investments. We help clients grow their savings with managed portfolios starting at $500. Returns depend on the market and are not guaranteed. Email me if you would like to learn more about how it works.',
  },
]

export const WHY_IT_MATTERS: Record<string, string> = {
  R1: 'No legitimate investment guarantees fixed high returns. 3% daily compounds to roughly 49,000% a year — a number no real strategy sustains. Guaranteed returns are the single most common marker in the SEC\u2019s fake-adviser cases.',
  R2: 'A real adviser or fund leaves a paper trail in SEC filings. No match does not prove fraud on its own, but it removes the easiest way to confirm the firm exists.',
  R3: 'Fraud platforms are usually disposable: registered days before the pitch, abandoned after the money lands. A domain younger than 90 days has no track record to check.',
  R4: 'The SEC does not issue "registration certificates", and a Form D filing is a notice, not an approval. Paperwork presented as proof of legitimacy is itself a warning sign.',
  R5: 'Money sent to a crypto wallet cannot be reversed or recovered through a bank. Regulated firms take payment into accounts in the client\u2019s own name.',
  R6: 'WhatsApp or Telegram-only contact, with no company domain or address, means there is nobody to hold accountable when the chat goes silent.',
  R7: 'Urgency and secrecy are pressure tools: they stop you checking, asking family, or sleeping on it. A real offer survives a day of questions.',
}

export const EVIDENCE_STRENGTH: Record<string, string> = {
  R1: "Pitch's own words",
  R2: 'Live check',
  R3: 'Live check',
  R4: "Pitch's own words",
  R5: "Pitch's own words",
  R6: "Pitch's own words",
  R7: "Pitch's own words",
}

export function verdictWord(verdict: Verdict): string {
  return verdict === 'DO_NOT_INVEST' ? 'DO NOT INVEST' : verdict
}

export function plainLine(payload: Payload): string {
  const { verdict, flags, unchecked } = payload
  if (verdict === 'DO_NOT_INVEST') {
    const high = flags.filter((f) => f.severity === 'high')
    const lead = high[0] ?? flags[0]
    return lead
      ? `Do not send money. The strongest signal: ${lead.name.toLowerCase()}.`
      : 'Do not send money based on this offer.'
  }
  if (verdict === 'CAUTION') {
    if (flags.length > 0) {
      return `Couldn\u2019t fully verify this offer — ask for the registration number and legal entity before sending anything.`
    }
    return `Couldn\u2019t verify everything (${unchecked.length} check${unchecked.length === 1 ? '' : 's'} could not run) — ask for the registration number before sending anything.`
  }
  return 'No flags found, and the checks that ran came back clean — based on what could be checked. This is not investment advice.'
}

export function conclusion(payload: Payload): string {
  const name =
    payload.extracted?.platform_name ??
    payload.extracted?.advisor_name ??
    'This offer'
  const n = payload.flags.length
  if (payload.verdict === 'DO_NOT_INVEST') {
    return `${name} raised ${n} flag${n === 1 ? '' : 's'} under rules R1–R7. Each finding below quotes the exact line or live check it fired on. The drafts at the end are ready for your signature — nothing is sent without you.`
  }
  if (payload.verdict === 'CAUTION') {
    return `${name} did not clear verification. ${n > 0 ? `${n} flag${n === 1 ? '' : 's'} fired; ` : ''}the evidence below names exactly what is missing. Ask the questions in the verification draft before any money moves.`
  }
  return `${name} passed the checks that ran: no guaranteed-return claims, no pressure language, and live checks found what a real firm should have. Keep the usual caution — a clean check is not a guarantee.`
}

interface ToolResult {
  found?: boolean | null
  age_days?: number | null
  registered?: string | null
  detail?: string
  source?: string | null
  results?: unknown[]
}

function toolResult(trace: TraceEvent[], tool: string): ToolResult | null {
  const event = [...trace]
    .reverse()
    .find((e) => e.type === 'tool_result' && e.tool === tool)
  return (event?.result as ToolResult) ?? null
}

export function domainAgeDays(payload: Payload): number | null {
  const result = toolResult(payload.trace, 'check_domain_age')
  return result?.age_days ?? null
}

export function formatDomainAge(days: number | null): string {
  if (days === null) return 'couldn\u2019t check'
  if (days < 90) return `${days} days`
  const years = Math.floor(days / 365)
  return years >= 1 ? `${years} yr${years === 1 ? '' : 's'}` : `${days} days`
}

export function checkRows(payload: Payload): CheckRow[] {
  const rows: CheckRow[] = []
  const edgar = toolResult(payload.trace, 'check_edgar')
  if (edgar) {
    rows.push({
      name: 'SEC registry (EDGAR)',
      result:
        edgar.found === true
          ? 'match found'
          : edgar.found === false
            ? 'no match found'
            : 'couldn\u2019t check',
      state:
        edgar.found === true ? 'ok' : edgar.found === false ? 'flag' : 'unchecked',
    })
  }
  const domain = toolResult(payload.trace, 'check_domain_age')
  if (domain) {
    rows.push({
      name: 'Domain age (RDAP)',
      result:
        domain.age_days !== null && domain.age_days !== undefined
          ? formatDomainAge(domain.age_days)
          : 'couldn\u2019t check',
      state:
        domain.age_days === null || domain.age_days === undefined
          ? 'unchecked'
          : domain.age_days < 90
            ? 'flag'
            : 'ok',
    })
  }
  const search = toolResult(payload.trace, 'search_web')
  if (search) {
    const count = search.results?.length ?? 0
    rows.push({
      name: 'Web search',
      result:
        count > 0
          ? `${count} result${count === 1 ? '' : 's'}${search.source === 'tavily' ? ' (Tavily)' : ''}`
          : search.source
            ? 'nothing found'
            : 'couldn\u2019t check',
      state: count > 0 ? 'ok' : search.source ? 'ok' : 'unchecked',
    })
  }
  rows.push({
    name: 'Rules R1–R7',
    result: `${payload.flags.length} flag${payload.flags.length === 1 ? '' : 's'}`,
    state: payload.flags.length > 0 ? 'flag' : 'ok',
  })
  return rows
}

export function checksRun(payload: Payload): number {
  return payload.trace.filter((e) => e.type === 'tool_result').length
}

export function couldNotCheck(payload: Payload): number {
  return checkRows(payload).filter((r) => r.state === 'unchecked').length
}

export function sortFlags(flags: Flag[]): Flag[] {
  return [...flags].sort((a, b) => {
    if (a.severity !== b.severity) return a.severity === 'high' ? -1 : 1
    return a.rule.localeCompare(b.rule)
  })
}
