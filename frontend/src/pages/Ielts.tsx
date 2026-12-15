import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import {
  BookOpen,
  CalendarClock,
  CheckCircle2,
  Clock,
  GraduationCap,
  Headphones,
  Layers,
  ListChecks,
  Mic,
  PenLine,
  Play,
  Sparkles,
  Square,
  Target,
  Timer,
  TriangleAlert,
} from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import { useTour } from '../context/TourContext'
import type { Document, IeltsView } from '../lib/types'
import { PageHeader, SectionHeading } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock, ProgressBar } from '../components/ui/Feedback'
import { Field, Input, Select, Textarea } from '../components/ui/Form'
import { Markdown } from '../components/ui/Markdown'
import { cn, formatDate, pct } from '../lib/utils'

type Tab = 'overview' | 'writing' | 'speaking' | 'reading' | 'plan'

const TABS: { id: Tab; label: string }[] = [
  { id: 'overview', label: 'Overview' },
  { id: 'writing', label: 'Writing' },
  { id: 'speaking', label: 'Speaking' },
  { id: 'reading', label: 'Reading & Listening' },
  { id: 'plan', label: 'Plan & Mock' },
]

const WRITING_PROMPTS: Record<number, string> = {
  1: 'The chart below shows the percentage of households with internet access in three countries between 2000 and 2020. Summarise the information by selecting and reporting the main features, and make comparisons where relevant.',
  2: 'Some people believe that universities should focus on academic subjects, while others think practical skills are more important. Discuss both views and give your own opinion.',
}

interface WritingResult {
  attempt_id: number
  bands: { task: number | null; coherence: number | null; lexical: number | null; grammar: number | null }
  overall_estimated: number | null
  feedback: {
    criterion_feedback: string[]
    grammar_errors: { original: string; corrected: string; reason: string }[]
    vocabulary_suggestions: string[]
    argument_weaknesses: string[]
    overall_comment: string
    next_exercise: string
    word_count: number
    under_length: boolean
    official: boolean
    disclaimer: string
  }
  flashcards_created: { id: number; front: string }[]
  disclaimer: string
}

interface SpeakingResult {
  attempt_id: number
  bands: { fluency: number | null; lexical: number | null; grammar: number | null; pronunciation: null }
  overall_estimated: number | null
  feedback: { feedback: string[]; strengths: string[]; improvements: string[]; next_practice: string; pronunciation_note: string }
  disclaimer: string
}

