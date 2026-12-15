import { useId } from 'react'
import { cn } from '../../lib/utils'

export interface Point {
  label: string
  value: number
}

export function BarChart({
  data,
  height = 140,
  className,
  formatValue = (value: number) => String(value),
  tone = 'accent',
}: {
  data: Point[]
  height?: number
  className?: string
  formatValue?: (value: number) => string
  tone?: 'accent' | 'warning'
}) {
  const max = Math.max(1, ...data.map((point) => point.value))
  const color = tone === 'warning' ? 'hsl(var(--warning))' : 'hsl(var(--accent))'
  if (!data.length) return <div className={cn('flex items-center justify-center text-xs text-muted', className)} style={{ height }}>No data yet</div>
  return (
    <div className={cn('w-full', className)}>
      <div className="flex items-end gap-1.5" style={{ height }}>
        {data.map((point, index) => (
          <div key={`${point.label}-${index}`} className="group flex h-full flex-1 flex-col justify-end gap-1">
            <div
              className="w-full rounded-t-[3px] transition-all duration-300 group-hover:opacity-80"
              style={{ height: `${Math.max(point.value ? 3 : 1, (point.value / max) * 100)}%`, background: point.value ? color : 'hsl(var(--surface-2))' }}
              title={`${point.label}: ${formatValue(point.value)}`}
            />
          </div>
        ))}
      </div>
      <div className="mt-2 flex justify-between gap-1 text-[10px] text-muted">
        {data.length > 1 && <span>{data[0].label}</span>}
        {data.length > 2 && <span className="hidden sm:inline">{data[Math.floor(data.length / 2)].label}</span>}
        <span>{data[data.length - 1].label}</span>
      </div>
    </div>
  )
}

export function LineChart({
  data,
  height = 140,
  className,
  formatValue = (value: number) => value.toFixed(2),
}: {
  data: Point[]
  height?: number
  className?: string
  formatValue?: (value: number) => string
}) {
  const gradientId = useId().replace(/:/g, '')
  const width = 400
  const padding = 8
  const max = Math.max(1, ...data.map((point) => point.value))
  const usable = height - padding * 2
  const points = data.map((point, index) => {
    const x = data.length <= 1 ? width / 2 : padding + (index / (data.length - 1)) * (width - padding * 2)
    const y = padding + usable - (point.value / max) * usable
    return { ...point, x, y }
  })
  const line = points.map((point) => `${point.x},${point.y}`).join(' ')
  const area = `0,${height - padding} ${line} ${width},${height - padding}`
  return (
    <div className={cn('w-full', className)}>
      {data.length === 0 ? (
        <div className="flex items-center justify-center text-xs text-muted" style={{ height }}>No data yet</div>
      ) : (
        <svg viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" style={{ height }} className="w-full overflow-visible" role="img" aria-label="Trend chart">
          <defs>
            <linearGradient id={`area-${gradientId}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="hsl(var(--accent))" stopOpacity="0.28" />
              <stop offset="100%" stopColor="hsl(var(--accent))" stopOpacity="0" />
            </linearGradient>
          </defs>
          <polygon points={area} fill={`url(#area-${gradientId})`} />
          <polyline points={line} fill="none" stroke="hsl(var(--accent))" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
          {points.map((point, index) => (
            <circle key={index} cx={point.x} cy={point.y} r="2.4" fill="hsl(var(--accent))" vectorEffect="non-scaling-stroke">
              <title>{`${point.label}: ${formatValue(point.value)}`}</title>
            </circle>
          ))}
        </svg>
      )}
      <div className="mt-1 flex justify-between text-[10px] text-muted">
        {data.length > 1 && <span>{data[0].label}</span>}
        <span>{data[data.length - 1]?.label}</span>
      </div>
    </div>
  )
}

export function Ring({
  value,
  size = 64,
  stroke = 5,
  label,
}: {
  value: number
  size?: number
  stroke?: number
  label?: string
}) {
  const radius = (size - stroke) / 2
  const circumference = 2 * Math.PI * radius
  const ratio = Math.max(0, Math.min(1, value))
  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="hsl(var(--surface-2))" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="hsl(var(--accent))"
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={circumference * (1 - ratio)}
          className="transition-all duration-700"
        />
      </svg>
      <span className="absolute text-[11px] font-semibold text-ink">{label ?? `${Math.round(ratio * 100)}%`}</span>
    </div>
  )
}

export function ActivityStrip({ days }: { days: { day: string; reviews: number; practice: number }[] }) {
  const max = Math.max(1, ...days.map((day) => day.reviews + day.practice))
  return (
    <div className="flex items-end gap-1" aria-label="Recent activity">
      {days.slice().reverse().map((day) => {
        const intensity = (day.reviews + day.practice) / max
        return (
          <div
            key={day.day}
            title={`${day.day}: ${day.reviews} reviews, ${day.practice} practice`}
            className="h-6 w-3 rounded-[3px] border border-border/60"
            style={{ background: intensity ? `hsl(var(--accent) / ${0.2 + intensity * 0.75})` : 'hsl(var(--surface-2))' }}
          />
        )
      })}
    </div>
  )
}
