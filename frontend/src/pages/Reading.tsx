import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  BookOpen,
  Brain,
  ChevronLeft,
  ChevronRight,
  Highlighter,
  Lightbulb,
  MessageSquare,
  NotebookPen,
  Search,
  Send,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { Document } from '../lib/types'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock, ProgressBar } from '../components/ui/Feedback'
import { Field, Input, Select, Textarea } from '../components/ui/Form'
import { Markdown } from '../components/ui/Markdown'
import { cn, formatDateTime } from '../lib/utils'

interface ReadingChunk { id: number; content: string; page: number | null; section: string | null; order_index: number }
interface ReadingSession {
  id: number; project_id: number; document_id: number; last_page: number | null; last_chunk_id: number | null; progress: number
  document: { id: number; title: string; filename: string; ext: string; pages: number | null; status: string; error: string | null }
  total_chunks: number; pages: number[]; can_embed_pdf: boolean
  highlights: { id: number; selected_text: string; note: string; page: number | null; created_at: string }[]
}

const QUICK_ACTIONS = [
  { label: 'Explain simply', icon: <Lightbulb size={11} />, question: 'Explain this simply, as if I were new to the topic.' },
  { label: 'Explain mathematically', icon: <Brain size={11} />, question: 'Explain this mathematically, defining every symbol.' },
  { label: 'Analogy', icon: <Sparkles size={11} />, question: 'Give me a precise analogy for this.' },
  { label: 'Real-world example', icon: <BookOpen size={11} />, question: 'Give a real-world example where this matters.' },
  { label: 'Test me', icon: <MessageSquare size={11} />, question: 'Ask me one question that tests whether I understood this. Do not give the answer.' },
  { label: 'Connect to what I know', icon: <Brain size={11} />, question: 'Connect this to concepts I already know from this project.' },
  { label: 'Find misconceptions', icon: <Search size={11} />, question: 'What do learners usually get wrong here, and how would I detect that mistake?' },
  { label: 'Make flashcards', icon: <NotebookPen size={11} />, question: 'Turn this passage into 2 flashcards. Give the front and back for each.' },
]

