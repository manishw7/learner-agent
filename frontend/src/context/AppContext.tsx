import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { X } from 'lucide-react'
import { api } from '../lib/api'
import { cn } from '../lib/utils'
import type { Project } from '../lib/types'

type Theme = 'dark' | 'light'
type ToastTone = 'default' | 'success' | 'error'

interface ToastItem {
  id: number
  title: string
  description?: string
  tone: ToastTone
}

interface AppContextValue {
  projects: Project[]
  refreshProjects: () => Promise<void>
  currentProjectId: number | null
  setCurrentProjectId: (id: number | null) => void
  theme: Theme
  toggleTheme: () => void
  toast: (title: string, options?: { description?: string; tone?: ToastTone }) => void
  commandOpen: boolean
  setCommandOpen: (open: boolean) => void
  rightPanelOpen: boolean
  setRightPanelOpen: (open: boolean) => void
  serverError: string | null
}

const AppContext = createContext<AppContextValue | null>(null)

function initialTheme(): Theme {
  const stored = localStorage.getItem('learner.theme')
  return stored === 'light' ? 'light' : 'dark'
}

function initialProject(): number | null {
  const stored = localStorage.getItem('learner.project')
  const parsed = stored ? Number(stored) : NaN
  return Number.isFinite(parsed) ? parsed : null
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [projects, setProjects] = useState<Project[]>([])
  const [currentProjectId, setCurrentProjectIdState] = useState<number | null>(initialProject)
  const [theme, setTheme] = useState<Theme>(initialTheme)
  const [toasts, setToasts] = useState<ToastItem[]>([])
  const [commandOpen, setCommandOpen] = useState(false)
  const [rightPanelOpen, setRightPanelOpen] = useState(() => localStorage.getItem('learner.rightPanel') !== 'closed')
  const [serverError, setServerError] = useState<string | null>(null)
  const toastId = useRef(0)
  const timers = useRef<number[]>([])

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    document.documentElement.classList.toggle('dark', theme === 'dark')
    localStorage.setItem('learner.theme', theme)
  }, [theme])

  useEffect(() => {
    localStorage.setItem('learner.rightPanel', rightPanelOpen ? 'open' : 'closed')
  }, [rightPanelOpen])

  useEffect(() => () => timers.current.forEach((timer) => window.clearTimeout(timer)), [])

  const refreshProjects = useCallback(async () => {
    try {
      const data = await api.get<{ projects: Project[] }>('/projects?include_archived=false')
      setProjects(data.projects)
      setServerError(null)
    } catch (error) {
      setServerError(error instanceof Error ? error.message : 'Cannot reach the local server')
    }
  }, [])

  useEffect(() => {
    void refreshProjects()
  }, [refreshProjects])

  useEffect(() => {
    const onServerError = (event: Event) => {
      const detail = (event as CustomEvent<string>).detail
      setServerError(detail || 'The local server is not reachable')
    }
    window.addEventListener('learner:server-error', onServerError)
    return () => window.removeEventListener('learner:server-error', onServerError)
  }, [])

  const setCurrentProjectId = useCallback((id: number | null) => {
    setCurrentProjectIdState(id)
    if (id === null) localStorage.removeItem('learner.project')
    else localStorage.setItem('learner.project', String(id))
  }, [])

  const toast = useCallback((title: string, options?: { description?: string; tone?: ToastTone }) => {
    const id = ++toastId.current
    setToasts((current) => [...current, { id, title, description: options?.description, tone: options?.tone ?? 'default' }])
    const timer = window.setTimeout(() => {
      setToasts((current) => current.filter((item) => item.id !== id))
    }, 4800)
    timers.current.push(timer)
  }, [])

  const toggleTheme = useCallback(() => setTheme((current) => (current === 'dark' ? 'light' : 'dark')), [])
  const dismissToast = (id: number) => setToasts((current) => current.filter((item) => item.id !== id))

  const value = useMemo<AppContextValue>(
    () => ({
      projects,
      refreshProjects,
      currentProjectId,
      setCurrentProjectId,
      theme,
      toggleTheme,
      toast,
      commandOpen,
      setCommandOpen,
      rightPanelOpen,
      setRightPanelOpen,
      serverError,
    }),
    [projects, refreshProjects, currentProjectId, setCurrentProjectId, theme, toggleTheme, toast, commandOpen, rightPanelOpen, serverError],
  )

  return (
    <AppContext.Provider value={value}>
      {children}
      <div aria-live="polite" className="pointer-events-none fixed bottom-4 right-4 z-[80] flex w-[min(92vw,360px)] flex-col gap-2">
        {toasts.map((item) => (
          <div
            key={item.id}
            className={cn(
              'pointer-events-auto animate-slide-up rounded-xl border bg-surface p-3.5 shadow-lift',
              item.tone === 'error' ? 'border-danger/40' : item.tone === 'success' ? 'border-success/40' : 'border-border',
            )}
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className={cn('text-sm font-medium', item.tone === 'error' ? 'text-danger' : item.tone === 'success' ? 'text-success' : 'text-ink')}>
                  {item.title}
                </p>
                {item.description && <p className="mt-1 text-xs leading-5 text-muted">{item.description}</p>}
              </div>
              <button onClick={() => dismissToast(item.id)} className="rounded-md p-1 text-muted transition hover:bg-surface-2 hover:text-ink" aria-label="Dismiss">
                <X size={14} />
              </button>
            </div>
          </div>
        ))}
      </div>
    </AppContext.Provider>
  )
}

export function useApp(): AppContextValue {
  const context = useContext(AppContext)
  if (!context) throw new Error('useApp must be used inside AppProvider')
  return context
}
