import type { ReactNode } from 'react'
import { AlertTriangle, Loader2 } from 'lucide-react'
import { cn } from '../../lib/utils'

export function Spinner({ size = 16, className }: { size?: number; className?: string }) {
  return <Loader2 size={size} className={cn('animate-spin text-muted', className)} />
}

export function LoadingBlock({ label = 'Loading…', className }: { label?: string; className?: string }) {
  return (
    <div className={cn('flex items-center justify-center gap-2 py-12 text-xs text-muted', className)}>
      <Spinner /> {label}
    </div>
  )
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
}: {
  icon?: ReactNode
  title: string
  description?: ReactNode
  action?: ReactNode
  className?: string
}) {
  return (
    <div className={cn('flex flex-col items-center justify-center rounded-xl border border-dashed border-border px-6 py-10 text-center', className)}>
      {icon && <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-xl border border-border bg-surface-2 text-muted">{icon}</div>}
      <p className="text-sm font-medium text-ink">{title}</p>
      {description && <div className="mt-1 max-w-md text-xs leading-5 text-muted">{description}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function ErrorNotice({ message, hint, className, action }: { message: string; hint?: string; className?: string; action?: ReactNode }) {
  return (
    <div className={cn('rounded-xl border border-danger/30 bg-danger/5 p-3.5', className)}>
      <div className="flex items-start gap-2.5">
        <AlertTriangle size={15} className="mt-0.5 shrink-0 text-danger" />
        <div className="min-w-0 text-xs leading-5">
          <p className="font-medium text-danger">{message}</p>
          {hint && <p className="mt-1 text-muted">{hint}</p>}
          {action && <div className="mt-2">{action}</div>}
        </div>
      </div>
    </div>
  )
}

export function ProgressBar({
  value,
  max = 1,
  className,
  tone = 'accent',
  label,
}: {
  value: number
  max?: number
  className?: string
  tone?: 'accent' | 'warning' | 'danger'
  label?: string
}) {
  const ratio = max > 0 ? Math.max(0, Math.min(1, value / max)) : 0
  const tones = { accent: 'bg-accent', warning: 'bg-warning', danger: 'bg-danger' }
  return (
    <div
      className={cn('h-1.5 w-full overflow-hidden rounded-full bg-surface-2', className)}
      role="progressbar"
      aria-valuenow={Math.round(ratio * 100)}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={label}
    >
      <div className={cn('h-full rounded-full transition-all duration-500', tones[tone])} style={{ width: `${ratio * 100}%` }} />
    </div>
  )
}

export function Badge({
  children,
  tone = 'default',
  className,
}: {
  children: ReactNode
  tone?: 'default' | 'accent' | 'success' | 'warning' | 'danger' | 'outline'
  className?: string
}) {
  const tones = {
    default: 'bg-surface-2 text-muted border-border',
    accent: 'bg-accent-soft text-accent border-accent/25',
    success: 'bg-success/10 text-success border-success/25',
    warning: 'bg-warning/10 text-warning border-warning/25',
    danger: 'bg-danger/10 text-danger border-danger/25',
    outline: 'bg-transparent text-muted border-border',
  }
  return (
    <span className={cn('inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium leading-4', tones[tone], className)}>
      {children}
    </span>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('animate-shimmer rounded-md bg-surface-2', className)} />
}
