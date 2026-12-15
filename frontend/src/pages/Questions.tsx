import { useCallback, useEffect, useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'
import {
  BookMarked,
  CheckCircle2,
  Download,
  Filter,
  Layers,
  Plus,
  Search,
  Sparkles,
  Timer,
  Trash2,
  Wand2,
} from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { Exercise, QuestionItem } from '../lib/types'
import { PageHeader, SectionHeading } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock } from '../components/ui/Feedback'
import { Field, Input, Select, Textarea } from '../components/ui/Form'
import { ConfirmDialog, Modal } from '../components/ui/Modal'
import { Markdown } from '../components/ui/Markdown'
import { pct, relativeTime } from '../lib/utils'

const TYPES = ['short_answer', 'multiple_choice', 'true_false', 'long_answer', 'essay', 'calculation', 'coding', 'reading_comprehension', 'listening']
const STATUS_TONE: Record<string, 'outline' | 'warning' | 'accent' | 'success'> = {
  new: 'outline', learning: 'warning', review: 'accent', mastered: 'success',
}

export default function Questions() {
  const { projectId } = useParams()
  const id = Number(projectId)
  const { toast } = useApp()
  const [questions, setQuestions] = useState<QuestionItem[]>([])
  const [stats, setStats] = useState<Record<string, number>>({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [topicFilter, setTopicFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [selected, setSelected] = useState<QuestionItem | null>(null)
  const [createOpen, setCreateOpen] = useState(false)
  const [createForm, setCreateForm] = useState({ question: '', question_type: 'short_answer', difficulty: 'medium', topic: '', reference_answer: '', explanation: '', tags: '' })
  const [generateOpen, setGenerateOpen] = useState(false)
  const [generateForm, setGenerateForm] = useState({ topic: '', count: 5, difficulty: 'medium' })
  const [importOpen, setImportOpen] = useState(false)
  const [importSource, setImportSource] = useState<'lesson' | 'mistake' | 'document' | 'session'>('lesson')
  const [importId, setImportId] = useState('')
  const [importOptions, setImportOptions] = useState<{ id: number; label: string }[]>([])
  const [busy, setBusy] = useState(false)
  const [answer, setAnswer] = useState('')
  const [confidence, setConfidence] = useState(50)
  const [attemptResult, setAttemptResult] = useState<Record<string, unknown> | null>(null)
  const [practice, setPractice] = useState<Exercise | null>(null)
  const [practiceAnswer, setPracticeAnswer] = useState('')
  const [practiceResult, setPracticeResult] = useState<Record<string, unknown> | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<QuestionItem | null>(null)
  const [examRun, setExamRun] = useState<{ run_id: number; output: { questions: { id: number; question: string }[]; minutes: number } } | null>(null)
  const [examAnswers, setExamAnswers] = useState<Record<number, string>>({})
  const [examSeconds, setExamSeconds] = useState(0)
  const [examTimer, setExamTimer] = useState(false)
  const [examResult, setExamResult] = useState<Record<string, unknown> | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const params = new URLSearchParams()
      if (search) params.set('search', search)
      if (topicFilter) params.set('topic', topicFilter)
      if (statusFilter) params.set('review_status', statusFilter)
      const data = await api.get<{ questions: QuestionItem[]; stats: Record<string, number> }>(`/projects/${id}/questions?${params.toString()}`)
      setQuestions(data.questions)
      setStats(data.stats)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load the question bank')
    } finally {
      setLoading(false)
    }
  }, [id, search, topicFilter, statusFilter])

  useEffect(() => { void load() }, [load])

  const topics = useMemo(() => [...new Set(questions.map((question) => question.topic).filter(Boolean))], [questions])

  const create = async () => {
    setBusy(true)
    try {
      const data = await api.post<{ question: QuestionItem; duplicate: boolean }>(`/projects/${id}/questions`, {
        ...createForm, tags: createForm.tags.split(',').map((tag) => tag.trim()).filter(Boolean),
      })
      setCreateOpen(false)
      setCreateForm({ question: '', question_type: 'short_answer', difficulty: 'medium', topic: '', reference_answer: '', explanation: '', tags: '' })
      toast(data.duplicate ? 'That question already exists' : 'Question added', { tone: data.duplicate ? 'default' : 'success' })
      await load()
    } catch (err) {
      toast('Could not add the question', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  const generate = async () => {
    setBusy(true)
    try {
      const data = await api.post<{ questions: QuestionItem[] }>(`/projects/${id}/questions/generate`, generateForm)
      setGenerateOpen(false)
      toast(`${data.questions.length} question(s) generated`, { description: `${data.questions.filter((question) => question.duplicate).length} duplicate(s) skipped.`, tone: 'success' })
      await load()
    } catch (err) {
      toast('Could not generate questions', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  const openImport = async (source: typeof importSource) => {
    setImportSource(source)
    setImportId('')
    setImportOptions([])
    setImportOpen(true)
    try {
      if (source === 'lesson') {
        const data = await api.get<{ curriculum: { modules: { title: string; lessons: { id: number; title: string }[] }[] } | null }>(`/projects/${id}/curriculum`)
        setImportOptions((data.curriculum?.modules ?? []).flatMap((module) => module.lessons.map((lesson) => ({ id: lesson.id, label: `${module.title} · ${lesson.title}` }))))
      } else if (source === 'mistake') {
        const data = await api.get<{ mistakes: { id: number; task: string }[] }>(`/projects/${id}/mistakes`)
        setImportOptions(data.mistakes.map((mistake) => ({ id: mistake.id, label: mistake.task.slice(0, 90) })))
      } else if (source === 'document') {
        const data = await api.get<{ documents: { id: number; title: string }[] }>(`/projects/${id}/documents`)
        setImportOptions(data.documents.map((document) => ({ id: document.id, label: document.title })))
      } else {
        const data = await api.get<{ sessions: { id: number; title: string }[] }>(`/projects/${id}/sessions`)
        setImportOptions(data.sessions.map((session) => ({ id: session.id, label: session.title })))
      }
    } catch (err) {
      toast('Could not load options', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const runImport = async () => {
    if (!importId) return
    setBusy(true)
    try {
      const route = {
        lesson: `/projects/${id}/questions/from-lesson`,
        mistake: `/projects/${id}/questions/from-mistake`,
        document: `/projects/${id}/questions/from-document`,
        session: `/projects/${id}/questions/from-session`,
      }[importSource]
      const body = {
        lesson: { lesson_id: Number(importId), count: 4 },
        mistake: { mistake_id: Number(importId) },
        document: { document_id: Number(importId), count: 5 },
        session: { session_id: Number(importId), count: 4 },
      }[importSource]
      await api.post(route, body)
      setImportOpen(false)
      toast('Questions imported', { tone: 'success' })
      await load()
    } catch (err) {
      toast('Import failed', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  const openQuestion = async (questionId: number) => {
    setAttemptResult(null)
    setAnswer('')
    setConfidence(50)
    setPractice(null)
    setPracticeResult(null)
    try {
      const data = await api.get<{ question: QuestionItem }>(`/questions/${questionId}`)
      setSelected(data.question)
    } catch (err) {
      toast('Could not open the question', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const submitAttempt = async () => {
    if (!selected) return
    setBusy(true)
    try {
      const data = await api.post<Record<string, unknown>>(`/questions/${selected.id}/attempts`, {
        answer, confidence: confidence / 100,
      })
      setAttemptResult(data)
      await load()
    } catch (err) {
      toast('Could not grade the answer', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  const toPractice = async () => {
    if (!selected) return
    try {
      const data = await api.post<{ exercise: Exercise }>(`/questions/${selected.id}/to-practice`, { kind: 'quiz' })
      setPractice(data.exercise)
      setPracticeAnswer('')
      setPracticeResult(null)
    } catch (err) {
      toast('Could not create the exercise', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const submitPractice = async () => {
    if (!practice) return
    setBusy(true)
    try {
      const data = await api.post<Record<string, unknown>>(`/exercises/${practice.id}/attempts`, { answer: practiceAnswer, hint_level: 0 })
      setPracticeResult(data)
    } catch (err) {
      toast('Could not grade the practice answer', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  const toFlashcard = async () => {
    if (!selected) return
    try {
      await api.post(`/questions/${selected.id}/to-flashcard`)
      toast('Flashcard created', { description: 'It enters the FSRS queue.', tone: 'success' })
    } catch (err) {
      toast('Could not create the card', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  useEffect(() => {
    if (!examTimer) return
    const timer = window.setInterval(() => {
      setExamSeconds((current) => {
        if (current <= 1) { window.clearInterval(timer); setExamTimer(false); return 0 }
        return current - 1
      })
    }, 1000)
    return () => window.clearInterval(timer)
  }, [examTimer])

  const startExam = async () => {
    try {
      const data = await api.post<{ run_id: number; output: { questions: { id: number; question: string }[]; minutes: number } }>(
        `/projects/${id}/capabilities/exam/run`, { question_count: 5, minutes: 20 },
      )
      setExamRun(data)
      setExamAnswers({})
      setExamResult(null)
      setExamSeconds(data.output.minutes * 60)
      setExamTimer(true)
    } catch (err) {
      toast('Could not start the exam', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const submitExam = async () => {
    if (!examRun) return
    setBusy(true)
    try {
      const answers = Object.entries(examAnswers).filter(([, value]) => value.trim()).map(([questionId, answer]) => ({ question_id: Number(questionId), answer }))
      const data = await api.post<{ exam: Record<string, unknown> }>(`/exam-runs/${examRun.run_id}/submit`, { answers })
      setExamResult(data.exam)
      setExamTimer(false)
      await load()
    } catch (err) {
      toast('Could not submit the exam', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  const remove = async () => {
    if (!deleteTarget) return
    await api.delete(`/questions/${deleteTarget.id}`)
    setDeleteTarget(null)
    setSelected(null)
    await load()
  }

  const attemptScore = attemptResult ? Number((attemptResult.attempt as { score?: number })?.score ?? 0) : null

  return (
    <div>
      <PageHeader
        eyebrow="Question Bank"
        title="Every serious question in one place"
        description="Complex assessment items, distinct from flashcards: reference answers, explanations, attempts and review status."
        actions={
          <>
            <Button variant="ghost" onClick={() => void openImport('document')}><BookMarked size={14} /> From source</Button>
            <Button variant="ghost" onClick={() => setGenerateOpen(true)}><Sparkles size={14} /> Generate</Button>
            <Button variant="secondary" onClick={() => void startExam()} disabled={stats.total === 0}><Timer size={14} /> Start exam</Button>
            <Button variant="primary" onClick={() => setCreateOpen(true)}><Plus size={14} /> New question</Button>
          </>
        }
      />

      {error && <ErrorNotice message={error} />}

      <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {[
          ['Total', stats.total ?? 0], ['New', stats.new ?? 0], ['Learning', stats.learning ?? 0], ['Mastered', stats.mastered ?? 0],
        ].map(([label, value]) => (
          <Card key={String(label)} className="px-3 py-2.5"><p className="text-[9px] uppercase tracking-wider text-muted">{label}</p><p className="mt-0.5 text-lg font-semibold">{value}</p></Card>
        ))}
      </div>

      <div className="mb-3 flex flex-wrap items-center gap-2">
        <div className="relative">
          <Search size={13} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-muted" />
          <Input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search questions…" className="h-8 w-56 pl-8 text-xs" />
        </div>
        <Select className="h-8 w-40 text-xs" value={topicFilter} onChange={(event) => setTopicFilter(event.target.value)} aria-label="Topic filter">
          <option value="">All topics</option>
          {topics.map((topic) => <option key={topic} value={topic}>{topic}</option>)}
        </Select>
        <Select className="h-8 w-36 text-xs" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} aria-label="Review status filter">
          <option value="">Any status</option>
          {['new', 'learning', 'review', 'mastered'].map((status) => <option key={status} value={status}>{status}</option>)}
        </Select>
        <span className="text-[10px] text-muted"><Filter size={10} className="inline" /> {questions.length} shown</span>
      </div>

      {loading ? <LoadingBlock label="Loading the question bank…" /> : questions.length === 0 ? (
        <EmptyState
          icon={<Layers size={18} />}
          title="No questions yet"
          description="Add one by hand, generate a set with the local model, or import from a lesson, mistake, document or tutoring session."
          action={<div className="flex flex-wrap justify-center gap-2"><Button variant="primary" onClick={() => setCreateOpen(true)}><Plus size={13} /> New question</Button><Button variant="secondary" onClick={() => setGenerateOpen(true)}><Sparkles size={13} /> Generate</Button></div>}
        />
      ) : (
        <ul className="space-y-2">
          {questions.map((question) => (
            <li key={question.id}>
              <Card className="group p-3.5 transition hover:border-accent/30">
                <div className="flex items-start gap-3">
                  <button onClick={() => void openQuestion(question.id)} className="min-w-0 flex-1 text-left">
                    <p className="line-clamp-2 text-[12px] font-medium leading-5 text-ink">{question.question}</p>
                    <div className="mt-1 flex flex-wrap items-center gap-1.5">
                      <Badge tone={STATUS_TONE[question.review_status]}>{question.review_status}</Badge>
                      <Badge tone="outline">{question.question_type}</Badge>
                      <Badge>{question.difficulty}</Badge>
                      {question.topic && <Badge tone="outline">{question.topic}</Badge>}
                      <span className="text-[9px] text-muted">{question.attempt_count ?? 0} attempts · avg {pct(question.average_score ?? 0)} · from {question.source_kind}</span>
                    </div>
                  </button>
                  <div className="flex shrink-0 gap-0.5 opacity-50 transition group-hover:opacity-100">
                    <button onClick={() => setDeleteTarget(question)} className="rounded-md p-1.5 text-muted hover:bg-surface-2 hover:text-danger" aria-label="Delete question"><Trash2 size={12} /></button>
                  </div>
                </div>
              </Card>
            </li>
          ))}
        </ul>
      )}

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="New question"
        description="Duplicates are detected by normalised text."
        footer={<><Button variant="ghost" onClick={() => setCreateOpen(false)}>Cancel</Button><Button variant="primary" loading={busy} onClick={() => void create()} disabled={createForm.question.trim().length < 5}>Save</Button></>}
      >
        <div className="space-y-3">
          <Field label="Question"><Textarea rows={3} value={createForm.question} onChange={(event) => setCreateForm({ ...createForm, question: event.target.value })} /></Field>
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label="Type"><Select value={createForm.question_type} onChange={(event) => setCreateForm({ ...createForm, question_type: event.target.value })}>{TYPES.map((type) => <option key={type} value={type}>{type}</option>)}</Select></Field>
            <Field label="Difficulty"><Select value={createForm.difficulty} onChange={(event) => setCreateForm({ ...createForm, difficulty: event.target.value })}>{['easy', 'medium', 'hard'].map((value) => <option key={value} value={value}>{value}</option>)}</Select></Field>
            <Field label="Topic"><Input value={createForm.topic} onChange={(event) => setCreateForm({ ...createForm, topic: event.target.value })} placeholder="e.g. dative case" /></Field>
          </div>
          <Field label="Reference answer"><Textarea rows={2} value={createForm.reference_answer} onChange={(event) => setCreateForm({ ...createForm, reference_answer: event.target.value })} /></Field>
          <Field label="Explanation"><Textarea rows={2} value={createForm.explanation} onChange={(event) => setCreateForm({ ...createForm, explanation: event.target.value })} /></Field>
          <Field label="Tags" hint="Comma separated."><Input value={createForm.tags} onChange={(event) => setCreateForm({ ...createForm, tags: event.target.value })} /></Field>
        </div>
      </Modal>

      <Modal
        open={generateOpen}
        onClose={() => setGenerateOpen(false)}
        title="Generate questions"
        description="Grounded in the project context and your library when present."
        footer={<><Button variant="ghost" onClick={() => setGenerateOpen(false)}>Cancel</Button><Button variant="primary" loading={busy} onClick={() => void generate()}>Generate</Button></>}
      >
        <div className="space-y-3">
          <Field label="Topic"><Input value={generateForm.topic} onChange={(event) => setGenerateForm({ ...generateForm, topic: event.target.value })} placeholder="e.g. German cases" /></Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="How many"><Input type="number" min={1} max={10} value={generateForm.count} onChange={(event) => setGenerateForm({ ...generateForm, count: Number(event.target.value) })} /></Field>
            <Field label="Difficulty"><Select value={generateForm.difficulty} onChange={(event) => setGenerateForm({ ...generateForm, difficulty: event.target.value })}>{['easy', 'medium', 'hard'].map((value) => <option key={value} value={value}>{value}</option>)}</Select></Field>
          </div>
        </div>
      </Modal>

      <Modal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        title="Import questions from a source"
        footer={<><Button variant="ghost" onClick={() => setImportOpen(false)}>Cancel</Button><Button variant="primary" loading={busy} disabled={!importId} onClick={() => void runImport()}>Import</Button></>}
      >
        <div className="space-y-3">
          <Field label="Source">
            <Select value={importSource} onChange={(event) => void openImport(event.target.value as typeof importSource)}>
              <option value="lesson">Lesson</option>
              <option value="mistake">Mistake</option>
              <option value="document">Document</option>
              <option value="session">Tutoring session</option>
            </Select>
          </Field>
          <Field label="Which one">
            <Select value={importId} onChange={(event) => setImportId(event.target.value)}>
              <option value="">Choose…</option>
              {importOptions.map((option) => <option key={option.id} value={option.id}>{option.label}</option>)}
            </Select>
          </Field>
          {importOptions.length === 0 && <p className="text-[11px] text-muted">Nothing available for this source yet.</p>}
        </div>
      </Modal>

      <Modal
        open={selected !== null}
        onClose={() => setSelected(null)}
        title="Question workspace"
        size="lg"
        footer={selected && (
          <>
            <Button variant="ghost" className="text-danger hover:text-danger" onClick={() => setDeleteTarget(selected)}><Trash2 size={13} /> Delete</Button>
            <div className="flex-1" />
            <Button variant="secondary" onClick={() => void toPractice()}><Wand2 size={13} /> Practice here</Button>
            <Button variant="secondary" onClick={() => void toFlashcard()}><Layers size={13} /> Make flashcard</Button>
          </>
        )}
      >
        {selected && (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-1.5">
              <Badge tone={STATUS_TONE[selected.review_status]}>{selected.review_status}</Badge>
              <Badge tone="outline">{selected.question_type}</Badge>
              <Badge>{selected.difficulty}</Badge>
              {selected.tags.map((tag) => <Badge key={tag}>{tag}</Badge>)}
              <span className="text-[10px] text-muted">created {relativeTime(selected.created_at)} · from {selected.source_kind}</span>
            </div>
            <Markdown content={selected.question} />
            <Field label="Your answer" hint="The reference answer is shown after grading.">
              <Textarea rows={5} value={answer} onChange={(event) => setAnswer(event.target.value)} />
            </Field>
            <div>
              <div className="flex items-center justify-between text-[10px] text-muted"><span>Confidence</span><span>{confidence}%</span></div>
              <input type="range" min={0} max={100} step={5} value={confidence} onChange={(event) => setConfidence(Number(event.target.value))} className="w-full accent-[hsl(var(--accent))]" aria-label="Confidence" />
            </div>
            <div className="flex justify-end"><Button variant="primary" loading={busy} disabled={!answer.trim()} onClick={() => void submitAttempt()}>Submit answer</Button></div>
            {attemptResult && (
              <div className="rounded-xl border border-border bg-surface-2/30 p-3 text-[12px] leading-6">
                <div className="flex items-center gap-2">
                  {attemptScore !== null && attemptScore >= 0.6 ? <CheckCircle2 size={14} className="text-success" /> : <Filter size={14} className="text-warning" />}
                  <strong>Score {pct(attemptScore ?? 0)}</strong>
                  <Badge tone="outline">review status: {String(attemptResult.review_status ?? '')}</Badge>
                </div>
                <p className="mt-1 whitespace-pre-wrap text-muted">{String((attemptResult.attempt as { feedback?: string })?.feedback ?? '')}</p>
                {selected.reference_answer && (
                  <details className="mt-2"><summary className="cursor-pointer text-[11px] text-muted">Reference answer</summary><p className="mt-1 text-ink">{selected.reference_answer}</p></details>
                )}
              </div>
            )}

            {practice && (
              <div className="rounded-xl border border-border p-3">
                <SectionHeading title="Mini practice" description="Created from this question; graded by the same exercise engine." />
                <Markdown content={practice.prompt} />
                <Textarea rows={3} className="mt-2" value={practiceAnswer} onChange={(event) => setPracticeAnswer(event.target.value)} />
                <div className="mt-2 flex justify-end"><Button size="sm" variant="primary" loading={busy} disabled={!practiceAnswer.trim()} onClick={() => void submitPractice()}>Submit practice</Button></div>
                {practiceResult && <p className="mt-2 text-[11px] leading-5 text-muted">Score {pct(Number(practiceResult.score ?? 0))} · {String(practiceResult.feedback ?? '')}</p>}
              </div>
            )}
          </div>
        )}
      </Modal>

      <Modal
        open={examRun !== null}
        onClose={() => { setExamRun(null); setExamTimer(false) }}
        title="Timed exam"
        description="Questions are drawn from your bank, least-attempted first. Answers are graded on submission."
        size="lg"
        footer={examRun && (
          <>
            <span className="mr-auto font-mono text-lg text-ink">
              {String(Math.floor(examSeconds / 60)).padStart(2, '0')}:{String(examSeconds % 60).padStart(2, '0')}
            </span>
            <Button variant="ghost" onClick={() => setExamTimer(!examTimer)}>{examTimer ? 'Pause' : 'Start'} timer</Button>
            <Button variant="primary" loading={busy} onClick={() => void submitExam()}>Submit exam</Button>
          </>
        )}
      >
        {examRun && (
          <div className="space-y-3">
            {examRun.output.questions.map((question, index) => (
              <div key={question.id} className="rounded-xl border border-border p-3">
                <p className="text-[11px] leading-5 text-ink">{index + 1}. {question.question}</p>
                <Textarea rows={2} className="mt-1.5 text-xs" value={examAnswers[question.id] ?? ''} onChange={(event) => setExamAnswers({ ...examAnswers, [question.id]: event.target.value })} placeholder="Your answer…" aria-label={`Exam answer ${index + 1}`} />
              </div>
            ))}
            {examResult && (
              <div className="rounded-xl border border-accent/20 bg-accent-soft/20 p-3 text-[11px] leading-5">
                <p className="font-medium text-accent">Exam graded · average score {pct(Number(examResult.average_score ?? 0))}</p>
                <ul className="mt-1 space-y-1 text-muted">
                  {((examResult.results ?? []) as { question_id: number; score: number; feedback: string }[]).map((item) => (
                    <li key={item.question_id}>Q{item.question_id}: {pct(item.score)} · {item.feedback.slice(0, 160)}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => void remove()}
        title="Delete this question?"
        danger
        confirmLabel="Delete"
        description={<>Its attempt history will also be erased. <span className="text-ink">{deleteTarget?.question.slice(0, 140)}</span></>}
      />
    </div>
  )
}
