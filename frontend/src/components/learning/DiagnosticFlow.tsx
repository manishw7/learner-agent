import { useEffect, useMemo, useState } from 'react'
import { ArrowRight, CheckCircle2, Lightbulb, Map, Sparkles, TriangleAlert } from 'lucide-react'
import { api } from '../../lib/api'
import type { DiagnosticItem, DiagnosticRun } from '../../lib/types'
import { Button } from '../ui/Button'
import { Badge, ErrorNotice, ProgressBar } from '../ui/Feedback'
import { Field, Textarea } from '../ui/Form'
import { cn } from '../../lib/utils'

const OUTCOME_META: Record<string, { label: string; tone: 'success' | 'warning' | 'danger' }> = {
  independent: { label: 'Solved independently', tone: 'success' },
  with_hint: { label: 'Solved with help', tone: 'warning' },
  unsolved: { label: 'Not solved yet', tone: 'danger' },
}

export function DiagnosticFlow({
  run,
  onRunChange,
  onGenerateRoadmap,
}: {
  run: DiagnosticRun
  onRunChange: (run: DiagnosticRun) => void
  onGenerateRoadmap: (runId: number) => void
}) {
  const firstOpen = useMemo(() => Math.max(0, run.items.findIndex((item) => !item.answer)), [run.id]) // eslint-disable-line react-hooks/exhaustive-deps
  const [index, setIndex] = useState(firstOpen)
  useEffect(() => {
    setIndex(Math.max(0, run.items.findIndex((item) => !item.answer)))
  }, [run.id]) // eslint-disable-line react-hooks/exhaustive-deps
  const [answer, setAnswer] = useState('')
  const [confidence, setConfidence] = useState(50)
  const [hint, setHint] = useState<string | null>(null)
  const [hintLoading, setHintLoading] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [finishing, setFinishing] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setAnswer('')
    setConfidence(50)
    setHint(null)
    setError(null)
  }, [index, run.id])

  const item: DiagnosticItem | undefined = run.items[index]
  const answered = run.items.filter((entry) => entry.answer !== null).length
  const total = run.items.length
  const allAnswered = answered === total
  const completed = run.status === 'completed'

  const patchItem = (updated: DiagnosticItem) => {
    onRunChange({
      ...run,
      items: run.items.map((entry) => (entry.id === updated.id ? { ...entry, ...updated } : entry)),
      progress: { answered: run.items.filter((entry) => (entry.id === updated.id ? true : entry.answer !== null)).length, total },
    })
  }

  const submitAnswer = async () => {
    if (!item || !answer.trim()) return
    setSubmitting(true)
    setError(null)
    try {
      const data = await api.post<{ item: DiagnosticItem }>(`/diagnostic-items/${item.id}/answer`, {
        answer,
        confidence: confidence / 100,
      })
      patchItem(data.item)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not submit the answer')
    } finally {
      setSubmitting(false)
    }
  }

  const requestHint = async () => {
    if (!item) return
    const level = Math.min(4, (item.hint_level || 0) + 1)
    setHintLoading(true)
    setError(null)
    try {
      const data = await api.post<{ hint: string; level: number }>(`/diagnostic-items/${item.id}/hint`, { level })
      setHint(data.hint)
      patchItem({ ...item, hint_level: Math.max(item.hint_level, data.level) })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not get a hint')
    } finally {
      setHintLoading(false)
    }
  }

  const finish = async () => {
    setFinishing(true)
    setError(null)
    try {
      const data = await api.post<{ run: DiagnosticRun }>(`/diagnostics/${run.id}/finish`)
      onRunChange(data.run)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not finish the diagnostic')
    } finally {
      setFinishing(false)
    }
  }

  if (completed) {
    return (
      <div className="space-y-4">
        <div className="rounded-2xl border border-border bg-surface p-5">
          <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-accent"><Sparkles size={12} /> Diagnostic complete</p>
          <p className="mt-2 text-sm leading-6 text-ink">{run.summary}</p>
          <div className="mt-3 grid grid-cols-3 gap-2 text-center">
            <div className="rounded-lg bg-surface-2/50 p-2"><p className="text-lg font-semibold text-success">{run.scores.independent}</p><p className="text-[10px] text-muted">independent</p></div>
            <div className="rounded-lg bg-surface-2/50 p-2"><p className="text-lg font-semibold text-warning">{run.scores.with_hint}</p><p className="text-[10px] text-muted">with help</p></div>
            <div className="rounded-lg bg-surface-2/50 p-2"><p className="text-lg font-semibold text-danger">{run.scores.unsolved}</p><p className="text-[10px] text-muted">unsolved</p></div>
          </div>
          <p className="mt-2 text-[10px] text-muted">Accuracy (independent = 1, hint = 0.5): {Math.round(run.scores.accuracy * 100)}% · hint dependence {Math.round(run.scores.hint_dependence * 100)}%</p>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-xl border border-border bg-surface p-4">
            <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-danger"><TriangleAlert size={12} /> What to work on</p>
            <ul className="mt-2 space-y-1.5 text-[11px] leading-5 text-muted">
              {run.weaknesses.length ? run.weaknesses.map((weakness, index) => <li key={index}>• {weakness}</li>) : <li>No specific weakness was identified.</li>}
            </ul>
          </div>
          <div className="rounded-xl border border-border bg-surface p-4">
            <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-success"><CheckCircle2 size={12} /> What already works</p>
            <ul className="mt-2 space-y-1.5 text-[11px] leading-5 text-muted">
              {run.strengths.length ? run.strengths.map((strength, index) => <li key={index}>• {strength}</li>) : <li>No clear strength recorded yet.</li>}
            </ul>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="primary" onClick={() => onGenerateRoadmap(run.id)}><Map size={15} /> Generate a roadmap from this diagnostic</Button>
          <Button variant="ghost" onClick={() => setIndex(0)}>Revisit questions</Button>
        </div>
        <details className="rounded-xl border border-border bg-surface p-4">
          <summary className="cursor-pointer text-xs font-medium text-ink">Review every question and your original answer</summary>
          <ol className="mt-3 space-y-3">
            {run.items.map((entry, entryIndex) => (
              <li key={entry.id} className="rounded-lg border border-border p-3 text-[11px] leading-5">
                <p className="font-medium text-ink">{entryIndex + 1}. {entry.question}</p>
                <p className="mt-1 text-muted">Your answer: {entry.answer || '(blank)'} {entry.confidence !== null && `· confidence ${Math.round((entry.confidence ?? 0) * 100)}%`}</p>
                <p className="mt-1">Expected: {entry.expected_answer}</p>
                <p className="mt-1 text-muted">{entry.feedback}</p>
                {entry.outcome && <Badge className="mt-1" tone={OUTCOME_META[entry.outcome]?.tone ?? 'outline'}>{OUTCOME_META[entry.outcome]?.label ?? entry.outcome}</Badge>}
              </li>
            ))}
          </ol>
        </details>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs text-muted">
          <span className="font-medium text-ink">Question {Math.min(index + 1, total)} of {total}</span>
          <span>· {answered} answered</span>
        </div>
        <div className="flex gap-1">
          {run.items.map((entry, entryIndex) => (
            <button
              key={entry.id}
              onClick={() => setIndex(entryIndex)}
              className={cn(
                'h-1.5 w-6 rounded-full transition',
                entryIndex === index ? 'bg-accent' : entry.answer ? 'bg-accent/40' : 'bg-surface-2',
              )}
              aria-label={`Question ${entryIndex + 1}`}
            />
          ))}
        </div>
      </div>
      <ProgressBar value={answered} max={total} label="Diagnostic progress" />

      {item && (
        <div className="rounded-2xl border border-border bg-surface p-5">
          <p className="text-sm leading-6 text-ink">{item.question}</p>

          {item.answer === null ? (
            <div className="mt-4 space-y-4">
              <Field label="Your answer" hint="Write what you actually think. It is preserved exactly as you wrote it.">
                <Textarea rows={5} value={answer} onChange={(event) => setAnswer(event.target.value)} placeholder="Reason it out here…" />
              </Field>
              <div>
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-medium text-ink">How confident are you?</span>
                  <span className="text-muted">{confidence < 34 ? 'Guessing' : confidence < 67 ? 'Fairly sure' : confidence < 90 ? 'Confident' : 'Certain'} · {confidence}%</span>
                </div>
                <input
                  type="range" min={0} max={100} step={5} value={confidence}
                  onChange={(event) => setConfidence(Number(event.target.value))}
                  className="mt-2 w-full accent-[hsl(var(--accent))]"
                  aria-label="Confidence"
                />
              </div>
              {hint && (
                <div className="rounded-xl border border-warning/25 bg-warning/5 p-3 text-[11px] leading-5 text-muted">
                  <p className="mb-1 font-medium text-warning">Hint level {item.hint_level}</p>
                  {hint}
                </div>
              )}
              {error && <ErrorNotice message={error} />}
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Button variant="ghost" size="sm" onClick={() => void requestHint()} loading={hintLoading}>
                  <Lightbulb size={13} /> {item.hint_level ? `Next hint (used ${item.hint_level})` : 'Give me a hint'}
                </Button>
                <Button variant="primary" onClick={() => void submitAnswer()} loading={submitting} disabled={!answer.trim()}>
                  Submit answer <ArrowRight size={14} />
                </Button>
              </div>
            </div>
          ) : (
            <div className="mt-4 space-y-3">
              <div className="rounded-xl border border-border bg-surface-2/40 p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={OUTCOME_META[item.outcome ?? '']?.tone ?? 'outline'}>{OUTCOME_META[item.outcome ?? '']?.label ?? item.outcome}</Badge>
                  {item.similarity !== undefined && <span className="text-[10px] text-muted">text overlap {Math.round(item.similarity * 100)}%</span>}
                  {item.hint_level > 0 && <Badge tone="warning">hint level {item.hint_level}</Badge>}
                  {item.confidence !== null && <span className="text-[10px] text-muted">confidence {Math.round((item.confidence ?? 0) * 100)}%</span>}
                </div>
                <p className="mt-2 text-[12px] leading-5 text-ink">{item.feedback}</p>
                {item.misconception && <p className="mt-1 text-[11px] leading-5 text-warning">Misconception: {item.misconception}</p>}
                {item.expected_answer && (
                  <details className="mt-2">
                    <summary className="cursor-pointer text-[10px] font-medium text-muted">Expected answer</summary>
                    <p className="mt-1 text-[11px] leading-5 text-muted">{item.expected_answer}</p>
                  </details>
                )}
              </div>
              <div className="flex justify-end gap-2">
                {index < total - 1 && <Button variant="secondary" onClick={() => setIndex(index + 1)}>Next question <ArrowRight size={13} /></Button>}
                {allAnswered && <Button variant="primary" onClick={() => void finish()} loading={finishing}>Finish diagnostic</Button>}
              </div>
            </div>
          )}
        </div>
      )}
      {error && !item?.answer && <ErrorNotice message={error} />}
    </div>
  )
}
