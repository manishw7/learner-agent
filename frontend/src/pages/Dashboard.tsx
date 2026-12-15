import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  CalendarClock,
  Flame,
  Layers,
  Plus,
  Sparkles,
  Target,
  TriangleAlert,
} from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { DashboardData } from '../lib/types'
import { PageHeader, SectionHeading } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, ProgressBar, Skeleton } from '../components/ui/Feedback'
import { DailyPlanCard } from '../components/learning/DailyPlan'
import { ActivityStrip, Ring } from '../components/ui/Charts'
import { formatDate, pct, relativeTime } from '../lib/utils'

function greeting(): string {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 18) return 'Good afternoon'
  return 'Good evening'
}

export default function Dashboard() {
  const [data, setData] = useState<DashboardData | null>(null)
  const [minutes, setMinutes] = useState(30)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [name, setName] = useState('')
  const { projects } = useApp()
  const navigate = useNavigate()

  useEffect(() => {
    api.get<{ profile: { display_name: string } }>('/profile').then((result) => setName(result.profile.display_name)).catch(() => undefined)
  }, [])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    api.get<DashboardData>(`/dashboard?minutes=${minutes}`)
      .then((result) => { if (!cancelled) { setData(result); setError(null) } })
      .catch((err) => { if (!cancelled) setError(err instanceof Error ? err.message : 'Could not load the dashboard') })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [minutes])

  const gamification = data?.gamification
  const openMistakes = data?.projects.reduce((sum, item) => sum + item.stats.mistakes_open, 0) ?? 0

  return (
    <div>
      <PageHeader
        eyebrow={new Date().toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })}
        title={`${greeting()}${name ? `, ${name}` : ''}.`}
        description="One calm place to see what you know, what is fading and what deserves the next hour."
        actions={<Button variant="primary" onClick={() => navigate('/projects?new=1')}><Plus size={15} /> New project</Button>}
      />

      {error && <ErrorNotice className="mb-5" message={error} />}

      {projects.length === 0 && !loading ? (
        <Card className="overflow-hidden">
          <div className="grid gap-6 p-6 sm:p-8 md:grid-cols-[1.2fr_1fr] md:items-center">
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-accent">First steps</p>
              <h2 className="mt-2 font-display text-2xl font-semibold tracking-tight">Start with something you actually want to be able to do.</h2>
              <p className="mt-2 max-w-lg text-[13px] leading-6 text-muted">
                Create a learning project, describe the real-world ability you are aiming for, and Learner Agent will build a diagnostic, a roadmap and a daily practice loop around it.
              </p>
              <div className="mt-5 flex flex-wrap gap-2">
                <Button variant="primary" onClick={() => navigate('/projects?new=1')}><Plus size={15} /> Create your first project</Button>
                <Button variant="ghost" onClick={() => navigate('/settings')}>Check local model setup <ArrowRight size={13} /></Button>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              {[
                { icon: <Target size={16} />, title: 'Diagnose first', text: 'Find what you already know before a syllabus is written.' },
                { icon: <Sparkles size={16} />, title: 'Socratic teaching', text: 'Questions, hints and explanations that adapt to you.' },
                { icon: <Layers size={16} />, title: 'Remember mistakes', text: 'Errors come back as reviews, not shame.' },
                { icon: <TriangleAlert size={16} />, title: 'Verify independence', text: 'Assessments check what you can do without help.' },
              ].map((feature) => (
                <div key={feature.title} className="rounded-xl border border-border bg-surface-2/40 p-3.5">
                  <div className="text-accent">{feature.icon}</div>
                  <p className="mt-2 text-xs font-semibold">{feature.title}</p>
                  <p className="mt-1 text-[11px] leading-5 text-muted">{feature.text}</p>
                </div>
              ))}
            </div>
          </div>
        </Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 lg:grid-cols-[1.35fr_1fr]">
            <div data-tour="dashboard-plan">
              <DailyPlanCard
                plan={data?.plan ?? null}
                minutes={minutes}
                onMinutesChange={setMinutes}
                loading={loading}
                showProject
                projectNames={Object.fromEntries(projects.map((project) => [project.id, project.name]))}
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <Card className="p-4">
                <div className="flex items-center justify-between text-muted"><Flame size={15} /><span className="text-[10px] uppercase tracking-wider">Streak</span></div>
                <p className="mt-2 font-display text-3xl font-semibold leading-none">{gamification?.streak ?? '–'}</p>
                <p className="mt-1 text-[11px] text-muted">days in a row</p>
              </Card>
              <Card className="p-4">
                <div className="flex items-center justify-between text-muted"><Sparkles size={15} /><span className="text-[10px] uppercase tracking-wider">Level</span></div>
                <p className="mt-2 font-display text-3xl font-semibold leading-none">{gamification?.level ?? '–'}</p>
                <p className="mt-1 text-[11px] text-muted">{gamification?.xp ?? 0} XP</p>
              </Card>
              <Card className="p-4">
                <div className="flex items-center justify-between text-muted"><Layers size={15} /><span className="text-[10px] uppercase tracking-wider">Due</span></div>
                <p className="mt-2 font-display text-3xl font-semibold leading-none">{data?.due_reviews ?? 0}</p>
                <p className="mt-1 text-[11px] text-muted">cards today</p>
              </Card>
              <Card className="p-4">
                <div className="flex items-center justify-between text-muted"><TriangleAlert size={15} /><span className="text-[10px] uppercase tracking-wider">Gaps</span></div>
                <p className="mt-2 font-display text-3xl font-semibold leading-none">{openMistakes}</p>
                <p className="mt-1 text-[11px] text-muted">open mistakes</p>
              </Card>
              <Card className="col-span-2 flex items-center justify-between gap-3 p-4">
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-muted">Recent activity</p>
                  <p className="mt-1 text-xs text-muted">{gamification?.today.reviews ?? 0} reviews · {gamification?.today.practice ?? 0} practice today</p>
                </div>
                <ActivityStrip days={gamification?.activity ?? []} />
              </Card>
            </div>
          </div>

          <section>
            <SectionHeading
              title="Learning projects"
              description="Every project keeps its own curriculum, memory and review queue."
              actions={<Button variant="ghost" size="sm" onClick={() => navigate('/projects')}>All projects <ArrowRight size={12} /></Button>}
            />
            {loading && !data ? (
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {[0, 1, 2].map((index) => <Skeleton key={index} className="h-40" />)}
              </div>
            ) : (
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {data?.projects.map((entry) => (
                  <button
                    key={entry.project.id}
                    onClick={() => navigate(`/projects/${entry.project.id}`)}
                    className="group rounded-2xl border border-border bg-surface p-4 text-left shadow-soft transition hover:-translate-y-0.5 hover:border-accent/30 hover:shadow-lift"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-ink">{entry.project.name}</p>
                        <p className="mt-0.5 line-clamp-2 min-h-8 text-[11px] leading-4 text-muted">{entry.project.objective || entry.project.description || 'No objective set yet'}</p>
                      </div>
                      <Ring value={entry.stats.mastery} size={46} stroke={4} />
                    </div>
                    <div className="mt-3">
                      <ProgressBar value={entry.stats.progress_pct} max={100} label="Lesson progress" />
                      <div className="mt-2 flex flex-wrap items-center gap-1.5">
                        <Badge tone="accent">{entry.stats.lessons_completed}/{entry.stats.lessons_total} lessons</Badge>
                        {entry.due_reviews > 0 && <Badge tone="warning">{entry.due_reviews} due</Badge>}
                        {entry.days_left !== null && (
                          <Badge tone={entry.days_left < 14 ? 'danger' : 'outline'}>
                            <CalendarClock size={10} /> {entry.days_left < 0 ? 'overdue' : `${entry.days_left}d left`}
                          </Badge>
                        )}
                      </div>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </section>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="p-5">
              <SectionHeading title="Recent teaching" description="Sessions you can reopen." />
              {data?.recent_sessions.length ? (
                <ul className="space-y-2">
                  {data.recent_sessions.map((session) => (
                    <li key={session.id}>
                      <Link to={`/projects/${session.project_id}/teach?session=${session.id}`} className="flex items-center justify-between gap-3 rounded-lg px-2 py-2 text-xs transition hover:bg-surface-2">
                        <span className="min-w-0">
                          <span className="block truncate font-medium text-ink">{session.title}</span>
                          <span className="mt-0.5 block text-[10px] text-muted">{session.project_name} · {relativeTime(session.started_at)}</span>
                        </span>
                        <ArrowRight size={12} className="shrink-0 text-muted" />
                      </Link>
                    </li>
                  ))}
                </ul>
              ) : <p className="py-4 text-xs text-muted">No teaching sessions yet. Open a project and start a conversation.</p>}
            </Card>
            <Card className="p-5">
              <SectionHeading title="Recent mistakes" description="Captured so they can be retested." />
              {data?.recent_mistakes.length ? (
                <ul className="space-y-2">
                  {data.recent_mistakes.map((mistake) => (
                    <li key={mistake.id}>
                      <Link to={`/projects/${mistake.project_id}/mistakes`} className="flex items-center justify-between gap-3 rounded-lg px-2 py-2 text-xs transition hover:bg-surface-2">
                        <span className="min-w-0">
                          <span className="block truncate font-medium text-ink">{mistake.task}</span>
                          <span className="mt-0.5 block text-[10px] text-muted">{mistake.project_name} · {mistake.error_category} · {relativeTime(mistake.created_at)}</span>
                        </span>
                        <ArrowRight size={12} className="shrink-0 text-muted" />
                      </Link>
                    </li>
                  ))}
                </ul>
              ) : <p className="py-4 text-xs text-muted">No mistakes recorded. They will appear here from teaching and practice.</p>}
            </Card>
          </div>

          {data?.next_review_at && (
            <p className="text-center text-[11px] text-muted">Next scheduled review: {formatDate(data.next_review_at)}</p>
          )}
        </div>
      )}
    </div>
  )
}
