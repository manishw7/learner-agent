import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ArchiveRestore, ArrowRight, CalendarClock, Plus, RotateCcw, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { DashboardData, Project } from '../lib/types'
import { PageHeader, SectionHeading } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, ProgressBar } from '../components/ui/Feedback'
import { Field, Input, Select, Textarea } from '../components/ui/Form'
import { Modal, ConfirmDialog } from '../components/ui/Modal'
import { formatDate, pct } from '../lib/utils'

interface Feasibility {
  available_hours: number | null
  estimated_hours: number | null
  warnings: string[]
}

const EXAMPLES = [
  { label: 'German to B2', name: 'German', objective: 'Hold a 20-minute everyday conversation in German and understand a B2 article without a dictionary.', start: 'A0', target: 'B2' },
  { label: 'IELTS Academic', name: 'IELTS Academic', objective: 'Score Band 8 in IELTS Academic (Listening, Reading, Writing, Speaking).', start: '6.5', target: '8.0' },
  { label: 'Deep Learning', name: 'Deep Learning', objective: 'Explain backpropagation, derive the gradients, implement a small neural network and debug it without AI assistance.', start: 'beginner', target: 'applied' },
  { label: 'GRE Quant', name: 'GRE', objective: 'Score 168+ in GRE Quantitative Reasoning under timed conditions.', start: '155', target: '168' },
]

