import type { Payload } from './types'
import { checkRows, sortFlags, verdictWord } from './copy'

/** Plain-text verdict receipt + regulator report summary.
 * Deterministic templates over the payload - no model text, no
 * invented facts. No regulator form accepts prefill, so the honest
 * feature is a copyable summary beside the official link. */

export function buildReceipt(payload: Payload): string {
  const name =
    payload.extracted?.platform_name ??
    payload.extracted?.advisor_name ??
    'Unnamed offer'
  const checked = payload.checked_at
    ? new Date(payload.checked_at).toLocaleString('en-GB', {
        day: 'numeric',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        timeZoneName: 'short',
      })
    : 'unknown time'
  const lines: string[] = [
    `INVESTGUARD VERDICT RECEIPT`,
    `Offer: ${name}`,
    `Verdict: ${payload.verdict ? verdictWord(payload.verdict) : '—'}`,
    `Checked: ${checked} · Rules ${payload.rules_version ?? 'R1-R9'}`,
    '',
  ]
  const flags = sortFlags(payload.flags)
  if (flags.length > 0) {
    lines.push(`FLAGS (${flags.length}):`)
    for (const f of flags) {
      lines.push(
        `- ${f.rule} ${f.name} (${f.severity} severity)`,
        `  Evidence: "${f.quote}"`,
        `  Source: ${f.source}`,
      )
    }
    lines.push('')
  } else {
    lines.push('FLAGS: none found.', '')
  }

  const maths = payload.evidence?.return_maths
  if (maths?.status === 'computed') {
    lines.push(
      'RETURN MATHS:',
      `- Claimed ${maths.claimed_rate_pct}% ${maths.period}: $1,000 ` +
        `would become ${maths.after_1y_display} in one year ` +
        `(${maths.formula}).`,
      '',
    )
  }

  lines.push('CHECKS RUN:')
  for (const row of checkRows(payload)) {
    lines.push(`- ${row.name}: ${row.result}`)
  }
  const ev = payload.evidence
  if (ev?.ofac && ev.ofac.status !== 'not_applicable') {
    lines.push(`- OFAC detail: ${ev.ofac.detail}`)
  }
  if (ev?.wayback && ev.wayback.status !== 'not_applicable') {
    lines.push(`- Wayback detail: ${ev.wayback.detail}`)
    if (ev.wayback.archive_url) {
      lines.push(`  Archive: ${ev.wayback.archive_url}`)
    }
  }
  if (ev?.safe_browsing && ev.safe_browsing.status !== 'not_applicable') {
    lines.push(`- Safe Browsing detail: ${ev.safe_browsing.detail}`)
  }
  lines.push('')

  if (payload.unchecked.length > 0) {
    lines.push('COULD NOT CHECK:')
    for (const u of payload.unchecked) lines.push(`- ${u}`)
    lines.push('')
  }

  lines.push(
    'Absence from a list is not proof of safety, and a clean check ' +
      'is not a guarantee. Rules decide; the model only extracts ' +
      'and drafts. Not investment advice.',
    'Checked with InvestGuard before money moves.',
  )
  return lines.join('\n')
}

export function buildReportSummary(payload: Payload): string {
  const name =
    payload.extracted?.platform_name ??
    payload.extracted?.advisor_name ??
    'an unnamed investment offer'
  const flags = sortFlags(payload.flags)
  const lines = [
    `I am reporting a suspected investment fraud offer from ${name}.`,
    `A pre-investment check (InvestGuard, rules ` +
      `${payload.rules_version ?? 'R1-R9'}) returned ` +
      `${payload.verdict ? verdictWord(payload.verdict) : 'no verdict'} ` +
      `with ${flags.length} flag${flags.length === 1 ? '' : 's'}:`,
    ...flags.map((f) => `- ${f.rule} ${f.name}: "${f.quote}" ` +
      `(source: ${f.source})`),
  ]
  if (payload.extracted?.website_domain) {
    lines.push(`Website/domain: ${payload.extracted.website_domain}`)
  }
  if (payload.extracted?.summary) {
    lines.push(`Offer summary: ${payload.extracted.summary}`)
  }
  if (payload.unchecked.length > 0) {
    lines.push(
      `Could not be checked: ${payload.unchecked.join('; ')}.`,
    )
  }
  lines.push(
    'I have kept the original messages. Please review whether this ' +
      'offer is registered and authorised.',
  )
  return lines.join('\n')
}

export interface Regulator {
  id: string
  name: string
  url: string
  who: string
  after: string
}

export const REGULATORS: Regulator[] = [
  {
    id: 'sec',
    name: 'SEC — Tips, Complaints and Referrals (US)',
    url: 'https://www.sec.gov/submit-tip-or-complaint/tips-complaints-resources/report-suspected-securities-fraud-or-wrongdoing',
    who: 'Unregistered or fraudulent securities offers, fake advisers, Ponzi/HYIP schemes.',
    after: 'You get a submission number. Keep it with your evidence.',
  },
  {
    id: 'ic3',
    name: 'FBI IC3 — Internet Crime Complaint Center (US)',
    url: 'https://www.ic3.gov/',
    who: 'Money sent online, crypto payment destinations, impersonation.',
    after: 'File with subject/company, contacts, websites and payment addresses. If you just sent money, also call your bank immediately about a recall — speed matters.',
  },
  {
    id: 'ftc',
    name: 'FTC — ReportFraud (US)',
    url: 'https://reportfraud.ftc.gov/',
    who: 'Fraud, scams and bad business practice, even if no money was lost.',
    after: 'Reports go to the Consumer Sentinel network used by law enforcement. Anonymous reporting is allowed.',
  },
  {
    id: 'fca',
    name: 'FCA — Report a scam (UK)',
    url: 'https://www.fca.org.uk/consumers/report-scam',
    who: 'UK firms, clone firms impersonating authorised companies, unauthorised investment offers.',
    after: 'The FCA can add the firm to its Warning List so others are warned.',
  },
  {
    id: 'uk-report-fraud',
    name: 'Report Fraud (UK police)',
    url: 'https://www.reportfraud.police.uk/',
    who: 'Fraud and cybercrime affecting people in the UK (replaced Action Fraud).',
    after: 'You receive a crime reference number. In Scotland, call Police Scotland on 101.',
  },
]

/** Deterministic routing: order regulators by pitch signals.
 * Crypto/sanctioned payment -> IC3 first; UK signals -> FCA first;
 * otherwise SEC first. All five stay visible - routing is ordering,
 * not hiding. */
export function routedRegulators(payload: Payload, pitch: string): Regulator[] {
  const rules = new Set(payload.flags.map((f) => f.rule))
  const text = pitch.toLowerCase()
  const ukSignal =
    /\b(fca|£|gbp|london|united kingdom|uk-based)\b/.test(text) ||
    (payload.extracted?.website_domain?.endsWith('.co.uk') ?? false)
  const order = ukSignal
    ? ['fca', 'uk-report-fraud', 'sec', 'ic3', 'ftc']
    : rules.has('R5') || rules.has('R8')
      ? ['ic3', 'sec', 'ftc', 'fca', 'uk-report-fraud']
      : ['sec', 'ic3', 'ftc', 'fca', 'uk-report-fraud']
  return order
    .map((id) => REGULATORS.find((r) => r.id === id)!)
    .filter(Boolean)
}
