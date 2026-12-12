import type { Payload, TraceEvent } from './types'

const API_URL = (import.meta.env.VITE_API_URL as string | undefined)?.replace(
  /\/$/,
  '',
) ?? 'http://localhost:8000'

export async function startCheck(
  input: string,
): Promise<{ sessionId: string }> {
  const trimmed = input.trim()
  const isUrl = /^https?:\/\/\S+$/.test(trimmed)
  const resp = await fetch(`${API_URL}/api/check`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(
      isUrl ? { url: trimmed } : { input_text: trimmed },
    ),
  })
  if (!resp.ok) {
    const detail = await resp
      .json()
      .then((d) => d.detail as string)
      .catch(() => `Request failed (${resp.status})`)
    throw new Error(detail)
  }
  const data = (await resp.json()) as { session_id: string }
  return { sessionId: data.session_id }
}

export function streamCheck(
  sessionId: string,
  onEvent: (event: TraceEvent) => void,
  onPayload: (payload: Payload) => void,
  onError: (message: string) => void,
): () => void {
  const source = new EventSource(`${API_URL}/api/stream/${sessionId}`)
  source.onmessage = (msg) => {
    try {
      const event = JSON.parse(msg.data) as TraceEvent & Payload
      if (event.type === 'payload') {
        onPayload(event as Payload)
        source.close()
      } else {
        onEvent(event as TraceEvent)
      }
    } catch {
      // ignore malformed frames; the payload event is what matters
    }
  }
  source.onerror = () => {
    // EventSource retries on its own; only surface a hard failure
    // if the connection is fully closed.
    if (source.readyState === EventSource.CLOSED) {
      onError('Connection to the checker was lost.')
    }
  }
  return () => source.close()
}

export async function approveDraft(
  sessionId: string,
  draftId: 'verification_request' | 'regulator_report',
  decision: 'approved' | 'rejected',
): Promise<void> {
  await fetch(`${API_URL}/api/approve`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      session_id: sessionId,
      draft_id: draftId,
      decision,
    }),
  }).catch(() => {
    // Approval is recorded locally in the UI regardless; the server
    // record is best-effort and nothing is ever sent either way.
  })
}