export default function Ielts() {
  const { projectId } = useParams()
  const id = Number(projectId)
  const { toast } = useApp()
  const { startTour } = useTour()
  const [searchParams, setSearchParams] = useSearchParams()
  const tab = (searchParams.get('tab') as Tab) || 'overview'
  const [view, setView] = useState<IeltsView | null>(null)
  const [notIelts, setNotIelts] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [plan, setPlan] = useState<Record<string, unknown> | null>(null)
  const [documents, setDocuments] = useState<Document[]>([])

  const setTab = (next: Tab) => {
    const params = new URLSearchParams(searchParams)
    params.set('tab', next)
    setSearchParams(params)
  }

  const load = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true)
    try {
      const data = await api.get<IeltsView>(`/projects/${id}/ielts`)
      setView(data)
      setNotIelts(false)
      setError(null)
      api.get<Record<string, unknown>>(`/projects/${id}/ielts/plan`).then(setPlan).catch(() => undefined)
      api.get<{ documents: Document[] }>(`/projects/${id}/documents`).then((docs) => setDocuments(docs.documents)).catch(() => undefined)
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Could not load IELTS'
      if (message.toLowerCase().includes('not an ielts')) setNotIelts(true)
      else setError(message)
    } finally {
      if (!quiet) setLoading(false)
    }
  }, [id])

  useEffect(() => { void load() }, [load])

  if (loading) return <LoadingBlock label="Opening your IELTS workspace…" />
  if (error) return <ErrorNotice message={error} action={<Button size="sm" onClick={() => void load()}>Retry</Button>} />
  if (notIelts || !view) {
    return (
      <div>
        <PageHeader eyebrow="IELTS Academic" title="This project is not an IELTS project" description="IELTS preparation lives inside a normal learning project with an IELTS framework attached." />
        <EmptyState
          icon={<GraduationCap size={18} />}
          title="Create an IELTS Academic project"
          description="Go to Projects and choose 'Start IELTS Academic Preparation'. That creates the project, the nine-branch Mastery Path and the IELTS workspace."
          action={<Link to="/projects?ielts=1"><Button variant="primary">Go to Projects</Button></Link>}
        />
      </div>
    )
  }

  const audio = documents.filter((document) => ['.mp3', '.wav', '.m4a', '.ogg', '.webm'].includes(document.ext))

  return (
    <div>
      <PageHeader
        eyebrow="IELTS Academic"
        title={view.project.name}
        description={view.project.objective}
        actions={
          <>
            <Button variant="ghost" onClick={() => startTour('ielts')} data-tour="ielts-tour-button"><Sparkles size={14} /> Getting-started tour</Button>
            <Badge tone="warning">AI-estimated feedback · not official</Badge>
          </>
        }
      />

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="flex gap-1 rounded-lg border border-border bg-surface-2/50 p-1" role="tablist" data-tour="ielts-tabs">
          {TABS.map((entry) => (
            <button key={entry.id} role="tab" aria-selected={tab === entry.id} onClick={() => setTab(entry.id)} className={cn('rounded-md px-3 py-1.5 text-xs font-medium transition', tab === entry.id ? 'bg-surface text-ink shadow-soft' : 'text-muted hover:text-ink')}>
              {entry.label}
            </button>
          ))}
        </div>
        <div className="ml-auto flex flex-wrap gap-1.5">
          <Badge tone="outline"><Target size={10} /> Target {view.config.target_overall}</Badge>
          {view.config.test_date && <Badge tone="outline"><CalendarClock size={10} /> {formatDate(view.config.test_date)}</Badge>}
          <Badge tone="outline">{view.flashcards.due} cards due</Badge>
        </div>
      </div>

      {tab === 'overview' && <Overview view={view} reload={() => load(true)} />}
      {tab === 'writing' && <Writing id={id} onCreated={() => load(true)} />}
      {tab === 'speaking' && <Speaking id={id} audio={audio} />}
      {tab === 'reading' && <ReadingListening id={id} audio={audio} />}
      {tab === 'plan' && <PlanAndMock id={id} view={view} plan={plan} />}
    </div>
  )
}

