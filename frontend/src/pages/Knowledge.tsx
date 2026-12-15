import { useCallback, useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import {
  BookOpen,
  FileText,
  Library,
  NotebookPen,
  RefreshCw,
  Search,
  Trash2,
  UploadCloud,
  X,
} from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { Document, Note } from '../lib/types'
import { PageHeader, SectionHeading } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock, ProgressBar, Spinner } from '../components/ui/Feedback'
import { Field, Input, Select, Textarea } from '../components/ui/Form'
import { ConfirmDialog, Modal } from '../components/ui/Modal'
import { formatDateTime, humanBytes } from '../lib/utils'

interface SearchHit {
  id: number
  document_id: number
  document_title: string
  content: string
  page: number | null
  section: string | null
  score: number
  match: string
  citation: string
}

const ACCEPT = '.pdf,.docx,.pptx,.md,.markdown,.txt,.csv,.html,.htm,.py,.js,.ts,.tsx,.jsx,.java,.c,.cpp,.h,.go,.rs,.sql,.json,.yaml,.yml,.toml,.sh'

const STATUS_META: Record<string, { tone: 'success' | 'accent' | 'warning' | 'danger' | 'outline'; label: string }> = {
  ready: { tone: 'success', label: 'indexed' },
  text_only: { tone: 'accent', label: 'text search only' },
  partial: { tone: 'warning', label: 'partially indexed' },
  processing: { tone: 'warning', label: 'processing' },
  pending: { tone: 'warning', label: 'queued' },
  error: { tone: 'danger', label: 'error' },
}

