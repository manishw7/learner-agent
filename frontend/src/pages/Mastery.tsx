import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  ArrowRight,
  BookOpen,
  GitBranch,
  Layers,
  Lock,
  MessageSquare,
  Pencil,
  Plus,
  RefreshCw,
  Sparkles,
  Target,
  Trash2,
} from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { Exercise, MasteryNode, MasteryPath, MasteryPathSummary } from '../lib/types'
import { PageHeader, SectionHeading } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock, ProgressBar } from '../components/ui/Feedback'
import { Field, Input, Select, Textarea } from '../components/ui/Form'
import { ConfirmDialog, Modal } from '../components/ui/Modal'
import { Markdown } from '../components/ui/Markdown'
import { cn, formatDateTime, pct, relativeTime } from '../lib/utils'

const STATUS_META: Record<string, { label: string; tone: 'outline' | 'accent' | 'warning' | 'success' | 'danger'; color: string }> = {
  not_started: { label: 'Not started', tone: 'outline', color: 'hsl(var(--muted))' },
  learning: { label: 'Learning', tone: 'accent', color: 'hsl(var(--accent))' },
  needs_revision: { label: 'Needs revision', tone: 'warning', color: 'hsl(var(--warning))' },
  demonstrated: { label: 'Demonstrated', tone: 'success', color: 'hsl(var(--success))' },
  verified: { label: 'Independently verified', tone: 'success', color: 'hsl(var(--accent))' },
}

function levelsFor(path: MasteryPath): Map<number, number> {
  const incoming = new Map<number, number[]>()
  path.nodes.forEach((node) => incoming.set(node.id, []))
  path.edges.forEach((edge) => incoming.get(edge.to)?.push(edge.from))
  const levels = new Map<number, number>()
  const resolve = (id: number, seen: Set<number>): number => {
    if (levels.has(id)) return levels.get(id)!
    if (seen.has(id)) return 0
    seen.add(id)
    const parents = incoming.get(id) ?? []
    const level = parents.length ? Math.max(...parents.map((parent) => resolve(parent, seen))) + 1 : 0
    levels.set(id, level)
    return level
  }
  path.nodes.forEach((node) => resolve(node.id, new Set()))
  return levels
}