export default function Projects() {
  const { projects, refreshProjects } = useApp()
  const [stats, setStats] = useState<Record<number, { progress: number; mastery: number; due: number }>>({})
  const [showArchived, setShowArchived] = useState(false)
  const [archived, setArchived] = useState<Project[]>([])
  const [open, setOpen] = useState(false)
  const [searchParams, setSearchParams] = useSearchParams()
  const [form, setForm] = useState({ name: '', objective: '', description: '', start_level: '', target_level: '', deadline: '', weekly_minutes: 300 })
  const [feasibility, setFeasibility] = useState<Feasibility | null>(null)
  const [checking, setChecking] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Project | null>(null)
  const navigate = useNavigate()

  useEffect(() => {
    if (searchParams.get('new') === '1') {
      setOpen(true)
      searchParams.delete('new')
      setSearchParams(searchParams, { replace: true })
    }
  }, [searchParams, setSearchParams])

  useEffect(() => {
    api.get<DashboardData>('/dashboard?minutes=30')
      .then((data) => {
        const map: Record<number, { progress: number; mastery: number; due: number }> = {}
        data.projects.forEach((entry) => {
          map[entry.project.id] = { progress: entry.stats.progress_pct, mastery: entry.stats.mastery, due: entry.due_reviews }
        })
        setStats(map)
      })
      .catch(() => undefined)
  }, [projects.length])

  const loadArchived = () => {
    api.get<{ projects: Project[] }>('/projects?include_archived=true')
      .then((data) => setArchived(data.projects.filter((project) => project.status !== 'active')))
      .catch(() => undefined)
  }

  useEffect(() => {
    if (showArchived) loadArchived()
  }, [showArchived, projects.length])

  useEffect(() => {
    if (!open) return
    const timer = window.setTimeout(() => {
      setChecking(true)
      api.post<Feasibility>('/projects/feasibility', {
        start_level: form.start_level, target_level: form.target_level,
        deadline: form.deadline || null, weekly_minutes: Number(form.weekly_minutes) || 0,
      }).then(setFeasibility).catch(() => setFeasibility(null)).finally(() => setChecking(false))
    }, 450)
    return () => window.clearTimeout(timer)
  }, [form.start_level, form.target_level, form.deadline, form.weekly_minutes, open])

  const resetForm = () => {
    setForm({ name: '', objective: '', description: '', start_level: '', target_level: '', deadline: '', weekly_minutes: 300 })
    setFeasibility(null)
    setError(null)
  }

  const submit = async () => {
    if (!form.name.trim()) { setError('Give the project a name.'); return }
    setSaving(true)
    setError(null)
    try {
      const result = await api.post<{ project: Project }>('/projects', {
        ...form,
        weekly_minutes: Number(form.weekly_minutes) || 0,
        deadline: form.deadline || null,
      })
      await refreshProjects()
      setOpen(false)
      resetForm()
      navigate(`/projects/${result.project.id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create the project')
    } finally {
      setSaving(false)
    }
  }

  const archive = async (project: Project) => {
    await api.post(`/projects/${project.id}/archive`)
    await refreshProjects()
    loadArchived()
  }

  const restore = async (project: Project) => {
    await api.post(`/projects/${project.id}/restore`)
    await refreshProjects()
    loadArchived()
  }

  const remove = async () => {
    if (!deleteTarget) return
    await api.delete(`/projects/${deleteTarget.id}?confirm=true`)
    setDeleteTarget(null)
    await refreshProjects()
    loadArchived()
  }

  const activeCards = useMemo(() => projects, [projects])

  return (
    <div>
      <PageHeader
        eyebrow="Learning projects"
        title="Everything you're learning"
        description="Each project is its own workspace: separate curriculum, mistakes, memories and review queue. Nothing leaks between them unless you link them."
        actions={<Button variant="primary" onClick={() => setOpen(true)}><Plus size={15} /> New project</Button>}
      />

      {activeCards.length === 0 ? (
        <EmptyState
          icon={<Plus size={18} />}
          title="No learning projects yet"
          description="A project is a subject or skill with an objective. You can create as many as you like and switch between them."
          action={<Button variant="primary" onClick={() => setOpen(true)}>Create a project</Button>}
        />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {activeCards.map((project) => {
            const stat = stats[project.id]
            return (
              <div key={project.id} className="group flex flex-col rounded-2xl border border-border bg-surface p-4 shadow-soft transition hover:border-accent/30">
                <button onClick={() => navigate(`/projects/${project.id}`)} className="flex-1 text-left">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-sm font-semibold text-ink">{project.name}</p>
                      <p className="mt-1 line-clamp-2 min-h-8 text-[11px] leading-4 text-muted">{project.objective || project.description || 'No objective yet'}</p>
                    </div>
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent-soft text-[11px] font-semibold text-accent">
                      {project.name.slice(0, 2).toUpperCase()}
                    </span>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {project.start_level && <Badge tone="outline">{project.start_level}</Badge>}
                    {project.target_level && <Badge tone="accent">→ {project.target_level}</Badge>}
                    {project.deadline && <Badge><CalendarClock size={10} /> {formatDate(project.deadline)}</Badge>}
                  </div>
                  <div className="mt-3">
                    <div className="flex items-center justify-between text-[10px] text-muted">
                      <span>Lesson progress</span>
                      <span>{stat ? `${Math.round(stat.progress)}%` : '–'} · mastery {stat ? pct(stat.mastery) : '–'}</span>
                    </div>
                    <ProgressBar className="mt-1" value={stat?.progress ?? 0} max={100} />
                  </div>
                </button>
                <div className="mt-3 flex items-center justify-between border-t border-border pt-2.5">
                  <button onClick={() => navigate(`/projects/${project.id}`)} className="inline-flex items-center gap-1 text-[11px] font-medium text-accent hover:underline">
                    Open workspace <ArrowRight size={11} />
                  </button>
                  <div className="flex gap-1">
                    {stat && stat.due > 0 && <Badge tone="warning">{stat.due} due</Badge>}
                    <button onClick={() => void archive(project)} className="rounded-md p-1 text-muted hover:bg-surface-2 hover:text-ink" title="Archive project" aria-label="Archive project">
                      <ArchiveRestore size={13} />
                    </button>
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}

      <div className="mt-8">
        <button onClick={() => setShowArchived((value) => !value)} className="text-xs font-medium text-muted hover:text-ink">
          {showArchived ? 'Hide' : 'Show'} archived projects
        </button>
        {showArchived && (
          <div className="mt-3 space-y-2">
            {archived.length === 0 && <p className="text-xs text-muted">Nothing archived.</p>}
            {archived.map((project) => (
              <Card key={project.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
                <div>
                  <p className="text-xs font-medium">{project.name}</p>
                  <p className="text-[10px] text-muted">{project.objective || 'No objective'} · {project.status}</p>
                </div>
                <div className="flex gap-1.5">
                  <Button size="sm" variant="ghost" onClick={() => void restore(project)}><RotateCcw size={12} /> Restore</Button>
                  <Button size="sm" variant="danger" onClick={() => setDeleteTarget(project)}><Trash2 size={12} /> Delete</Button>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>

      <Modal
        open={open}
        onClose={() => { setOpen(false); resetForm() }}
        title="New learning project"
        description="Define a real ability, not just a subject. You can refine everything later."
        size="lg"
        footer={
          <>
            <Button variant="ghost" onClick={() => { setOpen(false); resetForm() }}>Cancel</Button>
            <Button variant="primary" onClick={() => void submit()} loading={saving}>Create project</Button>
          </>
        }
      >
        <div className="space-y-4">
          <div className="flex flex-wrap gap-1.5">
            {EXAMPLES.map((example) => (
              <button
                key={example.label}
                onClick={() => setForm((current) => ({ ...current, name: example.name, objective: example.objective, start_level: example.start, target_level: example.target }))}
                className="rounded-full border border-border px-2.5 py-1 text-[10px] text-muted transition hover:border-accent/40 hover:text-ink"
              >
                {example.label}
              </button>
            ))}
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Project name" htmlFor="project-name">
              <Input id="project-name" value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} placeholder="German conversation" />
            </Field>
            <Field label="Weekly time available" htmlFor="weekly" hint="Minutes per week. Used to judge whether the plan is realistic.">
              <Input id="weekly" type="number" min={0} max={10080} value={form.weekly_minutes} onChange={(event) => setForm({ ...form, weekly_minutes: Number(event.target.value) })} />
            </Field>
          </div>
          <Field label="What do you want to be able to do?" htmlFor="objective" hint="A measurable ability beats a vague subject. Example: 'Explain backpropagation and implement a small neural network without AI help'.">
            <Textarea id="objective" rows={3} value={form.objective} onChange={(event) => setForm({ ...form, objective: event.target.value })} placeholder="I want to…" />
          </Field>
          <Field label="Notes / context (optional)" htmlFor="description">
            <Textarea id="description" rows={2} value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} placeholder="Why this matters, resources you already have, constraints…" />
          </Field>
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label="Starting level" htmlFor="start"><Input id="start" value={form.start_level} onChange={(event) => setForm({ ...form, start_level: event.target.value })} placeholder="A0 / beginner" /></Field>
            <Field label="Target level" htmlFor="target"><Input id="target" value={form.target_level} onChange={(event) => setForm({ ...form, target_level: event.target.value })} placeholder="B2 / applied" /></Field>
            <Field label="Deadline (optional)" htmlFor="deadline"><Input id="deadline" type="date" value={form.deadline} onChange={(event) => setForm({ ...form, deadline: event.target.value })} /></Field>
          </div>
          {checking && <p className="text-[11px] text-muted">Checking the timeline…</p>}
          {feasibility && (
            <div className="rounded-xl border border-border bg-surface-2/40 p-3">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Timeline check</p>
              <p className="mt-1 text-[11px] leading-5 text-ink">
                {feasibility.available_hours !== null ? `${feasibility.available_hours} hours available before the deadline.` : 'Add a deadline to check the pace.'}
                {feasibility.estimated_hours ? ` Reference effort for this level jump: ~${feasibility.estimated_hours} hours.` : ''}
              </p>
              {feasibility.warnings.map((warning, index) => (
                <p key={index} className="mt-1 text-[11px] leading-5 text-muted">• {warning}</p>
              ))}
              {feasibility.warnings.length === 0 && <p className="mt-1 text-[11px] text-muted">No obvious timeline conflict.</p>}
            </div>
          )}
          {error && <ErrorNotice message={error} />}
        </div>
      </Modal>

      <ConfirmDialog
        open={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => void remove()}
        title="Delete this project?"
        danger
        confirmLabel="Delete permanently"
        description={<>All curricula, sessions, flashcards, mistakes and memories for <strong className="text-ink">{deleteTarget?.name}</strong> will be erased. This cannot be undone. Consider archiving instead.</>}
      />
    </div>
  )
}
