import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { ChevronRight, Compass, Lightbulb, Plus, Sparkles, Target } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { Simulation } from '../lib/types'
import { PageHeader, SectionHeading } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock, ProgressBar } from '../components/ui/Feedback'
import { Field, Input, Select, Textarea } from '../components/ui/Form'
import { Modal } from '../components/ui/Modal'
import { formatDateTime, pct, relativeTime } from '../lib/utils'

interface SimulationDetail extends Simulation {
  decision_prompt: string
  attempts: { id: number; score: number; created_at: string }[]
}

interface AttemptResult {
  attempt: { id: number; revealed_outcome: string; prediction: string; created_at: string }
  revealed_outcome: string
  score: number
  feedback: string
  evaluation_criteria: string[]
  basis: string
}

export default function Simulations() {
  const { projectId } = useParams()
  const id = Number(projectId)
  const { toast } = useApp()
  const [list, setList] = useState<Simulation[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [detail, setDetail] = useState<SimulationDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [createOpen, setCreateOpen] = useState(false)
  const [createForm, setCreateForm] = useState({ topic: '', difficulty: 'medium' })
  const [creating, setCreating] = useState(false)
  const [form, setForm] = useState({ prediction: '', expected_outcome: '', risks: '', missing_info: '' })
  const [submitting, setSubmitting] = useState(false)
  const [result, setResult] = useState<AttemptResult | null>(null)

  useEffect(() => {
    let cancelled = false
    api.get<{ simulations: Simulation[] }>(`/projects/${id}/simulations`)
      .then((data) => {
        if (cancelled) return
        setList(data.simulations)
        if (data.simulations.length) setSelectedId((current) => current ?? data.simulations[0].id)
      })
      .catch((err) => !cancelled && setError(err instanceof Error ? err.message : 'Could not load simulations'))
      .finally(() => !cancelled && setLoading(false))
    return () => { cancelled = true }
  }, [id])

  useEffect(() => {
    if (!selectedId) { setDetail(null); return }
    setDetailLoading(true)
    setResult(null)
    api.get<{ simulation: SimulationDetail }>(`/simulations/${selectedId}`)
      .then((data) => setDetail(data.simulation))
      .catch((err) => toast('Could not open the simulation', { description: err instanceof Error ? err.message : undefined, tone: 'error' }))
      .finally(() => setDetailLoading(false))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId])

  const create = async () => {
    setCreating(true)
    try {
      const data = await api.post<{ simulation: Simulation }>(`/projects/${id}/simulations`, createForm)
      setCreateOpen(false)
      setList((current) => [data.simulation, ...current])
      setSelectedId(data.simulation.id)
      toast('Simulation ready', { tone: 'success' })
    } catch (err) {
      toast('Could not create the simulation', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setCreating(false)
    }
  }

  const attempt = async () => {
    if (!detail || !form.prediction.trim()) return
    setSubmitting(true)
    try {
      const data = await api.post<AttemptResult>(`/simulations/${detail.id}/attempts`, form)
      setResult(data)
      setDetail({ ...detail, attempts: [{ id: data.attempt.id, score: data.score, created_at: data.attempt.created_at }, ...detail.attempts] })
    } catch (err) {
      toast('Could not evaluate the attempt', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div>
      <PageHeader
        eyebrow="Simulations"
        title="Decide before you know"
        description="Realistic scenarios that withhold the outcome. Commit to a decision, a prediction and the risks you see; only then is the outcome revealed and your reasoning reviewed."
        actions={<Button variant="primary" onClick={() => setCreateOpen(true)}><Plus size={15} /> New simulation</Button>}
      />

      {error && <ErrorNotice message={error} />}

      <div className="grid gap-4 lg:grid-cols-[300px_1fr]">
        <div className="space-y-2">
          {loading ? <LoadingBlock /> : list.length === 0 ? (
            <EmptyState
              icon={<Compass size={18} />}
              title="No simulations yet"
              description="Create one from this project's objective: negotiation, debugging, language conversation, paper analysis or engineering decisions."
              action={<Button size="sm" variant="primary" onClick={() => setCreateOpen(true)}>Create the first one</Button>}
            />
          ) : list.map((simulation) => (
            <button
              key={simulation.id}
              onClick={() => setSelectedId(simulation.id)}
              className={`w-full rounded-xl border p-3 text-left transition ${selectedId === simulation.id ? 'border-accent/40 bg-accent-soft/20' : 'border-border bg-surface hover:bg-surface-2/40'}`}
            >
              <div className="flex items-start justify-between gap-2">
                <p className="text-xs font-medium leading-5 text-ink">{simulation.title}</p>
                <ChevronRight size={13} className={`mt-0.5 shrink-0 text-muted transition ${selectedId === simulation.id ? 'rotate-90' : ''}`} />
              </div>
              <div className="mt-1.5 flex flex-wrap gap-1">
                <Badge tone={simulation.basis === 'source' ? 'accent' : 'outline'}>{simulation.basis}</Badge>
                <Badge>{simulation.difficulty}</Badge>
                {(simulation.attempt_count ?? 0) > 0 && <Badge tone="success">{simulation.attempt_count} attempt{simulation.attempt_count === 1 ? '' : 's'}</Badge>}
              </div>
              <p className="mt-1 text-[10px] text-muted">{relativeTime(simulation.created_at)}</p>
            </button>
          ))}
        </div>

        <div>
          {detailLoading && !detail ? <LoadingBlock label="Opening the scenario…" /> : !detail ? (
            <EmptyState icon={<Compass size={18} />} title="Select a simulation" description="Pick a scenario on the left, or create a new one." />
          ) : (
            <div className="space-y-4">
              <Card className="p-5">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h2 className="font-display text-xl font-semibold tracking-tight">{detail.title}</h2>
                    <p className="mt-0.5 text-[11px] text-muted">{detail.setting}</p>
                  </div>
                  <div className="flex gap-1">
                    <Badge tone={detail.basis === 'source' ? 'accent' : 'outline'}>{detail.basis === 'source' ? 'grounded in your library' : 'fictional scenario'}</Badge>
                    <Badge>{detail.difficulty}</Badge>
                  </div>
                </div>
                <div className="mt-4 whitespace-pre-wrap text-[13px] leading-6 text-ink">{detail.briefing}</div>
                <div className="mt-4 rounded-xl border border-accent/20 bg-accent-soft/20 p-3">
                  <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-accent"><Target size={12} /> Your decision point</p>
                  <p className="mt-1 text-[13px] leading-6 text-ink">{detail.decision_prompt}</p>
                </div>
              </Card>

              {!result ? (
                <Card className="p-5">
                  <SectionHeading title="Commit before the reveal" description="The outcome is hidden until you submit. Short, specific answers beat essays." />
                  <div className="space-y-3">
                    <Field label="What would you do, and why?">
                      <Textarea rows={3} value={form.prediction} onChange={(event) => setForm({ ...form, prediction: event.target.value })} placeholder="My decision is… because…" />
                    </Field>
                    <Field label="What outcome do you expect?">
                      <Textarea rows={2} value={form.expected_outcome} onChange={(event) => setForm({ ...form, expected_outcome: event.target.value })} />
                    </Field>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <Field label="What could go wrong?">
                        <Textarea rows={2} value={form.risks} onChange={(event) => setForm({ ...form, risks: event.target.value })} />
                      </Field>
                      <Field label="What information would change your mind?">
                        <Textarea rows={2} value={form.missing_info} onChange={(event) => setForm({ ...form, missing_info: event.target.value })} />
                      </Field>
                    </div>
                    <div className="flex justify-end">
                      <Button variant="primary" loading={submitting} disabled={!form.prediction.trim()} onClick={() => void attempt()}>Lock my decision & reveal</Button>
                    </div>
                  </div>
                </Card>
              ) : (
                <Card className="p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="flex items-center gap-2 text-sm font-semibold"><Sparkles size={15} className="text-accent" /> Outcome revealed</h3>
                    <Badge tone={result.score >= 0.7 ? 'success' : result.score >= 0.4 ? 'warning' : 'danger'}>decision quality {pct(result.score)}</Badge>
                  </div>
                  <ProgressBar className="mt-3" value={result.score} />
                  <div className="mt-4">
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">What actually happened</p>
                    <p className="mt-1 whitespace-pre-wrap rounded-xl border border-border bg-surface-2/40 p-3 text-[12px] leading-6 text-ink">{result.revealed_outcome}</p>
                  </div>
                  <div className="mt-3">
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Coach feedback</p>
                    <p className="mt-1 whitespace-pre-wrap text-[12px] leading-6 text-muted">{result.feedback}</p>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1">{result.evaluation_criteria.map((criterion) => <Badge key={criterion} tone="outline">{criterion}</Badge>)}</div>
                  <div className="mt-4 flex gap-2">
                    <Button variant="secondary" onClick={() => { setResult(null); setForm({ prediction: '', expected_outcome: '', risks: '', missing_info: '' }) }}>Try again with what I know now</Button>
                  </div>
                </Card>
              )}

              {detail.attempts.length > 0 && !result && (
                <Card className="p-5">
                  <SectionHeading title="Previous attempts" description="Scores are decision-process quality, not luck." />
                  <ul className="space-y-1.5">
                    {detail.attempts.map((entry) => (
                      <li key={entry.id} className="flex items-center justify-between rounded-lg border border-border px-3 py-2 text-[11px]">
                        <span className="text-muted">Attempt #{entry.id} · {formatDateTime(entry.created_at)}</span>
                        <Badge tone={entry.score >= 0.7 ? 'success' : 'warning'}>{pct(entry.score)}</Badge>
                      </li>
                    ))}
                  </ul>
                </Card>
              )}
            </div>
          )}
        </div>
      </div>

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="New simulation"
        description="The scenario is generated for this project and labelled as fictional or source-grounded. No historical outcome is invented."
        footer={<><Button variant="ghost" onClick={() => setCreateOpen(false)}>Cancel</Button><Button variant="primary" loading={creating} onClick={() => void create()}>Create</Button></>}
      >
        <div className="space-y-3">
          <Field label="Topic (optional)" hint="Leave empty to use the project's objective.">
            <Input value={createForm.topic} onChange={(event) => setCreateForm({ ...createForm, topic: event.target.value })} placeholder="e.g. negotiating a deadline with a client" />
          </Field>
          <Field label="Difficulty">
            <Select value={createForm.difficulty} onChange={(event) => setCreateForm({ ...createForm, difficulty: event.target.value })}>
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </Select>
          </Field>
          <p className="flex items-start gap-1.5 text-[10px] leading-4 text-muted"><Lightbulb size={11} className="mt-0.5 shrink-0" /> The local model designs the scenario. With library material present it may ground it in your documents, but it always labels the basis honestly.</p>
        </div>
      </Modal>
    </div>
  )
}
