import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { Menu, Moon, PanelRight, Search, Sun } from 'lucide-react'
import { useApp } from '../../context/AppContext'
import { api } from '../../lib/api'
import { cn } from '../../lib/utils'
import type { SystemStatus } from '../../lib/types'

const SECTION_LABELS: Record<string, string> = {
  projects: 'Projects', teach: 'Teaching room', practice: 'Practice centre', curriculum: 'Curriculum',
  review: 'Review centre', flashcards: 'Flashcards', library: 'Knowledge library', mistakes: 'Mistake journal',
  simulations: 'Simulations', analytics: 'Analytics', memory: 'Memory & profile', settings: 'Settings', today: "Today's learning",
}

export function Topbar({ onMenu }: { onMenu: () => void }) {
  const { theme, toggleTheme, rightPanelOpen, setRightPanelOpen, setCommandOpen } = useApp()
  const location = useLocation()
  const navigate = useNavigate()
  const [status, setStatus] = useState<SystemStatus | null>(null)

  useEffect(() => {
    let cancelled = false
    api.get<SystemStatus>('/system/status').then((data) => !cancelled && setStatus(data)).catch(() => !cancelled && setStatus(null))
    return () => { cancelled = true }
  }, [location.pathname])

  const segments = location.pathname.split('/').filter(Boolean)
  const section = segments[0] === 'projects' && segments.length >= 2
    ? SECTION_LABELS[segments[2] ?? ''] ?? 'Project'
    : SECTION_LABELS[segments[0] ?? ''] ?? 'Dashboard'
  const modelReady = status?.ollama.reachable && status?.ollama.chat_model_available

  return (
    <header className="flex h-14 shrink-0 items-center gap-3 border-b border-border bg-bg/80 px-4 backdrop-blur sm:px-6">
      <button onClick={onMenu} className="rounded-md p-1.5 text-muted hover:bg-surface-2 hover:text-ink lg:hidden" aria-label="Open menu">
        <Menu size={18} />
      </button>
      <div className="min-w-0 flex-1">
        <p className="truncate text-[13px] font-semibold tracking-tight text-ink">{section}</p>
      </div>

      <button
        onClick={() => setCommandOpen(true)}
        className="hidden h-8 items-center gap-2 rounded-lg border border-border bg-surface px-2.5 text-xs text-muted transition hover:border-border hover:bg-surface-2 sm:flex"
        aria-label="Search everything"
      >
        <Search size={13} />
        <span>Search everything…</span>
        <kbd className="ml-3 rounded border border-border bg-surface-2 px-1.5 py-0.5 font-mono text-[10px]">⌘K</kbd>
      </button>
      <button onClick={() => setCommandOpen(true)} className="rounded-md p-1.5 text-muted hover:bg-surface-2 hover:text-ink sm:hidden" aria-label="Search">
        <Search size={17} />
      </button>

      <button
        onClick={() => navigate('/settings')}
        className="hidden items-center gap-1.5 rounded-full border border-border px-2.5 py-1 text-[10px] font-medium text-muted transition hover:text-ink md:flex"
        title={modelReady ? `Local model ready: ${status?.ollama.chat_model}` : status?.ollama.error ?? 'Ollama status unknown'}
      >
        <span className={cn('h-1.5 w-1.5 rounded-full', modelReady ? 'bg-success' : status ? 'bg-warning' : 'bg-muted')} />
        {modelReady ? 'Local model' : status?.ollama.reachable ? 'Model missing' : 'Ollama offline'}
      </button>

      <div className="h-5 w-px bg-border" />
      <button onClick={toggleTheme} className="rounded-md p-1.5 text-muted transition hover:bg-surface-2 hover:text-ink" aria-label="Toggle theme">
        {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
      </button>
      <button
        onClick={() => setRightPanelOpen(!rightPanelOpen)}
        className={cn('hidden rounded-md p-1.5 transition hover:bg-surface-2 hover:text-ink xl:block', rightPanelOpen ? 'text-ink' : 'text-muted')}
        aria-label="Toggle context panel"
        aria-pressed={rightPanelOpen}
      >
        <PanelRight size={16} />
      </button>
    </header>
  )
}
