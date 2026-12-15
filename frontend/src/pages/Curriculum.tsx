import { useCallback, useEffect, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import {
  ArrowRight,
  BookOpen,
  Check,
  ChevronDown,
  Dumbbell,
  Layers,
  Map,
  Pencil,
  Plus,
  RefreshCw,
  Sparkles,
  Trash2,
  Wand2,
} from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { Curriculum, DiagnosticRun, Lesson, Module } from '../lib/types'
import { PageHeader, SectionHeading } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock, ProgressBar } from '../components/ui/Feedback'
import { Field, Input, Select, Textarea } from '../components/ui/Form'
import { ConfirmDialog, Modal, Tabs } from '../components/ui/Modal'
import { Markdown } from '../components/ui/Markdown'
import { DiagnosticFlow } from '../components/learning/DiagnosticFlow'
import { formatDate, pct, relativeTime } from '../lib/utils'

type Tab = 'roadmap' | 'diagnostic'

const RUN_STATUS_TONE: Record<string, 'accent' | 'success' | 'outline'> = {
  in_progress: 'accent',
  completed: 'success',
  abandoned: 'outline',
}

export default function CurriculumPage() {
  const { projectId } = useParams()
  const id = Number(projectId)
  const { toast } = useApp()
  const [searchParams, setSearchParams] = useSearchParams()
  const [curriculum, setCurriculum] = useState<Curriculum | null>(null)
  const [runs, setRuns] = useState<DiagnosticRun[]>([])
  const [activeRun, setActiveRun] = useState<DiagnosticRun | null>(null)
  const [tab, setTab] = useState<Tab>('roadmap')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [generateOpen, setGenerateOpen] = useState(false)
  const [extraInstructions, setExtraInstructions] = useState('')
  const [generateDiagId, setGenerateDiagId] = useState<string>('')
  const [generating, setGenerating] = useState(false)
  const [starting, setStarting] = useState(false)
  const [questionCount, setQuestionCount] = useState(5)
  const [lessonModal, setLessonModal] = useState<{ lesson: Lesson; content: string; suggestions: { front: string; back: string }[] } | null>(null)
  const [lessonLoading, setLessonLoading] = useState(false)
  const [editingLesson, setEditingLesson] = useState(false)
  const [lessonDraft, setLessonDraft] = useState('')
  const [addLessonModule, setAddLessonModule] = useState<number | null>(null)
  const [newLesson, setNewLesson] = useState({ title: '', summary: '', kind: 'lesson' })
  const [confirm, setConfirm] = useState<{ title: string; description: string; action: () => Promise<void> } | null>(null)
  const [confirmLoading, setConfirmLoading] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [curriculumData, runsData] = await Promise.all([
        api.get<{ curriculum: Curriculum | null }>(`/projects/${id}/curriculum`),
        api.get<{ runs: DiagnosticRun[] }>(`/projects/${id}/diagnostics`),
      ])
      setCurriculum(curriculumData.curriculum)
      setRuns(runsData.runs)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load the curriculum')
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => { void load() }, [load])

  const openLessonParam = searchParams.get('lesson')
  useEffect(() => {
    if (!openLessonParam || !curriculum) return
    for (const module of curriculum.modules) {
      const lesson = module.lessons.find((entry) => entry.id === Number(openLessonParam))
      if (lesson) {
        void openLesson(lesson)
        break
      }
    }
    searchParams.delete('lesson')
    setSearchParams(searchParams, { replace: true })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [openLessonParam, curriculum])

  const generate = async () => {
    setGenerating(true)
    try {
      const result = await api.post<{ curriculum: Curriculum }>(`/projects/${id}/curriculum/generate`, {
        diagnostic_run_id: generateDiagId ? Number(generateDiagId) : null,
        extra_instructions: extraInstructions,
      })
      setCurriculum(result.curriculum)
      setGenerateOpen(false)
      setExtraInstructions('')
      toast('Roadmap ready', { description: `${result.curriculum.modules.length} modules created.`, tone: 'success' })
    } catch (err) {
      toast('Could not generate the roadmap', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setGenerating(false)
    }
  }

  const startDiagnostic = async () => {
    setStarting(true)
    try {
      const result = await api.post<{ run: DiagnosticRun }>(`/projects/${id}/diagnostics`, { question_count: questionCount })
      setActiveRun(result.run)
      setTab('diagnostic')
      await load()
    } catch (err) {
      toast('Could not start the diagnostic', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setStarting(false)
    }
  }

  const resumeRun = async (runId: number) => {
    try {
      const result = await api.get<{ run: DiagnosticRun }>(`/diagnostics/${runId}`)
      setActiveRun(result.run)
      setTab('diagnostic')
    } catch (err) {
      toast('Could not open the diagnostic', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const openLesson = async (lesson: Lesson) => {
    setLessonModal({ lesson, content: '', suggestions: [] })
    setEditingLesson(false)
    setLessonLoading(true)
    try {
      const result = await api.get<{ lesson: Lesson }>(`/lessons/${lesson.id}`)
      setLessonModal({ lesson: result.lesson, content: result.lesson.content ?? '', suggestions: [] })
      setLessonDraft(result.lesson.content ?? '')
    } catch (err) {
      toast('Could not open the lesson', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setLessonLoading(false)
    }
  }

  const generateLesson = async () => {
    if (!lessonModal) return
    setLessonLoading(true)
    try {
      const result = await api.post<{ content: string; flashcard_suggestions: { front: string; back: string }[] }>(`/lessons/${lessonModal.lesson.id}/generate`)
      setLessonModal({ ...lessonModal, content: result.content, suggestions: result.flashcard_suggestions })
      setLessonDraft(result.content)
      await load()
      toast('Lesson written', { tone: 'success' })
    } catch (err) {
      toast('Could not generate the lesson', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setLessonLoading(false)
    }
  }

  const saveLessonContent = async () => {
    if (!lessonModal) return
    try {
      await api.patch(`/lessons/${lessonModal.lesson.id}`, { content: lessonDraft })
      setLessonModal({ ...lessonModal, content: lessonDraft })
      setEditingLesson(false)
      await load()
      toast('Lesson saved')
    } catch (err) {
      toast('Could not save', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const toggleLessonComplete = async (lesson: Lesson) => {
    await api.patch(`/lessons/${lesson.id}`, { status: lesson.status === 'completed' ? 'in_progress' : 'completed' })
    if (lessonModal?.lesson.id === lesson.id) {
      setLessonModal({ ...lessonModal, lesson: { ...lessonModal.lesson, status: lesson.status === 'completed' ? 'in_progress' : 'completed' } })
    }
    await load()
  }

  const addSuggestionAsCard = async (suggestion: { front: string; back: string }) => {
    await api.post(`/projects/${id}/flashcards`, { front: suggestion.front, back: suggestion.back, card_type: 'concept', tags: [] })
    toast('Flashcard added to the review queue', { tone: 'success' })
  }

  const updateModuleStatus = async (module: Module, status: string) => {
    await api.patch(`/modules/${module.id}`, { status })
    await load()
  }

  const addLesson = async () => {
    if (!addLessonModule) return
    try {
      await api.post(`/modules/${addLessonModule}/lessons`, newLesson)
      setAddLessonModule(null)
      setNewLesson({ title: '', summary: '', kind: 'lesson' })
      await load()
      toast('Lesson added', { tone: 'success' })
    } catch (err) {
      toast('Could not add the lesson', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const removeModule = (module: Module) => setConfirm({
    title: 'Delete this module?',
    description: `"${module.title}" and its ${module.lessons.length} lessons will be deleted.`,
    action: async () => { await api.delete(`/modules/${module.id}?confirm=true`); await load() },
  })

  const removeLesson = (lesson: Lesson) => setConfirm({
    title: 'Delete this lesson?',
    description: `"${lesson.title}" will be deleted.`,
    action: async () => { await api.delete(`/lessons/${lesson.id}?confirm=true`); setLessonModal(null); await load() },
  })

  if (loading && !curriculum) return <LoadingBlock label="Opening the curriculum…" />
  if (error) return <ErrorNotice message={error} action={<Button size="sm" onClick={() => void load()}>Retry</Button>} />

  const completedRuns = runs.filter((run) => run.status === 'completed')
  const inProgressRun = runs.find((run) => run.status === 'in_progress')

  return (
    <div>
      <PageHeader
        eyebrow="Curriculum"
        title="Your roadmap, built around you"
        description="A diagnostic finds your real gaps. The roadmap turns them into modules, and each lesson is written when you open it."
        actions={
          <>
            <Button variant="ghost" onClick={() => setGenerateOpen(true)}><Sparkles size={14} /> {curriculum ? 'Regenerate roadmap' : 'Generate roadmap'}</Button>
            {!activeRun && <Button variant="primary" onClick={() => void startDiagnostic()} loading={starting}><Wand2 size={15} /> Run diagnostic</Button>}
          </>
        }
      />

      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <Tabs
          tabs={[
            { id: 'roadmap', label: 'Roadmap', count: curriculum?.modules.length },
            { id: 'diagnostic', label: 'Diagnostic', count: runs.length },
          ]}
          value={tab}
          onChange={(value) => setTab(value as Tab)}
        />
        {inProgressRun && tab !== 'diagnostic' && (
          <button onClick={() => void resumeRun(inProgressRun.id)} className="text-[11px] text-accent hover:underline">
            Diagnostic in progress · resume
          </button>
        )}
      </div>

      {tab === 'diagnostic' && (
        <div className="space-y-4">
          {activeRun ? (
            <DiagnosticFlow
              run={activeRun}
              onRunChange={(run) => { setActiveRun(run); if (run.status === 'completed') void load() }}
              onGenerateRoadmap={(runId) => { setGenerateDiagId(String(runId)); setGenerateOpen(true) }}
            />
          ) : (
            <Card className="p-5">
              <SectionHeading title="Cold-start diagnostic" description="Answer a few questions before any teaching. Your original answers are preserved and compared later." />
              <div className="flex flex-wrap items-end gap-3">
                <Field label="Number of questions" className="w-40">
                  <Select value={questionCount} onChange={(event) => setQuestionCount(Number(event.target.value))}>
                    {[3, 5, 6, 8].map((count) => <option key={count} value={count}>{count} questions</option>)}
                  </Select>
                </Field>
                <Button variant="primary" onClick={() => void startDiagnostic()} loading={starting}><Wand2 size={14} /> Start diagnostic</Button>
                <p className="pb-1 text-[11px] text-muted">Uses the local model. Takes about a minute to write the questions.</p>
              </div>
            </Card>
          )}

          <Card className="p-5">
            <SectionHeading title="Previous diagnostics" description="Every run is kept; attempts are never overwritten." />
            {runs.length === 0 ? (
              <p className="py-2 text-xs text-muted">No diagnostic has been run for this project yet.</p>
            ) : (
              <ul className="space-y-2">
                {runs.map((run) => (
                  <li key={run.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border bg-surface-2/25 px-3 py-2.5">
                    <div className="min-w-0">
                      <p className="flex items-center gap-2 text-xs font-medium text-ink">
                        Run #{run.id}
                        <Badge tone={RUN_STATUS_TONE[run.status] ?? 'outline'}>{run.status.replace('_', ' ')}</Badge>
                      </p>
                      <p className="mt-0.5 line-clamp-1 text-[10px] text-muted">{run.summary || 'No summary yet'} · {relativeTime(run.created_at)}</p>
                    </div>
                    <Button size="sm" variant="ghost" onClick={() => void resumeRun(run.id)}>{run.status === 'completed' ? 'Review' : 'Resume'} <ArrowRight size={12} /></Button>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      )}

      {tab === 'roadmap' && (
        <div className="space-y-4">
          {!curriculum ? (
            <EmptyState
              icon={<Map size={18} />}
              title="No roadmap yet"
              description="Run a diagnostic for a personalised plan, or generate a roadmap straight from your objective and adjust it afterwards."
              action={
                <div className="flex flex-wrap justify-center gap-2">
                  <Button variant="primary" onClick={() => void startDiagnostic()} loading={starting}>Run diagnostic first</Button>
                  <Button variant="secondary" onClick={() => setGenerateOpen(true)}>Generate from objective</Button>
                </div>
              }
            />
          ) : (
            <>
              <Card className="p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-accent">Roadmap v{curriculum.version}</p>
                    <h2 className="mt-1 font-display text-xl font-semibold tracking-tight">{curriculum.title}</h2>
                    <p className="mt-1 max-w-3xl text-xs leading-5 text-muted">{curriculum.summary}</p>
                  </div>
                  <Badge tone="outline">source: {curriculum.source}</Badge>
                </div>
                {curriculum.rationale && (
                  <details className="mt-3">
                    <summary className="cursor-pointer text-[10px] font-medium text-muted">Why this plan</summary>
                    <p className="mt-1 whitespace-pre-line text-[11px] leading-5 text-muted">{curriculum.rationale}</p>
                  </details>
                )}
              </Card>

              {curriculum.modules.map((module, moduleIndex) => {
                const done = module.lessons.filter((lesson) => lesson.status === 'completed').length
                return (
                  <details key={module.id} open={moduleIndex === 0} className="group rounded-2xl border border-border bg-surface shadow-soft">
                    <summary className="flex cursor-pointer list-none items-start gap-3 px-5 py-4">
                      <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-surface-2 font-mono text-[11px] text-muted">{moduleIndex + 1}</span>
                      <span className="min-w-0 flex-1">
                        <span className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-semibold text-ink">{module.title}</span>
                          <Badge tone={module.status === 'completed' ? 'success' : module.status === 'in_progress' ? 'accent' : 'outline'}>{module.status.replace('_', ' ')}</Badge>
                          <span className="text-[10px] text-muted">{done}/{module.lessons.length} lessons · {pct(module.mastery)} mastery estimate</span>
                        </span>
                        <span className="mt-0.5 block text-[11px] leading-5 text-muted">{module.description}</span>
                      </span>
                      <ChevronDown size={15} className="mt-1 shrink-0 text-muted transition group-open:rotate-180" />
                    </summary>
                    <div className="border-t border-border px-5 py-4">
                      {module.objectives.length > 0 && (
                        <div className="mb-3 flex flex-wrap gap-1">
                          {module.objectives.map((objective) => <Badge key={objective} tone="outline">{objective}</Badge>)}
                        </div>
                      )}
                      <ul className="space-y-1.5">
                        {module.lessons.map((lesson) => (
                          <li key={lesson.id} className="flex flex-wrap items-center gap-2 rounded-xl border border-border bg-surface-2/25 px-3 py-2">
                            <span className="text-muted">
                              {lesson.kind === 'practice' ? <Dumbbell size={14} /> : lesson.kind === 'assessment' ? <Layers size={14} /> : <BookOpen size={14} />}
                            </span>
                            <button onClick={() => void openLesson(lesson)} className="min-w-0 flex-1 text-left">
                              <span className={`block truncate text-xs font-medium ${lesson.status === 'completed' ? 'text-muted line-through' : 'text-ink'}`}>{lesson.title}</span>
                              <span className="block truncate text-[10px] text-muted">{lesson.summary || 'No summary'}</span>
                            </button>
                            <Badge tone={lesson.status === 'completed' ? 'success' : lesson.status === 'in_progress' ? 'accent' : 'outline'}>{lesson.status.replace('_', ' ')}</Badge>
                            <Button size="sm" variant="ghost" onClick={() => void openLesson(lesson)}>{lesson.content ? 'Open' : 'Read'}</Button>
                            <button onClick={() => void toggleLessonComplete(lesson)} className="rounded-md p-1.5 text-muted hover:bg-surface-2 hover:text-success" title={lesson.status === 'completed' ? 'Reopen lesson' : 'Mark completed'}>
                              <Check size={14} />
                            </button>
                          </li>
                        ))}
                      </ul>
                      <div className="mt-3 flex flex-wrap items-center gap-2">
                        <Button size="sm" variant="ghost" onClick={() => setAddLessonModule(module.id)}><Plus size={12} /> Add lesson</Button>
                        <Select
                          className="h-8 w-40 text-xs"
                          value={module.status}
                          onChange={(event) => void updateModuleStatus(module, event.target.value)}
                          aria-label="Module status"
                        >
                          <option value="not_started">Not started</option>
                          <option value="in_progress">In progress</option>
                          <option value="completed">Completed</option>
                        </Select>
                        <Button size="sm" variant="ghost" className="text-danger hover:text-danger" onClick={() => removeModule(module)}><Trash2 size={12} /> Delete module</Button>
                      </div>
                    </div>
                  </details>
                )
              })}
            </>
          )}
        </div>
      )}

      <Modal
        open={generateOpen}
        onClose={() => !generating && setGenerateOpen(false)}
        title={curriculum ? 'Regenerate the roadmap' : 'Generate a roadmap'}
        description="The local teacher writes a new roadmap. Your current one is kept as an inactive version, so no history is lost."
        footer={
          <>
            <Button variant="ghost" disabled={generating} onClick={() => setGenerateOpen(false)}>Cancel</Button>
            <Button variant="primary" loading={generating} onClick={() => void generate()}>Generate</Button>
          </>
        }
      >
        <div className="space-y-4">
          <Field label="Base it on a diagnostic (recommended)" hint="Completed diagnostics focus the plan on your real gaps.">
            <Select value={generateDiagId} onChange={(event) => setGenerateDiagId(event.target.value)}>
              <option value="">Objective only</option>
              {completedRuns.map((run) => <option key={run.id} value={run.id}>Run #{run.id} · {formatDate(run.created_at)} · {(run.summary ?? '').slice(0, 60)}</option>)}
            </Select>
          </Field>
          <Field label="Extra instructions (optional)" hint="Example: 'I have 6 weeks and already know basic Python. Focus on projects, not theory.'">
            <Textarea rows={3} value={extraInstructions} onChange={(event) => setExtraInstructions(event.target.value)} placeholder="Constraints, existing knowledge, preferred style…" />
          </Field>
          {generating && (
            <div className="rounded-xl border border-accent/25 bg-accent-soft/40 p-3 text-[11px] leading-5 text-muted">
              The local model is writing your roadmap. On a 16 GB M1 Pro this can take a couple of minutes. Keep this tab open.
            </div>
          )}
          <p className="text-[10px] leading-4 text-muted">Nothing is sent to a cloud service. If the model is offline, you will get a clear error instead of a fake plan.</p>
        </div>
      </Modal>

      <Modal
        open={lessonModal !== null}
        onClose={() => setLessonModal(null)}
        title={lessonModal?.lesson.title ?? 'Lesson'}
        description={lessonModal ? `Lesson ${lessonModal.lesson.id} · ${lessonModal.lesson.status.replace('_', ' ')}` : undefined}
        size="lg"
        footer={
          lessonModal && (
            <>
              <Button variant="ghost" onClick={() => removeLesson(lessonModal.lesson)}><Trash2 size={13} /> Delete</Button>
              <div className="flex-1" />
              {lessonModal.content ? (
                <Button variant="secondary" onClick={() => void toggleLessonComplete(lessonModal.lesson)}>
                  {lessonModal.lesson.status === 'completed' ? 'Reopen' : 'Mark completed'}
                </Button>
              ) : null}
              <Button variant="primary" loading={lessonLoading} onClick={() => void generateLesson()}>
                <Wand2 size={14} /> {lessonModal.content ? 'Rewrite with AI' : 'Write this lesson'}
              </Button>
            </>
          )
        }
      >
        {lessonLoading && !lessonModal?.content ? (
          <LoadingBlock label="Writing the lesson with the local model…" />
        ) : lessonModal?.content ? (
          <div>
            <div className="mb-2 flex justify-end gap-2">
              {editingLesson ? (
                <>
                  <Button size="sm" variant="ghost" onClick={() => { setEditingLesson(false); setLessonDraft(lessonModal.content) }}>Cancel</Button>
                  <Button size="sm" onClick={() => void saveLessonContent()}>Save</Button>
                </>
              ) : (
                <Button size="sm" variant="ghost" onClick={() => setEditingLesson(true)}><Pencil size={12} /> Edit</Button>
              )}
            </div>
            {editingLesson ? (
              <Textarea rows={20} value={lessonDraft} onChange={(event) => setLessonDraft(event.target.value)} className="font-mono text-xs" />
            ) : (
              <Markdown content={lessonModal.content} />
            )}
            {lessonModal.suggestions.length > 0 && (
              <div className="mt-5 rounded-xl border border-border bg-surface-2/30 p-3">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Suggested flashcards</p>
                <ul className="mt-2 space-y-2">
                  {lessonModal.suggestions.map((suggestion, index) => (
                    <li key={index} className="flex items-start justify-between gap-2 text-[11px]">
                      <span><span className="font-medium text-ink">{suggestion.front}</span><span className="block text-muted">{suggestion.back}</span></span>
                      <Button size="sm" variant="ghost" onClick={() => void addSuggestionAsCard(suggestion)}><Plus size={11} /> Add</Button>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        ) : (
          <EmptyState
            icon={<BookOpen size={18} />}
            title="This lesson hasn't been written yet"
            description="The roadmap defines what this lesson should cover. Generate it now and it will be tailored to your recorded weaknesses."
            action={<Button variant="primary" loading={lessonLoading} onClick={() => void generateLesson()}><Wand2 size={14} /> Write this lesson</Button>}
          />
        )}
      </Modal>

      <Modal
        open={addLessonModule !== null}
        onClose={() => setAddLessonModule(null)}
        title="Add a lesson"
        description="Add your own lesson to this module."
        footer={<><Button variant="ghost" onClick={() => setAddLessonModule(null)}>Cancel</Button><Button variant="primary" onClick={() => void addLesson()} disabled={!newLesson.title.trim()}>Add lesson</Button></>}
      >
        <div className="space-y-3">
          <Field label="Title"><Input value={newLesson.title} onChange={(event) => setNewLesson({ ...newLesson, title: event.target.value })} placeholder="e.g. Practise dative prepositions" /></Field>
          <Field label="Summary"><Input value={newLesson.summary} onChange={(event) => setNewLesson({ ...newLesson, summary: event.target.value })} placeholder="What should this lesson cover?" /></Field>
          <Field label="Kind">
            <Select value={newLesson.kind} onChange={(event) => setNewLesson({ ...newLesson, kind: event.target.value })}>
              <option value="lesson">Lesson</option>
              <option value="practice">Practice</option>
              <option value="assessment">Assessment</option>
            </Select>
          </Field>
        </div>
      </Modal>

      <ConfirmDialog
        open={confirm !== null}
        onClose={() => setConfirm(null)}
        onConfirm={() => {
          if (!confirm) return
          setConfirmLoading(true)
          confirm.action().then(() => setConfirm(null)).catch((err) => toast('Action failed', { description: err instanceof Error ? err.message : undefined, tone: 'error' })).finally(() => setConfirmLoading(false))
        }}
        title={confirm?.title ?? ''}
        description={confirm?.description ?? ''}
        confirmLabel="Delete"
        danger
        loading={confirmLoading}
      />
    </div>
  )
}
