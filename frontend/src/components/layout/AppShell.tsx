import { useEffect, useState } from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import { GraduationCap, Play, Plus, Sparkles, TriangleAlert } from 'lucide-react'
import { useApp } from '../../context/AppContext'
import { useTour } from '../../context/TourContext'
import { Sidebar } from './Sidebar'
import { Topbar } from './Topbar'
import { RightPanel } from './RightPanel'
import { CommandPalette } from './CommandPalette'
import { TourOverlay } from '../tour/TourOverlay'
import { Button } from '../ui/Button'
import { Modal } from '../ui/Modal'

export function AppShell() {
  const { setCommandOpen, serverError, refreshProjects } = useApp()
  const { startTour, savedIndex } = useTour()
  const navigate = useNavigate()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [welcomeOpen, setWelcomeOpen] = useState(() => !localStorage.getItem('learner.onboarded'))
  const location = useLocation()
  const resumeIndex = savedIndex('app')

  const dismissWelcome = () => {
    localStorage.setItem('learner.onboarded', '1')
    setWelcomeOpen(false)
  }
  const beginTour = () => {
    dismissWelcome()
    startTour('app', { restart: true })
  }
  const beginIelts = () => {
    dismissWelcome()
    navigate('/projects?ielts=1')
  }
  const beginProject = () => {
    dismissWelcome()
    navigate('/projects?new=1')
  }

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setCommandOpen(true)
      }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [setCommandOpen])

  useEffect(() => { setMobileOpen(false) }, [location.pathname])

  return (
    <div className="flex h-screen overflow-hidden bg-bg">
      <div className="hidden lg:flex">
        <Sidebar />
      </div>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="absolute inset-0 bg-black/50" onClick={() => setMobileOpen(false)} />
          <div className="relative z-10 h-full animate-fade-in bg-surface">
            <Sidebar onNavigate={() => setMobileOpen(false)} />
          </div>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar onMenu={() => setMobileOpen(true)} />
        {serverError && (
          <div role="alert" className="flex flex-wrap items-center gap-2 border-b border-danger/30 bg-danger/5 px-4 py-2 text-[11px] text-danger">
            <TriangleAlert size={13} />
            <span className="min-w-0 flex-1">
              Cannot reach the local server. Your data is safe on disk; actions will fail until it is back.
              <span className="ml-1 text-muted">{serverError}</span>
            </span>
            <Button size="sm" variant="ghost" onClick={() => void refreshProjects()}>Retry</Button>
          </div>
        )}
        <div className="flex min-h-0 flex-1">
          <main className="min-w-0 flex-1 overflow-y-auto">
            <div key={location.pathname} className="mx-auto w-full max-w-6xl animate-fade-in px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
              <Outlet />
            </div>
          </main>
          <RightPanel />
        </div>
      </div>
      <CommandPalette />
      <TourOverlay />

      <Modal
        open={welcomeOpen}
        onClose={dismissWelcome}
        title="Welcome to Learner Agent"
        description="A local-first learning OS. Everything stays on this machine: no account, no cloud model, no telemetry."
        size="md"
        footer={<Button variant="ghost" onClick={dismissWelcome}>Skip for now</Button>}
      >
        <div className="space-y-2">
          <button onClick={beginTour} className="flex w-full items-start gap-3 rounded-xl border border-accent/30 bg-accent-soft/30 p-3 text-left transition hover:border-accent/60">
            <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-ink"><Play size={15} /></span>
            <span><span className="block text-sm font-semibold text-ink">Take the guided tour</span><span className="mt-0.5 block text-[11px] leading-5 text-muted">A short walk through projects, diagnostics, Mastery Paths, teaching, practice, memory and backups.</span></span>
          </button>
          {resumeIndex !== null && (
            <button onClick={() => { dismissWelcome(); startTour('app') }} className="flex w-full items-center gap-3 rounded-xl border border-border p-3 text-left transition hover:bg-surface-2">
              <Sparkles size={15} className="text-accent" />
              <span className="text-xs font-medium text-ink">Resume the tour at step {resumeIndex + 1}</span>
            </button>
          )}
          <button onClick={beginIelts} className="flex w-full items-start gap-3 rounded-xl border border-border p-3 text-left transition hover:border-accent/30 hover:bg-surface-2/40">
            <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-surface-2 text-accent"><GraduationCap size={15} /></span>
            <span><span className="block text-sm font-semibold text-ink">Start learning IELTS Academic</span><span className="mt-0.5 block text-[11px] leading-5 text-muted">Create an IELTS project with a nine-branch Mastery Path, writing and speaking feedback, reading practice and a weekly plan.</span></span>
          </button>
          <button onClick={beginProject} className="flex w-full items-center gap-3 rounded-xl border border-border p-3 text-left transition hover:bg-surface-2">
            <Plus size={15} className="text-accent" />
            <span className="text-xs font-medium text-ink">Create my first project</span>
          </button>
        </div>
      </Modal>
    </div>
  )
}
