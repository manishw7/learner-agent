import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  BarChart3,
  Brain,
  Clock,
  Flame,
  Layers,
  ShieldCheck,
  Target,
  TrendingUp,
} from 'lucide-react'
import { api } from '../lib/api'
import type { Gamification, Project, ProjectStats } from '../lib/types'
import { PageHeader, SectionHeading } from '../components/ui/Page'
import { Card, StatCard } from '../components/ui/Card'
import { Badge, EmptyState, ErrorNotice, LoadingBlock, ProgressBar } from '../components/ui/Feedback'
import { BarChart, LineChart } from '../components/ui/Charts'
import { formatDate, minutesLabel, pct } from '../lib/utils'

interface Point { day: string; value: number }

interface ProjectAnalytics {
  project: Project
  summary: ProjectStats
  labels: Record<string, string>
  reviews_per_day: Point[]
  practice_accuracy_per_day: Point[]
  practice_volume_per_day: Point[]
  hint_dependence: { attempts: number; average_hint_level: number; share_with_hints: number }
  mistakes_by_category: { error_category: string; count: number; open: number }[]
  mastery: { id: number; title: string; status: string; mastery: number; mastery_source: string; lessons_total: number; lessons_done: number; lessons_progress: string }[]
  verified_assessments: { count: number; average_score: number }
  time: { sessions: number; minutes: number; messages: number }
  cards: { total: number; due: number; overdue: number; learning: number; mature: number; new: number }
  calibration: {
    items: number
    buckets: { range: string; count: number; mean_confidence: number; observed_success: number; gap: number }[]
    overall_gap: number | null
    interpretation: string
  }
  gamification: Gamification
}

interface GlobalOverview {
  projects: (ProjectStats & { project: Project })[]
  project_count: number
  totals: { due_reviews: number; open_mistakes: number; lessons_completed: number; average_mastery: number }
  gamification: Gamification
}

const shortDay = (day: string) => {
  const date = new Date(`${day}T00:00:00`)
  return Number.isNaN(date.getTime()) ? day : date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
}

