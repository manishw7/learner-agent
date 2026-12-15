import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { AlertTriangle, ArrowRight, BookMarked, CalendarClock, PanelRightClose, Target } from 'lucide-react'
import { useApp } from '../../context/AppContext'
import { useCurrentProject } from '../../hooks/useCurrentProject'
import { api } from '../../lib/api'
import { formatDate, pct } from '../../lib/utils'
import { Ring } from '../ui/Charts'
import { Badge } from '../ui/Feedback'
import { Button } from '../ui/Button'
import type { ContextPanel as ContextPanelData } from '../../lib/types'

export function RightPanel() {
  const { rightPanelOpen, setRightPanelOpen } = useApp()
  const { projectId } = useCurrentProject()
  const location = useLocation()
  const [context, setContext] = useState<ContextPanelData | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!rightPanelOpen || !projectId) {
      setContext(null)
      return
    }
    let cancelled = false
    api.get<ContextPanelData>(`/projects/${projectId}/context`)
      .then((data) => { if (!cancelled) { setContext(data); setError(null) } })
      .catch((err) => { if (!cancelled) setError(err instanceof Error ? err.message : 'Could not load context') })
    return () => { cancelled = true }
  }, [projectId, rightPanelOpen, location.pathname])

  if (!rightPanelOpen) return null

  return (
    <aside className="hidden w-[304px] shrink-0 overflow-y-auto border-l border-border bg-surface/40 px-4 py-4 xl:block">
      <div className="flex items-center justify-between pb-3">
        <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">Context</p>
        <Button variant="ghost" size="icon" className="h-7 w-7" onClick={() => setRightPanelOpen(false)} aria-label="Collapse context panel">
          <PanelRightClose size={14} />
        </Button>
      </div>

      {!projectId && (
        <div className="rounded-xl border border-dashed border-border p-4 text-xs leading-5 text-muted">
          Select a learning project to see its objective, active module, mastery and upcoming reviews here.
        </div>
      )}
      {error && <p className="rounded-lg border border-danger/30 p-3 text-xs text-danger">{error}</p>}

      {context && (
        <div className="space-y-4">
          <div className="rounded-xl border border-border bg-surface p-3.5">
            <div className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.1em] text-muted">
              <Target size={12} /> Objective
            </div>
            <p className="mt-1.5 text-xs leading-5 text-ink">{context.project.objective || context.project.description || 'No objective yet. Add one in the project settings.'}</p>
            <div className="mt-2 flex flex-wrap gap-1">
              {context.project.target_level && <Badge tone="accent">Target {context.project.target_level}</Badge>}
              {context.project.deadline && <Badge tone="outline">{formatDate(context.project.deadline)}</Badge>}
            </div>
          </div>

          <div className="rounded-xl border border-border bg-surface p-3.5">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-[0.1em] text-muted">Mastery estimate</p>
                <p className="mt-1 text-2xl font-display font-semibold leading-none">{pct(context.stats.mastery)}</p>
                <p className="mt-1 text-[10px] text-muted">AI-estimated from modules, not a certificate</p>
              </div>
              <Ring value={context.stats.mastery} />
            </div>
            <div className="mt-3 grid grid-cols-2 gap-2 border-t border-border pt-3 text-center">
              <div>
                <p className="text-lg font-semibold text-ink">{context.stats.cards_due}</p>
                <p className="text-[10px] text-muted">cards due</p>
              </div>
              <div>
                <p className="text-lg font-semibold text-ink">{context.stats.mistakes_open}</p>
                <p className="text-[10px] text-muted">open mistakes</p>
              </div>
            </div>
          </div>

          {context.active_module && (
            <div className="rounded-xl border border-border bg-surface p-3.5">
              <p className="text-[10px] font-semibold uppercase tracking-[0.1em] text-muted">Active module</p>
              <p className="mt-1.5 text-xs font-medium leading-5 text-ink">{context.active_module.title}</p>
              <div className="mt-2 flex items-center justify-between text-[10px] text-muted">
                <span>{context.active_module.status.replace('_', ' ')}</span>
                <span>{pct(context.active_module.mastery)} mastery</span>
              </div>
              {context.next_lesson && (
                <Link to={`/projects/${projectId}/teach?lesson=${context.next_lesson.id}`} className="mt-2.5 flex items-center gap-1 text-[11px] font-medium text-accent hover:underline">
                  Next: {context.next_lesson.title.slice(0, 40)} <ArrowRight size={11} />
                </Link>
              )}
            </div>
          )}

          {context.weak_concepts.length > 0 && (
            <div className="rounded-xl border border-border bg-surface p-3.5">
              <p className="text-[10px] font-semibold uppercase tracking-[0.1em] text-muted">Recurring weak spots</p>
              <div className="mt-2 flex flex-wrap gap-1">
                {context.weak_concepts.map((item) => (
                  <Badge key={item.concept} tone="warning">{item.concept} · {item.count}</Badge>
                ))}
              </div>
            </div>
          )}

          <div className="rounded-xl border border-border bg-surface p-3.5">
            <div className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.1em] text-muted">
              <CalendarClock size={12} /> Revisions
            </div>
            <p className="mt-1.5 text-xs text-ink">
              {context.upcoming_reviews.count} upcoming
              {context.upcoming_reviews.next_due ? ` · next ${formatDate(context.upcoming_reviews.next_due)}` : ''}
            </p>
            <Link to={`/projects/${projectId}/review`} className="mt-2 inline-flex items-center gap-1 text-[11px] font-medium text-accent hover:underline">
              Open review centre <ArrowRight size={11} />
            </Link>
          </div>

          {context.feasibility.warnings.length > 0 && (
            <div className="rounded-xl border border-warning/30 bg-warning/5 p-3.5">
              <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.1em] text-warning">
                <AlertTriangle size={12} /> Plan check
              </p>
              {context.feasibility.warnings.map((warning, index) => (
                <p key={index} className="mt-1.5 text-[11px] leading-4 text-muted">{warning}</p>
              ))}
            </div>
          )}

          {context.recent_notes.length > 0 && (
            <div className="rounded-xl border border-border bg-surface p-3.5">
              <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.1em] text-muted">
                <BookMarked size={12} /> Recent notes
              </p>
              <ul className="mt-2 space-y-1.5">
                {context.recent_notes.map((note) => (
                  <li key={note.id} className="truncate text-[11px] text-ink">{note.title}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </aside>
  )
}
