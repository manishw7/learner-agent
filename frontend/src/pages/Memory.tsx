import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Brain, Download, Link2, Pencil, Plus, Search, Trash2, UserRound, X } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { Memory } from '../lib/types'
import { PageHeader } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock, ProgressBar } from '../components/ui/Feedback'
import { Field, Input, Select, Textarea } from '../components/ui/Form'
import { ConfirmDialog, Modal } from '../components/ui/Modal'
import { formatDateTime } from '../lib/utils'

const LAYERS = ['learner', 'project', 'episodic', 'semantic', 'mistake', 'procedural'] as const
const LAYER_TONE: Record<string, 'accent' | 'warning' | 'danger' | 'success' | 'outline'> = {
  learner: 'accent', project: 'success', episodic: 'outline', semantic: 'accent', mistake: 'danger', procedural: 'warning',
}

interface Profile { id: number; display_name: string; preferences: Record<string, string>; goals: string[] }

export default function MemoryPage() {
  const { projects, toast } = useApp()
  const [searchParams] = useSearchParams()
  const [profile, setProfile] = useState<Profile | null>(null)
  const [memories, setMemories] = useState<Memory[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [projectFilter, setProjectFilter] = useState<string>(searchParams.get('project_id') ?? '')
  const [layerFilter, setLayerFilter] = useState<string>('')
  const [search, setSearch] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [savingProfile, setSavingProfile] = useState(false)
  const [prefKey, setPrefKey] = useState('')
  const [prefValue, setPrefValue] = useState('')
  const [createOpen, setCreateOpen] = useState(false)
  const [createForm, setCreateForm] = useState({ project_id: projectFilter, layer: 'semantic', content: '', importance: 0.5 })
  const [editing, setEditing] = useState<Memory | null>(null)
  const [editForm, setEditForm] = useState({ content: '', importance: 0.5 })
  const [deleteTarget, setDeleteTarget] = useState<Memory | null>(null)
  const [saving, setSaving] = useState(false)
  const [inspectQuery, setInspectQuery] = useState('')
  const [inspectResults, setInspectResults] = useState<Memory[]>([])
  const [inspecting, setInspecting] = useState(false)
  const [evidenceData, setEvidenceData] = useState<{
    memory: Memory
    origin: string
    origin_label: string
    evidence: { type: string; id: number | null; title: string; detail: string; created_at: string | null; route: string | null }[]
    influence: Record<string, unknown>
  } | null>(null)

  const loadProfile = useCallback(() => {
    api.get<{ profile: Profile }>('/profile').then((data) => { setProfile(data.profile); setDisplayName(data.profile.display_name) }).catch(() => undefined)
  }, [])

  const loadMemories = useCallback(async () => {
    setLoading(true)
    try {
      const params = new URLSearchParams({ limit: '500' })
      if (projectFilter) params.set('project_id', projectFilter)
      if (layerFilter) params.set('layer', layerFilter)
      const data = await api.get<{ memories: Memory[] }>(`/memories?${params.toString()}`)
      setMemories(data.memories)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load memories')
    } finally {
      setLoading(false)
    }
  }, [projectFilter, layerFilter])

  useEffect(() => { loadProfile() }, [loadProfile])
  useEffect(() => { void loadMemories() }, [loadMemories])

  const saveProfile = async () => {
    setSavingProfile(true)
    try {
      const data = await api.patch<{ profile: Profile }>('/profile', { display_name: displayName })
      setProfile(data.profile)
      toast('Profile updated', { tone: 'success' })
    } catch (err) {
      toast('Could not update profile', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setSavingProfile(false)
    }
  }

  const savePreferences = async (preferences: Record<string, string>) => {
    const data = await api.patch<{ profile: Profile }>('/profile', { preferences })
    setProfile(data.profile)
  }

  const addPreference = async () => {
    if (!prefKey.trim() || !prefValue.trim() || !profile) return
    await savePreferences({ ...profile.preferences, [prefKey.trim()]: prefValue.trim() })
    setPrefKey(''); setPrefValue('')
  }

  const removePreference = async (key: string) => {
    if (!profile) return
    const next = { ...profile.preferences }
    delete next[key]
    await savePreferences(next)
  }

  const createMemory = async () => {
    setSaving(true)
    try {
      await api.post('/memories', {
        project_id: createForm.project_id ? Number(createForm.project_id) : null,
        layer: createForm.layer, content: createForm.content, importance: Number(createForm.importance),
      })
      setCreateOpen(false)
      setCreateForm({ project_id: projectFilter, layer: 'semantic', content: '', importance: 0.5 })
      await loadMemories()
      toast('Memory saved', { tone: 'success' })
    } catch (err) {
      toast('Could not save memory', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setSaving(false)
    }
  }

  const saveEdit = async () => {
    if (!editing) return
    setSaving(true)
    try {
      await api.patch(`/memories/${editing.id}`, editForm)
      setEditing(null)
      await loadMemories()
      toast('Memory updated')
    } catch (err) {
      toast('Could not update memory', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setSaving(false)
    }
  }

  const removeMemory = async () => {
    if (!deleteTarget) return
    await api.delete(`/memories/${deleteTarget.id}`)
    setDeleteTarget(null)
    await loadMemories()
  }

  const openEvidence = async (memoryId: number) => {
    try {
      const data = await api.get<NonNullable<typeof evidenceData>>(`/memories/${memoryId}/evidence`)
      setEvidenceData(data)
    } catch (err) {
      toast('Could not load evidence', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const filtered = useMemo(() => {
    if (!search.trim()) return memories
    const needle = search.toLowerCase()
    return memories.filter((memory) => memory.content.toLowerCase().includes(needle))
  }, [memories, search])

  const inspect = async () => {
    const targetProject = Number(projectFilter || projects[0]?.id || 0)
    if (!targetProject || !inspectQuery.trim()) return
    setInspecting(true)
    try {
      const data = await api.get<{ results: Memory[] }>(
        `/projects/${targetProject}/memory/search?q=${encodeURIComponent(inspectQuery)}`,
      )
      setInspectResults(data.results)
    } catch (err) {
      toast('Retrieval test failed', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setInspecting(false)
    }
  }

  const layerCounts = useMemo(() => {
    const counts: Record<string, number> = {}
    memories.forEach((memory) => { counts[memory.layer] = (counts[memory.layer] ?? 0) + 1 })
    return counts
  }, [memories])

  const projectName = (projectId: number | null) => projectId ? projects.find((project) => project.id === projectId)?.name ?? `Project ${projectId}` : 'Global learner memory'
  const exportUrl = `/api/memories/export${projectFilter ? `?project_id=${projectFilter}` : ''}`

  return (
    <div>
      <PageHeader
        eyebrow="Memory & profile"
        title="What the teacher remembers about you"
        description="Layered, project-scoped memory you fully control: inspect, edit, export or delete anything. Retrieval is local and ranked in Python."
        actions={
          <>
            <a href={exportUrl} download className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-border px-3 text-xs text-muted transition hover:bg-surface-2 hover:text-ink"><Download size={13} /> Export</a>
            <Button variant="primary" onClick={() => setCreateOpen(true)}><Plus size={14} /> Add memory</Button>
          </>
        }
      />

      {error && <ErrorNotice message={error} />}

      <div className="grid gap-4 lg:grid-cols-[1fr_330px]">
        <div>
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <Select className="h-8 w-56 text-xs" value={projectFilter} onChange={(event) => setProjectFilter(event.target.value)} aria-label="Project filter">
              <option value="">All projects + global</option>
              {projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
            </Select>
            <Select className="h-8 w-40 text-xs" value={layerFilter} onChange={(event) => setLayerFilter(event.target.value)} aria-label="Layer filter">
              <option value="">All layers</option>
              {LAYERS.map((layer) => <option key={layer} value={layer}>{layer}</option>)}
            </Select>
            <div className="relative">
              <Search size={13} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-muted" />
              <Input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Filter in view…" className="h-8 w-48 pl-8 text-xs" />
            </div>
            <span className="text-[10px] text-muted">{filtered.length} memories</span>
          </div>

          {loading ? <LoadingBlock label="Reading memory…" /> : filtered.length === 0 ? (
            <EmptyState icon={<Brain size={18} />} title="No memories here" description="Memories are written as you learn: session summaries, mistakes, insights and preferences. You can also add them by hand." action={<Button size="sm" onClick={() => setCreateOpen(true)}><Plus size={12} /> Add one</Button>} />
          ) : (
            <ul className="space-y-2">
              {filtered.map((memory) => (
                <li key={memory.id} data-memory-id={memory.id} className="group rounded-xl border border-border bg-surface p-3.5 shadow-soft">
                  <div className="flex items-start gap-2">
                    <div className="min-w-0 flex-1">
                      <p className="text-[12px] leading-5 text-ink">{memory.content}</p>
                      <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[9px] text-muted">
                        <Badge tone={LAYER_TONE[memory.layer] ?? 'outline'}>{memory.layer}</Badge>
                        <Badge tone="outline">{projectName(memory.project_id)}</Badge>
                        <span>from {memory.source}</span>
                        <span>· importance {memory.importance.toFixed(1)}</span>
                        <span>· {formatDateTime(memory.created_at)}</span>
                      </div>
                    </div>
                    <div className="flex shrink-0 gap-0.5 opacity-50 transition group-hover:opacity-100">
                      <button onClick={() => void openEvidence(memory.id)} className="rounded-md p-1 text-muted hover:bg-surface-2 hover:text-ink" aria-label="Memory evidence"><Link2 size={12} /></button>
                      <button onClick={() => { setEditing(memory); setEditForm({ content: memory.content, importance: memory.importance }) }} className="rounded-md p-1 text-muted hover:bg-surface-2 hover:text-ink" aria-label="Edit memory"><Pencil size={12} /></button>
                      <button onClick={() => setDeleteTarget(memory)} className="rounded-md p-1 text-muted hover:bg-surface-2 hover:text-danger" aria-label="Delete memory"><Trash2 size={12} /></button>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="space-y-4">
          <Card className="p-5">
            <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-muted"><UserRound size={12} /> Learner profile</p>
            <Field label="Display name" className="mt-3">
              <div className="flex gap-2">
                <Input value={displayName} onChange={(event) => setDisplayName(event.target.value)} />
                <Button size="sm" loading={savingProfile} onClick={() => void saveProfile()}>Save</Button>
              </div>
            </Field>
            <div className="mt-4">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Preferences</p>
              {profile && Object.entries(profile.preferences).length === 0 && <p className="mt-1 text-[11px] text-muted">Nothing recorded. Preferences help the teacher adapt (e.g. "explanation_style" → "concise").</p>}
              <ul className="mt-1.5 space-y-1">
                {profile && Object.entries(profile.preferences).map(([key, value]) => (
                  <li key={key} className="flex items-center justify-between gap-2 rounded-lg border border-border px-2 py-1.5 text-[10px]">
                    <span className="min-w-0"><span className="font-medium text-ink">{key}</span><span className="block truncate text-muted">{value}</span></span>
                    <button onClick={() => void removePreference(key)} className="shrink-0 text-muted hover:text-danger" aria-label={`Remove ${key}`}><X size={11} /></button>
                  </li>
                ))}
              </ul>
              <div className="mt-2 flex gap-1.5">
                <Input value={prefKey} onChange={(event) => setPrefKey(event.target.value)} placeholder="key" className="h-7 text-[10px]" />
                <Input value={prefValue} onChange={(event) => setPrefValue(event.target.value)} placeholder="value" className="h-7 text-[10px]" />
                <Button size="sm" variant="ghost" className="h-7 px-2" onClick={() => void addPreference()} aria-label="Add preference"><Plus size={11} /></Button>
              </div>
            </div>
          </Card>

          <Card className="p-5">
            <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">Layers in this view</p>
            <ul className="mt-2 space-y-2">
              {LAYERS.map((layer) => (
                <li key={layer}>
                  <div className="flex items-center justify-between text-[10px]">
                    <span className="text-ink capitalize">{layer}</span>
                    <span className="text-muted">{layerCounts[layer] ?? 0}</span>
                  </div>
                  <ProgressBar className="mt-1" value={layerCounts[layer] ?? 0} max={Math.max(1, ...Object.values(layerCounts))} />
                </li>
              ))}
            </ul>
            <p className="mt-3 text-[10px] leading-4 text-muted">
              Memory is isolated per project by default. Only explicit project links allow cross-project retrieval, and only when asked for.
            </p>
          </Card>

          <Card className="p-5">
            <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">Retrieval inspector</p>
            <p className="mt-1 text-[10px] leading-4 text-muted">
              Query the memory engine and see why each result ranked where it did. Uses the selected project (or the first project).
            </p>
            <form onSubmit={(event) => { event.preventDefault(); void inspect() }} className="mt-2 flex gap-2">
              <Input value={inspectQuery} onChange={(event) => setInspectQuery(event.target.value)} placeholder="e.g. dative article confusion" className="h-8 text-xs" aria-label="Retrieval query" />
              <Button type="submit" size="sm" variant="secondary" loading={inspecting}>Test</Button>
            </form>
            {inspectResults.length > 0 && (
              <ul className="mt-3 space-y-2">
                {inspectResults.map((result) => (
                  <li key={result.id} className="rounded-lg border border-border bg-surface-2/25 p-2.5">
                    <p className="line-clamp-2 text-[10px] leading-4 text-ink">{result.content}</p>
                    <div className="mt-1.5 flex flex-wrap gap-1">
                      <Badge tone="accent">score {result.score?.toFixed(3)}</Badge>
                      {result.explain && (
                        <>
                          <Badge>fts {result.explain.fts.toFixed(2)}</Badge>
                          <Badge>vector {result.explain.vector.toFixed(2)}</Badge>
                          <Badge>recency {result.explain.recency.toFixed(2)}</Badge>
                          <Badge>importance {result.explain.importance.toFixed(2)}</Badge>
                          <Badge tone="outline">{result.explain.project_scope}</Badge>
                        </>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
            {inspectResults.length === 0 && inspectQuery && !inspecting && (
              <p className="mt-2 text-[10px] text-muted">No results yet. Run a query to inspect ranking.</p>
            )}
            <p className="mt-2 font-mono text-[9px] leading-4 text-muted">score = .45·fts + .40·vector + .10·recency + .05·importance</p>
          </Card>
        </div>
      </div>

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Add a memory"
        description="Use this for durable facts the teacher should know later, not for one-off chat."
        footer={<><Button variant="ghost" onClick={() => setCreateOpen(false)}>Cancel</Button><Button variant="primary" loading={saving} onClick={() => void createMemory()} disabled={!createForm.content.trim()}>Save memory</Button></>}
      >
        <div className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Project">
              <Select value={createForm.project_id} onChange={(event) => setCreateForm({ ...createForm, project_id: event.target.value })}>
                <option value="">Global learner memory</option>
                {projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
              </Select>
            </Field>
            <Field label="Layer">
              <Select value={createForm.layer} onChange={(event) => setCreateForm({ ...createForm, layer: event.target.value })}>
                {LAYERS.map((layer) => <option key={layer} value={layer}>{layer}</option>)}
              </Select>
            </Field>
          </div>
          <Field label="Content"><Textarea rows={4} value={createForm.content} onChange={(event) => setCreateForm({ ...createForm, content: event.target.value })} placeholder="e.g. Prefers concrete examples before formal definitions." /></Field>
          <Field label={`Importance · ${createForm.importance.toFixed(1)}`} hint="Higher-importance memories rank earlier in retrieval.">
            <input type="range" min={0} max={1} step={0.1} value={createForm.importance} onChange={(event) => setCreateForm({ ...createForm, importance: Number(event.target.value) })} className="w-full accent-[hsl(var(--accent))]" />
          </Field>
        </div>
      </Modal>

      <Modal
        open={editing !== null}
        onClose={() => setEditing(null)}
        title="Edit memory"
        footer={<><Button variant="ghost" onClick={() => setEditing(null)}>Cancel</Button><Button variant="primary" loading={saving} onClick={() => void saveEdit()}>Save</Button></>}
      >
        <div className="space-y-3">
          <Field label="Content"><Textarea rows={4} value={editForm.content} onChange={(event) => setEditForm({ ...editForm, content: event.target.value })} /></Field>
          <Field label={`Importance · ${editForm.importance.toFixed(1)}`}>
            <input type="range" min={0} max={1} step={0.1} value={editForm.importance} onChange={(event) => setEditForm({ ...editForm, importance: Number(event.target.value) })} className="w-full accent-[hsl(var(--accent))]" />
          </Field>
          <p className="text-[10px] text-muted">Editing re-embeds the memory locally when embeddings are available.</p>
        </div>
      </Modal>

      <Modal
        open={evidenceData !== null}
        onClose={() => setEvidenceData(null)}
        title="Memory evidence"
        description="What is remembered, why, and what supports it."
        size="lg"
      >
        {evidenceData && (
          <div className="space-y-4">
            <div className="rounded-xl border border-border p-3">
              <div className="flex flex-wrap items-center gap-1.5">
                <Badge tone="accent">{evidenceData.memory.layer}</Badge>
                <Badge tone="outline">{evidenceData.origin_label}</Badge>
                <span className="text-[10px] text-muted">importance {evidenceData.memory.importance.toFixed(1)} · {formatDateTime(evidenceData.memory.created_at)}</span>
              </div>
              <p className="mt-2 text-[12px] leading-6 text-ink">{evidenceData.memory.content}</p>
            </div>
            {evidenceData.evidence.length > 0 && (
              <div className="rounded-xl border border-border bg-surface-2/20 p-2">
                <svg viewBox="0 0 460 150" className="w-full" role="img" aria-label="Memory evidence graph">
                  <circle cx="230" cy="75" r="30" fill="hsl(var(--accent-soft))" stroke="hsl(var(--accent))" strokeWidth="1.5" />
                  <text x="230" y="72" textAnchor="middle" fontSize="9" fill="hsl(var(--ink))">memory</text>
                  <text x="230" y="84" textAnchor="middle" fontSize="8" fill="hsl(var(--muted))">{evidenceData.memory.layer}</text>
                  {evidenceData.evidence.slice(0, 6).map((link, index, list) => {
                    const angle = (Math.PI * 2 * index) / Math.max(1, list.length) - Math.PI / 2
                    const x = 230 + Math.cos(angle) * 150
                    const y = 75 + Math.sin(angle) * 52
                    return (
                      <g key={index}>
                        <line x1="230" y1="75" x2={x} y2={y} stroke="hsl(var(--border))" strokeWidth="1" />
                        <rect x={x - 42} y={y - 11} width="84" height="22" rx="6" fill="hsl(var(--surface))" stroke="hsl(var(--border))" />
                        <text x={x} y={y + 3} textAnchor="middle" fontSize="8.5" fill="hsl(var(--ink))">{link.type}{link.id ? ` #${link.id}` : ''}</text>
                      </g>
                    )
                  })}
                </svg>
              </div>
            )}
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Underlying evidence</p>
              {evidenceData.evidence.length === 0 ? <p className="mt-1 text-[11px] text-muted">No directly linked records: this is a standalone memory.</p> : (
                <ul className="mt-1 space-y-1.5">
                  {evidenceData.evidence.map((link, index) => (
                    <li key={index} className="rounded-lg border border-border bg-surface-2/25 p-2.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge tone="outline">{link.type}</Badge>
                        {link.created_at && <span className="text-[9px] text-muted">{formatDateTime(link.created_at)}</span>}
                        {link.route && <a href={link.route} className="ml-auto text-[10px] text-accent hover:underline">Open →</a>}
                      </div>
                      <p className="mt-1 text-[11px] font-medium text-ink">{link.title}</p>
                      {link.detail && <p className="mt-0.5 line-clamp-3 text-[10px] leading-4 text-muted">{link.detail}</p>}
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <div className="rounded-xl border border-border p-3">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">How it influences teaching</p>
              <p className="mt-1 text-[11px] leading-5 text-muted">
                Scope: {String(evidenceData.influence.project_scope)} · retrieved by hybrid ranking
                (FTS 0.45, vector 0.40, recency 0.10, importance 0.05) and injected into teaching context before a reply.
              </p>
              <p className="mt-1 text-[10px] text-muted">Last retrieved: {evidenceData.memory.last_used_at ? formatDateTime(evidenceData.memory.last_used_at) : 'never'}</p>
            </div>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => void removeMemory()}
        title="Delete this memory?"
        danger
        confirmLabel="Delete"
        description={<span className="text-ink">{deleteTarget?.content}</span>}
      />
    </div>
  )
}
