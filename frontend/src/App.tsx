import { useEffect, useRef, useState } from 'react'
import { AgentPipeline } from './components/AgentPipeline'
import { AgentTrace } from './components/AgentTrace'
import { CaseFilePanel } from './components/CaseFilePanel'
import { ChecksStrip } from './components/ChecksStrip'
import { ErrorState } from './components/ErrorState'
import { FindingRow } from './components/FindingRow'
import { GateCard, type Resolution } from './components/GateCard'
import { HonestySection } from './components/HonestySection'
import { PastePanel } from './components/PastePanel'
import { PitchPanel } from './components/PitchPanel'
import { ProgressRail } from './components/ProgressRail'
import { ReceiptPanel } from './components/ReceiptPanel'
import { ReceiptStream } from './components/ReceiptStream'
import { ReturnMathsCard } from './components/ReturnMathsCard'
import { TopBar } from './components/TopBar'
import { VerdictBlock } from './components/VerdictBlock'
import { useCheck } from './hooks/useCheck'
import { approveDraft } from './lib/api'
import { sortFlags, verdictWord } from './lib/copy'
import type { Flag, Phase } from './lib/types'

type DraftId = 'verification_request' | 'regulator_report'

export default function App() {
  const check = useCheck()
  const [paste, setPaste] = useState('')
  const [highlight, setHighlight] = useState<Flag | null>(null)
  const [pitchOpen, setPitchOpen] = useState(false)
  const [resolutions, setResolutions] = useState<
    Partial<Record<DraftId, Resolution>>
  >({})
  const verdictRef = useRef<HTMLDivElement>(null)

  const phase: Phase =
    check.state === 'verifying'
      ? 2
      : check.state === 'verdict'
        ? 3
        : 1
  const status =
    check.state === 'verifying'
      ? 'Verifying…'
      : check.state === 'verdict'
        ? 'Verdict ready'
        : 'Ready'

  useEffect(() => {
    if (check.state === 'verdict') {
      document.getElementById('verdict-heading')?.focus()
    }
    if (check.state === 'verifying') {
      document.getElementById('pipeline-heading')?.focus()
    }
  }, [check.state])

  const submit = (input: string) => {
    setPaste(input)
    setHighlight(null)
    setPitchOpen(false)
    setResolutions({})
    void check.submit(input)
  }

  const scrollToFinding = (flagId: string) => {
    document
      .getElementById(`finding-${flagId}`)
      ?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }

  const togglePitch = (flag: Flag) => {
    if (highlight?.id === flag.id && pitchOpen) {
      setPitchOpen(false)
      setHighlight(null)
    } else {
      setHighlight(flag)
      setPitchOpen(true)
    }
  }

  const resolve = (
    draftId: DraftId,
    resolution: Resolution,
    decision: 'approved' | 'rejected',
  ) => {
    setResolutions((prev) => ({ ...prev, [draftId]: resolution }))
    if (check.sessionId) {
      void approveDraft(check.sessionId, draftId, decision)
    }
  }

  const now = () =>
    new Date().toLocaleTimeString('en-GB', {
      hour: '2-digit',
      minute: '2-digit',
    })

  const payload = check.payload
  const flags = payload ? sortFlags(payload.flags) : []

  return (
    <div
      className="min-h-screen"
      onMouseMove={(e) => {
        const el = e.currentTarget
        el.style.setProperty('--spot-x', `${e.clientX}px`)
        el.style.setProperty('--spot-y', `${e.clientY}px`)
      }}
    >
      <div
        aria-hidden="true"
        className="ambient-orb"
        style={{
          width: 420,
          height: 420,
          top: -160,
          left: '8%',
          background: 'rgba(227,167,47,0.16)',
        }}
      />
      <div
        aria-hidden="true"
        className="ambient-orb"
        style={{
          width: 380,
          height: 380,
          top: -120,
          right: '4%',
          background: 'rgba(62,198,224,0.13)',
          animationDelay: '-7s',
        }}
      />
      <div aria-hidden="true" className="spotlight" />
      <div className="relative z-10">
        <TopBar status={status} />
      <div className="mx-auto grid max-w-[1280px] gap-6 px-4 py-6 sm:px-6 lg:grid-cols-[176px_1fr]">
        <ProgressRail phase={phase} />
        <main className="min-w-0 max-w-[1120px]">
          <p aria-live="polite" className="sr-only">
            {check.state === 'verdict' && payload?.verdict
              ? `Verdict: ${verdictWord(payload.verdict)}, ${payload.flags.length} flags.`
              : check.state === 'verifying'
                ? 'Verifying your offer.'
                : ''}
          </p>

          {(check.state === 'input' || check.state === 'error') && (
            <>
              {check.error && <ErrorState error={check.error} />}
              <div className="grid gap-6 lg:grid-cols-12">
                <div className="lg:col-span-7">
                  <PastePanel
                    initialValue={paste}
                    onSubmit={submit}
                    onValueChange={setPaste}
                  />
                </div>
                <div className="lg:col-span-5">
                  <CaseFilePanel mode="empty" />
                </div>
              </div>
            </>
          )}

          {check.state === 'verifying' && (
            <>
              <AgentPipeline
                events={check.events}
                startedAt={check.startedAt}
              />
              <div className="mt-6 grid gap-6 lg:grid-cols-12">
                <div className="lg:col-span-7">
                  <ReceiptStream events={check.events} />
                  <button
                    type="button"
                    onClick={check.cancel}
                    className="mt-6 min-h-11 px-2 py-2 font-medium text-muted underline-offset-4 hover:underline"
                  >
                    Stop waiting
                  </button>
                </div>
                <div className="lg:col-span-5">
                  <CaseFilePanel mode="assembling" events={check.events} />
                </div>
              </div>
            </>
          )}

          {check.state === 'verdict' && payload?.verdict && (
            <div ref={verdictRef}>
              <VerdictBlock payload={payload} onChipSelect={scrollToFinding} />
              <ChecksStrip payload={payload} />
              {payload.evidence?.return_maths && (
                <ReturnMathsCard maths={payload.evidence.return_maths} />
              )}

              {flags.length > 0 && (
                <section aria-label="Findings" className="mt-8">
                  <p className="font-mono text-xs tracking-[0.18em] text-gold uppercase">
                    01 · Evidence ledger
                  </p>
                  <h2 className="mt-1 font-display text-[28px] leading-[1.15] font-bold">
                    Findings
                  </h2>
                  <div className="mt-4 space-y-3">
                    {flags.map((flag, i) => (
                      <FindingRow
                        key={flag.id}
                        flag={flag}
                        index={i}
                        highlighted={highlight?.id === flag.id}
                        pitchOpen={highlight?.id === flag.id && pitchOpen}
                        onTogglePitch={togglePitch}
                      />
                    ))}
                  </div>
                </section>
              )}

              <PitchPanel
                pitch={paste}
                highlight={highlight?.quote ?? null}
                open={pitchOpen}
                onToggle={() => setPitchOpen((v) => !v)}
              />

              {payload.drafts && (
                <section aria-label="Drafts for your signature" className="mt-12">
                  <p className="font-mono text-xs tracking-[0.18em] text-gold uppercase">
                    02 · Human gate
                  </p>
                  <h2 className="mt-1 font-display text-[28px] leading-[1.15] font-bold">
                    Your signature
                  </h2>
                  <p className="mt-2 max-w-[65ch] text-muted">
                    The Drafter prepared two documents from the evidence.
                    Both wait for you — approve, edit, or discard. Nothing
                    is sent by InvestGuard.
                  </p>
                  <div className="mt-4 space-y-4">
                    <GateCard
                      title="Verification request"
                      draft={payload.drafts.verification_request}
                      resolution={resolutions.verification_request ?? null}
                      onApprove={(editedBody) =>
                        resolve(
                          'verification_request',
                          {
                            kind: 'approved',
                            at: now(),
                            edited: editedBody !== null,
                          },
                          'approved',
                        )
                      }
                      onDiscard={(reason) =>
                        resolve(
                          'verification_request',
                          { kind: 'discarded', at: now(), reason },
                          'rejected',
                        )
                      }
                    />
                    <GateCard
                      title="Regulator report draft"
                      draft={payload.drafts.regulator_report}
                      resolution={resolutions.regulator_report ?? null}
                      onApprove={(editedBody) =>
                        resolve(
                          'regulator_report',
                          {
                            kind: 'approved',
                            at: now(),
                            edited: editedBody !== null,
                          },
                          'approved',
                        )
                      }
                      onDiscard={(reason) =>
                        resolve(
                          'regulator_report',
                          { kind: 'discarded', at: now(), reason },
                          'rejected',
                        )
                      }
                    />
                  </div>
                </section>
              )}

              <ReceiptPanel payload={payload} pitch={paste} />
              <AgentTrace events={payload.trace} />
              <HonestySection payload={payload} />

              <button
                type="button"
                onClick={() => {
                  check.reset()
                  setHighlight(null)
                  setPitchOpen(false)
                  setResolutions({})
                  requestAnimationFrame(() =>
                    document.getElementById('pitch-input')?.focus(),
                  )
                }}
                className="mt-10 min-h-12 rounded-[10px] border border-line-strong px-6 py-2 font-semibold transition-colors hover:bg-raised"
              >
                Check another investment
              </button>
            </div>
          )}
        </main>
      </div>
      </div>
      <footer className="relative z-10 border-t border-line">
        <div className="mx-auto max-w-[1280px] px-4 py-4 text-sm text-faint sm:px-6">
          Rules decide. The model only extracts and drafts. · Not investment
          advice.
        </div>
      </footer>
    </div>
  )
}
