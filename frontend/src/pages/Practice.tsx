import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { CheckCircle2, Code2, Dumbbell, Play, Plus, Sparkles, XCircle } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { AssessmentSpec, Attempt, Exercise } from '../lib/types'
import { PageHeader, SectionHeading } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, ProgressBar } from '../components/ui/Feedback'
import { Field, Input, Select, Textarea } from '../components/ui/Form'
import { Markdown } from '../components/ui/Markdown'
import { formatDateTime, pct, relativeTime } from '../lib/utils'

interface PracticeKind { id: string; label: string; verification: string }

interface AttemptResult {
  attempt: Attempt
  score: number
  feedback: string
  expected_answer: string
  checks: Record<string, unknown>
  mistake_id: number | null
  xp_awarded: number
  independent: boolean
  assessment?: AssessmentSpec | null
}

interface SandboxResult {
  ok: boolean
  stdout: string
  stderr: string
  exit_code: number | null
  timed_out: boolean
  duration_ms: number
  network_isolated: boolean
}

export default function Practice() {
  const { projectId } = useParams()
  const id = Number(projectId)
  const { toast } = useApp()
  const [kinds, setKinds] = useState<PracticeKind[]>([])
  const [kind, setKind] = useState('quiz')
  const [difficulty, setDifficulty] = useState('medium')
  const [topic, setTopic] = useState('')
  const [exercise, setExercise] = useState<Exercise | null>(null)
  const [generating, setGenerating] = useState(false)
  const [answer, setAnswer] = useState('')
  const [hint, setHint] = useState(0)
  const [submitting, setSubmitting] = useState(false)
  const [result, setResult] = useState<AttemptResult | null>(null)
  const [attempts, setAttempts] = useState<Attempt[]>([])
  const [sandbox, setSandbox] = useState<SandboxResult | null>(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.get<{ kinds: PracticeKind[] }>('/practice/kinds').then((data) => setKinds(data.kinds)).catch(() => undefined)
    loadAttempts()
  }, [id])

  const loadAttempts = () => {
    api.get<{ attempts: Attempt[] }>(`/projects/${id}/attempts`).then((data) => setAttempts(data.attempts)).catch(() => undefined)
  }

  const generate = async () => {
    setGenerating(true)
    setError(null)
    setResult(null)
    setSandbox(null)
    try {
      const data = await api.post<{ exercise: Exercise }>(`/projects/${id}/exercises`, { kind, difficulty, topic })
      setExercise(data.exercise)
      setAnswer(data.exercise.verification.starter_code ?? '')
      setHint(0)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create the exercise')
    } finally {
      setGenerating(false)
    }
  }

  const submit = async () => {
    if (!exercise || !answer.trim()) return
    setSubmitting(true)
    setError(null)
    try {
      const data = await api.post<AttemptResult>(`/exercises/${exercise.id}/attempts`, { answer, hint_level: hint })
      setResult(data)
      loadAttempts()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not grade the answer')
    } finally {
      setSubmitting(false)
    }
  }

  const runCode = async () => {
    if (!exercise) return
    setRunning(true)
    setSandbox(null)
    try {
      const data = await api.post<SandboxResult>(`/projects/${id}/compute`, { code: answer })
      setSandbox(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not run the code')
    } finally {
      setRunning(false)
    }
  }

  const makeCard = async () => {
    if (!result?.mistake_id) return
    try {
      await api.post(`/mistakes/${result.mistake_id}/make-card`)
      toast('Mistake added to your review queue', { tone: 'success' })
    } catch (err) {
      toast('Could not create the card', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const selectedKind = kinds.find((entry) => entry.id === kind)
  const isCode = exercise?.verification.type === 'code'

  return (
    <div>
      <PageHeader
        eyebrow="Practice centre"
        title="Do the thing, not just read about it"
        description="Exercises are generated for this project and graded honestly: numeric answers by Python, code in a sandbox, open answers against a rubric."
      />

      <div className="grid gap-4 lg:grid-cols-[300px_1fr]">
        <div className="space-y-3">
          <Card className="p-4">
            <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">Build an exercise</p>
            <div className="mt-3 space-y-3">
              <Field label="Kind">
                <Select value={kind} onChange={(event) => setKind(event.target.value)}>
                  {kinds.map((entry) => <option key={entry.id} value={entry.id}>{entry.label}</option>)}
                </Select>
              </Field>
              <Field label="Difficulty">
                <Select value={difficulty} onChange={(event) => setDifficulty(event.target.value)}>
                  <option value="easy">Easy</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                </Select>
              </Field>
              <Field label="Topic (optional)" hint="Leave empty to use the project's current focus.">
                <Input value={topic} onChange={(event) => setTopic(event.target.value)} placeholder="e.g. dative prepositions" />
              </Field>
              <Button variant="primary" className="w-full" loading={generating} onClick={() => void generate()}>
                <Sparkles size={14} /> Generate exercise
              </Button>
              {generating && <p className="text-[10px] leading-4 text-muted">The local model is writing and calibrating the exercise. This can take under a minute.</p>}
              {selectedKind && <p className="text-[10px] leading-4 text-muted">Grading: {selectedKind.verification === 'llm' ? 'local model against a rubric' : selectedKind.verification === 'numeric' ? 'exact numeric check in Python' : 'sandboxed Python tests'}.</p>}
            </div>
          </Card>

          <Card className="p-4">
            <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">Recent attempts</p>
            {attempts.length === 0 ? <p className="mt-2 text-[11px] text-muted">No attempts yet.</p> : (
              <ul className="mt-2 space-y-2">
                {attempts.slice(0, 8).map((attempt) => (
                  <li key={attempt.id} className="rounded-lg border border-border p-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[10px] font-medium uppercase tracking-wide text-muted">{attempt.kind}</span>
                      <Badge tone={attempt.score >= 0.8 ? 'success' : attempt.score >= 0.5 ? 'warning' : 'danger'}>{Math.round(attempt.score * 100)}%</Badge>
                    </div>
                    <p className="mt-1 line-clamp-2 text-[11px] leading-4 text-muted">{attempt.prompt}</p>
                    <p className="mt-0.5 text-[9px] text-muted">{relativeTime(attempt.created_at)} · hint {attempt.hint_level} · {attempt.independent ? 'independent' : 'with help'}</p>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>

        <div className="min-w-0 space-y-4">
          {error && <ErrorNotice message={error} />}
          {!exercise ? (
            <EmptyState
              icon={<Dumbbell size={18} />}
              title="No exercise open"
              description="Pick a kind on the left and generate one. Practice adapts to this project: languages get dialogues, math gets exact checks, coding runs in a sandbox."
              className="min-h-[320px]"
            />
          ) : (
            <Card className="p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Badge tone="accent">{exercise.kind}</Badge>
                  <Badge tone="outline">{exercise.difficulty}</Badge>
                  {exercise.verification.type !== 'none' && <Badge tone="success">Python-checkable</Badge>}
                </div>
                <Button size="sm" variant="ghost" loading={generating} onClick={() => void generate()}>Another one</Button>
              </div>
              <div className="mt-3">
                <Markdown content={exercise.prompt} />
              </div>

              {exercise.assessment && (
                <div className="mt-3 rounded-xl border border-border bg-surface-2/30 p-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Assessment framework</p>
                    <Badge tone={exercise.assessment.official ? 'success' : 'outline'}>{exercise.assessment.label}</Badge>
                    {!exercise.assessment.official && <Badge tone="warning">AI-estimated, not official</Badge>}
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1">
                    {exercise.assessment.criteria.map((criterion) => (
                      <span key={criterion.id} title={criterion.description}><Badge>{criterion.label}</Badge></span>
                    ))}
                  </div>
                  {exercise.assessment.disclaimer && <p className="mt-2 text-[10px] leading-4 text-muted">{exercise.assessment.disclaimer}</p>}
                  {exercise.calibration_warning && <p className="mt-1 text-[10px] leading-4 text-warning">Calibration warning: {exercise.calibration_warning}</p>}
                </div>
              )}

              <div className="mt-4 space-y-3">
                <Field label={isCode ? 'Your code' : 'Your answer'} hint={isCode ? 'Write the function/script the prompt asks for. The hidden tests run on submit.' : 'Attempt it before asking for help. Your hint level is recorded.'}>
                  <Textarea
                    rows={isCode ? 10 : 7}
                    value={answer}
                    onChange={(event) => setAnswer(event.target.value)}
                    className={isCode ? 'font-mono text-xs' : ''}
                    placeholder={isCode ? 'def solve(...):\n    ...' : 'Reason it out here…'}
                  />
                </Field>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Select className="h-8 w-40 text-xs" value={hint} onChange={(event) => setHint(Number(event.target.value))} aria-label="Hint level">
                      {['No hint', '1 · Direction', '2 · Guided reasoning', '3 · Simpler example', '4 · Full explanation'].map((label, index) => <option key={label} value={index}>{label}</option>)}
                    </Select>
                    {isCode && <Button size="sm" variant="secondary" loading={running} onClick={() => void runCode()}><Play size={12} /> Run code</Button>}
                  </div>
                  <Button variant="primary" loading={submitting} disabled={!answer.trim()} onClick={() => void submit()}>Submit for grading</Button>
                </div>
              </div>

              {sandbox && (
                <div className="mt-3 rounded-xl border border-border bg-surface-2/50 p-3">
                  <div className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
                    <Code2 size={12} /> Sandbox run · {sandbox.duration_ms}ms · exit {sandbox.exit_code}
                    {sandbox.network_isolated ? ' · network isolated' : ' · network isolation unavailable'}
                  </div>
                  {sandbox.stdout && <pre className="mt-2 max-h-48 overflow-auto text-[11px] leading-5 text-ink">{sandbox.stdout}</pre>}
                  {sandbox.stderr && <pre className="mt-2 max-h-48 overflow-auto text-[11px] leading-5 text-danger">{sandbox.stderr}</pre>}
                  {!sandbox.stdout && !sandbox.stderr && <p className="mt-1 text-[11px] text-muted">No output.</p>}
                </div>
              )}
            </Card>
          )}

          {result && (
            <Card className="p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  {result.score >= 0.8 ? <CheckCircle2 size={16} className="text-success" /> : <XCircle size={16} className="text-danger" />}
                  <h3 className="text-sm font-semibold">Graded result</h3>
                  <Badge tone={result.score >= 0.8 ? 'success' : result.score >= 0.5 ? 'warning' : 'danger'}>{pct(result.score)}</Badge>
                  {result.independent && <Badge tone="accent">independent</Badge>}
                  {result.xp_awarded > 0 && <Badge tone="success">+{result.xp_awarded} XP</Badge>}
                </div>
                {result.mistake_id && <Button size="sm" variant="ghost" onClick={() => void makeCard()}><Plus size={12} /> Add to review</Button>}
              </div>
              <ProgressBar className="mt-3" value={result.score} tone={result.score >= 0.8 ? 'accent' : 'warning'} />
              <p className="mt-3 whitespace-pre-wrap text-[12px] leading-6 text-ink">{result.feedback}</p>
              {result.expected_answer && (
                <details className="mt-3 rounded-xl border border-border bg-surface-2/30 p-3">
                  <summary className="cursor-pointer text-[11px] font-medium text-muted">Reference answer</summary>
                  <p className="mt-2 whitespace-pre-wrap text-[12px] leading-6 text-ink">{result.expected_answer}</p>
                </details>
              )}
              {typeof result.checks?.sandbox === 'object' && result.checks.sandbox !== null && (
                <details className="mt-2 rounded-xl border border-border bg-surface-2/30 p-3">
                  <summary className="cursor-pointer text-[11px] font-medium text-muted">Test output</summary>
                  <pre className="mt-2 max-h-48 overflow-auto text-[11px] leading-5 text-muted">{JSON.stringify(result.checks.sandbox, null, 2)}</pre>
                </details>
              )}
              {result.mistake_id && <p className="mt-2 text-[10px] text-muted">This attempt was saved to your mistake journal (mistake #{result.mistake_id}) with a retest question.</p>}
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}
