import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  BookMarked,
  Check,
  ChevronRight,
  Download,
  MessageSquare,
  Pencil,
  RefreshCw,
  Sparkles,
  Wand2,
} from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { Book, BookSection } from '../lib/types'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock, ProgressBar } from '../components/ui/Feedback'
import { Modal } from '../components/ui/Modal'
import { Textarea } from '../components/ui/Form'
import { Markdown } from '../components/ui/Markdown'
import { cn, relativeTime } from '../lib/utils'

export default function BookReader() {
  const { bookId } = useParams()
  const id = Number(bookId)
  const { toast } = useApp()
  const navigate = useNavigate()
  const [book, setBook] = useState<Book | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [activeSectionId, setActiveSectionId] = useState<number | null>(null)
  const [busy, setBusy] = useState(false)
  const [editOpen, setEditOpen] = useState(false)
  const [editDraft, setEditDraft] = useState('')
  const [chatOpen, setChatOpen] = useState(false)
  const [chatSessionId, setChatSessionId] = useState<number | null>(null)
  const [chatInput, setChatInput] = useState('')
  const [chatBusy, setChatBusy] = useState(false)
  const [chatMessages, setChatMessages] = useState<{ role: string; content: string }[]>([])

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const data = await api.get<{ book: Book }>(`/books/${id}`)
      setBook(data.book)
      setActiveSectionId((current) => {
        if (current && data.book.chapters.some((chapter) => chapter.sections.some((section) => section.id === current))) return current
        return data.book.progress.last_section_id ?? data.book.chapters[0]?.sections[0]?.id ?? null
      })
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load the book')
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => { void load() }, [load])

  const active = useMemo(() => {
    if (!book || !activeSectionId) return null
    for (const chapter of book.chapters) {
      const section = chapter.sections.find((entry) => entry.id === activeSectionId)
      if (section) return { chapter, section }
    }
    return null
  }, [book, activeSectionId])

  const updateSection = (updated: BookSection) => {
    setBook((current) => current ? {
      ...current,
      chapters: current.chapters.map((chapter) => ({
        ...chapter,
        sections: chapter.sections.map((section) => section.id === updated.id ? updated : section),
      })),
    } : current)
  }

  const generateSection = async () => {
    if (!active) return
    setBusy(true)
    try {
      const data = await api.post<{ section: BookSection }>(`/book-sections/${active.section.id}/generate`)
      updateSection(data.section)
      toast('Section written', { tone: 'success' })
    } catch (err) {
      toast('Could not generate the section', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  const generateChapter = async () => {
    if (!active) return
    setBusy(true)
    try {
      await api.post(`/book-chapters/${active.chapter.id}/generate`, { limit: 3 })
      await load()
      toast('Next sections of this chapter written', { tone: 'success' })
    } catch (err) {
      toast('Could not generate the chapter', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  const saveEdit = async () => {
    if (!active) return
    setBusy(true)
    try {
      const data = await api.patch<{ section: BookSection }>(`/book-sections/${active.section.id}`, { content: editDraft })
      updateSection(data.section)
      setEditOpen(false)
      toast('Section saved')
    } catch (err) {
      toast('Could not save', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  const markRead = async () => {
    if (!active || !book) return
    try {
      const data = await api.post<{ sections_read: number; total: number }>(`/books/${book.id}/read`, { section_id: active.section.id })
      setBook({ ...book, progress: { ...book.progress, sections_read: data.sections_read, ratio: data.sections_read / Math.max(1, data.total) } })
      const flat = book.chapters.flatMap((chapter) => chapter.sections)
      const currentIndex = flat.findIndex((section) => section.id === active.section.id)
      const next = currentIndex >= 0 ? flat[currentIndex + 1] : undefined
      if (next) setActiveSectionId(next.id)
    } catch (err) {
      toast('Could not record progress', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const linkMastery = async () => {
    if (!book) return
    try {
      await api.post(`/books/${book.id}/mastery-path`)
      toast('Mastery Path created from this book', { tone: 'success' })
      navigate(`/projects/${book.project_id}/mastery`)
    } catch (err) {
      toast('Could not create a mastery path', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const sendChat = async () => {
    if (!active || !chatInput.trim()) return
    const message = chatInput.trim()
    setChatInput('')
    setChatMessages((current) => [...current, { role: 'user', content: message }])
    setChatBusy(true)
    try {
      if (!chatSessionId) {
        const data = await api.post<{ session_id: number; message: { content: string } }>(`/books/${book!.id}/chat`, {
          chapter_id: active.chapter.id, message, hint_level: 0,
        })
        setChatSessionId(data.session_id)
        setChatMessages((current) => [...current, { role: 'assistant', content: data.message.content }])
      } else {
        const data = await api.post<{ message: { content: string } }>(`/sessions/${chatSessionId}/messages`, { content: message, hint_level: 0 })
        setChatMessages((current) => [...current, { role: 'assistant', content: data.message.content }])
      }
    } catch (err) {
      toast('Chapter chat failed', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setChatBusy(false) }
  }

  if (loading) return <LoadingBlock label="Opening the book…" />
  if (error) return <ErrorNotice message={error} action={<Button size="sm" onClick={() => void load()}>Retry</Button>} />
  if (!book) return null

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <button onClick={() => navigate(`/projects/${book.project_id}/books`)} className="mb-1 flex items-center gap-1 text-[10px] text-muted hover:text-ink"><ArrowLeft size={11} /> All books</button>
          <h1 className="font-display text-[28px] font-semibold leading-tight tracking-tight">{book.title}</h1>
          <p className="mt-1 max-w-2xl text-[12px] leading-5 text-muted">{book.description}</p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <Button size="sm" variant="ghost" onClick={() => void linkMastery()}><BookMarked size={13} /> Mastery Path</Button>
          <a href={`/api/books/${book.id}/export`} download className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border px-2.5 text-[11px] text-muted transition hover:bg-surface-2 hover:text-ink"><Download size={12} /> Markdown</a>
          <Button size="sm" variant="secondary" onClick={() => setChatOpen(true)} disabled={!active}><MessageSquare size={13} /> Chapter chat</Button>
        </div>
      </div>

      <div className="mb-4 flex items-center gap-3">
        <ProgressBar value={book.progress.sections_read} max={Math.max(1, book.progress.total_sections)} label="Reading progress" />
        <span className="shrink-0 text-[10px] text-muted">{book.progress.sections_read}/{book.progress.total_sections} sections read · {book.progress.ready_sections} written</span>
      </div>

      <div className="grid gap-4 lg:grid-cols-[280px_1fr]">
        <aside className="rounded-2xl border border-border bg-surface p-2 lg:sticky lg:top-20 lg:max-h-[calc(100vh-7rem)] lg:overflow-y-auto">
          {book.chapters.map((chapter, chapterIndex) => (
            <div key={chapter.id} className="mb-2">
              <div className="flex items-center justify-between gap-1 px-2 py-1.5">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">{chapterIndex + 1}. {chapter.title}</p>
              </div>
              <ul>
                {chapter.sections.map((section) => (
                  <li key={section.id}>
                    <button
                      onClick={() => setActiveSectionId(section.id)}
                      className={cn(
                        'flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-[11px] transition',
                        section.id === activeSectionId ? 'bg-surface-2 text-ink' : 'text-muted hover:bg-surface-2/50 hover:text-ink',
                      )}
                    >
                      <span className={cn('h-1.5 w-1.5 shrink-0 rounded-full', section.status === 'ready' ? 'bg-success' : section.status === 'error' ? 'bg-danger' : 'bg-border')} />
                      <span className="min-w-0 flex-1 truncate">{section.title}</span>
                      {section.id === activeSectionId && <ChevronRight size={11} />}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </aside>

        <div className="min-w-0">
          {!active ? (
            <EmptyState icon={<Sparkles size={18} />} title="No sections" description="This book has no sections." />
          ) : (
            <Card className="p-5 sm:p-7">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-muted">{active.chapter.title}</p>
                  <h2 className="font-display text-xl font-semibold">{active.section.title}</h2>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  <Badge tone={active.section.status === 'ready' ? 'success' : active.section.status === 'error' ? 'danger' : 'outline'}>{active.section.status}</Badge>
                  <Button size="sm" variant="ghost" loading={busy} onClick={() => void generateSection()}><RefreshCw size={12} /> {active.section.content ? 'Regenerate' : 'Write section'}</Button>
                  {active.section.content && <Button size="sm" variant="ghost" onClick={() => { setEditDraft(active.section.content ?? ''); setEditOpen(true) }}><Pencil size={12} /> Edit</Button>}
                  {active.section.content && <Button size="sm" variant="ghost" onClick={() => void markRead()}><Check size={12} /> Read</Button>}
                </div>
              </div>
              <div className="pt-4">
                {busy && !active.section.content ? (
                  <LoadingBlock label="The local model is writing this section from your sources…" />
                ) : active.section.content ? (
                  <Markdown content={active.section.content} />
                ) : (
                  <EmptyState
                    icon={<Wand2 size={18} />}
                    title="Not written yet"
                    description="Generate this section. It retrieves only the relevant passages from the book's source documents, so the whole book is never sent to the model."
                    action={<Button variant="primary" loading={busy} onClick={() => void generateSection()}>Write this section</Button>}
                  />
                )}
                {active.section.citations.length > 0 && (
                  <div className="mt-5 rounded-xl border border-border bg-surface-2/30 p-3">
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Citations used</p>
                    <ul className="mt-1 space-y-0.5 text-[10px] text-muted">
                      {active.section.citations.map((citation, index) => (
                        <li key={index}>[{citation.title}, {citation.location}]</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
              <div className="mt-5 flex items-center justify-between border-t border-border pt-3 text-[10px] text-muted">
                <span>updated {relativeTime(active.section.updated_at)}</span>
                <Button size="sm" variant="ghost" loading={busy} onClick={() => void generateChapter()}><Sparkles size={12} /> Write next sections of chapter</Button>
              </div>
            </Card>
          )}
        </div>
      </div>

      <Modal
        open={editOpen}
        onClose={() => setEditOpen(false)}
        title="Edit section"
        size="lg"
        footer={<><Button variant="ghost" onClick={() => setEditOpen(false)}>Cancel</Button><Button variant="primary" loading={busy} onClick={() => void saveEdit()}>Save</Button></>}
      >
        <Textarea rows={18} value={editDraft} onChange={(event) => setEditDraft(event.target.value)} className="font-mono text-xs" />
      </Modal>

      <Modal
        open={chatOpen}
        onClose={() => setChatOpen(false)}
        title={`Chapter chat${active ? ` · ${active.chapter.title}` : ''}`}
        description="Grounded in this book; saved as a teaching session."
        size="lg"
        footer={
          <div className="flex w-full gap-2">
            <Textarea rows={1} value={chatInput} onChange={(event) => setChatInput(event.target.value)} placeholder="Ask about this chapter…" className="min-h-9 flex-1" />
            <Button variant="primary" loading={chatBusy} disabled={!chatInput.trim()} onClick={() => void sendChat()}>Send</Button>
          </div>
        }
      >
        <div className="max-h-[45vh] space-y-3 overflow-y-auto">
          {chatMessages.length === 0 && <p className="text-xs text-muted">Ask what a section means, request an example, or challenge the book's claim.</p>}
          {chatMessages.map((message, index) => (
            <div key={index} className={cn('rounded-xl px-3 py-2 text-[12px] leading-6', message.role === 'user' ? 'ml-8 bg-surface-2' : 'mr-4 border border-border')}>
              {message.role === 'user' ? message.content : <Markdown content={message.content} />}
            </div>
          ))}
        </div>
      </Modal>
    </div>
  )
}