function Graph({ path, onSelect }: { path: MasteryPath; onSelect: (node: MasteryNode) => void }) {
  const levels = useMemo(() => levelsFor(path), [path])
  const grouped = useMemo(() => {
    const map = new Map<number, MasteryNode[]>()
    path.nodes.forEach((node) => {
      const level = levels.get(node.id) ?? 0
      map.set(level, [...(map.get(level) ?? []), node])
    })
    return map
  }, [path, levels])
  const maxLevel = Math.max(0, ...levels.values())
  const maxRows = Math.max(1, ...[...grouped.values()].map((nodes) => nodes.length))
  const nodeWidth = 196
  const nodeHeight = 70
  const gapX = 70
  const gapY = 22
  const width = (maxLevel + 1) * (nodeWidth + gapX) + 40
  const height = maxRows * (nodeHeight + gapY) + 40
  const positions = new Map<number, { x: number; y: number }>()
  grouped.forEach((nodes, level) => {
    nodes.forEach((node, index) => {
      positions.set(node.id, { x: 20 + level * (nodeWidth + gapX), y: 20 + index * (nodeHeight + gapY) })
    })
  })

  return (
    <div className="overflow-x-auto rounded-2xl border border-border bg-surface p-2">
      <svg width={width} height={height} role="img" aria-label="Mastery prerequisite graph" className="min-w-full">
        {path.edges.map((edge, index) => {
          const from = positions.get(edge.from)
          const to = positions.get(edge.to)
          if (!from || !to) return null
          const x1 = from.x + nodeWidth
          const y1 = from.y + nodeHeight / 2
          const x2 = to.x
          const y2 = to.y + nodeHeight / 2
          const mid = (x1 + x2) / 2
          return (
            <path
              key={index}
              d={`M ${x1} ${y1} C ${mid} ${y1}, ${mid} ${y2}, ${x2} ${y2}`}
              fill="none"
              stroke="hsl(var(--border))"
              strokeWidth="1.4"
              markerEnd="url(#arrow)"
            />
          )
        })}
        <defs>
          <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 0 L 10 5 L 0 10 z" fill="hsl(var(--border))" />
          </marker>
        </defs>
        {path.nodes.map((node) => {
          const position = positions.get(node.id)!
          const meta = STATUS_META[node.status] ?? STATUS_META.not_started
          return (
            <g
              key={node.id}
              transform={`translate(${position.x}, ${position.y})`}
              onClick={() => onSelect(node)}
              className="cursor-pointer"
              role="button"
              tabIndex={0}
              onKeyDown={(event) => { if (event.key === 'Enter') onSelect(node) }}
              aria-label={`Knowledge point ${node.name}, ${meta.label}`}
            >
              <rect
                width={nodeWidth}
                height={nodeHeight}
                rx="12"
                fill="hsl(var(--surface-2) / 0.45)"
                stroke={node.locked ? 'hsl(var(--border))' : meta.color}
                strokeWidth={node.verified ? 2 : 1.2}
                strokeDasharray={node.locked ? '5 4' : undefined}
              />
              <circle cx="16" cy="18" r="5" fill={meta.color} opacity={node.locked ? 0.5 : 1} />
              <text x="28" y="21" fontSize="10" fill="hsl(var(--muted))">
                {node.kind}{node.locked ? ' · locked' : ''}
              </text>
              {node.name.slice(0, 26).match(/.{1,26}(\s|$)|.{1,26}/g)?.slice(0, 2).map((line, index) => (
                <text key={index} x="14" y={38 + index * 13} fontSize="11.5" fontWeight="600" fill="hsl(var(--ink))">
                  {line.trim()}
                </text>
              ))}
              <rect x="14" y={nodeHeight - 16} width={nodeWidth - 28} height="4" rx="2" fill="hsl(var(--border))" />
              <rect x="14" y={nodeHeight - 16} width={(nodeWidth - 28) * node.mastery_estimate} height="4" rx="2" fill={meta.color} />
              <text x={nodeWidth - 14} y={nodeHeight - 24} fontSize="9" textAnchor="end" fill="hsl(var(--muted))">
                {Math.round(node.mastery_estimate * 100)}%{node.verified ? ' ✓' : ''}
              </text>
              {node.locked && <text x={nodeWidth - 14} y="21" fontSize="9" textAnchor="end" fill="hsl(var(--muted))">locked</text>}
            </g>
          )
        })}
      </svg>
    </div>
  )
}