export default function Knowledge() {
  const { projectId } = useParams()
  const id = Number(projectId)
  const { toast } = useApp()
  const [documents, setDocuments] = useState<Document[]>([])
  const [notes, setNotes] = useState<Note[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [uploading, setUploading] = useState(false)
  const [dragging, setDragging] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)
  const [query, setQuery] = useState('')
  const [searching, setSearching] = useState(false)
  const [hits, setHits] = useState<SearchHit[] | null>(null)
  const [viewer, setViewer] = useState<{ document: Document; chunks: { id: number; content: string; page: number | null; section: string | null }[] } | null>(null)
  const [viewerLoading, setViewerLoading] = useState(false)
  const [deleteDoc, setDeleteDoc] = useState<Document | null>(null)
  const [noteOpen, setNoteOpen] = useState(false)
  const [noteForm, setNoteForm] = useState({ title: '', content: '', kind: 'note' })
  const [savingNote, setSavingNote] = useState(false)
  const [deleteNote, setDeleteNote] = useState<Note | null>(null)
  const [reindexing, setReindexing] = useState<number | null>(null)

  const load = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true)
    try {
      const [docData, noteData] = await Promise.all([
        api.get<{ documents: Document[] }>(`/projects/${id}/documents`),
        api.get<{ notes: Note[] }>(`/projects/${id}/notes`),
      ])
      setDocuments(docData.documents)
      setNotes(noteData.notes)
      setError(null)
    } catch (err) {
      if (!quiet) setError(err instanceof Error ? err.message : 'Could not load the library')
    } finally {
      if (!quiet) setLoading(false)
    }
  }, [id])

  useEffect(() => { void load() }, [load])

  useEffect(() => {
    if (!documents.some((document) => document.status === 'pending' || document.status === 'processing')) return
    const timer = window.setInterval(() => void load(true), 2500)
    return () => window.clearInterval(timer)
  }, [documents, load])

  const upload = async (files: FileList | File[]) => {
    const file = files[0]
    if (!file) return
    setUploading(true)
    try {
      const form = new FormData()
      form.append('file', file)
      const result = await api.upload<{ document: Document; duplicate: boolean }>(`/projects/${id}/documents`, form)
      toast(
        result.duplicate ? 'Already in your library' : `${file.name} uploaded`,
        {
          description: result.duplicate
            ? 'Identical content was detected, so nothing was stored twice.'
            : 'Text is extracted locally. Embeddings run if the embedding model is available.',
          tone: 'success',
        },
      )
      await load(true)
    } catch (err) {
      toast('Upload failed', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setUploading(false)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  const search = async () => {
    if (!query.trim()) { setHits(null); return }
    setSearching(true)
    try {
      const data = await api.get<{ results: SearchHit[] }>(`/projects/${id}/library/search?q=${encodeURIComponent(query)}`)
      setHits(data.results)
    } catch (err) {
      toast('Search failed', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setSearching(false)
    }
  }

  const openDocument = async (document: Document) => {
    setViewerLoading(true)
    try {
      const data = await api.get<{ chunks: { id: number; content: string; page: number | null; section: string | null }[] }>(`/documents/${document.id}/chunks?limit=100`)
      setViewer({ document, chunks: data.chunks })
    } catch (err) {
      toast('Could not read the document', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setViewerLoading(false)
    }
  }

  const removeDocument = async () => {
    if (!deleteDoc) return
    await api.delete(`/documents/${deleteDoc.id}`)
    setDeleteDoc(null)
    await load(true)
    toast('Document deleted')
  }

  const reindex = async (document: Document) => {
    setReindexing(document.id)
    try {
      const result = await api.post<{ document: Document }>(`/documents/${document.id}/reindex`)
      toast(
        result.document.status === 'ready' ? 'Document fully indexed' : 'Indexing retry finished with gaps',
        { description: result.document.error ?? undefined, tone: result.document.status === 'ready' ? 'success' : 'default' },
      )
      await load(true)
    } catch (err) {
      toast('Could not retry indexing', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setReindexing(null)
    }
  }

  const saveNote = async () => {
    if (!noteForm.title.trim() || !noteForm.content.trim()) return
    setSavingNote(true)
    try {
      await api.post(`/projects/${id}/notes`, noteForm)
      setNoteOpen(false)
      setNoteForm({ title: '', content: '', kind: 'note' })
      await load(true)
      toast('Note saved', { tone: 'success' })
    } catch (err) {
      toast('Could not save the note', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setSavingNote(false)
    }
  }

  const removeNote = async () => {
    if (!deleteNote) return
    await api.delete(`/notes/${deleteNote.id}`)
    setDeleteNote(null)
    await load(true)
  }

  const totalChunks = documents.reduce((sum, document) => sum + (document.chunk_count ?? 0), 0)

  return (
    <div>
      <PageHeader
        eyebrow="Knowledge library"
        title="Your own materials, made teachable"
        description="PDFs, slides, notes and code stay on this machine. Text is extracted locally, page references are kept, and lessons can be grounded in what you uploaded."
        actions={<Button variant="primary" onClick={() => setNoteOpen(true)}><NotebookPen size={14} /> New note</Button>}
      />

      {error && <ErrorNotice className="mb-4" message={error} />}

      <div className="grid gap-4 lg:grid-cols-[1.35fr_1fr]">
        <div className="space-y-4">
          <div
            onDragOver={(event) => { event.preventDefault(); setDragging(true) }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => { event.preventDefault(); setDragging(false); void upload(event.dataTransfer.files) }}
            className={`flex flex-col items-center justify-center rounded-2xl border border-dashed p-6 text-center transition ${dragging ? 'border-accent bg-accent-soft/30' : 'border-border bg-surface/50'}`}
          >
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-surface-2 text-accent"><UploadCloud size={18} /></div>
            <p className="mt-2 text-xs font-medium text-ink">Drop a file here, or choose one</p>
            <p className="mt-0.5 max-w-md text-[10px] leading-4 text-muted">PDF, DOCX, PPTX, Markdown, TXT, CSV, HTML and code files. Maximum 40 MB. Parsed locally with no upload to any service.</p>
            <input ref={fileRef} type="file" accept={ACCEPT} className="hidden" onChange={(event) => event.target.files && void upload(event.target.files)} />
            <Button size="sm" variant="secondary" className="mt-3" loading={uploading} onClick={() => fileRef.current?.click()}>Choose file</Button>
          </div>

          <Card className="p-5">
            <SectionHeading
              title="Documents"
              description={`${documents.length} file${documents.length === 1 ? '' : 's'} · ${totalChunks} indexed sections`}
            />
            {loading ? <LoadingBlock /> : documents.length === 0 ? (
              <EmptyState icon={<Library size={18} />} title="The library is empty" description="Upload a textbook chapter, your own notes or a codebase file to ground lessons in your material." />
            ) : (
              <ul className="space-y-2">
                {documents.map((document) => {
                  const status = STATUS_META[document.status] ?? STATUS_META.pending
                  return (
                    <li key={document.id} className="flex flex-wrap items-center gap-2 rounded-xl border border-border bg-surface-2/25 px-3 py-2.5">
                      <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-surface text-muted"><FileText size={15} /></span>
                      <button onClick={() => void openDocument(document)} className="min-w-0 flex-1 text-left">
                        <span className="block truncate text-xs font-medium text-ink">{document.title}</span>
                        <span className="block text-[10px] text-muted">
                          {document.filename} · {humanBytes(document.size_bytes)}
                          {document.pages ? ` · ${document.pages} pages` : ''}
                          {document.chunk_count ? ` · ${document.chunk_count} sections` : ''}
                        </span>
                      </button>
                      <Badge tone={status.tone}>{status.label}</Badge>
                      {(document.status === 'pending' || document.status === 'processing') && <Spinner size={12} />}
                      {(document.status === 'text_only' || document.status === 'partial') && (
                        <button
                          onClick={() => void reindex(document)}
                          disabled={reindexing === document.id}
                          className="inline-flex items-center gap-1 rounded-md px-1.5 py-1 text-[10px] text-muted transition hover:bg-surface-2 hover:text-ink disabled:opacity-50"
                          title="Retry embedding with the current embedding model"
                        >
                          {reindexing === document.id ? <Spinner size={11} /> : <RefreshCw size={11} />} Retry indexing
                        </button>
                      )}
                      <button onClick={() => setDeleteDoc(document)} className="rounded-md p-1.5 text-muted hover:bg-surface-2 hover:text-danger" aria-label="Delete document"><Trash2 size={13} /></button>
                      {document.error && <p className={`w-full text-[10px] leading-4 ${document.status === 'error' ? 'text-danger' : 'text-muted'}`}>{document.error}</p>}
                      {(document.chunk_count ?? 0) > 0 && (
                        <div className="w-full">
                          <ProgressBar
                            value={document.indexed_chunks ?? 0}
                            max={Math.max(1, document.chunk_count ?? 1)}
                            tone={document.status === 'ready' ? 'accent' : 'warning'}
                            label="Embedding progress"
                          />
                          <p className="mt-1 text-[9px] text-muted">{document.indexed_chunks ?? 0} of {document.chunk_count} sections embedded · keyword search is always available</p>
                        </div>
                      )}
                    </li>
                  )
                })}
              </ul>
            )}
          </Card>
        </div>

        <div className="space-y-4">
          <Card className="p-5">
            <SectionHeading title="Search the library" description="Hybrid keyword + semantic search, scoped to this project." />
            <form onSubmit={(event) => { event.preventDefault(); void search() }} className="flex gap-2">
              <Input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="e.g. attention masking" aria-label="Search library" />
              <Button type="submit" variant="secondary" loading={searching}><Search size={14} /></Button>
            </form>
            {hits !== null && (
              <div className="mt-3 space-y-2">
                {hits.length === 0 ? <p className="text-[11px] text-muted">No relevant passages found. That usually means the library does not cover it.</p> : hits.map((hit) => (
                  <div key={hit.id} className="rounded-xl border border-border bg-surface-2/25 p-3">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-[10px] font-medium text-accent">{hit.citation}</p>
                      <Badge tone="outline">{hit.match} · {Math.round(hit.score * 100)}</Badge>
                    </div>
                    <p className="mt-1.5 line-clamp-4 whitespace-pre-wrap text-[11px] leading-5 text-muted">{hit.content}</p>
                  </div>
                ))}
              </div>
            )}
            <p className="mt-3 text-[10px] leading-4 text-muted">Documents marked “text search only” were indexed without embeddings, so only keyword matching applies.</p>
          </Card>

          <Card className="p-5">
            <SectionHeading title="Notes & study guides" description="Written here or saved by the teacher." />
            {notes.length === 0 ? (
              <p className="py-2 text-xs text-muted">No notes yet.</p>
            ) : (
              <ul className="space-y-2">
                {notes.slice(0, 8).map((note) => (
                  <li key={note.id} className="group rounded-xl border border-border bg-surface-2/25 p-3">
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-xs font-medium text-ink">{note.title}</p>
                      <button onClick={() => setDeleteNote(note)} className="rounded p-0.5 text-muted opacity-0 transition hover:text-danger group-hover:opacity-100" aria-label="Delete note"><X size={12} /></button>
                    </div>
                    <p className="mt-1 line-clamp-3 whitespace-pre-wrap text-[10px] leading-4 text-muted">{note.content}</p>
                    <p className="mt-1 text-[9px] text-muted">{note.kind} · {formatDateTime(note.updated_at)}</p>
                  </li>
                ))}
              </ul>
            )}
            <Button size="sm" variant="ghost" className="mt-2" onClick={() => setNoteOpen(true)}><NotebookPen size={12} /> Write a note</Button>
          </Card>
        </div>
      </div>

      <Modal
        open={viewer !== null}
        onClose={() => setViewer(null)}
        title={viewer?.document.title ?? 'Document'}
        description={viewer ? `${viewer.chunks.length} sections shown · ${viewer.document.error ?? 'extracted locally'}` : undefined}
        size="lg"
      >
        {viewerLoading ? <LoadingBlock /> : (
          <div className="space-y-3">
            {viewer?.chunks.map((chunk) => (
              <div key={chunk.id} className="rounded-xl border border-border bg-surface-2/20 p-3">
                <div className="flex flex-wrap gap-1.5">
                  {chunk.page && <Badge tone="accent">p.{chunk.page}</Badge>}
                  {chunk.section && <Badge tone="outline">{chunk.section}</Badge>}
                </div>
                <p className="mt-1.5 whitespace-pre-wrap text-[11px] leading-5 text-muted">{chunk.content}</p>
              </div>
            ))}
            {viewer?.chunks.length === 0 && <EmptyState icon={<BookOpen size={18} />} title="No extracted text" description="This file may be empty, scanned or unsupported in parts." />}
          </div>
        )}
      </Modal>

      <Modal
        open={noteOpen}
        onClose={() => setNoteOpen(false)}
        title="New note"
        description="Notes are searchable and can be used as teaching context."
        footer={<><Button variant="ghost" onClick={() => setNoteOpen(false)}>Cancel</Button><Button variant="primary" loading={savingNote} onClick={() => void saveNote()} disabled={!noteForm.title.trim() || !noteForm.content.trim()}>Save note</Button></>}
      >
        <div className="space-y-3">
          <Field label="Title"><Input value={noteForm.title} onChange={(event) => setNoteForm({ ...noteForm, title: event.target.value })} placeholder="Attention masking: key idea" /></Field>
          <Field label="Kind">
            <Select value={noteForm.kind} onChange={(event) => setNoteForm({ ...noteForm, kind: event.target.value })}>
              <option value="note">Note</option>
              <option value="study_guide">Study guide</option>
              <option value="summary">Summary</option>
            </Select>
          </Field>
          <Field label="Content"><Textarea rows={8} value={noteForm.content} onChange={(event) => setNoteForm({ ...noteForm, content: event.target.value })} placeholder="Write what you want future-you to remember…" /></Field>
        </div>
      </Modal>

      <ConfirmDialog
        open={deleteDoc !== null}
        onClose={() => setDeleteDoc(null)}
        onConfirm={() => void removeDocument()}
        title="Delete this document?"
        danger
        confirmLabel="Delete"
        description={<>The stored file and all its extracted sections will be removed. <span className="text-ink">{deleteDoc?.title}</span></>}
      />
      <ConfirmDialog
        open={deleteNote !== null}
        onClose={() => setDeleteNote(null)}
        onConfirm={() => void removeNote()}
        title="Delete this note?"
        danger
        confirmLabel="Delete"
        description={<span className="text-ink">{deleteNote?.title}</span>}
      />
    </div>
  )
}
