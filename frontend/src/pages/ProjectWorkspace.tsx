import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  ArrowRight,
  BookOpen,
  CalendarClock,
  Dumbbell,
  GraduationCap,
  Layers,
  Link2,
  MessagesSquare,
  Pencil,
  Plus,
  RotateCcw,
  Target,
  Trash2,
  Unlink,
} from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { ContextPanel, Curriculum, DailyPlan, ProjectSummary, Session } from '../lib/types'
import { PageHeader, SectionHeading } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock, ProgressBar } from '../components/ui/Feedback'
import { Field, Input, Select, Textarea } from '../components/ui/Form'
import { Modal, ConfirmDialog } from '../components/ui/Modal'
import { Ring } from '../components/ui/Charts'
import { DailyPlanCard } from '../components/learning/DailyPlan'
import { formatDate, minutesLabel, pct, relativeTime } from '../lib/utils'

export default function ProjectWorkspace() {
  const { projectId } = useParams()
  const id = Number(projectId)
  const navigate = useNavigate()
  const { refreshProjects, projects, toast } = useApp()
  const [project, setProject] = useState<ProjectSummary | null>(null)
  const [context, setContext] = useState<ContextPanel | null>(null)
  const [curriculum, setCurriculum] = useState<Curriculum | null>(null)
  const [sessions, setSessions] = useState<Session[]>([])
  const [plan, setPlan] = useState<DailyPlan | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [editOpen, setEditOpen] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState({ name: '', objective: '', start_level: '', target_level: '', deadline: '', weekly_minutes: 300 })
  const [linkTarget, setLinkTarget] = useState<string>('')

  const load = useCallback(async () => {
    if (!Number.isFinite(id)) return
    setLoading(true)
    try {
      const [projectData, contextData, curriculumData, sessionData, planData] = await Promise.all([
        api.get<ProjectSummary>(`/projects/${id}`),
        api.get<ContextPanel>(`/projects/${id}/context`),
        api.get<{ curriculum: Curriculum | null }>(`/projects/${id}/curriculum`),
        api.get<{ sessions: Session[] }>(`/projects/${id}/sessions`),
        api.get<DailyPlan>(`/projects/${id}/plan?minutes=30`),
      ])
      setProject(projectData)
      setContext(contextData)
      setCurriculum(curriculumData.curriculum)
      setSessions(sessionData.sessions)
      setPlan(planData)
      setForm({
        name: projectData.name, objective: projectData.objective, start_level: projectData.start_level,
        target_level: projectData.target_level, deadline: projectData.deadline ?? '',
        weekly_minutes: projectData.weekly_minutes,
      })
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load this project')
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => { void load() }, [load])

  const save = async () => {
    setSaving(true)
    try {
      await api.patch(`/projects/${id}`, {
        ...form,
        weekly_minutes: Number(form.weekly_minutes) || 0,
        deadline: form.deadline || null,
      })
      setEditOpen(false)
      await Promise.all([load(), refreshProjects()])
      toast('Project updated', { tone: 'success' })
    } catch (err) {
      toast('Could not update project', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setSaving(false)
    }
  }

  const archive = async () => {
    await api.post(`/projects/${id}/archive`)
    await refreshProjects()
    navigate('/projects')
  }

  const remove = async () => {
    await api.delete(`/projects/${id}?confirm=true`)
    setDeleteOpen(false)
    await refreshProjects()
    navigate('/projects')
  }

  const link = async () => {
    if (!linkTarget) return
    await api.post(`/projects/${id}/links`, { linked_project_id: Number(linkTarget), note: '' })
    setLinkTarget('')
    await load()
  }

  const unlink = async (linkedId: number) => {
    await api.delete(`/projects/${id}/links/${linkedId}`)
    await load()
  }

  if (loading && !project) return <LoadingBlock label="Opening your project…" />
  if (error) return <ErrorNotice message={error} action={<Button size="sm" onClick={() => void load()}>Retry</Button>} />
  if (!project) return null

  const quickActions = [
    { title: 'Teaching room', description: 'Talk, reason and get taught Socratically.', icon: <MessagesSquare size={16} />, to: `/projects/${id}/teach` },
    { title: 'Practice centre', description: 'Exercises, coding, roleplay and simulations of skill.', icon: <Dumbbell size={16} />, to: `/projects/${id}/practice` },
    { title: 'Curriculum', description: 'Diagnostic, roadmap and lessons.', icon: <BookOpen size={16} />, to: `/projects/${id}/curriculum` },
    { title: 'Review centre', description: `${project.stats.cards_due} cards waiting for recall.`, icon: <RotateCcw size={16} />, to: `/projects/${id}/review` },
  ]

  return (
    <div>
      <PageHeader
        eyebrow={<>Project workspace {project.status !== 'active' && <Badge className="ml-1" tone="warning">{project.status}</Badge>}</>}
        title={project.name}
        description={project.objective || project.description || 'No objective set yet. Open the editor and define what you want to be able to do.'}
        actions={
          <>
            <Button variant="ghost" onClick={() => setEditOpen(true)}><Pencil size={14} /> Edit</Button>
            <Button variant="primary" onClick={() => navigate(`/projects/${id}/teach`)}><MessagesSquare size={15} /> Start teaching</Button>
          </>
        }
      />

      <div className="grid gap-4 md:grid-cols-[1.3fr_1fr]">
        <Card className="p-5">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-muted"><Target size={12} /> Learning contract</p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {project.start_level && <Badge tone="outline">From {project.start_level}</Badge>}
                {project.target_level && <Badge tone="accent">To {project.target_level}</Badge>}
                {project.deadline && <Badge><CalendarClock size={10} /> {formatDate(project.deadline)}</Badge>}
                <Badge>{Math.round(project.weekly_minutes / 60)}h / week</Badge>
              </div>
              <p className="mt-3 text-[11px] leading-5 text-muted">
                {context?.feasibility.warnings.length
                  ? context.feasibility.warnings.join(' ')
                  : 'The timeline has no obvious conflict. Adjust the plan whenever life changes.'}
              </p>
            </div>
            <Ring value={project.stats.mastery} size={78} stroke={6} />
          </div>
          <div className="mt-5 grid grid-cols-2 gap-3 border-t border-border pt-4 sm:grid-cols-4">
            {[
              ['Lessons', `${project.stats.lessons_completed}/${project.stats.lessons_total}`],
              ['Due cards', String(project.stats.cards_due)],
              ['Open mistakes', String(project.stats.mistakes_open)],
              ['XP', String(project.stats.xp)],
            ].map(([label, value]) => (
              <div key={label}>
                <p className="text-lg font-semibold leading-none">{value}</p>
                <p className="mt-1 text-[10px] text-muted">{label}</p>
              </div>
            ))}
          </div>
        </Card>

        <DailyPlanCard plan={plan} minutes={30} className="md:row-span-1" loading={loading} />
      </div>

      <div className="mt-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {quickActions.map((action) => (
          <Link key={action.title} to={action.to} className="group rounded-2xl border border-border bg-surface p-4 shadow-soft transition hover:-translate-y-0.5 hover:border-accent/30">
            <div className="flex items-center justify-between">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent-soft text-accent">{action.icon}</span>
              <ArrowRight size={14} className="text-muted opacity-0 transition group-hover:opacity-100" />
            </div>
            <p className="mt-3 text-xs font-semibold">{action.title}</p>
            <p className="mt-0.5 text-[11px] leading-5 text-muted">{action.description}</p>
          </Link>
        ))}
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-[1.2fr_1fr]">
        <Card className="p-5">
          <SectionHeading
            title="Roadmap"
            description={curriculum ? `${curriculum.modules.length} modules · version ${curriculum.version}` : 'No curriculum yet.'}
            actions={curriculum && <Button size="sm" variant="ghost" onClick={() => navigate(`/projects/${id}/curriculum`)}>Open <ArrowRight size={12} /></Button>}
          />
          {!curriculum ? (
            <EmptyState
              icon={<BookOpen size={18} />}
              title="Build your roadmap"
              description="Run a short diagnostic, then let the local teacher design a curriculum around your actual gaps."
              action={<Button size="sm" variant="primary" onClick={() => navigate(`/projects/${id}/curriculum`)}>Go to curriculum</Button>}
            />
          ) : (
            <ul className="space-y-2">
              {curriculum.modules.slice(0, 5).map((module) => {
                const done = module.lessons.filter((lesson) => lesson.status === 'completed').length
                return (
                  <li key={module.id} className="rounded-xl border border-border bg-surface-2/25 p-3">
                    <div className="flex items-center justify-between gap-2">
                      <p className="min-w-0 truncate text-xs font-medium">{module.title}</p>
                      <Badge tone={module.status === 'completed' ? 'success' : module.status === 'in_progress' ? 'accent' : 'outline'}>{module.status.replace('_', ' ')}</Badge>
                    </div>
                    <div className="mt-2 flex items-center justify-between text-[10px] text-muted">
                      <span>{done}/{module.lessons.length} lessons</span>
                      <span>{pct(module.mastery)} mastery estimate</span>
                    </div>
                    <ProgressBar className="mt-1" value={done} max={Math.max(1, module.lessons.length)} />
                  </li>
                )
              })}
            </ul>
          )}
        </Card>

        <Card className="p-5">
          <SectionHeading
            title="Recent sessions"
            description="Teaching conversations in this project."
            actions={<Button size="sm" variant="ghost" onClick={() => navigate(`/projects/${id}/teach`)}><Plus size={12} /> New</Button>}
          />
          {sessions.length === 0 ? (
            <EmptyState icon={<MessagesSquare size={18} />} title="No sessions yet" description="Start a Socratic session and the transcript will be kept here." />
          ) : (
            <ul className="space-y-1.5">
              {sessions.slice(0, 6).map((session) => (
                <li key={session.id}>
                  <Link to={`/projects/${id}/teach?session=${session.id}`} className="flex items-center justify-between gap-3 rounded-lg px-2 py-2 text-xs transition hover:bg-surface-2">
                    <span className="min-w-0">
                      <span className="block truncate font-medium text-ink">{session.title}</span>
                      <span className="mt-0.5 block text-[10px] text-muted">{session.mode} · {session.message_count ?? 0} messages · {relativeTime(session.started_at)}</span>
                    </span>
                    <ArrowRight size={12} className="shrink-0 text-muted" />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <div className="mt-6 grid gap-4 md:grid-cols-2">
        <Card className="p-5">
          <SectionHeading title="Linked projects" description="Explicit links allow cross-project retrieval when you ask for it." />
          {project.links.length === 0 ? (
            <p className="py-2 text-xs text-muted">No links. Projects stay isolated by default.</p>
          ) : (
            <ul className="space-y-1.5">
              {project.links.map((link) => (
                <li key={link.id} className="flex items-center justify-between rounded-lg border border-border px-3 py-2 text-xs">
                  <Link to={`/projects/${link.id}`} className="font-medium text-ink hover:underline">{link.name}</Link>
                  <button onClick={() => void unlink(link.id)} className="text-muted hover:text-danger" aria-label={`Unlink ${link.name}`}><Unlink size={13} /></button>
                </li>
              ))}
            </ul>
          )}
          <div className="mt-3 flex gap-2">
            <Select value={linkTarget} onChange={(event) => setLinkTarget(event.target.value)} aria-label="Project to link">
              <option value="">Choose a project…</option>
              {projects.filter((item) => item.id !== id && !project.links.some((link) => link.id === item.id)).map((item) => (
                <option key={item.id} value={item.id}>{item.name}</option>
              ))}
            </Select>
            <Button size="sm" onClick={() => void link()} disabled={!linkTarget}><Link2 size={13} /> Link</Button>
          </div>
        </Card>

        <Card className="p-5">
          <SectionHeading title="Project controls" description="Archive keeps everything. Delete is permanent." />
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" onClick={() => void archive()}>Archive project</Button>
            <Button variant="danger" onClick={() => setDeleteOpen(true)}><Trash2 size={14} /> Delete</Button>
          </div>
          <p className="mt-3 text-[11px] leading-5 text-muted">
            Summary: {project.stats.lessons_total} lessons · {project.stats.cards_total} cards · {project.stats.mistakes_total} recorded mistakes · {project.stats.attempts} graded attempts.
            {project.stats.last_session_at ? ` Last session ${relativeTime(project.stats.last_session_at)}.` : ''}
          </p>
        </Card>
      </div>

      <Modal
        open={editOpen}
        onClose={() => setEditOpen(false)}
        title="Edit project"
        description="Change the objective, level, deadline or time budget. The roadmap does not regenerate automatically."
        footer={<><Button variant="ghost" onClick={() => setEditOpen(false)}>Cancel</Button><Button variant="primary" loading={saving} onClick={() => void save()}>Save changes</Button></>}
      >
        <div className="space-y-4">
          <Field label="Name" htmlFor="edit-name"><Input id="edit-name" value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></Field>
          <Field label="Objective" htmlFor="edit-objective"><Textarea id="edit-objective" rows={3} value={form.objective} onChange={(event) => setForm({ ...form, objective: event.target.value })} /></Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Starting level" htmlFor="edit-start"><Input id="edit-start" value={form.start_level} onChange={(event) => setForm({ ...form, start_level: event.target.value })} /></Field>
            <Field label="Target level" htmlFor="edit-target"><Input id="edit-target" value={form.target_level} onChange={(event) => setForm({ ...form, target_level: event.target.value })} /></Field>
            <Field label="Deadline" htmlFor="edit-deadline"><Input id="edit-deadline" type="date" value={form.deadline} onChange={(event) => setForm({ ...form, deadline: event.target.value })} /></Field>
            <Field label="Weekly minutes" htmlFor="edit-weekly"><Input id="edit-weekly" type="number" value={form.weekly_minutes} onChange={(event) => setForm({ ...form, weekly_minutes: Number(event.target.value) })} /></Field>
          </div>
        </div>
      </Modal>

      <ConfirmDialog
        open={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        onConfirm={() => void remove()}
        title="Delete this project?"
        danger
        confirmLabel="Delete permanently"
        description={<>This erases the curriculum, sessions, cards, mistakes and memories of <strong className="text-ink">{project.name}</strong>. Make a backup first if you need one.</>}
      />
    </div>
  )
}
