import { useCallback, useEffect, useRef, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import {
  ArrowUp,
  BookOpen,
  CheckCircle2,
  MessagesSquare,
  Plus,
  Square,
  User,
  Wand2,
} from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { Message, Session, TeachingMode } from '../lib/types'
import { PageHeader } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock, Spinner } from '../components/ui/Feedback'
import { Field, Input, Select, Textarea } from '../components/ui/Form'
import { Modal } from '../components/ui/Modal'
import { Markdown } from '../components/ui/Markdown'
import { cn, formatDateTime, relativeTime } from '../lib/utils'

const HINT_LABELS = ['No hint', '1 · Direction', '2 · Guided reasoning', '3 · Simpler example', '4 · Full explanation']

function parseMeta(meta: unknown): Record<string, unknown> {
  if (!meta) return {}
  if (typeof meta === 'string') {
    try { return JSON.parse(meta) } catch { return {} }
  }
  return meta as Record<string, unknown>
}

function normalizeMessage(message: Message): Message {
  return { ...message, meta: parseMeta(message.meta) }
}

export default function TeachingRoom() {
  const { projectId } = useParams()
  const id = Number(projectId)
  const { toast, projects } = useApp()
  const project = projects.find((entry) => entry.id === id)
  const [searchParams, setSearchParams] = useSearchParams()
  const sessionParam = Number(searchParams.get('session') || 0)
  const lessonParam = Number(searchParams.get('lesson') || 0) || null
  const [modes, setModes] = useState<TeachingMode[]>([])
  const [sessions, setSessions] = useState<Session[]>([])
  const [session, setSession] = useState<Session | null>(null)
  const [loading, setLoading] = useState(false)
  const [draft, setDraft] = useState('')
  const [hint, setHint] = useState(0)
  const [sending, setSending] = useState(false)
  const [ending, setEnding] = useState(false)
  const [newOpen, setNewOpen] = useState(false)
  const [newMode, setNewMode] = useState('socratic')
  const [newTitle, setNewTitle] = useState('')
  const [attachLesson, setAttachLesson] = useState<number | null>(lessonParam)
  const [lessons, setLessons] = useState<{ id: number; title: string; module_title: string }[]>([])
  const [creating, setCreating] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const scrollRef = useRef<HTMLDivElement>(null)
  const composerRef = useRef<HTMLTextAreaElement>(null)

  const loadSessions = useCallback(() => {
    api.get<{ sessions: Session[] }>(`/projects/${id}/sessions`).then((data) => setSessions(data.sessions)).catch(() => undefined)
  }, [id])

  useEffect(() => {
    api.get<{ modes: TeachingMode[] }>('/teaching/modes').then((data) => setModes(data.modes)).catch(() => undefined)
    loadSessions()
    api.get<{ curriculum: { modules: { title: string; lessons: { id: number; title: string }[] }[] } | null }>(`/projects/${id}/curriculum`)
      .then((data) => {
        const flat = (data.curriculum?.modules ?? []).flatMap((module) =>
          module.lessons.map((lesson) => ({ id: lesson.id, title: lesson.title, module_title: module.title })),
        )
        setLessons(flat)
      })
      .catch(() => undefined)
  }, [id, loadSessions])

  useEffect(() => {
    if (!sessionParam) { setSession(null); return }
    setLoading(true)
    api.get<{ session: Session }>(`/sessions/${sessionParam}`)
      .then((data) => setSession({ ...data.session, messages: (data.session.messages ?? []).map(normalizeMessage) }))
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not open the session'))
      .finally(() => setLoading(false))
  }, [sessionParam])

  useEffect(() => {
    const node = scrollRef.current
    if (node) node.scrollTop = node.scrollHeight
  }, [session?.messages?.length, sending])

  useEffect(() => {
    if (lessonParam && !sessionParam) {
      setAttachLesson(lessonParam)
      setNewOpen(true)
    }
  }, [lessonParam, sessionParam])

  const currentMode = modes.find((mode) => mode.id === session?.mode) ?? modes.find((mode) => mode.id === newMode)

  const createSession = async () => {
    setCreating(true)
    try {
      const result = await api.post<{ session: Session }>(`/projects/${id}/sessions`, {
        mode: newMode,
        title: newTitle.trim() || null,
        lesson_id: attachLesson,
      })
      setNewOpen(false)
      setNewTitle('')
      setSearchParams({ session: String(result.session.id) })
      loadSessions()
    } catch (err) {
      toast('Could not start the session', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setCreating(false)
    }
  }

  const send = async () => {
    if (!session || !draft.trim() || sending || session.ended_at) return
    const text = draft.trim()
    setDraft('')
    setSending(true)
    const optimistic: Message = {
      id: -Date.now(), session_id: session.id, project_id: session.project_id, role: 'user',
      content: text, meta: {}, created_at: new Date().toISOString(),
    }
    setSession({ ...session, messages: [...(session.messages ?? []), optimistic] })
    try {
      const result = await api.post<{ message: Message; tool_calls: { name: string }[]; user_message_id: number }>(
        `/sessions/${session.id}/messages`, { content: text, hint_level: hint },
      )
      setSession((previous) => previous ? {
        ...previous,
        messages: [
          ...(previous.messages ?? []).filter((message) => message.id !== optimistic.id),
          { ...optimistic, id: result.user_message_id },
          normalizeMessage(result.message),
        ],
      } : previous)
      loadSessions()
    } catch (err) {
      setDraft(text)
      toast('The teacher could not answer', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
      setSession((previous) => previous ? { ...previous, messages: (previous.messages ?? []).filter((message) => message.id !== optimistic.id) } : previous)
    } finally {
      setSending(false)
      composerRef.current?.focus()
    }
  }

  const endSession = async () => {
    if (!session) return
    setEnding(true)
    try {
      const result = await api.post<{ session: Session }>(`/sessions/${session.id}/end`)
      setSession({ ...result.session, messages: (result.session.messages ?? []).map(normalizeMessage) })
      loadSessions()
      toast('Session closed and summarised into memory', { tone: 'success' })
    } catch (err) {
      toast('Could not end the session', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setEnding(false)
    }
  }

  const modeLabel = (modeId: string) => modes.find((mode) => mode.id === modeId)?.label ?? modeId
  const messages = session?.messages ?? []
  const examMode = session?.mode === 'exam'

  return (
    <div>
      <PageHeader
        eyebrow={project?.name ?? 'Teaching room'}
        title="Teaching room"
        description="A Socratic teacher that asks, waits, diagnoses and remembers. Choose a mode and a hint level; every exchange is stored locally."
        actions={
          <>
            {session && !session.ended_at && (
              <Button variant="ghost" onClick={() => void endSession()} loading={ending}><CheckCircle2 size={14} /> End session</Button>
            )}
            <Button variant="primary" onClick={() => setNewOpen(true)}><Plus size={15} /> New session</Button>
          </>
        }
      />

      <Card className="flex h-[calc(100vh-13.5rem)] min-h-[560px] flex-col overflow-hidden">
        <div className="flex flex-wrap items-center gap-2 border-b border-border px-4 py-2.5">
          <Select
            className="h-8 w-full max-w-[340px] text-xs"
            value={session?.id ?? ''}
            onChange={(event) => setSearchParams(event.target.value ? { session: event.target.value } : {})}
            aria-label="Session"
          >
            <option value="">Choose a session…</option>
            {sessions.map((entry) => (
              <option key={entry.id} value={entry.id}>{entry.title} · {relativeTime(entry.started_at)}</option>
            ))}
          </Select>
          {session && <Badge tone="accent">{modeLabel(session.mode)}</Badge>}
          {session?.ended_at && <Badge tone="outline">ended</Badge>}
          <div className="ml-auto flex items-center gap-2">
            <span className="hidden text-[10px] text-muted sm:inline">Hint level</span>
            <Select
              className="h-8 w-44 text-xs"
              value={hint}
              onChange={(event) => setHint(Number(event.target.value))}
              disabled={!session || Boolean(session.ended_at) || examMode}
              aria-label="Hint level"
            >
              {HINT_LABELS.map((label, index) => <option key={label} value={index}>{label}</option>)}
            </Select>
          </div>
        </div>

        <div ref={scrollRef} className="flex-1 overflow-y-auto px-4 py-5 sm:px-6">
          {loading && <LoadingBlock label="Opening the session…" />}
          {error && <ErrorNotice message={error} />}
          {!session && !loading && (
            <div className="mx-auto max-w-2xl py-6">
              <EmptyState
                icon={<MessagesSquare size={18} />}
                title="Start a teaching session"
                description="Pick a mode that matches what you need right now. In Socratic mode the teacher asks one question at a time and waits for your reasoning."
                action={<Button variant="primary" onClick={() => setNewOpen(true)}><Plus size={14} /> New session</Button>}
              />
              <div className="mt-5 grid gap-2 sm:grid-cols-2">
                {modes.slice(0, 6).map((mode) => (
                  <button
                    key={mode.id}
                    onClick={() => { setNewMode(mode.id); setNewOpen(true) }}
                    className="rounded-xl border border-border bg-surface p-3 text-left transition hover:border-accent/30 hover:bg-surface-2/40"
                  >
                    <p className="text-xs font-semibold">{mode.label}</p>
                    <p className="mt-0.5 text-[10px] leading-4 text-muted">{mode.description}</p>
                  </button>
                ))}
              </div>
            </div>
          )}

          {session && messages.length === 0 && !loading && (
            <div className="mx-auto max-w-2xl py-6 text-center">
              <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl bg-accent-soft text-accent"><Wand2 size={20} /></div>
              <h2 className="mt-3 font-display text-xl font-semibold">{modeLabel(session.mode)}</h2>
              <p className="mx-auto mt-1 max-w-md text-xs leading-5 text-muted">{currentMode?.description}</p>
              <div className="mt-4 flex flex-wrap justify-center gap-2">
                {(currentMode?.suggestions ?? []).map((suggestion) => (
                  <button key={suggestion} onClick={() => { setDraft(suggestion); composerRef.current?.focus() }} className="rounded-full border border-border px-3 py-1.5 text-[11px] text-muted transition hover:border-accent/40 hover:text-ink">
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="mx-auto max-w-3xl space-y-4">
            {session?.ended_at && session.summary && (
              <div className="rounded-xl border border-border bg-surface-2/40 p-3 text-[11px] leading-5 text-muted">
                <p className="font-semibold text-ink">Session summary</p>
                {session.summary}
              </div>
            )}
            {messages.map((message) => {
              const isUser = message.role === 'user'
              const meta = parseMeta(message.meta)
              const toolCalls = (meta.tool_calls as { name: string }[] | undefined) ?? []
              const hintLevel = Number(meta.hint_level ?? 0)
              return (
                <div key={`${message.id}-${message.created_at}`} className={cn('flex gap-3', isUser && 'flex-row-reverse')}>
                  <div className={cn('mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-border', isUser ? 'bg-surface-2 text-muted' : 'bg-accent-soft text-accent')}>
                    {isUser ? <User size={13} /> : <Wand2 size={13} />}
                  </div>
                  <div className={cn('min-w-0 max-w-[85%]', isUser && 'text-right')}>
                    <div className={cn('rounded-2xl px-4 py-2.5 text-left', isUser ? 'rounded-tr-sm bg-surface-2 text-ink' : 'rounded-tl-sm border border-border bg-surface')}>
                      {isUser ? (
                        <p className="whitespace-pre-wrap text-[13px] leading-6">{message.content}</p>
                      ) : (
                        <Markdown content={message.content} className="text-[13px] leading-6" />
                      )}
                    </div>
                    <div className={cn('mt-1 flex flex-wrap items-center gap-1.5 text-[10px] text-muted', isUser && 'justify-end')}>
                      {hintLevel > 0 && <Badge tone="warning">hint {hintLevel}</Badge>}
                      {toolCalls.map((call, index) => <Badge key={index} tone="outline">tool: {call.name.replace(/_/g, ' ')}</Badge>)}
                      <span>{formatDateTime(message.created_at)}</span>
                    </div>
                  </div>
                </div>
              )
            })}
            {sending && (
              <div className="flex gap-3">
                <div className="mt-0.5 flex h-7 w-7 items-center justify-center rounded-lg border border-border bg-accent-soft text-accent"><Wand2 size={13} /></div>
                <div className="flex items-center gap-2 rounded-2xl rounded-tl-sm border border-border bg-surface px-4 py-3 text-xs text-muted">
                  <Spinner size={13} /> Thinking locally with Qwen…
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="border-t border-border bg-surface p-3 sm:p-4">
          {session && !session.ended_at ? (
            <div className="mx-auto max-w-3xl">
              <div className="flex items-end gap-2 rounded-xl border border-border bg-surface-2/50 p-2 focus-within:border-accent/40">
                <Textarea
                  ref={composerRef}
                  rows={2}
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' && !event.shiftKey) {
                      event.preventDefault()
                      void send()
                    }
                  }}
                  placeholder={`Message the ${modeLabel(session.mode).toLowerCase()}…  (Enter sends, Shift+Enter makes a new line)`}
                  className="min-h-[44px] flex-1 resize-none border-0 bg-transparent px-2 py-1 text-[13px] focus:bg-transparent"
                  disabled={sending}
                  aria-label="Message"
                />
                <Button variant="primary" size="icon" onClick={() => void send()} disabled={!draft.trim() || sending} aria-label="Send message">
                  <ArrowUp size={16} />
                </Button>
              </div>
              <div className="mt-1.5 flex items-center justify-between px-1 text-[10px] text-muted">
                <span>{hint === 0 ? 'No hint requested' : `Hint level ${hint} will be recorded with this message`}</span>
                <span>{examMode ? 'Exam mode: tools and hints are disabled' : 'Tools available: memory, library, calculation, mistake capture'}</span>
              </div>
            </div>
          ) : session ? (
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="flex items-center gap-1.5 text-[11px] text-muted"><Square size={11} /> This session has ended. Its summary was saved to project memory.</p>
              <Button variant="primary" size="sm" onClick={() => setNewOpen(true)}><Plus size={13} /> New session</Button>
            </div>
          ) : (
            <p className="text-center text-[11px] text-muted">Choose or start a session to begin.</p>
          )}
        </div>
      </Card>

      <Modal
        open={newOpen}
        onClose={() => setNewOpen(false)}
        title="New teaching session"
        description="The mode changes how the teacher behaves, not just the label."
        size="lg"
        footer={<><Button variant="ghost" onClick={() => setNewOpen(false)}>Cancel</Button><Button variant="primary" loading={creating} onClick={() => void createSession()}>Start session</Button></>}
      >
        <div className="space-y-4">
          <div className="grid gap-2 sm:grid-cols-2">
            {modes.map((mode) => (
              <button
                key={mode.id}
                onClick={() => setNewMode(mode.id)}
                className={cn(
                  'rounded-xl border p-3 text-left transition',
                  newMode === mode.id ? 'border-accent/50 bg-accent-soft/40' : 'border-border bg-surface-2/20 hover:border-accent/25',
                )}
              >
                <p className="flex items-center gap-1.5 text-xs font-semibold text-ink">
                  {newMode === mode.id && <CheckCircle2 size={12} className="text-accent" />}
                  {mode.label}
                </p>
                <p className="mt-0.5 text-[10px] leading-4 text-muted">{mode.description}</p>
              </button>
            ))}
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Session title (optional)">
              <Input value={newTitle} onChange={(event) => setNewTitle(event.target.value)} placeholder="e.g. Dative case confusion" />
            </Field>
            <Field label="Attach a lesson (optional)" hint="The lesson material is then available to the teacher.">
              <Select value={attachLesson ?? ''} onChange={(event) => setAttachLesson(event.target.value ? Number(event.target.value) : null)}>
                <option value="">No lesson</option>
                {lessons.map((lesson) => <option key={lesson.id} value={lesson.id}>{lesson.module_title} · {lesson.title}</option>)}
              </Select>
            </Field>
          </div>
          <div className="rounded-xl border border-border bg-surface-2/30 p-3 text-[11px] leading-5 text-muted">
            <p className="flex items-center gap-1.5 font-medium text-ink"><BookOpen size={12} /> Mode behaviour</p>
            {currentMode?.instruction}
          </div>
        </div>
      </Modal>
    </div>
  )
}
