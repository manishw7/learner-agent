import { useEffect, useState } from 'react'
import { BookOpen, Compass, Play, Sparkles } from 'lucide-react'
import { api } from '../lib/api'
import { useTour } from '../context/TourContext'
import { PageHeader } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { ErrorNotice, LoadingBlock } from '../components/ui/Feedback'
import { Markdown } from '../components/ui/Markdown'
import { cn } from '../lib/utils'

interface Guide { slug: string; title: string }

export default function Help() {
  const { startTour, completed, savedIndex } = useTour()
  const [guides, setGuides] = useState<Guide[]>([])
  const [active, setActive] = useState<string>('')
  const [markdown, setMarkdown] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.get<{ guides: Guide[] }>('/help')
      .then((data) => {
        setGuides(data.guides)
        if (data.guides[0]) setActive(data.guides[0].slug)
        else setLoading(false)
      })
      .catch((err) => { setError(err instanceof Error ? err.message : 'Could not load guides'); setLoading(false) })
  }, [])

  useEffect(() => {
    if (!active) return
    setLoading(true)
    api.get<{ markdown: string }>(`/help/${active}`)
      .then((data) => { setMarkdown(data.markdown); setError(null) })
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load the guide'))
      .finally(() => setLoading(false))
  }, [active])

  return (
    <div>
      <PageHeader
        eyebrow="Help & guides"
        title="Learn how the system works"
        description="Written guides rendered from the local docs folder, plus the interactive tours."
      />

      <Card className="mb-4 flex flex-wrap items-center gap-2 p-3">
        <span className="text-[10px] font-semibold uppercase tracking-wider text-muted">Guided tours</span>
        <Button size="sm" variant="secondary" onClick={() => startTour('app', { restart: true })}><Play size={12} /> {completed('app') ? 'Restart' : 'Start'} application tour</Button>
        <Button size="sm" variant="secondary" onClick={() => startTour('ielts', { restart: true })}><GraduationIcon /> {completed('ielts') ? 'Restart' : 'Start'} IELTS tour</Button>
        {savedIndex('app') !== null && <span className="text-[10px] text-muted">App tour resumable at step {savedIndex('app')! + 1}</span>}
        <span className="ml-auto flex items-center gap-1 text-[10px] text-muted"><Sparkles size={11} /> Tours navigate the real UI and highlight real elements.</span>
      </Card>

      {error && <ErrorNotice message={error} />}
      <div className="grid gap-4 lg:grid-cols-[220px_1fr]">
        <div className="flex gap-1 overflow-x-auto lg:flex-col">
          {guides.map((guide) => (
            <button
              key={guide.slug}
              onClick={() => setActive(guide.slug)}
              className={cn(
                'flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-left text-[11px] font-medium transition',
                active === guide.slug ? 'bg-surface-2 text-ink' : 'text-muted hover:bg-surface-2/50 hover:text-ink',
              )}
            >
              <BookOpen size={12} /> {guide.title}
            </button>
          ))}
        </div>
        <Card className="min-h-[50vh] p-5 sm:p-7">
          {loading ? <LoadingBlock label="Loading guide…" /> : markdown ? <Markdown content={markdown} /> : (
            <div className="flex flex-col items-center justify-center py-16 text-center">
              <Compass size={22} className="text-muted" />
              <p className="mt-2 text-sm font-medium">No guide selected</p>
              <p className="mt-1 text-xs text-muted">Guides appear here once they exist in the local docs folder.</p>
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}

function GraduationIcon() {
  return <Compass size={12} />
}
