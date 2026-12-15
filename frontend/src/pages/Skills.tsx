import { useCallback, useEffect, useState } from 'react'
import { CheckCircle2, Download, FileText, Plus, ShieldAlert, Sparkles, Trash2, Upload } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { Skill } from '../lib/types'
import { PageHeader } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock } from '../components/ui/Feedback'
import { Field, Input, Textarea } from '../components/ui/Form'
import { ConfirmDialog, Modal } from '../components/ui/Modal'
import { relativeTime } from '../lib/utils'

export default function Skills() {
  const { toast } = useApp()
  const [skills, setSkills] = useState<Skill[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [editing, setEditing] = useState<Skill | null>(null)
  const [creating, setCreating] = useState(false)
  const [form, setForm] = useState({ name: '', description: '', content: '', persona: false })
  const [importOpen, setImportOpen] = useState(false)
  const [importText, setImportText] = useState('')
  const [busy, setBusy] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<Skill | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const data = await api.get<{ skills: Skill[] }>('/skills')
      setSkills(data.skills)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load skills')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void load() }, [load])

  const openCreate = () => {
    setForm({ name: '', description: '', content: '', persona: false })
    setCreating(true)
  }

  const openEdit = (skill: Skill) => {
    setForm({ name: skill.name, description: skill.description, content: skill.content, persona: Boolean(skill.persona) })
    setEditing(skill)
  }

  const save = async () => {
    setBusy(true)
    try {
      if (editing) {
        await api.patch(`/skills/${editing.id}`, form)
        toast('Skill updated')
      } else {
        await api.post('/skills', form)
        toast('Skill created', { description: 'Created by you, so it is approved.', tone: 'success' })
      }
      setEditing(null)
      setCreating(false)
      await load()
    } catch (err) {
      toast('Could not save the skill', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  const toggle = async (skill: Skill, field: 'approved' | 'enabled') => {
    try {
      await api.patch(`/skills/${skill.id}`, { [field]: !skill[field] })
      await load()
    } catch (err) {
      toast('Could not update the skill', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  const importSkill = async () => {
    setBusy(true)
    try {
      await api.post('/skills/import', { markdown: importText })
      setImportOpen(false)
      setImportText('')
      await load()
      toast('Imported skill is unapproved', { description: 'Review it and approve it before it can influence teaching.', tone: 'success' })
    } catch (err) {
      toast('Import failed', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally { setBusy(false) }
  }

  const remove = async () => {
    if (!deleteTarget) return
    try {
      await api.delete(`/skills/${deleteTarget.id}`)
      setDeleteTarget(null)
      await load()
    } catch (err) {
      toast('Could not delete', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
      setDeleteTarget(null)
    }
  }

  const modalOpen = creating || editing !== null
  const closeModal = () => { setCreating(false); setEditing(null) }
  const personas = skills.filter((skill) => skill.persona)
  const plainSkills = skills.filter((skill) => !skill.persona)

  return (
    <div>
      <PageHeader
        eyebrow="Skills & personas"
        title="Reusable teaching behaviour you control"
        description="Local Markdown skills and teacher personas. Imported skills stay unapproved until you explicitly review and approve them; nothing in them is ever executed."
        actions={
          <>
            <Button variant="ghost" onClick={() => setImportOpen(true)}><Upload size={14} /> Import Markdown</Button>
            <Button variant="primary" onClick={openCreate}><Plus size={14} /> New skill</Button>
          </>
        }
      />

      {error && <ErrorNotice message={error} />}
      {loading ? <LoadingBlock /> : (
        <div className="space-y-6">
          <section>
            <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted">Personas ({personas.length})</h2>
            <div className="grid gap-2.5 md:grid-cols-2 xl:grid-cols-3">
              {personas.map((skill) => <SkillCard key={skill.id} skill={skill} onEdit={openEdit} onToggle={toggle} onDelete={setDeleteTarget} />)}
            </div>
          </section>
          <section>
            <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted">Skills ({plainSkills.length})</h2>
            {plainSkills.length === 0 ? (
              <EmptyState icon={<FileText size={18} />} title="No plain skills yet" description="Import a Markdown skill or create your own." />
            ) : (
              <div className="grid gap-2.5 md:grid-cols-2 xl:grid-cols-3">
                {plainSkills.map((skill) => <SkillCard key={skill.id} skill={skill} onEdit={openEdit} onToggle={toggle} onDelete={setDeleteTarget} />)}
              </div>
            )}
          </section>
        </div>
      )}

      <Modal
        open={modalOpen}
        onClose={closeModal}
        title={editing ? `Edit ${editing.name}` : 'New skill'}
        description="Markdown instructions loaded into a teaching session only when approved and enabled."
        size="lg"
        footer={<><Button variant="ghost" onClick={closeModal}>Cancel</Button><Button variant="primary" loading={busy} onClick={() => void save()} disabled={!form.name.trim()}>Save</Button></>}
      >
        <div className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Name"><Input value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></Field>
            <Field label="Description"><Input value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} /></Field>
          </div>
          <Field label="Instructions (Markdown)" hint="Describe behaviour: how to question, correct, cite, and what never to do.">
            <Textarea rows={12} value={form.content} onChange={(event) => setForm({ ...form, content: event.target.value })} className="font-mono text-xs" />
          </Field>
          <label className="flex items-center gap-2 text-xs text-ink">
            <input type="checkbox" checked={form.persona} onChange={(event) => setForm({ ...form, persona: event.target.checked })} className="accent-[hsl(var(--accent))]" />
            This is a persona (a teacher voice) rather than a tool skill
          </label>
        </div>
      </Modal>

      <Modal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        title="Import a skill"
        description="Paste a Markdown skill. Frontmatter (name, description, persona) is read, but approval claims inside the file are ignored."
        footer={<><Button variant="ghost" onClick={() => setImportOpen(false)}>Cancel</Button><Button variant="primary" loading={busy} onClick={() => void importSkill()} disabled={importText.trim().length < 10}>Import as unapproved</Button></>}
      >
        <div className="space-y-3">
          <div className="rounded-xl border border-warning/30 bg-warning/5 p-3 text-[11px] leading-5 text-muted">
            <p className="flex items-center gap-1.5 font-medium text-warning"><ShieldAlert size={12} /> Untrusted input</p>
            Imported instructions can try to manipulate the teacher. They are stored unapproved and are never loaded until you read them and approve them.
          </div>
          <Field label="Markdown">
            <Textarea rows={12} value={importText} onChange={(event) => setImportText(event.target.value)} className="font-mono text-xs" placeholder={'---\nname: My coach\ndescription: ...\n---\nInstructions…'} />
          </Field>
        </div>
      </Modal>

      <ConfirmDialog
        open={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => void remove()}
        title="Delete this skill?"
        danger
        confirmLabel="Delete"
        description={<span className="text-ink">{deleteTarget?.name}</span>}
      />
    </div>
  )
}

function SkillCard({
  skill, onEdit, onToggle, onDelete,
}: {
  skill: Skill
  onEdit: (skill: Skill) => void
  onToggle: (skill: Skill, field: 'approved' | 'enabled') => Promise<void>
  onDelete: (skill: Skill) => void
}) {
  return (
    <Card data-skill={skill.name} className="group flex flex-col p-4">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="truncate text-xs font-semibold text-ink">{skill.name}</p>
          <p className="mt-0.5 line-clamp-2 text-[10px] leading-4 text-muted">{skill.description}</p>
        </div>
        <span className="text-accent"><Sparkles size={14} /></span>
      </div>
      <div className="mt-2 flex flex-wrap gap-1">
        {skill.approved ? <Badge tone="success"><CheckCircle2 size={9} /> approved</Badge> : <Badge tone="warning">unapproved</Badge>}
        {skill.enabled ? <Badge tone="outline">enabled</Badge> : <Badge tone="outline">disabled</Badge>}
        {skill.builtin ? <Badge>built-in</Badge> : null}
      </div>
      <p className="mt-2 line-clamp-3 text-[10px] leading-4 text-muted">{skill.content}</p>
      <div className="mt-auto flex flex-wrap items-center gap-1 pt-3">
        <Button size="sm" variant="ghost" onClick={() => onEdit(skill)}>Edit</Button>
        <Button size="sm" variant="ghost" onClick={() => void onToggle(skill, 'approved')}>{skill.approved ? 'Unapprove' : 'Approve'}</Button>
        <Button size="sm" variant="ghost" onClick={() => void onToggle(skill, 'enabled')}>{skill.enabled ? 'Disable' : 'Enable'}</Button>
        <a href={`/api/skills/${skill.id}/export`} download className="ml-auto rounded-md p-1.5 text-muted hover:bg-surface-2 hover:text-ink" aria-label={`Export ${skill.name}`}><Download size={12} /></a>
        {!skill.builtin && <button onClick={() => onDelete(skill)} className="rounded-md p-1.5 text-muted hover:bg-surface-2 hover:text-danger" aria-label={`Delete ${skill.name}`}><Trash2 size={12} /></button>}
      </div>
      <p className="mt-1 text-[9px] text-muted">updated {relativeTime(skill.updated_at)}</p>
    </Card>
  )
}
