import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  BookOpen,
  Brain,
  CornerDownLeft,
  FileText,
  FolderKanban,
  GraduationCap,
  LayoutDashboard,
  Layers,
  Loader2,
  NotebookPen,
  Plus,
  Search,
  Settings,
} from 'lucide-react'
import { useApp } from '../../context/AppContext'
import { useCurrentProject } from '../../hooks/useCurrentProject'
import { api } from '../../lib/api'
import { cn } from '../../lib/utils'
import type { SearchResult } from '../../lib/types'

const TYPE_ICONS: Record<string, React.ReactNode> = {
  project: <FolderKanban size={14} />,
  lesson: <GraduationCap size={14} />,
  note: <FileText size={14} />,
  flashcard: <Layers size={14} />,
  document: <BookOpen size={14} />,
  mistake: <NotebookPen size={14} />,
  memory: <Brain size={14} />,
}

const TYPE_LABELS: Record<string, string> = {
  project: 'Projects', lesson: 'Lessons', note: 'Notes', flashcard: 'Flashcards',
  document: 'Documents', mistake: 'Mistakes', memory: 'Memories',
}

export function CommandPalette() {
  const { commandOpen, setCommandOpen } = useApp()
  const { projectId } = useCurrentProject()
  const navigate = useNavigate()
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<SearchResult[]>([])
  const [loading, setLoading] = useState(false)
  const [active, setActive] = useState(0)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (commandOpen) {
      setQuery('')
      setResults([])
      setActive(0)
      window.setTimeout(() => inputRef.current?.focus(), 20)
    }
  }, [commandOpen])

  useEffect(() => {
    if (!commandOpen) return
    const trimmed = query.trim()
    if (!trimmed) {
      setResults([])
      setLoading(false)
      return
    }
    setLoading(true)
    const timer = window.setTimeout(() => {
      api.get<{ results: SearchResult[] }>(`/search?q=${encodeURIComponent(trimmed)}`)
        .then((data) => { setResults(data.results); setActive(0) })
        .catch(() => setResults([]))
        .finally(() => setLoading(false))
    }, 180)
    return () => window.clearTimeout(timer)
  }, [query, commandOpen])

  const quickLinks = useMemo(() => {
    const links = [
      { title: 'Dashboard', path: '/', icon: <LayoutDashboard size={14} /> },
      { title: "Today's learning", path: '/today', icon: <GraduationCap size={14} /> },
      { title: 'My learning projects', path: '/projects', icon: <FolderKanban size={14} /> },
      { title: 'Create a new project', path: '/projects?new=1', icon: <Plus size={14} /> },
      ...(projectId ? [
        { title: 'Open teaching room', path: `/projects/${projectId}/teach`, icon: <GraduationCap size={14} /> },
        { title: 'Review due cards', path: `/projects/${projectId}/review`, icon: <Layers size={14} /> },
        { title: 'Open knowledge library', path: `/projects/${projectId}/library`, icon: <BookOpen size={14} /> },
      ] : []),
      { title: 'Memory & profile', path: '/memory', icon: <Brain size={14} /> },
      { title: 'Settings', path: '/settings', icon: <Settings size={14} /> },
    ]
    return links
  }, [projectId])

  const flat = query.trim() ? results : quickLinks.map((link) => ({
    type: 'action', id: 0, title: link.title, subtitle: 'Quick action', project_id: null, path: link.path,
  }))

  useEffect(() => {
    if (!commandOpen) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { event.preventDefault(); setCommandOpen(false) }
      if (event.key === 'ArrowDown') { event.preventDefault(); setActive((index) => Math.min(index + 1, Math.max(0, flat.length - 1))) }
      if (event.key === 'ArrowUp') { event.preventDefault(); setActive((index) => Math.max(0, index - 1)) }
      if (event.key === 'Enter' && flat[active]) {
        event.preventDefault()
        setCommandOpen(false)
        navigate(flat[active].path)
      }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [commandOpen, flat, active, navigate, setCommandOpen])

  if (!commandOpen) return null

  let lastType = ''
  return (
    <div
      className="fixed inset-0 z-[75] flex items-start justify-center bg-black/55 p-4 pt-[10vh] backdrop-blur-[3px]"
      onMouseDown={(event) => event.target === event.currentTarget && setCommandOpen(false)}
    >
      <div role="dialog" aria-modal="true" aria-label="Command palette" className="w-full max-w-xl animate-slide-up overflow-hidden rounded-2xl border border-border bg-surface shadow-lift">
        <div className="flex items-center gap-2.5 border-b border-border px-4">
          <Search size={16} className="text-muted" />
          <input
            ref={inputRef}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search projects, lessons, notes, cards, documents, memories…"
            className="h-12 flex-1 bg-transparent text-sm text-ink outline-none placeholder:text-muted/70"
            aria-label="Search"
          />
          {loading && <Loader2 size={14} className="animate-spin text-muted" />}
          <kbd className="rounded border border-border bg-surface-2 px-1.5 py-0.5 font-mono text-[10px] text-muted">esc</kbd>
        </div>
        <div className="max-h-[55vh] overflow-y-auto p-2">
          {flat.length === 0 && !loading && (
            <p className="px-3 py-8 text-center text-xs text-muted">No matches. Try a different word.</p>
          )}
          {flat.map((item, index) => {
            const showHeader = item.type !== lastType && item.type !== 'action'
            lastType = item.type
            return (
              <div key={`${item.type}-${item.id}-${index}`}>
                {showHeader && (
                  <p className="px-3 pb-1 pt-2 text-[10px] font-semibold uppercase tracking-[0.1em] text-muted/70">
                    {TYPE_LABELS[item.type] ?? item.type}
                  </p>
                )}
                <button
                  onMouseEnter={() => setActive(index)}
                  onClick={() => { setCommandOpen(false); navigate(item.path) }}
                  className={cn(
                    'flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left transition',
                    active === index ? 'bg-surface-2 text-ink' : 'text-muted hover:bg-surface-2/60 hover:text-ink',
                  )}
                >
                  <span className={cn('flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-border', active === index ? 'bg-accent-soft text-accent' : 'bg-surface text-muted')}>
                    {item.type === 'action' ? quickLinks.find((link) => link.path === item.path)?.icon ?? <ArrowRight size={14} /> : TYPE_ICONS[item.type] ?? <ArrowRight size={14} />}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-xs font-medium">{item.title}</span>
                    <span className="block truncate text-[10px] text-muted">{item.subtitle}</span>
                  </span>
                  {active === index && <CornerDownLeft size={12} className="text-muted" />}
                </button>
              </div>
            )
          })}
        </div>
        <div className="flex items-center gap-4 border-t border-border px-4 py-2 text-[10px] text-muted">
          <span>↑↓ navigate</span><span>↵ open</span><span>esc close</span>
        </div>
      </div>
    </div>
  )
}
