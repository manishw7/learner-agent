import { useCallback, useEffect, useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'
import { AlertTriangle, CheckCircle2, ChevronDown, Download, Layers, Pencil, RotateCcw, Search, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { Mistake } from '../lib/types'
import { PageHeader, SectionHeading } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock } from '../components/ui/Feedback'
import { Field, Input, Select, Textarea } from '../components/ui/Form'
import { ConfirmDialog, Modal, Tabs } from '../components/ui/Modal'
import { formatDate, formatDateTime } from '../lib/utils'

type Filter = 'open' | 'resolved' | 'all'

interface Pattern {
  category: string
  count?: number
  open?: number
  summary?: string
  examples?: string[]
  concepts?: { concept: string; count: number }[]
}

export default function Mistakes() {
  const { projectId } = useParams()
  const id = Number(projectId)
  const { toast } = useApp()
  const [mistakes, setMistakes] = useState<Mistake[]>([])
  const [patterns, setPatterns] = useState<Pattern[]>([])
  const [filter, setFilter] = useState<Filter>('open')
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [expanded, setExpanded] = useState<Set<number>>(new Set())
  const [editing, setEditing] = useState<Mistake | null>(null)
  const [form, setForm] = useState({ correct_explanation: '', retest_question: '', error_category: 'conceptual', related_concepts: '', resolution_note: '', resolved: false })
  const [saving, setSaving] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<Mistake | null>(null)
  const [cardBusy, setCardBusy] = useState<number | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [mistakeData, patternData] = await Promise.all([
        api.get<{ mistakes: Mistake[] }>(`/projects/${id}/mistakes`),
        api.get<{ patterns: Pattern[] }>(`/projects/${id}/mistake-patterns`),
      ])
      setMistakes(mistakeData.mistakes)
      setPatterns(patternData.patterns)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load the mistake journal')
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => { void load() }, [load])

  const toggle = (mistakeId: number) => {
    setExpanded((current) => {
      const next = new Set(current)
      if (next.has(mistakeId)) next.delete(mistakeId)
      else next.add(mistakeId)
      return next
    })
  }

  const openEdit = (mistake: Mistake) => {
    setEditing(mistake)
    setForm({
      correct_explanation: mistake.correct_explanation,
      retest_question: mistake.retest_question,
      error_category: mistake.error_category,
      related_concepts: mistake.related_concepts.join(', '),
      resolution_note: mistake.resolution_note ?? '',
      resolved: Boolean(mistake.resolved),
    })
  }

  const save = async () => {
    if (!editing) return
    setSaving(true)
    try {
      await api.patch(`/mistakes/${editing.id}`, {
        correct_explanation: form.correct_explanation,
        retest_question: form.retest_question,
        error_category: form.error_category,
        related_concepts: form.related_concepts.split(',').map((item) => item.trim()).filter(Boolean),
        resolution_note: form.resolution_note || null,
        resolved: form.resolved,
      })
      setEditing(null)
      await load()
      toast('Mistake updated', { tone: 'success' })
    } catch (err) {
      toast('Could not update', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setSaving(false)
    }
  }

  const quickResolve = async (mistake: Mistake) => {
    await api.patch(`/mistakes/${mistake.id}`, { resolved: !mistake.resolved })
    await load()
  }

  const remove = async () => {
    if (!deleteTarget) return
    await api.delete(`/mistakes/${deleteTarget.id}`)
    setDeleteTarget(null)
    await load()
  }

  const makeCard = async (mistake: Mistake) => {
    setCardBusy(mistake.id)
    try {
      await api.post(`/mistakes/${mistake.id}/make-card`)
      toast('Added to your review queue', { tone: 'success' })
    } catch (err) {
      toast('Could not create the card', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setCardBusy(null)
    }
  }

  const filtered = useMemo(() => {
    return mistakes.filter((mistake) => {
      if (filter === 'open' && mistake.resolved) return false
      if (filter === 'resolved' && !mistake.resolved) return false
      if (search) {
        const haystack = `${mistake.task} ${mistake.correct_explanation} ${mistake.related_concepts.join(' ')} ${mistake.error_category}`.toLowerCase()
        if (!haystack.includes(search.toLowerCase())) return false
      }
      return true
    })
  }, [mistakes, filter, search])

  const conceptPattern = patterns.find((pattern) => pattern.category === 'concepts')
  const categoryPatterns = patterns.filter((pattern) => pattern.category !== 'concepts')
  const openCount = mistakes.filter((mistake) => !mistake.resolved).length

  return (
    <div>
      <PageHeader
        eyebrow="Mistake journal"
        title="Errors are data, not verdicts"
        description="Every wrong answer worth learning from is kept with your original reasoning and a correction. Patterns here drive what the teacher focuses on next."
        actions={
          <>
            <a href={`/api/projects/${id}/mistakes/export?format=csv`} download className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-border px-3 text-xs text-muted transition hover:bg-surface-2 hover:text-ink"><Download size={13} /> CSV</a>
            <a href={`/api/projects/${id}/mistakes/export?format=json`} download className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-border px-3 text-xs text-muted transition hover:bg-surface-2 hover:text-ink"><Download size={13} /> JSON</a>
          </>
        }
      />

      {error && <ErrorNotice message={error} />}

      {categoryPatterns.length > 0 && (
        <Card className="mb-4 p-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-muted"><AlertTriangle size={12} className="text-warning" /> Observed patterns</span>
            {categoryPatterns.map((pattern) => (
              <Badge key={pattern.category} tone="warning">{pattern.category}: {pattern.count}{pattern.open ? ` · ${pattern.open} open` : ''}</Badge>
            ))}
            {conceptPattern?.concepts?.map((item) => <Badge key={item.concept}>{item.concept} × {item.count}</Badge>)}
          </div>
          <p className="mt-2 text-[11px] leading-5 text-muted">
            Patterns are counted from your recorded mistakes, not guessed. The teacher uses them when planning the next lesson.
          </p>
        </Card>
      )}

      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <Tabs
          tabs={[
            { id: 'open', label: 'Open', count: openCount },
            { id: 'resolved', label: 'Resolved', count: mistakes.length - openCount },
            { id: 'all', label: 'All', count: mistakes.length },
          ]}
          value={filter}
          onChange={(value) => setFilter(value as Filter)}
        />
        <div className="relative">
          <Search size={13} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-muted" />
          <Input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search mistakes…" className="h-8 w-56 pl-8 text-xs" />
        </div>
      </div>

      {loading ? <LoadingBlock label="Opening the journal…" /> : filtered.length === 0 ? (
        <EmptyState
          icon={<CheckCircle2 size={18} />}
          title={filter === 'open' ? 'No open mistakes' : 'Nothing here yet'}
          description="Mistakes are captured automatically during practice and teaching. They also become retest flashcards."
        />
      ) : (
        <ul className="space-y-2">
          {filtered.map((mistake) => {
            const isOpen = expanded.has(mistake.id)
            return (
              <li key={mistake.id}>
                <Card className="overflow-hidden">
                  <button onClick={() => toggle(mistake.id)} className="flex w-full items-start gap-3 px-4 py-3 text-left">
                    <span className={`mt-1 h-2 w-2 shrink-0 rounded-full ${mistake.resolved ? 'bg-success' : 'bg-warning'}`} />
                    <span className="min-w-0 flex-1">
                      <span className="block text-xs font-medium leading-5 text-ink">{mistake.task}</span>
                      <span className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[10px] text-muted">
                        <Badge tone={mistake.resolved ? 'success' : 'warning'}>{mistake.resolved ? 'resolved' : 'open'}</Badge>
                        <Badge tone="outline">{mistake.error_category}</Badge>
                        {mistake.hint_level > 0 && <Badge>hint {mistake.hint_level}</Badge>}
                        {mistake.confidence !== null && <span>confidence {Math.round((mistake.confidence ?? 0) * 100)}%</span>}
                        <span>· {formatDateTime(mistake.created_at)}</span>
                        {mistake.source && <span>· from {mistake.source}</span>}
                      </span>
                    </span>
                    <ChevronDown size={14} className={`mt-1 shrink-0 text-muted transition ${isOpen ? 'rotate-180' : ''}`} />
                  </button>
                  {isOpen && (
                    <div className="border-t border-border px-4 py-3">
                      <div className="grid gap-3 sm:grid-cols-2">
                        <div>
                          <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Your answer</p>
                          <p className="mt-1 whitespace-pre-wrap text-[11px] leading-5 text-ink">{mistake.learner_answer || '(not recorded)'}</p>
                        </div>
                        <div>
                          <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Correction</p>
                          <p className="mt-1 whitespace-pre-wrap text-[11px] leading-5 text-ink">{mistake.correct_explanation || '(not recorded)'}</p>
                        </div>
                        {mistake.reasoning && (
                          <div className="sm:col-span-2">
                            <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Original reasoning</p>
                            <p className="mt-1 whitespace-pre-wrap text-[11px] leading-5 text-muted">{mistake.reasoning}</p>
                          </div>
                        )}
                        {mistake.retest_question && (
                          <div className="sm:col-span-2 rounded-lg border border-border bg-surface-2/30 p-2.5">
                            <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Retest question</p>
                            <p className="mt-1 text-[11px] leading-5 text-ink">{mistake.retest_question}</p>
                          </div>
                        )}
                        {mistake.related_concepts.length > 0 && (
                          <div className="sm:col-span-2 flex flex-wrap gap-1">{mistake.related_concepts.map((concept) => <Badge key={concept}>{concept}</Badge>)}</div>
                        )}
                        {mistake.resolution_note && <p className="sm:col-span-2 text-[11px] text-muted">Resolution: {mistake.resolution_note}</p>}
                      </div>
                      <div className="mt-3 flex flex-wrap gap-1.5 border-t border-border pt-3">
                        <Button size="sm" variant="secondary" loading={cardBusy === mistake.id} onClick={() => void makeCard(mistake)}><Layers size={12} /> Make flashcard</Button>
                        <Button size="sm" variant="ghost" onClick={() => void quickResolve(mistake)}>{mistake.resolved ? <><RotateCcw size={12} /> Reopen</> : <><CheckCircle2 size={12} /> Mark resolved</>}</Button>
                        <Button size="sm" variant="ghost" onClick={() => openEdit(mistake)}><Pencil size={12} /> Edit</Button>
                        <Button size="sm" variant="ghost" className="text-danger hover:text-danger" onClick={() => setDeleteTarget(mistake)}><Trash2 size={12} /> Delete</Button>
                        <span className="ml-auto text-[10px] text-muted">Retest after {formatDate(mistake.review_date)}</span>
                      </div>
                    </div>
                  )}
                </Card>
              </li>
            )
          })}
        </ul>
      )}

      <Modal
        open={editing !== null}
        onClose={() => setEditing(null)}
        title="Edit mistake"
        description="Fix the correction, sharpen the retest, or resolve it with a note."
        footer={<><Button variant="ghost" onClick={() => setEditing(null)}>Cancel</Button><Button variant="primary" loading={saving} onClick={() => void save()}>Save</Button></>}
      >
        <div className="space-y-3">
          <Field label="Correct explanation"><Textarea rows={4} value={form.correct_explanation} onChange={(event) => setForm({ ...form, correct_explanation: event.target.value })} /></Field>
          <Field label="Retest question"><Textarea rows={2} value={form.retest_question} onChange={(event) => setForm({ ...form, retest_question: event.target.value })} /></Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Error category">
              <Select value={form.error_category} onChange={(event) => setForm({ ...form, error_category: event.target.value })}>
                {['conceptual', 'procedural', 'factual', 'careless', 'prerequisite_gap'].map((category) => <option key={category} value={category}>{category}</option>)}
              </Select>
            </Field>
            <Field label="Related concepts" hint="Comma separated."><Input value={form.related_concepts} onChange={(event) => setForm({ ...form, related_concepts: event.target.value })} /></Field>
          </div>
          <Field label="Resolution note"><Input value={form.resolution_note} onChange={(event) => setForm({ ...form, resolution_note: event.target.value })} placeholder="What did you actually fix?" /></Field>
          <label className="flex items-center gap-2 text-xs text-ink">
            <input type="checkbox" checked={form.resolved} onChange={(event) => setForm({ ...form, resolved: event.target.checked })} className="accent-[hsl(var(--accent))]" />
            Mark as resolved
          </label>
        </div>
      </Modal>

      <ConfirmDialog
        open={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => void remove()}
        title="Delete this mistake?"
        danger
        confirmLabel="Delete"
        description={<>You will lose the correction and retest history for: <span className="text-ink">{deleteTarget?.task}</span></>}
      />
    </div>
  )
}
