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

export interface Payload {
  status: 'ok' | 'not_an_offer' | 'rate_limited' | 'timeout' | 'error'
  degraded: boolean
  error: string | null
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
