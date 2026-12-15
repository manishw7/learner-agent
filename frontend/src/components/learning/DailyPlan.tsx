import { useNavigate } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  CalendarClock,
  Dumbbell,
  GraduationCap,
  Layers,
  Map,
  RotateCcw,
  Sparkles,
} from 'lucide-react'
import type { DailyPlan } from '../../lib/types'
import { Badge } from '../ui/Feedback'
import { Button } from '../ui/Button'
import { cn, minutesLabel } from '../../lib/utils'

const TYPE_ICON: Record<string, React.ReactNode> = {
  review: <RotateCcw size={15} />,
  lesson: <GraduationCap size={15} />,
  mistake_retest: <AlertTriangle size={15} />,
  curriculum: <Map size={15} />,
  diagnostic: <BookOpen size={15} />,
  practice: <Dumbbell size={15} />,
  assessment: <Layers size={15} />,
}

const TYPE_LABEL: Record<string, string> = {
  review: 'Spaced review',
  lesson: 'Next lesson',
  mistake_retest: 'Mistake retest',
  curriculum: 'Roadmap',
  diagnostic: 'Diagnostic',
  practice: 'Practice',
  assessment: 'Assessment',
}

export function DailyPlanCard({
  plan,
  minutes,
  onMinutesChange,
  loading,
  showProject = false,
  projectNames = {},
  className,
}: {
  plan: DailyPlan | null
  minutes: number
  onMinutesChange?: (minutes: number) => void
  loading?: boolean
  showProject?: boolean
  projectNames?: Record<number, string>
  className?: string
}) {
  const navigate = useNavigate()
  const options = [15, 30, 45, 60]
  return (
    <div className={cn('rounded-2xl border border-border bg-surface p-5 shadow-soft', className)}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-accent">
            <Sparkles size={12} /> Your plan
          </p>
          <h2 className="mt-1 font-display text-xl font-semibold tracking-tight">What to do next</h2>
          <p className="mt-0.5 text-xs text-muted">
            {plan ? `${minutesLabel(plan.minutes_planned)} planned of ${plan.minutes_requested} available` : 'Building your plan…'}
          </p>
        </div>
        {onMinutesChange && (
          <div className="flex items-center gap-1 rounded-lg border border-border bg-surface-2/50 p-1">
            {options.map((option) => (
              <button
                key={option}
                onClick={() => onMinutesChange(option)}
                className={cn(
                  'rounded-md px-2.5 py-1 text-[11px] font-medium transition',
                  minutes === option ? 'bg-surface text-ink shadow-soft' : 'text-muted hover:text-ink',
                )}
              >
                {option}m
              </button>
            ))}
          </div>
        )}
      </div>

      <div className={cn('mt-4 space-y-2 transition-opacity', loading && 'opacity-50')}>
        {plan?.items.map((item, index) => (
          <button
            key={`${item.type}-${item.project_id}-${index}`}
            onClick={() => navigate(item.path)}
            className="group flex w-full items-start gap-3 rounded-xl border border-border bg-surface-2/30 p-3 text-left transition hover:border-accent/30 hover:bg-surface-2/70"
          >
            <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-border bg-surface text-accent">
              {TYPE_ICON[item.type] ?? <BookOpen size={15} />}
            </span>
            <span className="min-w-0 flex-1">
              <span className="flex flex-wrap items-center gap-1.5">
                <span className="text-xs font-semibold text-ink">{item.title}</span>
                <Badge tone="outline">{TYPE_LABEL[item.type] ?? item.type}</Badge>
                {showProject && projectNames[item.project_id] && <Badge>{projectNames[item.project_id]}</Badge>}
              </span>
              <span className="mt-0.5 block text-[11px] leading-5 text-muted">{item.reason}</span>
            </span>
            <span className="flex shrink-0 items-center gap-2 text-[10px] text-muted">
              {minutesLabel(item.estimated_minutes)}
              <ArrowRight size={13} className="opacity-0 transition group-hover:opacity-100" />
            </span>
          </button>
        ))}
        {plan && plan.items.length === 0 && (
          <div className="rounded-xl border border-dashed border-border p-4 text-xs leading-5 text-muted">
            {plan.notes[0] ?? 'Nothing needs your attention right now.'}
          </div>
        )}
        {!plan && !loading && (
          <div className="rounded-xl border border-dashed border-border p-4 text-xs text-muted">No plan loaded yet.</div>
        )}
      </div>

      {plan?.notes.length ? (
        <p className="mt-3 flex items-start gap-1.5 text-[11px] leading-5 text-muted">
          <CalendarClock size={12} className="mt-1 shrink-0" /> {plan.notes.join(' ')}
        </p>
      ) : null}
      {plan && plan.items.length > 0 && (
        <Button variant="ghost" size="sm" className="mt-2 -ml-2" onClick={() => navigate(plan.items[0].path)}>
          Start with {TYPE_LABEL[plan.items[0].type]?.toLowerCase() ?? 'this'} <ArrowRight size={12} />
        </Button>
      )}
    </div>
  )
}
