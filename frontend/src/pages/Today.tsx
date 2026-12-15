import { useEffect, useState } from 'react'
import { Flame, Sparkles, Trophy } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { DashboardData } from '../lib/types'
import { PageHeader } from '../components/ui/Page'
import { DailyPlanCard } from '../components/learning/DailyPlan'
import { Card } from '../components/ui/Card'
import { ActivityStrip } from '../components/ui/Charts'
import { ErrorNotice, LoadingBlock, ProgressBar } from '../components/ui/Feedback'
import { minutesLabel } from '../lib/utils'

export default function Today() {
  const [data, setData] = useState<DashboardData | null>(null)
  const [minutes, setMinutes] = useState(30)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const { projects } = useApp()

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    api.get<DashboardData>(`/dashboard?minutes=${minutes}`)
      .then((result) => { if (!cancelled) { setData(result); setError(null) } })
      .catch((err) => { if (!cancelled) setError(err instanceof Error ? err.message : "Could not build today's plan") })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [minutes])

  return (
    <div>
      <PageHeader
        eyebrow={new Date().toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })}
        title="Today's learning"
        description="A realistic plan for the time you actually have, built from due reviews, unfinished lessons and open mistakes."
      />
      {error && <ErrorNotice className="mb-4" message={error} />}
      <div className="grid gap-4 lg:grid-cols-[1.5fr_1fr]">
        <DailyPlanCard
          plan={data?.plan ?? null}
          minutes={minutes}
          onMinutesChange={setMinutes}
          loading={loading}
          showProject
          projectNames={Object.fromEntries(projects.map((project) => [project.id, project.name]))}
        />
        <div className="space-y-4">
          <Card className="p-5">
            <div className="flex items-center justify-between">
              <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">Momentum</p>
              <Flame size={15} className="text-warning" />
            </div>
            <p className="mt-2 font-display text-3xl font-semibold">{data?.gamification.streak ?? 0} <span className="text-sm font-normal text-muted">day streak</span></p>
            <div className="mt-3 flex items-center justify-between text-[11px] text-muted">
              <span>Level {data?.gamification.level ?? 1}</span>
              <span>{data?.gamification.xp ?? 0} / {data?.gamification.next_level_at ?? 50} XP</span>
            </div>
            <ProgressBar className="mt-1.5" value={data?.gamification.xp ?? 0} max={data?.gamification.next_level_at ?? 50} label="Level progress" />
            <div className="mt-4 flex items-center justify-between">
              <span className="text-[11px] text-muted">Last 14 days</span>
              <ActivityStrip days={data?.gamification.activity ?? []} />
            </div>
          </Card>

          <Card className="p-5">
            <div className="flex items-center justify-between">
              <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">Today's numbers</p>
              <Sparkles size={15} className="text-accent" />
            </div>
            <div className="mt-3 grid grid-cols-3 gap-2 text-center">
              <div className="rounded-lg bg-surface-2/50 p-2">
                <p className="text-lg font-semibold">{data?.gamification.today.reviews ?? 0}</p>
                <p className="text-[10px] text-muted">reviews</p>
              </div>
              <div className="rounded-lg bg-surface-2/50 p-2">
                <p className="text-lg font-semibold">{data?.gamification.today.practice ?? 0}</p>
                <p className="text-[10px] text-muted">practice</p>
              </div>
              <div className="rounded-lg bg-surface-2/50 p-2">
                <p className="text-lg font-semibold">{minutesLabel(data?.gamification.today.minutes ?? 0)}</p>
                <p className="text-[10px] text-muted">time</p>
              </div>
            </div>
          </Card>

          <Card className="p-5">
            <div className="flex items-center justify-between">
              <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">Achievements</p>
              <Trophy size={15} className="text-warning" />
            </div>
            {loading && !data ? <LoadingBlock /> : (
              <ul className="mt-2 space-y-1.5">
                {data?.gamification.achievements.slice(0, 5).map((achievement) => (
                  <li key={achievement.id} className="flex items-start gap-2 text-[11px]">
                    <span className={achievement.unlocked ? 'text-warning' : 'text-muted/40'}>◆</span>
                    <span className={achievement.unlocked ? 'text-ink' : 'text-muted'}>
                      {achievement.title}
                      <span className="block text-[10px] text-muted">{achievement.description}</span>
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>
    </div>
  )
}
