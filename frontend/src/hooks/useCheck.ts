import { useCallback, useEffect, useRef, useState } from 'react'
import { startCheck, streamCheck } from '../lib/api'
import type { Payload, TraceEvent } from '../lib/types'

export type AppState = 'input' | 'verifying' | 'verdict' | 'error'

export interface CheckError {
  kind: 'not_an_offer' | 'rate_limited' | 'timeout' | 'error' | 'cancelled'
  message: string
}

export function useCheck() {
  const [state, setState] = useState<AppState>('input')
  const [events, setEvents] = useState<TraceEvent[]>([])
  const [payload, setPayload] = useState<Payload | null>(null)
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [error, setError] = useState<CheckError | null>(null)
  const [startedAt, setStartedAt] = useState<number | null>(null)
  const closeRef = useRef<(() => void) | null>(null)

  const stopStream = useCallback(() => {
    closeRef.current?.()
    closeRef.current = null
  }, [])

  useEffect(() => stopStream, [stopStream])

  const submit = useCallback(
    async (input: string) => {
      stopStream()
      setEvents([])
      setPayload(null)
      setError(null)
      setState('verifying')
      setStartedAt(Date.now())
      try {
        const { sessionId: id } = await startCheck(input)
        setSessionId(id)
        closeRef.current = streamCheck(
          id,
          (event) => setEvents((prev) => [...prev, event]),
          (result) => {
            setPayload(result)
            // A verdict that exists is never hidden: a degraded
            // payload (AI rate-limited, deterministic verdict
            // present) renders the full verdict with its honest
            // degraded note, whatever the status field says.
            if (result.verdict) {
              setState('verdict')
            } else if (result.status === 'not_an_offer') {
              setError({
                kind: 'not_an_offer',
                message:
                  'This does not look like an investment offer, so there was nothing to verify. Paste a pitch, an adviser message, or a platform URL.',
              })
              setState('error')
            } else if (result.status === 'rate_limited') {
              setError({
                kind: 'rate_limited',
                message:
                  'The checker hit its rate limit. Wait about a minute, then try again — your paste is still here.',
              })
              setState('error')
            } else if (result.status === 'timeout') {
              setError({
                kind: 'timeout',
                message:
                  'The check timed out before a verdict. The partial trace is below; try again in a moment.',
              })
              setState('error')
            } else {
              setError({
                kind: 'error',
                message:
                  'Something went wrong during the check. Your paste is still here — try again.',
              })
              setState('error')
            }
          },
          (message) => {
            setError({ kind: 'error', message })
            setState('error')
          },
        )
      } catch (err) {
        setError({
          kind: 'error',
          message:
            err instanceof Error
              ? err.message
              : 'Could not reach the checker. Is the backend running?',
        })
        setState('error')
      }
    },
    [stopStream],
  )

  const cancel = useCallback(() => {
    stopStream()
    setError({
      kind: 'cancelled',
      message: 'Cancelled — nothing was checked. Your paste is still here.',
    })
    setState('input')
  }, [stopStream])

  const reset = useCallback(() => {
    stopStream()
    setEvents([])
    setPayload(null)
    setSessionId(null)
    setError(null)
    setStartedAt(null)
    setState('input')
  }, [stopStream])

  return {
    state,
    events,
    payload,
    sessionId,
    error,
    startedAt,
    submit,
    cancel,
    reset,
  }
}