export default function Analytics() {
  const { projectId } = useParams()
  const id = projectId ? Number(projectId) : null
  const [data, setData] = useState<ProjectAnalytics | null>(null)
  const [overview, setOverview] = useState<GlobalOverview | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    const request = id
      ? api.get<ProjectAnalytics>(`/projects/${id}/analytics`)
      : api.get<GlobalOverview>('/analytics/overview')
    request
      .then((result) => {
        if (cancelled) return
        if (id) setData(result as ProjectAnalytics)
        else setOverview(result as GlobalOverview)
        setError(null)
      })
      .catch((err) => !cancelled && setError(err instanceof Error ? err.message : 'Could not load analytics'))
      .finally(() => !cancelled && setLoading(false))
    return () => { cancelled = true }
  }, [id])

  if (loading) return <LoadingBlock label="Crunching your learning data…" />
  if (error) return <ErrorNotice message={error} />

  if (!id || !data) {
    return (
      <div>
        <PageHeader eyebrow="Analytics" title="What the evidence says" description="Across all projects. Select a project for detailed mastery, calibration and review data." />
        {!overview || overview.project_count === 0 ? (
          <EmptyState icon={<BarChart3 size={18} />} title="Nothing to analyse yet" description="Create a project and start learning; this page fills with real data only." />
        ) : (
          <div className="space-y-5">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard label="Due reviews" value={overview.totals.due_reviews} icon={<Layers size={14} />} />
              <StatCard label="Open mistakes" value={overview.totals.open_mistakes} icon={<Brain size={14} />} />
              <StatCard label="Lessons completed" value={overview.totals.lessons_completed} icon={<TrendingUp size={14} />} />
              <StatCard label="Average mastery estimate" value={pct(overview.totals.average_mastery)} icon={<Target size={14} />} />
            </div>
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
              {overview.projects.map((entry) => (
                <Link key={entry.project.id} to={`/projects/${entry.project.id}/analytics`} className="rounded-2xl border border-border bg-surface p-4 shadow-soft transition hover:border-accent/30">
                  <p className="text-sm font-semibold text-ink">{entry.project.name}</p>
                  <p className="mt-1 line-clamp-2 text-[11px] leading-5 text-muted">{entry.project.objective || 'No objective'}</p>
                  <div className="mt-3 flex items-center justify-between text-[10px] text-muted"><span>Mastery estimate</span><span>{pct(entry.mastery)}</span></div>
                  <ProgressBar className="mt-1" value={entry.mastery} />
                  <div className="mt-2 flex flex-wrap gap-1"><Badge>{entry.cards_due} due</Badge><Badge tone="warning">{entry.mistakes_open} open mistakes</Badge></div>
                </Link>
              ))}
            </div>
          </div>
        )}
      </div>
    )
  }

  const calibrationHasData = data.calibration.items > 0
  const accuracyData = data.practice_accuracy_per_day.map((point) => ({ label: shortDay(point.day), value: point.value }))
  const reviewData = data.reviews_per_day.map((point) => ({ label: shortDay(point.day), value: point.value }))
  const volumeData = data.practice_volume_per_day.map((point) => ({ label: shortDay(point.day), value: point.value }))
  const maxMistake = Math.max(1, ...data.mistakes_by_category.map((entry) => entry.count))

  return (
    <div>
      <PageHeader
        eyebrow={data.project.name}
        title="What the evidence says"
        description="Confidence, accuracy, model estimates and verified performance are kept separate on purpose. None of them alone means mastery."
        actions={<Link to={`/projects/${data.project.id}`}><Badge tone="outline">Back to workspace</Badge></Link>}
      />

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Mastery estimate (AI)" value={pct(data.summary.mastery)} hint="From module estimates, not a certificate" icon={<Target size={14} />} tone="accent" />
        <StatCard label="Practice accuracy (observed)" value={pct(data.summary.accuracy)} hint={`${data.summary.attempts} graded attempts`} icon={<TrendingUp size={14} />} />
        <StatCard label="Due cards" value={data.cards.due} hint={`${data.cards.mature} mature · ${data.cards.learning} learning`} icon={<Layers size={14} />} />
        <StatCard label="Verified assessments" value={data.verified_assessments.count ? pct(data.verified_assessments.average_score) : '–'} hint={data.verified_assessments.count ? `${data.verified_assessments.count} independent assessment(s)` : 'No independent assessment yet'} icon={<ShieldCheck size={14} />} tone={data.verified_assessments.count ? 'accent' : 'default'} />
      </div>

      <div className="mt-5 grid gap-4 lg:grid-cols-3">
        <Card className="p-5">
          <SectionHeading title="Reviews per day" description="Last 14 days of actual reviews." />
          <BarChart data={reviewData} height={120} />
        </Card>
        <Card className="p-5">
          <SectionHeading title="Practice accuracy" description="Average graded score per day." />
          <LineChart data={accuracyData} height={120} formatValue={(value) => pct(value)} />
        </Card>
        <Card className="p-5">
          <SectionHeading title="Practice volume" description="Attempts per day." />
          <BarChart data={volumeData} height={120} />
        </Card>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <SectionHeading title="Confidence calibration" description="Self-reported confidence vs observed success on the diagnostic." />
          {!calibrationHasData ? (
            <p className="py-3 text-xs text-muted">No confidence data yet. Run a diagnostic and rate your confidence.</p>
          ) : (
            <>
              <div className="flex items-center justify-between">
                <span className="text-[11px] text-muted">Overall gap (confidence − success)</span>
                <Badge tone={(data.calibration.overall_gap ?? 0) > 0.15 ? 'warning' : 'outline'}>
                  {data.calibration.overall_gap !== null ? data.calibration.overall_gap.toFixed(2) : '–'}
                </Badge>
              </div>
              <table className="mt-2 w-full text-[11px]">
                <thead><tr className="text-left text-[9px] uppercase tracking-wider text-muted"><th className="py-1">Confidence</th><th>Items</th><th>Reported</th><th>Observed</th><th>Gap</th></tr></thead>
                <tbody>
                  {data.calibration.buckets.map((bucket) => (
                    <tr key={bucket.range} className="border-t border-border">
                      <td className="py-1.5 text-ink">{bucket.range}</td>
                      <td className="text-muted">{bucket.count}</td>
                      <td className="text-muted">{pct(bucket.mean_confidence)}</td>
                      <td className="text-muted">{pct(bucket.observed_success)}</td>
                      <td className={bucket.gap > 0.15 ? 'text-warning' : bucket.gap < -0.15 ? 'text-success' : 'text-muted'}>{bucket.gap.toFixed(2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="mt-2 text-[10px] leading-4 text-muted">{data.calibration.interpretation}</p>
            </>
          )}
        </Card>

        <Card className="p-5">
          <SectionHeading title="Hint dependence" description="How much help you needed in practice." />
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-muted">Average hint level</span>
            <span className="font-medium text-ink">{data.hint_dependence.average_hint_level.toFixed(2)} / 4</span>
          </div>
          <ProgressBar className="mt-1.5" value={data.hint_dependence.average_hint_level} max={4} />
          <div className="mt-3 flex items-center justify-between text-[11px]">
            <span className="text-muted">Attempts that used a hint</span>
            <span className="font-medium text-ink">{pct(data.hint_dependence.share_with_hints)}</span>
          </div>
          <ProgressBar className="mt-1.5" value={data.hint_dependence.share_with_hints} tone="warning" />
          <p className="mt-3 text-[10px] leading-4 text-muted">
            Lower is better over time, but hints are allowed: the goal is to need fewer of them, not to never ask.
          </p>
          <div className="mt-4 grid grid-cols-2 gap-2 text-center">
            <div className="rounded-lg bg-surface-2/50 p-2"><Clock size={13} className="mx-auto text-muted" /><p className="mt-1 text-sm font-semibold">{minutesLabel(data.time.minutes)}</p><p className="text-[10px] text-muted">time in sessions</p></div>
            <div className="rounded-lg bg-surface-2/50 p-2"><Flame size={13} className="mx-auto text-warning" /><p className="mt-1 text-sm font-semibold">{data.gamification.streak} days</p><p className="text-[10px] text-muted">current streak</p></div>
          </div>
        </Card>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-[1.2fr_1fr]">
        <Card className="p-5">
          <SectionHeading title="Module mastery estimates" description="Labelled with where the estimate comes from." />
          {data.mastery.length === 0 ? <p className="py-2 text-xs text-muted">No modules yet.</p> : (
            <ul className="space-y-2.5">
              {data.mastery.map((module) => (
                <li key={module.id}>
                  <div className="flex items-center justify-between gap-2 text-[11px]">
                    <span className="truncate font-medium text-ink">{module.title}</span>
                    <span className="shrink-0 text-muted">{pct(module.mastery)} · {module.mastery_source.replace(/_/g, ' ')}</span>
                  </div>
                  <ProgressBar className="mt-1" value={module.mastery} />
                  <p className="mt-0.5 text-[9px] text-muted">{module.lessons_progress} lessons · {module.status.replace('_', ' ')}</p>
                </li>
              ))}
            </ul>
          )}
          <p className="mt-3 text-[10px] leading-4 text-muted">Mastery is an estimate from module work. Completing lessons alone never marks a skill as mastered.</p>
        </Card>

        <Card className="p-5">
          <SectionHeading title="Mistakes by category" description="Recorded errors, including resolved ones." />
          {data.mistakes_by_category.length === 0 ? <p className="py-2 text-xs text-muted">No mistakes recorded.</p> : (
            <ul className="space-y-2">
              {data.mistakes_by_category.map((entry) => (
                <li key={entry.error_category}>
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="text-ink">{entry.error_category}</span>
                    <span className="text-muted">{entry.count} total · {entry.open} open</span>
                  </div>
                  <ProgressBar className="mt-1" value={entry.count} max={maxMistake} tone="warning" />
                </li>
              ))}
            </ul>
          )}
          <div className="mt-4 rounded-xl border border-border bg-surface-2/30 p-3">
            <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-muted"><Brain size={11} /> Four kinds of evidence</p>
            <ul className="mt-1.5 space-y-1 text-[10px] leading-4 text-muted">
              <li><span className="text-ink">Self-reported:</span> your confidence.</li>
              <li><span className="text-ink">Observed:</span> graded attempts and reviews.</li>
              <li><span className="text-ink">AI-estimated:</span> model-written mastery estimates.</li>
              <li><span className="text-ink">Verified:</span> independent assessment scores.</li>
            </ul>
          </div>
        </Card>
      </div>

      <p className="mt-4 text-center text-[10px] text-muted">Generated from local data {formatDate(new Date().toISOString())} · nothing here leaves this machine.</p>
    </div>
  )
}
