import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Brain, Check, Layers, RotateCcw, Sparkles, Timer } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { Flashcard, ReviewCounts } from '../lib/types'
import { PageHeader } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock, ProgressBar } from '../components/ui/Feedback'
import { formatDateTime } from '../lib/utils'

const RATINGS = [
  { value: 1, label: 'Again', hint: 'Forgot it', tone: 'danger' },
  { value: 2, label: 'Hard', hint: 'Recalled with effort', tone: 'warning' },
  { value: 3, label: 'Good', hint: 'Recalled', tone: 'accent' },
  { value: 4, label: 'Easy', hint: 'Immediate', tone: 'success' },
] as const

export default function ReviewCentre() {
  const { projectId } = useParams()
  const id = Number(projectId)
  const { toast } = useApp()
  const [queue, setQueue] = useState<Flashcard[]>([])
  const [counts, setCounts] = useState<ReviewCounts | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [revealed, setRevealed] = useState(false)
  const [rating, setRating] = useState(false)
  const [tally, setTally] = useState<Record<number, number>>({ 1: 0, 2: 0, 3: 0, 4: 0 })
  const [reviewedCount, setReviewedCount] = useState(0)
  const [initialTotal, setInitialTotal] = useState(0)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const data = await api.get<{ queue: Flashcard[]; counts: ReviewCounts }>(`/projects/${id}/review-queue?limit=100`)
      setQueue(data.queue)
      setCounts(data.counts)
      setInitialTotal(data.queue.length)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load the review queue')
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => { void load() }, [load])

  const card = queue[0]

  const rate = useCallback(async (value: number) => {
    if (!card || rating) return
    setRating(true)
    try {
      await api.post(`/flashcards/${card.id}/review`, { rating: value })
      setTally((current) => ({ ...current, [value]: current[value] + 1 }))
      setReviewedCount((count) => count + 1)
      setQueue((current) => current.slice(1))
      setRevealed(false)
    } catch (err) {
      toast('Could not save the review', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setRating(false)
    }
  }, [card, rating, toast])

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null
      if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return
      if (!card) return
      if (!revealed && (event.code === 'Space' || event.key === 'Enter')) {
        event.preventDefault()
        setRevealed(true)
      } else if (revealed && ['1', '2', '3', '4'].includes(event.key)) {
        event.preventDefault()
        void rate(Number(event.key))
      }
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [card, revealed, rate])

  const done = !loading && queue.length === 0 && reviewedCount > 0

  useEffect(() => {
    if (!done) return
    api.get<{ queue: Flashcard[]; counts: ReviewCounts }>(`/projects/${id}/review-queue?limit=1`)
      .then((data) => setCounts(data.counts))
      .catch(() => undefined)
  }, [done, id])

  return (
    <div>
      <PageHeader
        eyebrow="Review centre"
        title="Remember it on purpose"
        description="FSRS schedules each card from your own ratings. Python computes the dates; the model never guesses them."
        actions={<Link to={`/projects/${id}/flashcards`}><Button variant="secondary"><Layers size={14} /> Manage cards</Button></Link>}
      />

      <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {[
          ['Due now', counts?.due ?? 0, 'text-accent'],
          ['Overdue', counts?.overdue ?? 0, 'text-danger'],
          ['Learning', counts?.learning ?? 0, 'text-warning'],
          ['Mature', counts?.mature ?? 0, 'text-success'],
        ].map(([label, value, tone]) => (
          <Card key={String(label)} className="px-4 py-3">
            <p className="text-[10px] uppercase tracking-wider text-muted">{label}</p>
            <p className={`mt-1 text-xl font-semibold ${tone}`}>{value}</p>
          </Card>
        ))}
      </div>

      {error && <ErrorNotice className="mb-4" message={error} />}

      <div className="mx-auto max-w-2xl">
        {loading ? (
          <LoadingBlock label="Gathering due cards…" />
        ) : done ? (
          <Card className="p-6 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-accent-soft text-accent"><Check size={22} /></div>
            <h2 className="mt-3 font-display text-2xl font-semibold">Review complete</h2>
            <p className="mt-1 text-xs text-muted">{reviewedCount} card{reviewedCount === 1 ? '' : 's'} reviewed. Your next dates were scheduled automatically.</p>
            <div className="mt-4 grid grid-cols-4 gap-2 text-center">
              {RATINGS.map((entry) => (
                <div key={entry.value} className="rounded-lg bg-surface-2/50 p-2">
                  <p className="text-lg font-semibold">{tally[entry.value]}</p>
                  <p className="text-[10px] text-muted">{entry.label}</p>
                </div>
              ))}
            </div>
            <div className="mt-5 flex justify-center gap-2">
              <Button variant="secondary" onClick={() => void load()}><RotateCcw size={13} /> Check for more</Button>
              <Link to={`/projects/${id}/flashcards`}><Button variant="primary">Back to cards</Button></Link>
            </div>
          </Card>
        ) : !card ? (
          <EmptyState
            icon={<Layers size={18} />}
            title="Nothing is due right now"
            description={counts?.total ? `${counts.total} cards exist; the next ones are scheduled for later. You can still study ahead in the card bank.` : 'You have no cards yet. Create some from a lesson or mistake, or let the teacher generate them.'}
            action={<Link to={`/projects/${id}/flashcards`}><Button variant="primary">Open the card bank</Button></Link>}
          />
        ) : (
          <Card className="overflow-hidden">
            <div className="flex items-center justify-between border-b border-border px-4 py-2.5 text-[10px] text-muted">
              <span>{Math.max(1, initialTotal - reviewedCount)} remaining · card #{card.id}</span>
              <span className="flex items-center gap-2">
                <Badge tone="outline">{card.state}</Badge>
                <span>{card.reps} reps{card.lapses ? ` · ${card.lapses} lapses` : ''}</span>
              </span>
            </div>
            <div className="px-5 py-8 text-center sm:px-10">
              <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted">Front</p>
              <p className="mt-3 whitespace-pre-wrap font-display text-xl leading-8 text-ink sm:text-2xl">{card.front}</p>
              {card.tags.length > 0 && <div className="mt-3 flex flex-wrap justify-center gap-1">{card.tags.map((tag) => <Badge key={tag}>{tag}</Badge>)}</div>}
              {revealed ? (
                <div className="mt-8 border-t border-dashed border-border pt-6 text-left">
                  <p className="text-center text-[10px] font-semibold uppercase tracking-[0.14em] text-muted">Back</p>
                  <p className="mt-3 whitespace-pre-wrap text-[14px] leading-7 text-ink">{card.back}</p>
                </div>
              ) : (
                <div className="mt-8">
                  <Button variant="primary" size="lg" onClick={() => setRevealed(true)}><Brain size={16} /> Show answer <span className="ml-1 text-[10px] opacity-70">space</span></Button>
                </div>
              )}
            </div>
            {revealed && (
              <div className="grid grid-cols-2 gap-2 border-t border-border bg-surface-2/30 p-3 sm:grid-cols-4">
                {RATINGS.map((entry) => (
                  <button
                    key={entry.value}
                    onClick={() => void rate(entry.value)}
                    disabled={rating}
                    className="rounded-lg border border-border bg-surface px-2 py-2.5 text-center transition hover:border-accent/40 disabled:opacity-50"
                  >
                    <span className="block text-xs font-semibold text-ink">{entry.label}</span>
                    <span className="block text-[10px] text-muted">{entry.hint} · {entry.value}</span>
                  </button>
                ))}
              </div>
            )}
          </Card>
        )}

        {queue.length > 0 && (
          <div className="mt-3">
            <ProgressBar value={reviewedCount} max={Math.max(1, initialTotal)} label="Review progress" />
            <div className="mt-2 flex items-center justify-between text-[10px] text-muted">
              <span>{reviewedCount} reviewed this session</span>
              <span className="flex items-center gap-1"><Timer size={11} /> Shortcut: space to reveal, 1–4 to rate</span>
            </div>
          </div>
        )}
      </div>

      <div className="mx-auto mt-6 max-w-2xl rounded-xl border border-border bg-surface-2/25 p-4 text-[11px] leading-5 text-muted">
        <p className="flex items-center gap-1.5 font-medium text-ink"><Sparkles size={12} className="text-accent" /> Why this works</p>
        <p className="mt-1">Each rating updates the card's stability and difficulty with FSRS-6. Cards you barely recall come back soon; solid ones wait longer. The full review log is local and exportable.</p>
        {card && <p className="mt-2">Next due date is computed by Python at rating time, not by the language model.</p>}
      </div>
    </div>
  )
}
