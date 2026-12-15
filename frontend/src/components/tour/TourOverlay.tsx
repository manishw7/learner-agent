import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { ArrowLeft, ArrowRight, X } from 'lucide-react'
import { useTour } from '../../context/TourContext'
import { useApp } from '../../context/AppContext'
import { TOURS } from '../../data/tours'
import { Button } from '../ui/Button'
import { cn } from '../../lib/utils'

export function TourOverlay() {
  const { active, next, previous, stopTour } = useTour()
  const { currentProjectId } = useApp()
  const location = useLocation()
  const navigate = useNavigate()
  const [rect, setRect] = useState<DOMRect | null>(null)

  const total = active ? TOURS[active.id].steps.length : 0
  const step = active ? TOURS[active.id].steps[active.index] : null
  const rawRoute = step?.route.replace(':projectId', String(currentProjectId ?? '')) ?? ''
  const targetRoute = rawRoute.startsWith('/projects/') && !currentProjectId ? '/projects' : rawRoute

  useEffect(() => {
    if (!step) return
    const current = location.pathname + location.search
    if (current !== targetRoute) navigate(targetRoute)
  }, [step, targetRoute, location.pathname, location.search, navigate])

  useEffect(() => {
    setRect(null)
    if (!step?.selector) return
    let cancelled = false
    const started = Date.now()
    const timer = window.setInterval(() => {
      if (cancelled) return
      const element = document.querySelector(step.selector!)
      if (element) {
        element.scrollIntoView({ block: 'center', behavior: 'instant' as ScrollBehavior })
        setRect(element.getBoundingClientRect())
        window.clearInterval(timer)
      } else if (Date.now() - started > 6000) {
        window.clearInterval(timer)
      }
    }, 250)
    return () => { cancelled = true; window.clearInterval(timer) }
  }, [step, location.pathname, location.search])

  useEffect(() => {
    if (!active) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { event.preventDefault(); stopTour() }
      else if (event.key === 'ArrowRight') { event.preventDefault(); next() }
      else if (event.key === 'ArrowLeft') { event.preventDefault(); previous() }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [active, next, previous, stopTour])

  if (!active || !step) return null

  const tooltipWidth = 340
  let style: React.CSSProperties = { position: 'fixed', left: '50%', top: '50%', transform: 'translate(-50%, -50%)', width: tooltipWidth }
  if (rect) {
    const margin = 16
    let left = rect.right + margin
    let top = Math.max(16, Math.min(rect.top, window.innerHeight - 300))
    if (left + tooltipWidth > window.innerWidth - 16) left = Math.max(16, rect.left - tooltipWidth - margin)
    if (left < 16) left = 16
    style = { position: 'fixed', left, top, width: tooltipWidth }
  }

  return (
    <div className="pointer-events-none fixed inset-0 z-[95]" data-testid="tour-overlay">
      {rect ? (
        <div
          className="pointer-events-none absolute rounded-xl border border-accent/60 transition-all duration-300"
          style={{
            left: rect.left - 6,
            top: rect.top - 6,
            width: rect.width + 12,
            height: rect.height + 12,
            boxShadow: '0 0 0 9999px rgba(0,0,0,0.62)',
          }}
        />
      ) : (
        <div className="absolute inset-0 bg-black/60" />
      )}
      <div
        className="pointer-events-auto animate-slide-up rounded-2xl border border-border bg-surface p-4 shadow-lift"
        style={style}
        role="dialog"
        aria-label="Guided tour"
      >
        <div className="flex items-center justify-between">
          <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-accent">
            Guided tour · {active.index + 1}/{total}
          </p>
          <button onClick={stopTour} className="rounded p-1 text-muted hover:text-ink" aria-label="Close tour">
            <X size={14} />
          </button>
        </div>
        <h2 className="mt-2 font-display text-lg font-semibold leading-tight">{step.title}</h2>
        <p className="mt-1 text-[12px] leading-6 text-muted">{step.body}</p>
        <div className="mt-3 flex items-center justify-between gap-2">
          <Button size="sm" variant="ghost" onClick={stopTour}>Skip</Button>
          <div className="flex gap-1.5">
            <Button size="sm" variant="secondary" onClick={previous} disabled={active.index === 0}>
              <ArrowLeft size={12} /> Previous
            </Button>
            <Button size="sm" variant="primary" onClick={next}>
              {active.index + 1 === total ? 'Finish' : <>Next <ArrowRight size={12} /></>}
            </Button>
          </div>
        </div>
        <div className="mt-3 flex gap-1">
          {Array.from({ length: total }).map((_, index) => (
            <span key={index} className={cn('h-1 flex-1 rounded-full transition-colors', index <= active.index ? 'bg-accent' : 'bg-surface-2')} />
          ))}
        </div>
      </div>
    </div>
  )
}
