import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import {
  BarChart3,
  BookOpen,
  Brain,
  CalendarCheck,
  Check,
  Compass,
  Dumbbell,
  FolderKanban,
  GraduationCap,
  Layers,
  LayoutDashboard,
  Map,
  MessagesSquare,
  NotebookPen,
  RotateCcw,
  Settings,
  X,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { cn } from '../../lib/utils'
import { useApp } from '../../context/AppContext'
import { useCurrentProject } from '../../hooks/useCurrentProject'

function BrandMark() {
  return (
    <svg viewBox="0 0 32 32" className="h-8 w-8" aria-hidden="true">
      <rect width="32" height="32" rx="9" fill="hsl(var(--accent))" />
      <path d="M9 22.5V9.5h4.2c3.6 0 5.8 2.4 5.8 6.5s-2.2 6.5-5.8 6.5H9Z" stroke="hsl(var(--accent-ink))" strokeWidth="2" fill="none" />
      <path d="M21.5 13.5c1.9 0 3 1.3 3 3.2 0 2.6-1.7 4.3-4.3 4.3" stroke="hsl(var(--accent-ink))" strokeWidth="1.6" strokeLinecap="round" fill="none" />
      <circle cx="23" cy="10" r="1.6" fill="hsl(var(--accent-ink))" />
    </svg>
  )
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return <p className="px-3 pb-1 pt-5 text-[10px] font-semibold uppercase tracking-[0.12em] text-muted/70">{children}</p>
}

function Item({
  to,
  icon,
  label,
  disabled,
  onNavigate,
  end,
  badge,
}: {
  to: string
  icon: React.ReactNode
  label: string
  disabled?: boolean
  onNavigate?: () => void
  end?: boolean
  badge?: React.ReactNode
}) {
  if (disabled) {
    return (
      <span className="flex cursor-not-allowed items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] text-muted/45" title="Select a learning project first">
        {icon}
        {label}
      </span>
    )
  }
  return (
    <NavLink
      to={to}
      end={end}
      onClick={onNavigate}
      className={({ isActive }) =>
        cn(
          'group flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors',
          isActive ? 'bg-surface-2 text-ink' : 'text-muted hover:bg-surface-2/60 hover:text-ink',
        )
      }
    >
      {({ isActive }) => (
        <>
          <span className={cn('transition-colors', isActive ? 'text-accent' : 'text-muted group-hover:text-ink')}>{icon}</span>
          <span className="flex-1">{label}</span>
          {badge}
        </>
      )}
    </NavLink>
  )
}

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const { projects, currentProjectId } = useApp()
  const { projectId } = useCurrentProject()
  const navigate = useNavigate()
  const location = useLocation()
  const [switcherOpen, setSwitcherOpen] = useState(false)
  useEffect(() => setSwitcherOpen(false), [location.pathname])
  const active = projectId ?? currentProjectId
  const project = projects.find((item) => item.id === active) ?? null
  const base = project ? `/projects/${project.id}` : ''

  return (
    <aside className="flex h-full w-[252px] shrink-0 flex-col border-r border-border bg-surface/60">
      <div className="flex items-center justify-between px-4 pb-3 pt-5">
        <button onClick={() => { navigate('/'); onNavigate?.() }} className="flex items-center gap-2.5 rounded-lg text-left">
          <BrandMark />
          <span>
            <span className="block font-display text-[17px] font-semibold leading-tight tracking-tight">Learner Agent</span>
            <span className="block text-[10px] font-medium uppercase tracking-[0.14em] text-muted">Personal learning OS</span>
          </span>
        </button>
        <button onClick={onNavigate} className="rounded-md p-1.5 text-muted hover:bg-surface-2 hover:text-ink lg:hidden" aria-label="Close menu">
          <X size={16} />
        </button>
      </div>

      <div className="relative px-3 pt-2">
        <button
          onClick={() => setSwitcherOpen((open) => !open)}
          aria-expanded={switcherOpen}
          aria-haspopup="listbox"
          className="flex w-full items-center gap-2.5 rounded-xl border border-border bg-surface-2/50 px-3 py-2.5 text-left transition hover:bg-surface-2"
        >
          <span className="flex h-7 w-7 items-center justify-center rounded-md bg-accent-soft text-[11px] font-semibold text-accent">
            {project ? project.name.slice(0, 2).toUpperCase() : 'LA'}
          </span>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-xs font-semibold text-ink">{project?.name ?? 'Choose a project'}</span>
            <span className="block truncate text-[10px] text-muted">{project ? project.target_level || 'learning project' : `${projects.length} project${projects.length === 1 ? '' : 's'}`}</span>
          </span>
          <FolderKanban size={14} className="text-muted" />
        </button>
        {switcherOpen && (
          <>
            <div className="fixed inset-0 z-20" onClick={() => setSwitcherOpen(false)} aria-hidden="true" />
            <div role="listbox" aria-label="Switch project" className="absolute left-3 right-3 top-[calc(100%+4px)] z-30 max-h-64 overflow-y-auto rounded-xl border border-border bg-surface p-1 shadow-lift">
            {projects.length === 0 && (
              <p className="px-2.5 py-2 text-[11px] text-muted">No projects yet.</p>
            )}
            {projects.map((entry) => (
              <button
                key={entry.id}
                role="option"
                aria-selected={entry.id === active}
                onClick={() => { navigate(`/projects/${entry.id}`); setSwitcherOpen(false); onNavigate?.() }}
                className={cn(
                  'flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-[11px] transition',
                  entry.id === active ? 'bg-surface-2 text-ink' : 'text-muted hover:bg-surface-2/60 hover:text-ink',
                )}
              >
                <span className="min-w-0 flex-1 truncate">{entry.name}</span>
                {entry.id === active && <Check size={12} className="shrink-0 text-accent" />}
              </button>
            ))}
            <div className="my-1 border-t border-border" />
            <button
              onClick={() => { navigate('/projects'); setSwitcherOpen(false); onNavigate?.() }}
              className="w-full rounded-lg px-2.5 py-2 text-left text-[11px] text-muted transition hover:bg-surface-2/60 hover:text-ink"
            >
              All projects & creation…
            </button>
            </div>
          </>
        )}
      </div>

      <nav className="flex-1 overflow-y-auto px-3 pb-4 no-scrollbar">
        <SectionLabel>Workspace</SectionLabel>
        <Item to="/" end icon={<LayoutDashboard size={15} />} label="Dashboard" onNavigate={onNavigate} />
        <Item to="/today" icon={<CalendarCheck size={15} />} label="Today's learning" onNavigate={onNavigate} />
        <Item to="/projects" icon={<FolderKanban size={15} />} label="My projects" onNavigate={onNavigate} />

        <SectionLabel>This project</SectionLabel>
        <Item to={project ? base : '/projects'} disabled={!project} end icon={<GraduationCap size={15} />} label="Overview" onNavigate={onNavigate} />
        <Item to={project ? `${base}/teach` : '/projects'} disabled={!project} icon={<MessagesSquare size={15} />} label="Teaching room" onNavigate={onNavigate} />
        <Item to={project ? `${base}/practice` : '/projects'} disabled={!project} icon={<Dumbbell size={15} />} label="Practice centre" onNavigate={onNavigate} />
        <Item to={project ? `${base}/curriculum` : '/projects'} disabled={!project} icon={<Map size={15} />} label="Curriculum" onNavigate={onNavigate} />
        <Item to={project ? `${base}/review` : '/projects'} disabled={!project} icon={<RotateCcw size={15} />} label="Review centre" onNavigate={onNavigate} />
        <Item to={project ? `${base}/flashcards` : '/projects'} disabled={!project} icon={<Layers size={15} />} label="Flashcards" onNavigate={onNavigate} />
        <Item to={project ? `${base}/library` : '/projects'} disabled={!project} icon={<BookOpen size={15} />} label="Knowledge library" onNavigate={onNavigate} />
        <Item to={project ? `${base}/mistakes` : '/projects'} disabled={!project} icon={<NotebookPen size={15} />} label="Mistake journal" onNavigate={onNavigate} />
        <Item to={project ? `${base}/simulations` : '/projects'} disabled={!project} icon={<Compass size={15} />} label="Simulations" onNavigate={onNavigate} />
        <Item to={project ? `${base}/analytics` : '/projects'} disabled={!project} icon={<BarChart3 size={15} />} label="Analytics" onNavigate={onNavigate} />

        <SectionLabel>System</SectionLabel>
        <Item to="/memory" icon={<Brain size={15} />} label="Memory & profile" onNavigate={onNavigate} />
        <Item to="/settings" icon={<Settings size={15} />} label="Settings" onNavigate={onNavigate} />
      </nav>

      <div className="border-t border-border px-4 py-3">
        <p className="text-[10px] leading-4 text-muted">
          Local-first. Your data stays in this project folder.
        </p>
      </div>
    </aside>
  )
}
