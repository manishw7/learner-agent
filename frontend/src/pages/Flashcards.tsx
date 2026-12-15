import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Download, Layers, Pencil, Plus, Search, Sparkles, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { Flashcard, ReviewCounts } from '../lib/types'
import { PageHeader } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock } from '../components/ui/Feedback'
import { Field, Input, Select, Textarea } from '../components/ui/Form'
import { ConfirmDialog, Modal, Tabs } from '../components/ui/Modal'
import { formatDateTime, relativeTime } from '../lib/utils'

type Filter = 'all' | 'due' | 'learning' | 'review'

export default function Flashcards() {
  const { projectId } = useParams()
  const id = Number(projectId)
  const { toast } = useApp()
  const navigate = useNavigate()
  const [cards, setCards] = useState<Flashcard[]>([])
  const [counts, setCounts] = useState<ReviewCounts | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [filter, setFilter] = useState<Filter>('all')
  const [search, setSearch] = useState('')
  const [editing, setEditing] = useState<Flashcard | null>(null)
  const [creating, setCreating] = useState(false)
  const [form, setForm] = useState({ front: '', back: '', tags: '' })
  const [saving, setSaving] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<Flashcard | null>(null)
  const [generateOpen, setGenerateOpen] = useState(false)
  const [generateForm, setGenerateForm] = useState({ topic: '', count: 3 })
  const [generating, setGenerating] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const data = await api.get<{ cards: Flashcard[]; counts: ReviewCounts }>(`/projects/${id}/flashcards`)
      setCards(data.cards)
      setCounts(data.counts)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load flashcards')
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => { void load() }, [load])

  const openCreate = () => { setForm({ front: '', back: '', tags: '' }); setCreating(true) }
  const openEdit = (card: Flashcard) => { setForm({ front: card.front, back: card.back, tags: card.tags.join(', ') }); setEditing(card) }

  const save = async () => {
    if (!form.front.trim() || !form.back.trim()) return
    setSaving(true)
    try {
      const tags = form.tags.split(',').map((tag) => tag.trim()).filter(Boolean)
      if (editing) {
        await api.patch(`/flashcards/${editing.id}`, { front: form.front, back: form.back, tags })
        toast('Card updated')
      } else {
        await api.post(`/projects/${id}/flashcards`, { front: form.front, back: form.back, tags })
        toast('Card added', { tone: 'success' })
      }
      setCreating(false)
      setEditing(null)
      await load()
    } catch (err) {
      toast('Could not save the card', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setSaving(false)
    }
  }

  const remove = async () => {
    if (!deleteTarget) return
    await api.delete(`/flashcards/${deleteTarget.id}`)
    setDeleteTarget(null)
    await load()
  }

  const generate = async () => {
    setGenerating(true)
    try {
      await api.post(`/projects/${id}/flashcards/generate`, { topic: generateForm.topic, count: Number(generateForm.count) })
      setGenerateOpen(false)
      toast('Cards generated and added to the queue', { tone: 'success' })
      await load()
    } catch (err) {
      toast('Could not generate cards', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setGenerating(false)
    }
  }

  const filtered = useMemo(() => {
    const now = new Date().toISOString()
    return cards.filter((card) => {
      if (search && !`${card.front} ${card.back} ${card.tags.join(' ')}`.toLowerCase().includes(search.toLowerCase())) return false
      if (filter === 'due') return card.due <= now
      if (filter === 'learning') return card.state === 'learning' || card.state === 'relearning'
      if (filter === 'review') return card.state === 'review'
      return true
    })
  }, [cards, filter, search])

  const modalOpen = creating || editing !== null
  const closeModal = () => { setCreating(false); setEditing(null) }

  return (
    <div>
      <PageHeader
        eyebrow="Flashcards"
        title="Your knowledge, in small retrievable pieces"
        description="Cards are generated from lessons and mistakes, or written by hand. FSRS decides when each returns."
        actions={
          <>
            <Button variant="ghost" onClick={() => setGenerateOpen(true)}><Sparkles size={14} /> Generate</Button>
            <Button variant="ghost" onClick={openCreate}><Plus size={14} /> Add card</Button>
            <Button variant="primary" onClick={() => navigate(`/projects/${id}/review`)}>Start review{counts?.due ? ` (${counts.due})` : ''}</Button>
          </>
        }
      />

      {error && <ErrorNotice message={error} />}

      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <Tabs
          tabs={[
            { id: 'all', label: 'All cards', count: counts?.total },
            { id: 'due', label: 'Due now', count: counts?.due },
            { id: 'learning', label: 'Learning', count: counts?.learning },
            { id: 'review', label: 'Review', count: (counts?.total ?? 0) - (counts?.learning ?? 0) },
          ]}
          value={filter}
          onChange={(value) => setFilter(value as Filter)}
        />
        <div className="flex items-center gap-2">
          <div className="relative">
            <Search size={13} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-muted" />
            <Input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search cards…" className="h-8 w-52 pl-8 text-xs" />
          </div>
          <a href={`/api/projects/${id}/flashcards/export?format=tsv`} download className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border px-2.5 text-[11px] text-muted transition hover:bg-surface-2 hover:text-ink">
            <Download size={12} /> TSV
          </a>
          <a href={`/api/projects/${id}/flashcards/export?format=json`} download className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border px-2.5 text-[11px] text-muted transition hover:bg-surface-2 hover:text-ink">
            <Download size={12} /> JSON
          </a>
        </div>
      </div>

      {loading ? <LoadingBlock label="Loading your cards…" /> : filtered.length === 0 ? (
        <EmptyState
          icon={<Layers size={18} />}
          title={cards.length === 0 ? 'No flashcards yet' : 'No cards match this filter'}
          description={cards.length === 0 ? 'Generate cards from a topic, create them from mistakes, or write them by hand.' : 'Try another filter or clear the search.'}
          action={cards.length === 0 ? <div className="flex gap-2"><Button variant="secondary" onClick={() => setGenerateOpen(true)}><Sparkles size={13} /> Generate</Button><Button variant="primary" onClick={openCreate}><Plus size={13} /> Add card</Button></div> : undefined}
        />
      ) : (
        <div className="grid gap-2.5 md:grid-cols-2">
          {filtered.map((card) => (
            <Card key={card.id} className="group flex flex-col p-4">
              <div className="flex items-start justify-between gap-3">
                <p className="text-[13px] font-medium leading-6 text-ink">{card.front}</p>
                <div className="flex shrink-0 gap-1 opacity-60 transition group-hover:opacity-100">
                  <button onClick={() => openEdit(card)} className="rounded-md p-1 text-muted hover:bg-surface-2 hover:text-ink" aria-label="Edit card"><Pencil size={12} /></button>
                  <button onClick={() => setDeleteTarget(card)} className="rounded-md p-1 text-muted hover:bg-surface-2 hover:text-danger" aria-label="Delete card"><Trash2 size={12} /></button>
                </div>
              </div>
              <p className="mt-1.5 line-clamp-2 text-[11px] leading-5 text-muted">{card.back}</p>
              <div className="mt-auto flex flex-wrap items-center gap-1.5 pt-3">
                <Badge tone={card.state === 'review' ? 'success' : 'warning'}>{card.state}</Badge>
                {card.due <= new Date().toISOString() ? <Badge tone="accent">due now</Badge> : <Badge tone="outline">{formatDateTime(card.due)}</Badge>}
                <Badge>{card.reps} reps</Badge>
                {card.tags.slice(0, 3).map((tag) => <Badge key={tag}>{tag}</Badge>)}
                <span className="ml-auto text-[10px] text-muted">{relativeTime(card.last_review ?? card.created_at)}</span>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={modalOpen}
        onClose={closeModal}
        title={editing ? 'Edit card' : 'New flashcard'}
        description="A good card tests one idea and can be answered without extra context."
        footer={<><Button variant="ghost" onClick={closeModal}>Cancel</Button><Button variant="primary" loading={saving} onClick={() => void save()} disabled={!form.front.trim() || !form.back.trim()}>Save card</Button></>}
      >
        <div className="space-y-3">
          <Field label="Front (question)"><Input value={form.front} onChange={(event) => setForm({ ...form, front: event.target.value })} placeholder="What dative article does 'Mann' take?" /></Field>
          <Field label="Back (answer)"><Textarea rows={4} value={form.back} onChange={(event) => setForm({ ...form, back: event.target.value })} placeholder="dem Mann — dative masculine." /></Field>
          <Field label="Tags" hint="Comma separated."><Input value={form.tags} onChange={(event) => setForm({ ...form, tags: event.target.value })} placeholder="dative, articles" /></Field>
        </div>
      </Modal>

      <Modal
        open={generateOpen}
        onClose={() => setGenerateOpen(false)}
        title="Generate flashcards"
        description="The local model writes cards grounded in this project's context. Review them before relying on them."
        footer={<><Button variant="ghost" onClick={() => setGenerateOpen(false)}>Cancel</Button><Button variant="primary" loading={generating} onClick={() => void generate()} disabled={!generateForm.topic.trim()}>Generate</Button></>}
      >
        <div className="space-y-3">
          <Field label="Topic"><Input value={generateForm.topic} onChange={(event) => setGenerateForm({ ...generateForm, topic: event.target.value })} placeholder="e.g. German dative prepositions" /></Field>
          <Field label="How many"><Select value={generateForm.count} onChange={(event) => setGenerateForm({ ...generateForm, count: Number(event.target.value) })}>{[1, 2, 3, 4, 5, 6, 8].map((count) => <option key={count} value={count}>{count} cards</option>)}</Select></Field>
          {generating && <p className="text-[11px] text-muted">Writing cards with the local model…</p>}
        </div>
      </Modal>

      <ConfirmDialog
        open={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => void remove()}
        title="Delete this card?"
        danger
        confirmLabel="Delete"
        description={<>The card and its review history will be erased. <span className="text-ink">{deleteTarget?.front}</span></>}
      />
    </div>
  )
}