function Overview({ view, reload }: { view: IeltsView; reload: () => Promise<void> }) {
  const [busy, setBusy] = useState(false)
  const path = view.mastery_path
  const generateCards = async () => {
    setBusy(true)
    try {
      const data = await api.post<{ cards: { id: number }[] }>(`/projects/${view.project.id}/ielts/revisions`, { count: 8 })
      toast_count(data.cards.length)
      await reload()
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Could not generate revisions')
    } finally { setBusy(false) }
  }
  const toast_count = (count: number) => {
    const node = document.createElement('div')
    node.textContent = `${count} revision cards created`
    node.style.cssText = 'position:fixed;bottom:20px;right:20px;z-index:9999;background:hsl(var(--surface));color:hsl(var(--ink));border:1px solid hsl(var(--border));padding:10px 14px;border-radius:10px;font-size:12px'
    document.body.appendChild(node)
    setTimeout(() => node.remove(), 3000)
  }
  return (
    <div className="space-y-4" data-tour="ielts-overview">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[
          ['Target overall', view.config.target_overall, <Target key="t" size={14} />],
          ['Test date', view.config.test_date ? formatDate(view.config.test_date) : 'Not set', <CalendarClock key="c" size={14} />],
          ['Weekly hours', `${view.config.weekly_hours}h`, <Clock key="h" size={14} />],
          ['Baseline', view.baseline.diagnostic_run_id ? `Diagnostic #${view.baseline.diagnostic_run_id}` : 'Pending diagnostic', <ListChecks key="b" size={14} />],
        ].map(([label, value, icon]) => (
          <Card key={String(label)} className="p-4">
            <div className="flex items-center justify-between text-muted"><span className="text-[9px] uppercase tracking-wider">{label}</span>{icon}</div>
            <p className="mt-1.5 text-lg font-semibold">{String(value)}</p>
          </Card>
        ))}
      </div>

      <div className="rounded-xl border border-warning/30 bg-warning/5 p-3 text-[11px] leading-5 text-muted">
        <p className="flex items-center gap-1.5 font-medium text-warning"><TriangleAlert size={12} /> Score honesty</p>
        {view.disclaimer} Your self-declared ability is stored separately from the diagnostic baseline: the diagnostic is the baseline.
      </div>

      <div className="grid gap-4 lg:grid-cols-[1.2fr_1fr]">
        <Card className="p-5">
          <SectionHeading title="Mastery Path" description="Nine branches: four skills, grammar, vocabulary, strategy and a full mock." actions={<Link to={`/projects/${view.project.id}/mastery`} className="text-[11px] text-accent hover:underline">Open graph →</Link>} />
          {path ? (
            <div className="space-y-2">
              <div className="flex items-center justify-between text-[11px] text-muted"><span>{path.stats.total} knowledge points · {path.stats.verified} verified</span><span>avg mastery {pct(path.stats.average_mastery)}</span></div>
              <ProgressBar value={path.stats.average_mastery} />
              <div className="grid gap-1.5 sm:grid-cols-2">
                {path.nodes.map((node) => (
                  <div key={node.id} className="flex items-center justify-between rounded-lg border border-border px-2 py-1.5 text-[10px]">
                    <span className="min-w-0 truncate text-ink">{node.name}</span>
                    <Badge tone={node.status === 'verified' ? 'success' : node.status === 'learning' ? 'accent' : 'outline'}>{node.status.replace('_', ' ')}</Badge>
                  </div>
                ))}
              </div>
            </div>
          ) : <p className="text-xs text-muted">The Mastery Path was removed. Generate one from the Mastery page.</p>}
        </Card>

        <div className="space-y-4">
          <Card className="p-5">
            <SectionHeading title="Next revision batch" description="Cards from grammar, vocabulary, writing, speaking, reading and listening errors." />
            <Button variant="secondary" className="w-full" loading={busy} onClick={() => void generateCards()}><Layers size={13} /> Generate revision cards from my evidence</Button>
            <p className="mt-2 text-[10px] leading-4 text-muted">They enter the same FSRS queue as every other card. If there is not enough evidence yet, the app says so instead of inventing cards.</p>
          </Card>
          <Card className="p-5">
            <SectionHeading title="Recent practice" />
            {view.attempts.length === 0 ? <p className="text-[11px] text-muted">No writing or speaking attempts yet.</p> : (
              <ul className="space-y-1.5">
                {view.attempts.slice(0, 6).map((attempt) => (
                  <li key={attempt.id} className="flex items-center justify-between rounded-lg border border-border px-2 py-1.5 text-[10px]">
                    <span className="text-ink">{attempt.kind.replace('_', ' ')}</span>
                    <span className="text-muted">
                      {attempt.scores.overall_estimated !== undefined && attempt.scores.overall_estimated !== null ? `est. band ${attempt.scores.overall_estimated} · ` : ''}
                      {new Date(attempt.created_at).toLocaleDateString()}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
          <Card className="p-5">
            <SectionHeading title="Question bank" description="Reading and listening items you generated." />
            <p className="text-[11px] text-muted">{view.question_stats.total} questions · {view.question_stats.learning} learning · {view.question_stats.mastered} mastered</p>
            <Link to={`/projects/${view.project.id}/questions`} className="mt-2 inline-block text-[11px] text-accent hover:underline">Open the Question Bank →</Link>
          </Card>
        </div>
      </div>
    </div>
  )
}

function BandCard({ label, band, evidence }: { label: string; band: number | null; evidence?: string }) {
  return (
    <div className="rounded-xl border border-border p-3">
      <p className="text-[9px] uppercase tracking-wider text-muted">{label}</p>
      <p className="mt-1 text-xl font-semibold">{band === null ? '–' : band.toFixed(1)}</p>
      {evidence && <p className="mt-1 text-[9px] leading-4 text-muted">{evidence}</p>}
    </div>
  )
}

function Writing({ id, onCreated }: { id: number; onCreated: () => Promise<void> }) {
  const { toast } = useApp()
  const [taskType, setTaskType] = useState(2)
  const [prompt, setPrompt] = useState(WRITING_PROMPTS[2])
  const [essay, setEssay] = useState('')
  const [reasoning, setReasoning] = useState('fast')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<WritingResult | null>(null)
  const wordCount = essay.trim() ? essay.trim().split(/\s+/).length : 0
  const minimum = taskType === 1 ? 150 : 250

  const submit = async () => {
    setBusy(true)
    setResult(null)
    try {
      const data = await api.post<WritingResult>(`/projects/${id}/ielts/writing`, { task_type: taskType, prompt, essay, reasoning_mode: reasoning })
      setResult(data)
      await onCreated()
    } catch (err) {
      toast('Could not assess the essay', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  return (
    <div className="space-y-4" data-tour="ielts-writing">
      <Card className="p-5">
        <SectionHeading title={`Writing Task ${taskType}`} description="Criterion-wise AI feedback with evidence. It will not rewrite your essay." />
        <div className="grid gap-3 sm:grid-cols-[160px_1fr]">
          <Field label="Task">
            <Select value={taskType} onChange={(event) => { const value = Number(event.target.value); setTaskType(value); setPrompt(WRITING_PROMPTS[value]) }}>
              <option value={1}>Task 1 (report)</option>
              <option value={2}>Task 2 (essay)</option>
            </Select>
          </Field>
          <Field label="Prompt">
            <Textarea rows={2} value={prompt} onChange={(event) => setPrompt(event.target.value)} />
          </Field>
        </div>
        <Field label={`Your response (${wordCount} words · minimum ${minimum})`} className="mt-3" hint={wordCount > 0 && wordCount < minimum ? 'Under length is penalised in the real exam; still submit to get feedback.' : 'Write your own answer. Feedback first, no rewriting.'}>
          <Textarea rows={12} value={essay} onChange={(event) => setEssay(event.target.value)} placeholder="Write your essay…" />
        </Field>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-[10px] text-muted">
            Reasoning
            <Select className="h-7 w-24 text-[11px]" value={reasoning} onChange={(event) => setReasoning(event.target.value)}><option value="fast">Fast</option><option value="deep">Deep</option></Select>
          </div>
          <Button variant="primary" loading={busy} disabled={wordCount < 40} onClick={() => void submit()}><PenLine size={14} /> Get criterion feedback</Button>
        </div>
      </Card>

      {result && (
        <Card className="p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <SectionHeading title="AI-estimated bands" description="Per criterion, from explicit evidence. Not an official score." />
            <Badge tone="warning">Overall estimate {result.overall_estimated ?? '–'}</Badge>
          </div>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            <BandCard label={taskType === 1 ? 'Task Achievement' : 'Task Response'} band={result.bands.task} />
            <BandCard label="Coherence & Cohesion" band={result.bands.coherence} />
            <BandCard label="Lexical Resource" band={result.bands.lexical} />
            <BandCard label="Grammatical Range & Accuracy" band={result.bands.grammar} />
          </div>
          {result.feedback.under_length && <p className="mt-3 rounded-lg border border-warning/30 bg-warning/5 p-2 text-[11px] text-warning">Your essay is {result.feedback.word_count} words, below the {minimum}-word minimum.</p>}
          <div className="mt-4 grid gap-3 lg:grid-cols-2">
            <div className="rounded-xl border border-border p-3">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Criterion feedback</p>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-[11px] leading-5 text-muted">{result.feedback.criterion_feedback.map((item, index) => <li key={index}>{item}</li>)}</ul>
            </div>
            <div className="rounded-xl border border-border p-3">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Argument weaknesses</p>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-[11px] leading-5 text-muted">{result.feedback.argument_weaknesses.map((item, index) => <li key={index}>{item}</li>)}</ul>
            </div>
          </div>
          {result.feedback.grammar_errors.length > 0 && (
            <div className="mt-3 rounded-xl border border-border p-3">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Grammar corrections</p>
              <ul className="mt-1 space-y-1.5 text-[11px] leading-5">
                {result.feedback.grammar_errors.map((error, index) => (
                  <li key={index}><span className="text-danger line-through">{error.original}</span> → <span className="text-success">{error.corrected}</span> <span className="text-muted">({error.reason})</span></li>
                ))}
              </ul>
            </div>
          )}
          {result.feedback.vocabulary_suggestions.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-1.5">{result.feedback.vocabulary_suggestions.map((item, index) => <Badge key={index} tone="outline">{item}</Badge>)}</div>
          )}
          <div className="mt-3 rounded-xl border border-accent/20 bg-accent-soft/20 p-3 text-[11px] leading-5">
            <p className="font-medium text-accent">Next exercise</p>
            <p className="mt-0.5 text-muted">{result.feedback.next_exercise}</p>
            <p className="mt-1 text-[10px] text-muted">{result.feedback.overall_comment}</p>
          </div>
          {result.flashcards_created.length > 0 && <p className="mt-2 text-[10px] text-muted">{result.flashcards_created.length} grammar flashcard(s) created from your errors, plus a mistake-journal entry.</p>}
          <p className="mt-2 text-[10px] text-muted">{result.disclaimer}</p>
        </Card>
      )}
    </div>
  )
}

function Speaking({ id, audio }: { id: number; audio: Document[] }) {
  const { toast } = useApp()
  const [part, setPart] = useState(2)
  const [prompt, setPrompt] = useState('Describe a skill you learned recently. You should say what it was, how you learned it and why it was useful.')
  const [transcript, setTranscript] = useState('')
  const [audioId, setAudioId] = useState<number | ''>('')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<SpeakingResult | null>(null)

  const submit = async () => {
    setBusy(true)
    try {
      const data = await api.post<SpeakingResult>(`/projects/${id}/ielts/speaking`, {
        part, prompt, transcript, audio_document_id: audioId === '' ? null : Number(audioId),
      })
      setResult(data)
    } catch (err) {
      toast('Could not assess the speaking response', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  return (
    <div className="space-y-4" data-tour="ielts-speaking">
      <Card className="p-5">
        <SectionHeading title="Speaking practice" description="Text-based unless you attach audio. Pronunciation cannot be judged from a transcript." />
        <div className="grid gap-3 sm:grid-cols-[150px_1fr]">
          <Field label="Part">
            <Select value={part} onChange={(event) => {
              const value = Number(event.target.value)
              setPart(value)
              setPrompt(value === 1 ? 'What do you do in your free time?' : value === 2 ? 'Describe a skill you learned recently. You should say what it was, how you learned it and why it was useful.' : 'Do you think practical skills are valued enough in education?')
            }}>
              <option value={1}>Part 1</option><option value={2}>Part 2</option><option value={3}>Part 3</option>
            </Select>
          </Field>
          <Field label="Prompt / cue card"><Textarea rows={2} value={prompt} onChange={(event) => setPrompt(event.target.value)} /></Field>
        </div>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <Field label="Audio attachment (optional)" hint="Local audio files uploaded to the library.">
            <Select value={audioId} onChange={(event) => setAudioId(event.target.value === '' ? '' : Number(event.target.value))}>
              <option value="">No audio</option>
              {audio.map((document) => <option key={document.id} value={document.id}>{document.title}</option>)}
            </Select>
          </Field>
          <Field label="Transcript of what you said">
            <Textarea rows={5} value={transcript} onChange={(event) => setTranscript(event.target.value)} placeholder="Speak out loud, then type (or paste) what you said…" />
          </Field>
        </div>
        {audioId !== '' && <audio controls src={`/api/documents/${audioId}/file`} className="mt-2 w-full" />}
        {audioId !== '' && <p className="mt-1 text-[10px] text-warning">Audio playback is available, but local speech recognition is not configured: pronunciation still cannot be assessed.</p>}
        <div className="mt-3 flex justify-end"><Button variant="primary" loading={busy} disabled={transcript.trim().split(/\s+/).length < 15} onClick={() => void submit()}><Mic size={14} /> Assess my speaking</Button></div>
      </Card>
      {result && (
        <Card className="p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <SectionHeading title="AI-estimated speaking bands" />
            <Badge tone="warning">Overall estimate {result.overall_estimated ?? '–'}</Badge>
          </div>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            <BandCard label="Fluency & Coherence" band={result.bands.fluency} />
            <BandCard label="Lexical Resource" band={result.bands.lexical} />
            <BandCard label="Grammatical Range & Accuracy" band={result.bands.grammar} />
            <BandCard label="Pronunciation" band={null} evidence="Not assessed: text only" />
          </div>
          <p className="mt-3 rounded-lg border border-warning/30 bg-warning/5 p-2 text-[11px] text-warning">{result.feedback.pronunciation_note}</p>
          <div className="mt-3 grid gap-3 sm:grid-cols-3">
            <div><p className="text-[10px] uppercase tracking-wider text-muted">Feedback</p><ul className="mt-1 list-disc space-y-1 pl-4 text-[11px] leading-5 text-muted">{result.feedback.feedback.map((item, index) => <li key={index}>{item}</li>)}</ul></div>
            <div><p className="text-[10px] uppercase tracking-wider text-muted">Strengths</p><ul className="mt-1 list-disc space-y-1 pl-4 text-[11px] leading-5 text-muted">{result.feedback.strengths.map((item, index) => <li key={index}>{item}</li>)}</ul></div>
            <div><p className="text-[10px] uppercase tracking-wider text-muted">Improve</p><ul className="mt-1 list-disc space-y-1 pl-4 text-[11px] leading-5 text-muted">{result.feedback.improvements.map((item, index) => <li key={index}>{item}</li>)}</ul></div>
          </div>
          <p className="mt-2 text-[10px] text-muted">{result.disclaimer}</p>
        </Card>
      )}
    </div>
  )
}

function ReadingListening({ id, audio }: { id: number; audio: Document[] }) {
  const { toast } = useApp()
  const [difficulty, setDifficulty] = useState('medium')
  const [topic, setTopic] = useState('')
  const [busy, setBusy] = useState(false)
  const [reading, setReading] = useState<{ note_id: number; title: string; passage: string; questions: { id: number; question: string }[] } | null>(null)
  const [transcript, setTranscript] = useState('')
  const [audioId, setAudioId] = useState<number | ''>('')
  const [listening, setListening] = useState<{ note_id: number; questions: { id: number; question: string }[]; speech_note: string } | null>(null)

  const generateReading = async () => {
    setBusy(true)
    try {
      const data = await api.post<typeof reading>(`/projects/${id}/ielts/reading`, { difficulty, topic })
      setReading(data)
    } catch (err) {
      toast('Could not generate reading practice', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  const generateListening = async () => {
    setBusy(true)
    try {
      const data = await api.post<typeof listening>(`/projects/${id}/ielts/listening`, {
        transcript, question_count: 5, audio_document_id: audioId === '' ? null : Number(audioId),
      })
      setListening(data)
    } catch (err) {
      toast('Could not generate listening practice', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  return (
    <div className="space-y-4" data-tour="ielts-reading">
      <Card className="p-5">
        <SectionHeading title="Reading practice" description="An original passage plus mixed question types, saved to the Question Bank." />
        <div className="flex flex-wrap items-end gap-2">
          <Field label="Difficulty" className="w-32"><Select value={difficulty} onChange={(event) => setDifficulty(event.target.value)}>{['easy', 'medium', 'hard'].map((value) => <option key={value} value={value}>{value}</option>)}</Select></Field>
          <Field label="Topic (optional)" className="min-w-48 flex-1"><Input value={topic} onChange={(event) => setTopic(event.target.value)} placeholder="e.g. urban ecology" /></Field>
          <Button variant="primary" loading={busy} onClick={() => void generateReading()}><BookOpen size={14} /> Generate passage</Button>
        </div>
        {reading && (
          <div className="mt-3 rounded-xl border border-border p-3">
            <div className="flex items-center justify-between"><p className="text-xs font-semibold">{reading.title}</p><Badge tone="outline">note #{reading.note_id}</Badge></div>
            <p className="mt-2 whitespace-pre-wrap text-[12px] leading-6 text-muted">{reading.passage}</p>
            <ul className="mt-3 space-y-1.5">
              {reading.questions.map((question, index) => <li key={question.id} className="rounded-lg bg-surface-2/40 p-2 text-[11px] leading-5 text-ink">{index + 1}. {question.question}</li>)}
            </ul>
            <Link to={`/projects/${id}/questions`} className="mt-2 inline-block text-[10px] text-accent hover:underline">Practice these in the Question Bank →</Link>
          </div>
        )}
      </Card>

      <Card className="p-5" data-tour="ielts-listening">
        <SectionHeading title="Listening practice" description="Attach local audio for playback, paste its transcript, and generate questions from the transcript." />
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Audio (optional)"><Select value={audioId} onChange={(event) => setAudioId(event.target.value === '' ? '' : Number(event.target.value))}><option value="">No audio</option>{audio.map((document) => <option key={document.id} value={document.id}>{document.title}</option>)}</Select></Field>
          <Field label="Transcript" hint="Required for question generation and error analysis."><Textarea rows={4} value={transcript} onChange={(event) => setTranscript(event.target.value)} placeholder="Paste the transcript of the audio…" /></Field>
        </div>
        {audioId !== '' && <audio controls src={`/api/documents/${audioId}/file`} className="mt-2 w-full" />}
        <div className="mt-2 flex justify-end"><Button variant="primary" loading={busy} disabled={transcript.trim().split(/\s+/).length < 40} onClick={() => void generateListening()}><Headphones size={14} /> Generate questions</Button></div>
        {listening && (
          <div className="mt-3 rounded-xl border border-border p-3">
            <p className="text-[11px] text-warning">{listening.speech_note}</p>
            <ul className="mt-2 space-y-1.5">{listening.questions.map((question, index) => <li key={question.id} className="rounded-lg bg-surface-2/40 p-2 text-[11px] leading-5">{index + 1}. {question.question}</li>)}</ul>
            <Link to={`/projects/${id}/questions`} className="mt-2 inline-block text-[10px] text-accent hover:underline">Open in Question Bank →</Link>
          </div>
        )}
      </Card>
    </div>
  )
}

function PlanAndMock({ id, view, plan }: { id: number; view: IeltsView; plan: Record<string, unknown> | null }) {
  const { toast } = useApp()
  const [mock, setMock] = useState<{ attempt_id: number; plan: { minutes: number; reading: { id: number; question: string }[]; listening: { id: number; question: string }[]; writing_task1: string; writing_task2: string; speaking: Record<string, string>; note: string } } | null>(null)
  const [answers, setAnswers] = useState<Record<number, string>>({})
  const [result, setResult] = useState<Record<string, unknown> | null>(null)
  const [busy, setBusy] = useState(false)
  const [secondsLeft, setSecondsLeft] = useState(0)
  const [timerRunning, setTimerRunning] = useState(false)

  useEffect(() => {
    if (!timerRunning) return
    const timer = window.setInterval(() => {
      setSecondsLeft((current) => {
        if (current <= 1) { window.clearInterval(timer); setTimerRunning(false); return 0 }
        return current - 1
      })
    }, 1000)
    return () => window.clearInterval(timer)
  }, [timerRunning])

  const startMock = async () => {
    setBusy(true)
    try {
      const data = await api.post<typeof mock>(`/projects/${id}/ielts/mock`, { minutes: 30 })
      setMock(data)
      setResult(null)
      setAnswers({})
      if (data) { setSecondsLeft(data.plan.minutes * 60); setTimerRunning(false) }
    } catch (err) {
      toast('Could not start the mock', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  const submitMock = async () => {
    if (!mock) return
    setBusy(true)
    try {
      const readingAnswers = Object.entries(answers).filter(([, value]) => value.trim()).map(([questionId, answer]) => ({ question_id: Number(questionId), answer }))
      const data = await api.post<{ results: Record<string, unknown> }>(`/api/ielts/mock/${mock.attempt_id}/submit`.replace('/api/', '/'), { reading_answers: readingAnswers })
      setResult(data.results)
      setTimerRunning(false)
    } catch (err) {
      toast('Could not submit the mock', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  const allocation = (plan?.allocation ?? []) as { skill: string; minutes: number; reason: string }[]
  const maxMinutes = Math.max(1, ...allocation.map((entry) => entry.minutes))
  const review = (plan?.review ?? {}) as { minutes?: number; due_cards?: number; reason?: string }
  const mockPlan = (plan?.mock ?? {}) as { minutes?: number; cadence?: string; reason?: string }
  const mmss = `${String(Math.floor(secondsLeft / 60)).padStart(2, '0')}:${String(secondsLeft % 60).padStart(2, '0')}`

  return (
    <div className="space-y-4">
      <Card className="p-5" data-tour="ielts-plan">
        <SectionHeading title="This week's plan" description="Weighted by evidence, with a floor for every skill. No band is derived from an accuracy percentage." />
        {!plan ? <LoadingBlock /> : (
          <>
            <div className="space-y-2">
              {allocation.map((entry) => (
                <div key={entry.skill}>
                  <div className="flex items-center justify-between text-[11px]"><span className="font-medium text-ink">{entry.skill}</span><span className="text-muted">{entry.minutes} min</span></div>
                  <ProgressBar className="mt-1" value={entry.minutes} max={maxMinutes} />
                  <p className="mt-0.5 text-[9px] text-muted">{entry.reason}</p>
                </div>
              ))}
            </div>
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              <div className="rounded-xl border border-border p-2.5 text-[10px] text-muted"><p className="font-medium text-ink">Spaced review · {review.minutes ?? 0} min</p>{review.reason}</div>
              <div className="rounded-xl border border-border p-2.5 text-[10px] text-muted"><p className="font-medium text-ink">Mock · {mockPlan.cadence ?? 'monthly'} · {mockPlan.minutes ?? 0} min</p>{mockPlan.reason}</div>
            </div>
          </>
        )}
      </Card>

      <Card className="p-5" data-tour="ielts-mock">
        <SectionHeading title="Timed mock examination" description="A practice structure, not an official test. Bands are never derived from percentages." actions={<Button size="sm" variant="secondary" loading={busy} onClick={() => void startMock()}><Play size={12} /> Start mock</Button>} />
        {mock && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border p-3">
              <div className="flex items-center gap-2"><Timer size={15} className="text-accent" /><span className="font-mono text-lg">{mmss}</span><Badge tone="outline">{mock.plan.minutes} min</Badge></div>
              <div className="flex gap-1.5">
                <Button size="sm" variant="secondary" onClick={() => setTimerRunning(!timerRunning)}>{timerRunning ? <Square size={11} /> : <Play size={11} />} {timerRunning ? 'Pause timer' : 'Start timer'}</Button>
                <Button size="sm" variant="primary" loading={busy} onClick={() => void submitMock()}>Submit reading answers</Button>
              </div>
            </div>
            <p className="text-[10px] text-muted">{mock.plan.note}</p>
            {mock.plan.reading.length === 0 && <p className="text-[11px] text-muted">No reading questions in the bank yet: generate reading practice first.</p>}
            {mock.plan.reading.map((question) => (
              <div key={question.id} className="rounded-xl border border-border p-3">
                <p className="text-[11px] leading-5 text-ink">{question.question}</p>
                <Input className="mt-1.5 h-8 text-xs" value={answers[question.id] ?? ''} onChange={(event) => setAnswers({ ...answers, [question.id]: event.target.value })} placeholder="Your answer…" aria-label={`Answer for question ${question.id}`} />
              </div>
            ))}
            <div className="grid gap-2 sm:grid-cols-2">
              <div className="rounded-xl border border-border p-3"><p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Writing Task 1</p><p className="mt-1 text-[11px] leading-5 text-muted">{mock.plan.writing_task1}</p></div>
              <div className="rounded-xl border border-border p-3"><p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Writing Task 2</p><p className="mt-1 text-[11px] leading-5 text-muted">{mock.plan.writing_task2}</p></div>
            </div>
            <div className="rounded-xl border border-border p-3"><p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Speaking</p>{Object.entries(mock.plan.speaking).map(([part, text]) => <p key={part} className="mt-1 text-[11px] leading-5 text-muted"><span className="text-ink">{part}:</span> {text}</p>)}</div>
          </div>
        )}
        {result && (
          <div className="mt-3 rounded-xl border border-accent/20 bg-accent-soft/20 p-3 text-[11px] leading-5">
            <p className="flex items-center gap-1.5 font-medium text-accent"><CheckCircle2 size={12} /> Mock reading submitted</p>
            <p className="mt-1 text-muted">Correct {String(result.reading_correct)} of {String(result.reading_answered)} · accuracy {pct(Number(result.reading_accuracy ?? 0))}</p>
            <p className="mt-1 text-[10px] text-muted">{String(result.note ?? '')}</p>
          </div>
        )}
      </Card>
    </div>
  )
}
