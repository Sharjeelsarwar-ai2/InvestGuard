export type Verdict = 'SAFE' | 'CAUTION' | 'DO_NOT_INVEST'

export interface Flag {
  id: string
  rule: string
  name: string
  quote: string
  source: string
  severity: 'high' | 'medium'
}

export interface Extracted {
  is_investment_offer: boolean
  platform_name: string | null
  advisor_name: string | null
  promised_returns: string | null
  payment_method: string | null
  contact_channel: string | null
  website_domain: string | null
  physical_address: string | null
  registration_claims: string[]
  urgency_language: string[]
  summary: string | null
}

export interface Draft {
  subject: string
  body: string
}

export interface ReturnMaths {
  status: 'computed' | 'not_claimed'
  claimed_rate_pct?: number
  period?: string
  quote?: string
  derived_from?: string | null
  principal?: number
  after_1y_display?: string
  multiple_1y_display?: string
  formula?: string
  detail: string
}

export interface OfacEvidence {
  status: 'hit' | 'no_hit' | 'couldnt_check' | 'not_applicable'
  detail: string
  list_publish_date?: string
  list_size?: number
  source?: string
  results?: {
    address: string
    chain: string
    listed: boolean
    entity: string | null
    currency: string | null
    programs: string[]
  }[]
}

export interface WaybackEvidence {
  status: 'found' | 'no_captures' | 'couldnt_check' | 'not_applicable'
  detail: string
  domain?: string
  first_capture?: string
  age_days?: number
  claimed_years?: number | null
  contradiction?: boolean
  archive_url?: string
  source?: string
}

export interface SafeBrowsingEvidence {
  status: 'hit' | 'no_hit' | 'couldnt_check' | 'not_applicable'
  detail: string
  urls_checked?: string[]
  matches?: { threat_type: string; url: string }[]
  source?: string
}

export interface Evidence {
  return_maths?: ReturnMaths
  ofac?: OfacEvidence
  wayback?: WaybackEvidence
  safe_browsing?: SafeBrowsingEvidence
}

export interface Payload {
  status: 'ok' | 'not_an_offer' | 'rate_limited' | 'timeout' | 'error'
  degraded: boolean
  error: string | null
  checked_at?: string
  rules_version?: string
  evidence?: Evidence
  extracted: Extracted | null
  verdict: Verdict | null
  flags: Flag[]
  unchecked: string[]
  verifier_report: string | null
  drafts: {
    verification_request: Draft
    regulator_report: Draft
  } | null
  trace: TraceEvent[]
}

export interface TraceEvent {
  t: number
  type:
    | 'agent_start'
    | 'tool_call'
    | 'tool_result'
    | 'agent_text'
    | 'note'
    | 'result'
    | 'payload'
  agent: string
  tool?: string
  args?: Record<string, unknown>
  result?: unknown
  duration_ms?: number | null
  text?: string
  status?: string
  verdict?: string | null
}

export interface CheckRow {
  name: string
  result: string
  state: 'ok' | 'flag' | 'unchecked' | 'pending' | 'running'
}

export type Phase = 1 | 2 | 3 | 4