export default function Reading() {
  const { projectId, documentId } = useParams()
  const project = Number(projectId)
  const document = Number(documentId)
  const { toast } = useApp()
  const navigate = useNavigate()
  const [session, setSession] = useState<ReadingSession | null>(null)
  const [chunks, setChunks] = useState<ReadingChunk[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState<number | ''>('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selection, setSelection] = useState('')
  const [passage, setPassage] = useState('')
  const [question, setQuestion] = useState('')
  const [tutorSession, setTutorSession] = useState<number | null>(null)
  const [messages, setMessages] = useState<{ role: string; content: string }[]>([])
  const [sending, setSending] = useState(false)
  const [activeChunk, setActiveChunk] = useState<number | null>(null)
  const textRef = useRef<HTMLDivElement>(null)

  const load = useCallback(async (targetPage?: number | '') => {
    setLoading(true)
    try {
      const query = new URLSearchParams({ limit: '120' })
      if (targetPage !== undefined && targetPage !== '') query.set('page', String(targetPage))
      const data = await api.get<{ session: ReadingSession; chunks: ReadingChunk[]; total: number }>(`/projects/${project}/reading/${document}?${query.toString()}`)
      setSession(data.session)
      setChunks(data.chunks)
      setTotal(data.total)
      if (targetPage === undefined && data.session.last_page) setPage(data.session.last_page)
      else if (targetPage !== undefined) setPage(targetPage)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not open the reading session')
    } finally {
      setLoading(false)
    }
  }, [project, document])

  useEffect(() => { void load() }, [load])

  const captureSelection = () => {
    const selected = window.getSelection()?.toString().trim() ?? ''
    if (selected.length > 1) {
      setSelection(selected.slice(0, 6000))
      setPassage(selected.slice(0, 6000))
    }
  }

  const changePage = async (next: number | '') => {
    setPage(next)
    await load(next)
    if (next !== '') await api.post(`/projects/${project}/reading/${document}/progress`, { page: Number(next) }).catch(() => undefined)
  }

  const openChunk = async (chunk: ReadingChunk) => {
    setActiveChunk(chunk.id)
    await api.post(`/projects/${project}/reading/${document}/progress`, { chunk_id: chunk.id }).catch(() => undefined)
  }

  const saveHighlight = async () => {
    if (passage.trim().length < 2) return
    try {
      await api.post(`/projects/${project}/reading/${document}/highlights`, {
        selected_text: passage, chunk_id: activeChunk, page: page === '' ? null : Number(page),
      })
      await load(page)
      toast('Highlight saved', { tone: 'success' })
    } catch (err) {
      toast('Could not save the highlight', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const deleteHighlight = async (id: number) => {
    await api.delete(`/reading-highlights/${id}`)
    await load(page)
  }

  const send = async (overrideQuestion?: string) => {
    const text = (overrideQuestion ?? question).trim()
    if (!text) return
    setSending(true)
    setMessages((current) => [...current, { role: 'user', content: text }])
    setQuestion('')
    try {
      if (!tutorSession) {
        const data = await api.post<{ run_id: number; output: { session_id: number; message: { content: string } } }>(
          `/projects/${project}/capabilities/immersive_reading/run`,
          { document_id: document, page: page === '' ? null : Number(page), selection: passage, question: text },
        )
        setTutorSession(data.output.session_id)
        setMessages((current) => [...current, { role: 'assistant', content: data.output.message.content }])
      } else {
        const data = await api.post<{ message: { content: string } }>(`/sessions/${tutorSession}/messages`, { content: text, hint_level: 0 })
        setMessages((current) => [...current, { role: 'assistant', content: data.message.content }])
      }
    } catch (err) {
      toast('Little Tutor failed', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setSending(false) }
  }

  const saveNote = async (content: string) => {
    try {
      await api.post(`/projects/${project}/notes`, {
        title: `Reading note: ${session?.document.title ?? 'document'}${page ? ` p.${page}` : ''}`,
        content, kind: 'study_guide',
      })
      toast('Saved to the project notes', { tone: 'success' })
    } catch (err) {
      toast('Could not save the note', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  if (loading && !session) return <LoadingBlock label="Opening the document…" />
  if (error) return <ErrorNotice message={error} action={<Button size="sm" onClick={() => void load()}>Retry</Button>} />
  if (!session) return null
  const isPdf = session.document.ext === '.pdf'
  const isAudio = ['.mp3', '.wav', '.m4a', '.ogg', '.webm'].includes(session.document.ext)

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <button onClick={() => navigate(`/projects/${project}/library`)} className="flex items-center gap-1 text-[10px] text-muted hover:text-ink"><ArrowLeft size={11} /> Library</button>
          <h1 className="font-display text-xl font-semibold">{session.document.title}</h1>
          <Badge tone="outline">{session.document.ext.replace('.', '')}</Badge>
          {session.document.pages ? <Badge>{session.document.pages} pages</Badge> : null}
        </div>
        <div className="flex items-center gap-2">
          <span className="text-[10px] text-muted">Reading progress {Math.round(session.progress * 100)}%</span>
          <ProgressBar className="w-32" value={session.progress} />
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <Card className="flex min-h-[70vh] flex-col overflow-hidden">
          <div className="flex flex-wrap items-center gap-2 border-b border-border px-3 py-2">
            <Button size="sm" variant="ghost" onClick={() => void changePage(Math.max(1, Number(page || 1) - 1))} aria-label="Previous page"><ChevronLeft size={13} /></Button>
            {isPdf || session.pages.length > 0 ? (
              <Select className="h-7 w-36 text-[11px]" value={page} onChange={(event) => void changePage(event.target.value === '' ? '' : Number(event.target.value))} aria-label="Page">
                <option value="">All pages</option>
                {session.pages.map((entry) => <option key={entry} value={entry}>Page {entry}</option>)}
              </Select>
            ) : <span className="text-[10px] text-muted">No page numbers in this document</span>}
            <Button size="sm" variant="ghost" onClick={() => void changePage(Number(page || 0) + 1)} aria-label="Next page"><ChevronRight size={13} /></Button>
            <span className="ml-auto text-[10px] text-muted">{chunks.length} of {total} sections</span>
          </div>

          {isAudio ? (
            <div className="p-6">
              <audio controls src={`/api/documents/${document}/file`} className="w-full" />
              <p className="mt-2 text-[11px] text-muted">Audio playback only. Local speech recognition is not configured, so the app cannot transcribe it.</p>
            </div>
          ) : isPdf ? (
            <iframe
              title={session.document.title}
              src={`/api/documents/${document}/file${page ? `#page=${page}` : ''}`}
              className="min-h-[64vh] flex-1 bg-surface-2"
            />
          ) : (
            <div ref={textRef} onMouseUp={captureSelection} className="flex-1 space-y-3 overflow-y-auto p-4 text-[13px] leading-7">
              {chunks.map((chunk) => (
                <div
                  key={chunk.id}
                  onClick={() => void openChunk(chunk)}
                  className={cn('cursor-text rounded-lg border p-3 transition', activeChunk === chunk.id ? 'border-accent/40 bg-accent-soft/20' : 'border-transparent hover:border-border')}
                >
                  <div className="mb-1 flex gap-1.5">{chunk.page ? <Badge tone="accent">p.{chunk.page}</Badge> : null}{chunk.section ? <Badge tone="outline">{chunk.section}</Badge> : null}</div>
                  <p className="whitespace-pre-wrap">{chunk.content}</p>
                </div>
              ))}
              {chunks.length === 0 && <EmptyState icon={<BookOpen size={18} />} title="No extracted text on this page" description="Try another page or check the document status in the library." />}
            </div>
          )}

          {session.highlights.length > 0 && (
            <div className="max-h-32 overflow-y-auto border-t border-border p-2">
              <p className="px-1 text-[9px] uppercase tracking-wider text-muted">Highlights</p>
              {session.highlights.map((highlight) => (
                <div key={highlight.id} className="group flex items-start gap-2 rounded-md px-1 py-1 text-[10px] hover:bg-surface-2">
                  <span className="line-clamp-2 flex-1 text-muted">{highlight.selected_text}</span>
                  {highlight.page ? <Badge tone="outline">p.{highlight.page}</Badge> : null}
                  <button onClick={() => void deleteHighlight(highlight.id)} className="text-muted opacity-0 hover:text-danger group-hover:opacity-100" aria-label="Delete highlight"><Trash2 size={10} /></button>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="flex min-h-[70vh] flex-col overflow-hidden">
          <div className="border-b border-border px-3 py-2">
            <p className="flex items-center gap-1.5 text-xs font-semibold"><Sparkles size={13} className="text-accent" /> Little Tutor</p>
            <p className="mt-0.5 text-[10px] leading-4 text-muted">Select a passage on the left, or paste one below. It inherits this document, page and project.</p>
          </div>
          <div className="space-y-2 border-b border-border p-3">
            <Field label="Selected / pasted passage">
              <Textarea rows={3} value={passage} onChange={(event) => setPassage(event.target.value)} placeholder="Select text in the document, or paste a difficult paragraph here…" />
            </Field>
            <div className="flex flex-wrap gap-1">
              {QUICK_ACTIONS.map((action) => (
                <button key={action.label} onClick={() => void send(action.question)} disabled={sending || (!passage.trim() && !question.trim())} className="inline-flex items-center gap-1 rounded-full border border-border px-2 py-0.5 text-[9px] text-muted transition hover:border-accent/40 hover:text-ink disabled:opacity-40">
                  {action.icon} {action.label}
                </button>
              ))}
            </div>
          </div>
          <div className="flex-1 space-y-3 overflow-y-auto p-3">
            {messages.length === 0 && <p className="text-[11px] leading-5 text-muted">Ask about the passage: an explanation, an analogy, a test question, or what you might be misunderstanding.</p>}
            {messages.map((message, index) => (
              <div key={index} className={cn('rounded-xl px-3 py-2 text-[12px] leading-6', message.role === 'user' ? 'ml-6 bg-surface-2' : 'mr-2 border border-border')}>
                {message.role === 'user' ? message.content : <Markdown content={message.content} />}
                {message.role === 'assistant' && (
                  <button onClick={() => void saveNote(message.content)} className="mt-1 inline-flex items-center gap-1 text-[9px] text-muted hover:text-accent"><NotebookPen size={9} /> Save as note</button>
                )}
              </div>
            ))}
            {sending && <p className="flex items-center gap-1.5 text-[10px] text-muted"><Send size={10} className="animate-pulse" /> Asking the local teacher…</p>}
          </div>
          <div className="border-t border-border p-2">
            <div className="flex items-end gap-1.5">
              <Textarea rows={2} value={question} onChange={(event) => setQuestion(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); void send() } }} placeholder="Ask a follow-up…" className="min-h-9 flex-1 text-[12px]" aria-label="Ask Little Tutor" />
              <Button size="icon" variant="primary" loading={sending} onClick={() => void send()} disabled={!question.trim()} aria-label="Send to Little Tutor"><Send size={13} /></Button>
            </div>
            <p className="mt-1 text-[9px] text-muted">{tutorSession ? `Tutor session #${tutorSession} is saved in the Teaching room.` : 'The first question starts a saved tutoring session.'}</p>
          </div>
        </Card>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <Button size="sm" variant="secondary" onClick={() => void saveHighlight()} disabled={passage.trim().length < 2}><Highlighter size={12} /> Highlight passage</Button>
        <Button size="sm" variant="ghost" onClick={() => setPassage(selection)} disabled={!selection}><Search size={12} /> Use selection ({selection.length} chars)</Button>
        <span className="text-[10px] text-muted">Reading position is saved locally. Explanations are saved only when you ask.</span>
        <Link to={`/projects/${project}/questions`} className="ml-auto text-[10px] text-accent hover:underline">Make questions from this material →</Link>
      </div>
    </div>
  )
}
