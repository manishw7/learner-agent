import { useEffect, useState } from 'react'
import {
  CheckCircle2,
  Database,
  Download,
  HardDrive,
  Info,
  Moon,
  ShieldCheck,
  Sun,
  Trash2,
  TriangleAlert,
  Wrench,
} from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { SettingsData, SystemStatus, ToolInfo } from '../lib/types'
import { PageHeader, SectionHeading } from '../components/ui/Page'
import { Card, StatCard } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, ErrorNotice, LoadingBlock, ProgressBar } from '../components/ui/Feedback'
import { Field, Input, Select } from '../components/ui/Form'
import { ConfirmDialog } from '../components/ui/Modal'
import { formatDateTime, humanBytes } from '../lib/utils'

interface Backup { filename: string; size: number; modified: string }

export default function Settings() {
  const { theme, toggleTheme, toast, refreshProjects } = useApp()
  const [status, setStatus] = useState<SystemStatus | null>(null)
  const [settings, setSettings] = useState<SettingsData | null>(null)
  const [tools, setTools] = useState<ToolInfo[]>([])
  const [backups, setBackups] = useState<Backup[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [backingUp, setBackingUp] = useState(false)
  const [restoreTarget, setRestoreTarget] = useState<string | null>(null)
  const [restoring, setRestoring] = useState(false)
  const [verification, setVerification] = useState<{ filename: string; ok: boolean; integrity?: string; schema_version?: number; error?: string } | null>(null)
  const [retention, setRetention] = useState(10)
  const [deleteBackupTarget, setDeleteBackupTarget] = useState<string | null>(null)
  const [form, setForm] = useState({
    chat_model: '', embedding_model: '', context_window: 8192, temperature: 0.6,
    max_tool_iterations: 4, retrieval_top_k: 6, embeddings_enabled: true, python_sandbox: 'enabled',
    reasoning_mode: 'fast',
  })

  useEffect(() => {
    let cancelled = false
    Promise.all([
      api.get<SystemStatus>('/system/status'),
      api.get<SettingsData>('/settings'),
      api.get<{ tools: ToolInfo[] }>('/tools'),
      api.get<{ backups: Backup[] }>('/settings/backups'),
    ]).then(([statusData, settingsData, toolData, backupData]) => {
      if (cancelled) return
      setStatus(statusData)
      setSettings(settingsData)
      setTools(toolData.tools)
      setBackups(backupData.backups)
      const current = settingsData.settings
      setRetention(Number(current.backup_retention ?? 10))
      setForm({
        chat_model: current.chat_model ?? '',
        embedding_model: current.embedding_model ?? '',
        context_window: Number(current.context_window ?? 8192),
        temperature: Number(current.temperature ?? 0.6),
        max_tool_iterations: Number(current.max_tool_iterations ?? 4),
        retrieval_top_k: Number(current.retrieval_top_k ?? 6),
        embeddings_enabled: current.embeddings_enabled !== 'false',
        python_sandbox: current.python_sandbox ?? 'enabled',
        reasoning_mode: current.reasoning_mode === 'deep' ? 'deep' : 'fast',
      })
      setError(null)
    }).catch((err) => !cancelled && setError(err instanceof Error ? err.message : 'Could not load settings'))
      .finally(() => !cancelled && setLoading(false))
    return () => { cancelled = true }
  }, [])

  const save = async () => {
    setSaving(true)
    try {
      await api.put('/settings', form)
      toast('Settings saved', { tone: 'success' })
      const refreshed = await api.get<SettingsData>('/settings')
      setSettings(refreshed)
    } catch (err) {
      toast('Could not save settings', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setSaving(false)
    }
  }

  const backup = async () => {
    setBackingUp(true)
    try {
      const data = await api.post<{ backup: Backup }>('/settings/backup')
      setBackups((current) => [data.backup, ...current])
      toast('Backup created', { description: data.backup.filename, tone: 'success' })
    } catch (err) {
      toast('Backup failed', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setBackingUp(false)
    }
  }

  const verify = async (filename: string) => {
    try {
      const data = await api.get<{ filename: string; ok: boolean; integrity?: string; schema_version?: number; error?: string }>(`/settings/backups/${encodeURIComponent(filename)}/verify`)
      setVerification(data)
    } catch (err) {
      setVerification({ filename, ok: false, error: err instanceof Error ? err.message : 'Verify failed' })
    }
  }

  const saveRetention = async () => {
    try {
      await api.put('/settings', { backup_retention: Number(retention) })
      toast('Backup retention saved', { tone: 'success' })
    } catch (err) {
      toast('Could not save retention', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const removeBackup = async () => {
    if (!deleteBackupTarget) return
    try {
      await api.delete(`/settings/backups/${encodeURIComponent(deleteBackupTarget)}?confirm=true`)
      setBackups((current) => current.filter((entry) => entry.filename !== deleteBackupTarget))
      toast('Backup deleted')
    } catch (err) {
      toast('Could not delete backup', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setDeleteBackupTarget(null)
    }
  }

  const restore = async () => {
    if (!restoreTarget) return
    setRestoring(true)
    try {
      await api.post('/settings/restore', { filename: restoreTarget, confirm: true })
      toast('Backup restored', { description: 'Reloading the app with the restored data…', tone: 'success' })
      await refreshProjects()
      window.setTimeout(() => window.location.reload(), 900)
    } catch (err) {
      toast('Restore failed', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
      setRestoring(false)
      setRestoreTarget(null)
    }
  }

  if (loading) return <LoadingBlock label="Checking the local setup…" />
  if (error) return <ErrorNotice message={error} action={<Button size="sm" onClick={() => window.location.reload()}>Reload</Button>} />

  const ollama = status?.ollama
  const modelNames = ollama?.models.map((model) => model.name) ?? []
  const chatMissing = ollama ? !ollama.chat_model_available : false
  const embedMissing = ollama ? !ollama.embedding_model_available : false
  const modelReady = Boolean(ollama?.reachable && !chatMissing)
  const contextMax = 32768

  return (
    <div>
      <PageHeader
        eyebrow="Settings"
        title="Local setup, honestly reported"
        description="Everything runs on this machine. No account, no cloud model, no telemetry. Missing models are never downloaded silently."
      />

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Ollama"
          value={ollama?.reachable ? 'Reachable' : 'Offline'}
          hint={ollama?.url}
          tone={ollama?.reachable ? 'accent' : 'danger'}
          icon={ollama?.reachable ? <CheckCircle2 size={14} /> : <TriangleAlert size={14} />}
        />
        <StatCard label="Chat model" value={ollama?.chat_model ?? '–'} hint={chatMissing ? 'Not installed' : 'Available'} tone={chatMissing ? 'warning' : 'default'} />
        <StatCard label="Embedding model" value={ollama?.embedding_model ?? '–'} hint={embedMissing ? 'Not installed (keyword retrieval only)' : 'Available'} />
        <StatCard label="Server binding" value="127.0.0.1" hint="Local-only by default" icon={<ShieldCheck size={14} />} />
      </div>

      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <SectionHeading title="Local model" description="Ollama on this machine. The context window is kept modest for 16 GB of unified memory." />
          {!ollama?.reachable && (
            <ErrorNotice
              className="mb-3"
              message="Ollama is not reachable."
              hint="Run `ollama serve` in a terminal, then reload this page. The app will not fall back to a cloud model."
            />
          )}
          <div className="space-y-3">
            <Field label="Chat model" hint={chatMissing ? `Not installed. Run: ollama pull ${form.chat_model}` : 'Used for teaching, planning and grading.'}>
              <Select value={form.chat_model} onChange={(event) => setForm({ ...form, chat_model: event.target.value })}>
                {form.chat_model && !modelNames.includes(form.chat_model) && <option value={form.chat_model}>{form.chat_model} (not installed)</option>}
                {modelNames.map((name) => <option key={name} value={name}>{name}</option>)}
              </Select>
            </Field>
            <Field label="Embedding model" hint={embedMissing ? `Not installed. Run: ollama pull ${form.embedding_model}` : 'Used for semantic memory and library search.'}>
              <Select value={form.embedding_model} onChange={(event) => setForm({ ...form, embedding_model: event.target.value })}>
                {form.embedding_model && !modelNames.includes(form.embedding_model) && <option value={form.embedding_model}>{form.embedding_model} (not installed)</option>}
                {modelNames.map((name) => <option key={name} value={name}>{name}</option>)}
              </Select>
            </Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label={`Context window · ${form.context_window}`} hint="Bigger uses more memory. 8192 is a safe default here.">
                <input type="range" min={2048} max={contextMax} step={1024} value={form.context_window} onChange={(event) => setForm({ ...form, context_window: Number(event.target.value) })} className="w-full accent-[hsl(var(--accent))]" />
                <ProgressBar value={form.context_window} max={contextMax} />
              </Field>
              <Field label={`Temperature · ${form.temperature.toFixed(1)}`} hint="Lower is more precise; higher is more exploratory.">
                <input type="range" min={0} max={1.2} step={0.1} value={form.temperature} onChange={(event) => setForm({ ...form, temperature: Number(event.target.value) })} className="w-full accent-[hsl(var(--accent))]" />
                <ProgressBar value={form.temperature} max={1.2} />
              </Field>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Max tool iterations">
                <Input type="number" min={1} max={8} value={form.max_tool_iterations} onChange={(event) => setForm({ ...form, max_tool_iterations: Number(event.target.value) })} />
              </Field>
              <Field label="Retrieved memories per turn">
                <Input type="number" min={1} max={12} value={form.retrieval_top_k} onChange={(event) => setForm({ ...form, retrieval_top_k: Number(event.target.value) })} />
              </Field>
            </div>
            <label className="flex items-center gap-2 text-xs text-ink">
              <input type="checkbox" checked={form.embeddings_enabled} onChange={(event) => setForm({ ...form, embeddings_enabled: event.target.checked })} className="accent-[hsl(var(--accent))]" />
              Use embeddings for semantic retrieval (falls back to keyword search when disabled or unavailable)
            </label>
            <Field
              label="Reasoning mode"
              hint="Fast disables Qwen's hidden thinking for quick replies. Deep enables it for hard planning and analysis. You can switch per teaching message too."
            >
              <div className="grid grid-cols-2 gap-2">
                {[
                  { id: 'fast', label: 'Fast', text: 'Routine chat, corrections, cards' },
                  { id: 'deep', label: 'Deep', text: 'Hard derivations, planning, analysis' },
                ].map((mode) => (
                  <button
                    key={mode.id}
                    type="button"
                    onClick={() => setForm({ ...form, reasoning_mode: mode.id })}
                    className={`rounded-lg border p-2.5 text-left transition ${form.reasoning_mode === mode.id ? 'border-accent/50 bg-accent-soft/40' : 'border-border hover:border-accent/25'}`}
                  >
                    <span className="block text-xs font-semibold text-ink">{mode.label}</span>
                    <span className="mt-0.5 block text-[10px] leading-4 text-muted">{mode.text}</span>
                  </button>
                ))}
              </div>
            </Field>
            <div className="flex justify-end"><Button variant="primary" loading={saving} onClick={() => void save()}>Save model settings</Button></div>
          </div>
        </Card>

        <div className="space-y-4">
          <Card className="p-5">
            <SectionHeading title="Privacy & data" description="Where your learning data lives and what leaves the machine." />
            <dl className="grid gap-2 text-[11px] sm:grid-cols-2">
              {[
                ['Data directory', settings?.data_dir],
                ['Database', settings?.database],
                ['Server binding', '127.0.0.1 only'],
                ['Cloud LLM configured', 'No'],
                ['Telemetry / analytics', 'No'],
                ['External fonts / CDNs', 'No'],
              ].map(([label, value]) => (
                <div key={label} className="rounded-lg border border-border bg-surface-2/25 px-2.5 py-2">
                  <dt className="text-[9px] uppercase tracking-wider text-muted">{label}</dt>
                  <dd className="mt-0.5 break-all font-medium text-ink">{value}</dd>
                </div>
              ))}
            </dl>
            <p className="mt-3 flex items-start gap-1.5 text-[10px] leading-4 text-muted">
              <Info size={11} className="mt-0.5 shrink-0" /> The only network traffic is to your local Ollama server on 127.0.0.1. There is no hosted authentication, cloud database or third-party inference.
            </p>
          </Card>

          <Card className="p-5">
            <SectionHeading title="Appearance" description="Dark by default; light mode is fully supported." />
            <div className="flex items-center justify-between rounded-xl border border-border p-3">
              <span className="text-xs text-ink">Theme</span>
              <Button variant="secondary" size="sm" onClick={toggleTheme}>{theme === 'dark' ? <><Moon size={13} /> Dark</> : <><Sun size={13} /> Light</>} · switch</Button>
            </div>
          </Card>

          <Card className="p-5">
            <SectionHeading title="About" description="This machine, this build." />
            <dl className="space-y-1.5 text-[11px]">
              {[
                ['Learner Agent', `v${status?.app.version ?? '0.1.0'}`],
                ['Platform', status?.platform],
                ['Python', status?.python],
                ['API docs', '/api/docs (local)'],
              ].map(([label, value]) => (
                <div key={label} className="flex justify-between gap-2 border-b border-border/60 pb-1.5 last:border-0">
                  <dt className="text-muted">{label}</dt><dd className="text-right font-medium text-ink">{value}</dd>
                </div>
              ))}
            </dl>
          </Card>
        </div>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-[1fr_1.2fr]">
        <Card className="p-5" data-tour="settings-backup">
          <SectionHeading title="Backup & restore" description="Complete backups: SQLite snapshot, manifest with checksums, and your uploaded documents." />
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" loading={backingUp} onClick={() => void backup()}><Download size={13} /> Back up now</Button>
            <Button variant="ghost" onClick={() => { void navigator.clipboard.writeText(settings?.data_dir ?? ''); toast('Data path copied') }}><Database size={13} /> Copy data path</Button>
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-muted">
            Keep the latest
            <Input type="number" min={1} max={100} value={retention} onChange={(event) => setRetention(Number(event.target.value))} className="h-7 w-16 text-xs" aria-label="Backup retention" />
            backups
            <Button size="sm" variant="ghost" onClick={() => void saveRetention()}>Save</Button>
            <span className="text-[10px]">(older learner backups rotate automatically)</span>
          </div>
          <div className="mt-3 max-h-64 space-y-2 overflow-y-auto">
            {backups.length === 0 && <p className="text-xs text-muted">No backups yet. Create one before big changes.</p>}
            {backups.map((entry) => (
              <div key={entry.filename} className="rounded-xl border border-border bg-surface-2/25 p-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="min-w-0 truncate font-mono text-[10px] text-ink">{entry.filename}</p>
                  <div className="flex gap-1">
                    <Button size="sm" variant="ghost" onClick={() => void verify(entry.filename)}>Verify</Button>
                    <Button size="sm" variant="ghost" onClick={() => setRestoreTarget(entry.filename)}>Restore</Button>
                    <Button size="sm" variant="ghost" className="text-danger hover:text-danger" onClick={() => setDeleteBackupTarget(entry.filename)} aria-label={`Delete ${entry.filename}`}><Trash2 size={12} /></Button>
                  </div>
                </div>
                <p className="text-[10px] text-muted">{humanBytes(entry.size)} · {formatDateTime(entry.modified)}</p>
                {verification?.filename === entry.filename && (
                  <p className={`mt-1 text-[10px] ${verification.ok ? 'text-success' : 'text-danger'}`}>
                    {verification.ok ? `Integrity OK · schema v${verification.schema_version}` : `Verification failed: ${verification.error ?? verification.integrity}`}
                  </p>
                )}
              </div>
            ))}
          </div>
          <p className="mt-3 flex items-start gap-1.5 text-[10px] leading-4 text-muted">
            <HardDrive size={11} className="mt-0.5 shrink-0" /> Restoring replaces the live database. A pre-restore safety backup is created automatically, and the app reloads afterwards.
          </p>
        </Card>

        <Card className="p-5">
          <SectionHeading title="Tool registry" description={`${tools.length} registered tools · ${tools.filter((tool) => tool.exposed_to_model).length} exposed to the local model.`} />
          <div className="max-h-[340px] overflow-y-auto">
            <table className="w-full text-left text-[11px]">
              <thead className="sticky top-0 bg-surface"><tr className="text-[9px] uppercase tracking-wider text-muted"><th className="py-1.5">Tool</th><th>Permission</th><th>Model</th></tr></thead>
              <tbody>
                {tools.map((tool) => (
                  <tr key={tool.name} className="border-t border-border/60">
                    <td className="py-1.5 pr-2"><span className="font-mono text-[10px] text-ink">{tool.name}</span><span className="block text-[9px] leading-4 text-muted">{tool.description}</span></td>
                    <td><Badge tone={tool.permission === 'read' ? 'outline' : tool.permission === 'execute' ? 'warning' : 'accent'}>{tool.permission}</Badge></td>
                    <td>{tool.exposed_to_model ? <span className="text-success">yes</span> : <span className="text-muted">no</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-2 flex items-center gap-1.5 text-[10px] text-muted"><Wrench size={11} /> Every call is schema-validated and logged locally.</p>
        </Card>
      </div>

      <ConfirmDialog
        open={restoreTarget !== null}
        onClose={() => setRestoreTarget(null)}
        onConfirm={() => void restore()}
        title="Restore this backup?"
        danger
        confirmLabel="Restore and reload"
        loading={restoring}
        description={<>The current database will be replaced by <span className="font-mono text-ink">{restoreTarget}</span>. A safety backup of the current state is made first. Anything learned since that backup will be gone from the live app (but remains in the safety backup).</>}
      />
      <ConfirmDialog
        open={deleteBackupTarget !== null}
        onClose={() => setDeleteBackupTarget(null)}
        onConfirm={() => void removeBackup()}
        title="Delete this backup?"
        danger
        confirmLabel="Delete backup"
        description={<>This permanently removes <span className="font-mono text-ink">{deleteBackupTarget}</span> from disk. Restore it first if you might need it.</>}
      />
    </div>
  )
}
