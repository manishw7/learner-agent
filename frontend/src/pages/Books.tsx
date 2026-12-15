import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { BookOpen, Library, Plus, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { Book, Document } from '../lib/types'
import { PageHeader } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock, ProgressBar } from '../components/ui/Feedback'
import { Field, Input, Select, Textarea } from '../components/ui/Form'
import { ConfirmDialog, Modal } from '../components/ui/Modal'
import { humanBytes, relativeTime } from '../lib/utils'

export default function Books() {
  const { projectId } = useParams()
  const id = Number(projectId)
  const { toast } = useApp()
  const navigate = useNavigate()
  const [books, setBooks] = useState<Book[]>([])
  const [documents, setDocuments] = useState<Document[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [createOpen, setCreateOpen] = useState(false)
  const [form, setForm] = useState({ title: '', extra_instructions: '', reasoning_mode: 'fast', document_ids: [] as number[] })
  const [creating, setCreating] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<Book | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [bookData, docData] = await Promise.all([
        api.get<{ books: Book[] }>(`/projects/${id}/books`),
        api.get<{ documents: Document[] }>(`/projects/${id}/documents`),
      ])
      setBooks(bookData.books)
      setDocuments(docData.documents.filter((document) => (document.chunk_count ?? 0) > 0))
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load books')
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => { void load() }, [load])

  const create = async () => {
    setCreating(true)
    try {
      const data = await api.post<{ book: Book }>(`/projects/${id}/books`, form)
      setCreateOpen(false)
      setForm({ title: '', extra_instructions: '', reasoning_mode: 'fast', document_ids: [] })
      toast('Book outline created', { description: 'Generate sections as you read.', tone: 'success' })
      navigate(`/books/${data.book.id}`)
    } catch (err) {
      toast('Could not create the book', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    } finally {
      setCreating(false)
    }
  }

  const remove = async () => {
    if (!deleteTarget) return
    try {
      await api.delete(`/books/${deleteTarget.id}?confirm=true`)
      setDeleteTarget(null)
      await load()
    } catch (err) {
      toast('Could not delete', { description: err instanceof Error ? err.message : undefined, tone: 'error' })
    }
  }

  return (
    <div>
      <PageHeader
        eyebrow="Interactive books"
        title="Study books built from your own library"
        description="Select documents and the local model designs a chapter structure. Each section is generated separately, cited against your sources and editable."
        actions={<Button variant="primary" onClick={() => setCreateOpen(true)}><Plus size={14} /> New book</Button>}
      />
      {error && <ErrorNotice message={error} />}
      {loading ? <LoadingBlock /> : books.length === 0 ? (
        <EmptyState
          icon={<BookOpen size={18} />}
          title="No books yet"
          description={documents.length === 0 ? 'Upload documents to the Knowledge Library first, then turn them into a structured book.' : 'Turn your library into a structured, chapter-by-chapter study book.'}
          action={<Button variant="primary" onClick={() => setCreateOpen(true)}><Plus size={13} /> Create a book</Button>}
        />
      ) : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {books.map((book) => (
            <Card key={book.id} className="group flex flex-col p-4">
              <button onClick={() => navigate(`/books/${book.id}`)} className="text-left">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-semibold text-ink">{book.title}</p>
                  <Badge tone={book.status === 'ready' ? 'success' : book.status === 'generating' ? 'warning' : 'outline'}>{book.status}</Badge>
                </div>
                <p className="mt-1 line-clamp-2 min-h-8 text-[11px] leading-4 text-muted">{book.description || 'No description'}</p>
                <div className="mt-3 flex items-center justify-between text-[10px] text-muted">
                  <span>{book.chapters?.length ?? 0} chapters · {book.ready_count ?? 0}/{book.section_count ?? 0} sections written</span>
                  <span>{Math.round((book.progress?.ratio ?? 0) * 100)}% read</span>
                </div>
                <ProgressBar className="mt-1" value={book.progress?.ratio ?? 0} />
                <div className="mt-2 flex flex-wrap gap-1">
                  <Badge>{book.source_document_ids?.length ?? 0} sources</Badge>
                  <Badge tone="outline">{relativeTime(book.updated_at)}</Badge>
                </div>
              </button>
              <div className="mt-3 flex items-center justify-between border-t border-border pt-2">
                <button onClick={() => navigate(`/books/${book.id}`)} className="text-[11px] font-medium text-accent hover:underline">Open reader</button>
                <button onClick={() => setDeleteTarget(book)} className="rounded-md p-1 text-muted opacity-60 hover:bg-surface-2 hover:text-danger group-hover:opacity-100" aria-label={`Delete ${book.title}`}><Trash2 size={12} /></button>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create an interactive book"
        description="The outline is designed from the documents you select. Nothing is loaded whole into one model request."
        size="lg"
        footer={<><Button variant="ghost" onClick={() => setCreateOpen(false)}>Cancel</Button><Button variant="primary" loading={creating} onClick={() => void create()} disabled={form.document_ids.length === 0}>Create outline</Button></>}
      >
        <div className="space-y-3">
          <Field label="Book title (optional)" hint="The model may refine it.">
            <Input value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} placeholder="e.g. Transformers from scratch" />
          </Field>
          <Field label="Source documents" hint="Only text-bearing documents from this project.">
            {documents.length === 0 ? (
              <div className="rounded-xl border border-dashed border-border p-3 text-[11px] text-muted">
                <Library size={13} className="mb-1" /> No processed documents. Upload something in the Knowledge Library first.
              </div>
            ) : (
              <div className="max-h-52 space-y-1 overflow-y-auto rounded-xl border border-border p-2">
                {documents.map((document) => (
                  <label key={document.id} className="flex items-center gap-2 rounded-md px-2 py-1.5 text-[11px] hover:bg-surface-2">
                    <input
                      type="checkbox"
                      checked={form.document_ids.includes(document.id)}
                      onChange={(event) => setForm({
                        ...form,
                        document_ids: event.target.checked
                          ? [...form.document_ids, document.id]
                          : form.document_ids.filter((docId) => docId !== document.id),
                      })}
                      className="accent-[hsl(var(--accent))]"
                    />
                    <span className="min-w-0 flex-1 truncate text-ink">{document.title}</span>
                    <span className="text-[9px] text-muted">{document.chunk_count} sections · {humanBytes(document.size_bytes)}</span>
                  </label>
                ))}
              </div>
            )}
          </Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Reasoning" hint="Deep is recommended for designing a book.">
              <Select value={form.reasoning_mode} onChange={(event) => setForm({ ...form, reasoning_mode: event.target.value })}>
                <option value="fast">Fast</option>
                <option value="deep">Deep</option>
              </Select>
            </Field>
          </div>
          <Field label="Extra instructions">
            <Textarea rows={2} value={form.extra_instructions} onChange={(event) => setForm({ ...form, extra_instructions: event.target.value })} placeholder="e.g. Focus on intuition, keep math minimal, add many examples." />
          </Field>
        </div>
      </Modal>

      <ConfirmDialog
        open={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => void remove()}
        title="Delete this book?"
        danger
        confirmLabel="Delete book"
        description={<span className="text-ink">{deleteTarget?.title}</span>}
      />
    </div>
  )
}