export default function Mastery() {
  const { projectId } = useParams()
  const projectIdNumber = Number(projectId)
  const { toast } = useApp()
  const navigate = useNavigate()
  const [paths, setPaths] = useState<MasteryPathSummary[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [path, setPath] = useState<MasteryPath | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [generateOpen, setGenerateOpen] = useState(false)
  const [generateForm, setGenerateForm] = useState({ objective: '', node_limit: 18, extra_instructions: '', reasoning_mode: 'deep' })
  const [generating, setGenerating] = useState(false)
  const [node, setNode] = useState<MasteryNode | null>(null)
  const [nodeLoading, setNodeLoading] = useState(false)
  const [editOpen, setEditOpen] = useState(false)
  const [editForm, setEditForm] = useState({ name: '', explanation: '', kind: 'concept', objectives: '', diagnostic_question: '' })
  const [prereqOpen, setPrereqOpen] = useState(false)
  const [prereqSelection, setPrereqSelection] = useState<number[]>([])
  const [addOpen, setAddOpen] = useState(false)
  const [addForm, setAddForm] = useState({ name: '', explanation: '', kind: 'concept' })
  const [deleteTarget, setDeleteTarget] = useState<MasteryNode | null>(null)
  const [exercise, setExercise] = useState<Exercise | null>(null)
  const [practiceAnswer, setPracticeAnswer] = useState('')
  const [practiceResult, setPracticeResult] = useState<Record<string, unknown> | null>(null)
  const [practiceBusy, setPracticeBusy] = useState(false)
  const [evidenceForm, setEvidenceForm] = useState({ kind: 'practice', score: 0.7, independent: true, note: '' })

  const loadPath = useCallback(async (id: number) => {
    const data = await api.get<{ path: MasteryPath }>(`/mastery-paths/${id}`)
    setPath(data.path)
  }, [])

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const data = await api.get<{ paths: MasteryPathSummary[] }>(`/projects/${projectIdNumber}/mastery-paths`)
      setPaths(data.paths)
      const nextId = selectedId && data.paths.some((entry) => entry.id === selectedId) ? selectedId : data.paths[0]?.id ?? null
      setSelectedId(nextId)
      if (nextId) await loadPath(nextId)
      else setPath(null)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load mastery paths')
    } finally {
      setLoading(false)
    }
  }, [projectIdNumber, selectedId, loadPath])

  useEffect(() => { void load() }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const choosePath = async (id: number) => {
    setSelectedId(id)
    try { await loadPath(id) } catch (err) { toast('Could not open path', { description: err instanceof Error ? err.message : undefined, tone: 'error' }) }
  }

  const generate = async () => {
    setGenerating(true)
    try {
      const data = await api.post<{ path: MasteryPath }>(`/projects/${projectIdNumber}/mastery-paths/generate`, generateForm)
      setGenerateOpen(false)
      setGenerateForm({ objective: '', node_limit: 18, extra_instructions: '', reasoning_mode: 'deep' })
      setPaths((current) => [{
        id: data.path.id, project_id: data.path.project_id, title: data.path.title,
        objective: data.path.objective, status: data.path.status, created_at: data.path.created_at,
        node_count: data.path.nodes.length, verified_count: 0, average_mastery: 0,
      }, ...current])
      setSelectedId(data.path.id)
      setPath(data.path)
      toast('Mastery Path created', { description: `${data.path.nodes.length} knowledge points.`, tone: 'success' })
    } catch (err) {
      toast('Could not generate the path', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setGenerating(false)
    }
  }

  const openNode = async (id: number, keepPractice = false) => {
    setNodeLoading(true)
    if (!keepPractice) {
      setExercise(null)
      setPracticeResult(null)
    }
    try {
      const data = await api.get<{ node: MasteryNode }>(`/mastery-nodes/${id}`)
      setNode(data.node)
    } catch (err) {
      toast('Could not open the knowledge point', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setNodeLoading(false)
    }
  }

  const refreshNodeAndPath = async (id: number, keepPractice = false) => {
    await openNode(id, keepPractice)
    if (selectedId) await loadPath(selectedId)
  }

  const saveNode = async () => {
    if (!node) return
    try {
      await api.patch(`/mastery-nodes/${node.id}`, {
        ...editForm,
        objectives: editForm.objectives.split(',').map((item) => item.trim()).filter(Boolean),
      })
      setEditOpen(false)
      await refreshNodeAndPath(node.id)
      toast('Knowledge point updated')
    } catch (err) {
      toast('Could not update', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const savePrereqs = async () => {
    if (!node) return
    try {
      await api.put(`/mastery-nodes/${node.id}/prerequisites`, { prerequisite_ids: prereqSelection })
      setPrereqOpen(false)
      await refreshNodeAndPath(node.id)
      toast('Prerequisites updated')
    } catch (err) {
      toast('Could not update prerequisites', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const addNode = async () => {
    if (!path) return
    try {
      await api.post(`/mastery-paths/${path.id}/nodes`, addForm)
      setAddOpen(false)
      setAddForm({ name: '', explanation: '', kind: 'concept' })
      await loadPath(path.id)
      toast('Knowledge point added')
    } catch (err) {
      toast('Could not add node', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const removeNode = async () => {
    if (!deleteTarget) return
    try {
      await api.delete(`/mastery-nodes/${deleteTarget.id}?confirm=true`)
      setDeleteTarget(null)
      setNode(null)
      if (selectedId) await loadPath(selectedId)
      toast('Knowledge point deleted')
    } catch (err) {
      toast('Could not delete', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const recordEvidence = async () => {
    if (!node) return
    try {
      await api.post(`/mastery-nodes/${node.id}/evidence`, evidenceForm)
      await refreshNodeAndPath(node.id)
      toast('Evidence recorded')
    } catch (err) {
      toast('Could not record evidence', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const generatePractice = async () => {
    if (!node) return
    setPracticeBusy(true)
    setPracticeResult(null)
    try {
      const data = await api.post<{ exercise: Exercise }>(`/mastery-nodes/${node.id}/practice`, { kind: 'quiz', difficulty: 'medium' })
      setExercise(data.exercise)
      setPracticeAnswer('')
    } catch (err) {
      toast('Could not generate practice', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setPracticeBusy(false)
    }
  }

  const submitPractice = async () => {
    if (!exercise || !practiceAnswer.trim()) return
    setPracticeBusy(true)
    try {
      const data = await api.post<Record<string, unknown>>(`/exercises/${exercise.id}/attempts`, { answer: practiceAnswer, hint_level: 0 })
      if (node) await refreshNodeAndPath(node.id, true)
      setPracticeResult(data)
    } catch (err) {
      toast('Could not grade the answer', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setPracticeBusy(false)
    }
  }

  const makeCards = async () => {
    if (!node) return
    try {
      const data = await api.post<{ cards: { id: number }[] }>(`/mastery-nodes/${node.id}/review-cards`, { count: 3 })
      toast(`${data.cards.length} review card(s) added`, { description: 'Tagged to this knowledge point; FSRS will schedule them.', tone: 'success' })
      await refreshNodeAndPath(node.id)
    } catch (err) {
      toast('Could not create cards', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const startDiagnostic = async () => {
    if (!node) return
    try {
      const data = await api.post<{ session: { id: number } }>(`/mastery-nodes/${node.id}/diagnostic-session`)
      navigate(`/projects/${projectIdNumber}/teach?session=${data.session.id}`)
    } catch (err) {
      toast('Could not start the diagnostic', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const stats = path?.stats ?? {}
  const otherNodes = path?.nodes.filter((entry) => entry.id !== node?.id) ?? []

  return (
    <div>
      <PageHeader
        eyebrow="Mastery Paths"
        title="Know exactly what you have mastered"
        description="A prerequisite graph of knowledge points. Evidence from practice, reviews and assessments decides the status; completing a lesson does not."
        actions={<Button variant="primary" onClick={() => setGenerateOpen(true)}><Sparkles size={15} /> Generate path</Button>}
      />

      {error && <ErrorNotice message={error} />}
      {loading ? <LoadingBlock label="Loading mastery paths…" /> : paths.length === 0 ? (
        <EmptyState
          icon={<GitBranch size={18} />}
          title="No Mastery Path yet"
          description="Turn your objective into a dependency graph of knowledge points, then master them one by one with evidence."
          action={<Button variant="primary" onClick={() => setGenerateOpen(true)}>Generate your first path</Button>}
        />
      ) : (
        <>
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <Select className="h-8 w-72 text-xs" value={selectedId ?? ''} onChange={(event) => void choosePath(Number(event.target.value))} aria-label="Mastery path">
              {paths.map((entry) => <option key={entry.id} value={entry.id}>{entry.title} · {entry.node_count} points</option>)}
            </Select>
            {path && <Badge tone="accent">{path.status}</Badge>}
            <span className="text-[11px] text-muted">{path ? path.objective : ''}</span>
            <div className="ml-auto flex gap-1.5">
              <Button size="sm" variant="ghost" onClick={() => setAddOpen(true)} disabled={!path}><Plus size={12} /> Add point</Button>
            </div>
          </div>

          <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
            {[
              ['Points', stats.total ?? 0],
              ['Verified', stats.verified ?? 0],
              ['Demonstrated', stats.demonstrated ?? 0],
              ['Learning', stats.learning ?? 0],
              ['Locked', stats.locked ?? 0],
              ['Avg mastery', pct(stats.average_mastery ?? 0)],
            ].map(([label, value]) => (
              <Card key={String(label)} className="px-3 py-2.5">
                <p className="text-[9px] uppercase tracking-wider text-muted">{label}</p>
                <p className="mt-0.5 text-lg font-semibold">{value}</p>
              </Card>
            ))}
          </div>

          {path && <div data-tour="mastery-graph"><Graph path={path} onSelect={(entry) => void openNode(entry.id)} /></div>}

          <div className="mt-3 flex flex-wrap items-center gap-3 text-[10px] text-muted">
            {Object.entries(STATUS_META).map(([key, meta]) => (
              <span key={key} className="flex items-center gap-1"><span className="h-2 w-2 rounded-full" style={{ background: meta.color }} /> {meta.label}</span>
            ))}
            <span className="flex items-center gap-1"><Lock size={10} /> locked = an unmet prerequisite</span>
            <span>Click any node to open its workspace.</span>
          </div>
        </>
      )}

      <Modal
        open={generateOpen}
        onClose={() => setGenerateOpen(false)}
        title="Generate a Mastery Path"
        description="The local model drafts a prerequisite graph from your objective. You can then edit every node and edge."
        footer={<><Button variant="ghost" onClick={() => setGenerateOpen(false)}>Cancel</Button><Button variant="primary" loading={generating} onClick={() => void generate()}>Generate</Button></>}
      >
        <div className="space-y-3">
          <Field label="Objective" hint="Defaults to the project objective if left empty.">
            <Textarea rows={2} value={generateForm.objective} onChange={(event) => setGenerateForm({ ...generateForm, objective: event.target.value })} placeholder="e.g. Understand transformers well enough to implement attention" />
          </Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Knowledge points"><Input type="number" min={5} max={40} value={generateForm.node_limit} onChange={(event) => setGenerateForm({ ...generateForm, node_limit: Number(event.target.value) })} /></Field>
            <Field label="Reasoning" hint="Deep is recommended for planning.">
              <Select value={generateForm.reasoning_mode} onChange={(event) => setGenerateForm({ ...generateForm, reasoning_mode: event.target.value })}>
                <option value="fast">Fast</option><option value="deep">Deep</option>
              </Select>
            </Field>
          </div>
          <Field label="Extra instructions"><Textarea rows={2} value={generateForm.extra_instructions} onChange={(event) => setGenerateForm({ ...generateForm, extra_instructions: event.target.value })} /></Field>
          <p className="text-[10px] leading-4 text-muted">Generation uses your project objective, memories and library excerpts. It may take a minute or two in Deep mode.</p>
        </div>
      </Modal>

      <Modal
        open={node !== null}
        onClose={() => setNode(null)}
        title={node?.name ?? 'Knowledge point'}
        description={node ? `${node.kind} · ${STATUS_META[node.status]?.label} · mastery estimate ${pct(node.mastery_estimate)}${node.verified ? ' · independently verified' : ''}` : undefined}
        size="lg"
        footer={node && (
          <>
            <Button variant="ghost" className="text-danger hover:text-danger" onClick={() => setDeleteTarget(node)}><Trash2 size={13} /> Delete</Button>
            <div className="flex-1" />
            <Button variant="secondary" onClick={() => { setEditForm({ name: node.name, explanation: node.explanation, kind: node.kind, objectives: node.objectives.join(', '), diagnostic_question: node.diagnostic_question }); setEditOpen(true) }}><Pencil size={13} /> Edit</Button>
            <Button variant="primary" onClick={() => void startDiagnostic()}><MessageSquare size={13} /> Diagnostic session</Button>
          </>
        )}
      >
        {nodeLoading || !node ? <LoadingBlock /> : (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-1.5">
              <Badge tone={STATUS_META[node.status]?.tone}>{STATUS_META[node.status]?.label}</Badge>
              {node.locked && <Badge tone="warning"><Lock size={10} /> locked by prerequisites</Badge>}
              {node.learner_override ? <Badge tone="outline">learner override</Badge> : null}
              <Badge tone="outline">{node.evidence?.length ?? 0} evidence events</Badge>
              <Badge tone="outline">{node.cards?.length ?? 0} cards</Badge>
            </div>

            <Markdown content={node.explanation || '_No explanation yet._'} />

            {node.objectives.length > 0 && (
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Objectives</p>
                <ul className="mt-1 list-disc pl-5 text-[12px] leading-6 text-ink">{node.objectives.map((objective) => <li key={objective}>{objective}</li>)}</ul>
              </div>
            )}

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl border border-border p-3">
                <p className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-muted">Prerequisites <button onClick={() => { setPrereqSelection(node.prerequisites.map((entry) => entry.id)); setPrereqOpen(true) }} className="text-accent hover:underline">edit</button></p>
                {node.prerequisites.length === 0 ? <p className="mt-1 text-[11px] text-muted">None: this is a root point.</p> : (
                  <ul className="mt-1 space-y-1">{node.prerequisites.map((entry) => <li key={entry.id}><button onClick={() => void openNode(entry.id)} className="text-[11px] text-ink hover:text-accent">{entry.name} <span className="text-muted">({entry.status})</span></button></li>)}</ul>
                )}
              </div>
              <div className="rounded-xl border border-border p-3">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Unlocks</p>
                {node.dependents.length === 0 ? <p className="mt-1 text-[11px] text-muted">Nothing depends on this yet.</p> : (
                  <ul className="mt-1 space-y-1">{node.dependents.map((entry) => <li key={entry.id}><button onClick={() => void openNode(entry.id)} className="text-[11px] text-ink hover:text-accent">{entry.name}</button></li>)}</ul>
                )}
              </div>
            </div>

            {node.diagnostic_question && (
              <div className="rounded-xl border border-accent/20 bg-accent-soft/20 p-3">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-accent">Diagnostic question</p>
                <p className="mt-1 text-[12px] leading-6 text-ink">{node.diagnostic_question}</p>
              </div>
            )}

            <div className="rounded-xl border border-border p-3">
              <SectionHeading title="Practice & evidence" description="Python grades; every event is stored." />
              <div className="flex flex-wrap gap-1.5">
                <Button size="sm" variant="secondary" loading={practiceBusy} onClick={() => void generatePractice()}><RefreshCw size={12} /> Generate practice</Button>
                <Button size="sm" variant="ghost" onClick={() => void makeCards()}><Layers size={12} /> Create review cards</Button>
              </div>
              {exercise && (
                <div className="mt-3 rounded-lg border border-border bg-surface-2/30 p-3">
                  <Markdown content={exercise.prompt} />
                  <Textarea rows={3} className="mt-2" value={practiceAnswer} onChange={(event) => setPracticeAnswer(event.target.value)} placeholder="Your answer…" />
                  <div className="mt-2 flex justify-end"><Button size="sm" variant="primary" loading={practiceBusy} disabled={!practiceAnswer.trim()} onClick={() => void submitPractice()}>Submit</Button></div>
                  {practiceResult && (
                    <div className="mt-2 rounded-lg border border-border p-2 text-[11px] leading-5">
                      <p>Score: <strong>{pct(Number(practiceResult.score ?? 0))}</strong></p>
                      <p className="text-muted">{String(practiceResult.feedback ?? '')}</p>
                    </div>
                  )}
                </div>
              )}
              <div className="mt-3 grid gap-2 border-t border-border pt-3 sm:grid-cols-[1fr_1fr_auto_auto]">
                <Select className="h-8 text-xs" value={evidenceForm.kind} onChange={(event) => setEvidenceForm({ ...evidenceForm, kind: event.target.value })} aria-label="Evidence kind">
                  {['practice', 'recall', 'application', 'assessment', 'review', 'manual'].map((kind) => <option key={kind} value={kind}>{kind}</option>)}
                </Select>
                <Input className="h-8 text-xs" value={evidenceForm.note} onChange={(event) => setEvidenceForm({ ...evidenceForm, note: event.target.value })} placeholder="Note (optional)" />
                <Input className="h-8 w-20 text-xs" type="number" min={0} max={1} step={0.1} value={evidenceForm.score} onChange={(event) => setEvidenceForm({ ...evidenceForm, score: Number(event.target.value) })} aria-label="Evidence score" />
                <Button size="sm" onClick={() => void recordEvidence()}>Record</Button>
              </div>
              <label className="mt-2 flex items-center gap-2 text-[10px] text-muted">
                <input type="checkbox" checked={evidenceForm.independent} onChange={(event) => setEvidenceForm({ ...evidenceForm, independent: event.target.checked })} className="accent-[hsl(var(--accent))]" />
                This evidence was produced without hints or help.
              </label>
            </div>

            {node.evidence && node.evidence.length > 0 && (
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Evidence history</p>
                <ul className="mt-1 max-h-48 space-y-1 overflow-y-auto">
                  {node.evidence.map((event) => (
                    <li key={event.id} className="flex items-center justify-between gap-2 rounded-md border border-border px-2 py-1.5 text-[10px]">
                      <span className="flex items-center gap-1.5"><Badge tone="outline">{event.kind}</Badge>{event.independent ? <Badge tone="success">independent</Badge> : null}<span className="text-muted">{event.note || event.source_type}</span></span>
                      <span className="shrink-0 text-muted">{pct(event.score)} · {formatDateTime(event.created_at)}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </Modal>

      <Modal
        open={editOpen}
        onClose={() => setEditOpen(false)}
        title="Edit knowledge point"
        footer={<><Button variant="ghost" onClick={() => setEditOpen(false)}>Cancel</Button><Button variant="primary" onClick={() => void saveNode()}>Save</Button></>}
      >
        <div className="space-y-3">
          <Field label="Name"><Input value={editForm.name} onChange={(event) => setEditForm({ ...editForm, name: event.target.value })} /></Field>
          <Field label="Explanation"><Textarea rows={4} value={editForm.explanation} onChange={(event) => setEditForm({ ...editForm, explanation: event.target.value })} /></Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Kind">
              <Select value={editForm.kind} onChange={(event) => setEditForm({ ...editForm, kind: event.target.value })}>
                {['memory', 'concept', 'procedure', 'design'].map((kind) => <option key={kind} value={kind}>{kind}</option>)}
              </Select>
            </Field>
            <Field label="Objectives" hint="Comma separated."><Input value={editForm.objectives} onChange={(event) => setEditForm({ ...editForm, objectives: event.target.value })} /></Field>
          </div>
          <Field label="Diagnostic question"><Textarea rows={2} value={editForm.diagnostic_question} onChange={(event) => setEditForm({ ...editForm, diagnostic_question: event.target.value })} /></Field>
        </div>
      </Modal>

      <Modal
        open={prereqOpen}
        onClose={() => setPrereqOpen(false)}
        title="Edit prerequisites"
        description="Cycles are rejected automatically by Python."
        footer={<><Button variant="ghost" onClick={() => setPrereqOpen(false)}>Cancel</Button><Button variant="primary" onClick={() => void savePrereqs()}>Save</Button></>}
      >
        <div className="max-h-72 space-y-1 overflow-y-auto">
          {otherNodes.map((entry) => (
            <label key={entry.id} className="flex items-center gap-2 rounded-md px-2 py-1.5 text-[11px] hover:bg-surface-2">
              <input
                type="checkbox"
                checked={prereqSelection.includes(entry.id)}
                onChange={(event) => setPrereqSelection((current) => event.target.checked ? [...current, entry.id] : current.filter((id) => id !== entry.id))}
                className="accent-[hsl(var(--accent))]"
              />
              {entry.name}
              <span className="ml-auto text-[9px] text-muted">{entry.status}</span>
            </label>
          ))}
        </div>
      </Modal>

      <Modal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        title="Add a knowledge point"
        footer={<><Button variant="ghost" onClick={() => setAddOpen(false)}>Cancel</Button><Button variant="primary" onClick={() => void addNode()} disabled={!addForm.name.trim()}>Add</Button></>}
      >
        <div className="space-y-3">
          <Field label="Name"><Input value={addForm.name} onChange={(event) => setAddForm({ ...addForm, name: event.target.value })} /></Field>
          <Field label="Explanation"><Textarea rows={3} value={addForm.explanation} onChange={(event) => setAddForm({ ...addForm, explanation: event.target.value })} /></Field>
          <Field label="Kind">
            <Select value={addForm.kind} onChange={(event) => setAddForm({ ...addForm, kind: event.target.value })}>
              {['memory', 'concept', 'procedure', 'design'].map((kind) => <option key={kind} value={kind}>{kind}</option>)}
            </Select>
          </Field>
        </div>
      </Modal>

      <ConfirmDialog
        open={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => void removeNode()}
        title="Delete this knowledge point?"
        danger
        confirmLabel="Delete"
        description={<>The node, its evidence and its prerequisite edges will be erased. <span className="text-ink">{deleteTarget?.name}</span></>}
      />
    </div>
  )
}
