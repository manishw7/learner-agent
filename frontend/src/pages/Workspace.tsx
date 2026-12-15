import { useEffect, useId, useState } from 'react'
import { useLocation, useParams } from 'react-router-dom'
import { BookOpen, Boxes, CheckCircle2, Compass, Lightbulb, Loader2, ShieldCheck, Sparkles, TriangleAlert, Workflow } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../context/AppContext'
import type { CapabilityRun } from '../lib/types'
import { PageHeader, SectionHeading } from '../components/ui/Page'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge, EmptyState, ErrorNotice, ProgressBar } from '../components/ui/Feedback'
import { Field, Select, Textarea } from '../components/ui/Form'
import { BarChart } from '../components/ui/Charts'
import { cn } from '../lib/utils'

type Mode = 'solve' | 'research' | 'visualize'

const CONFIG: Record<Mode, { capability: string; title: string; eyebrow: string; description: string; placeholder: string; icon: React.ReactNode; deep: boolean }> = {
  solve: {
    capability: 'solve', title: 'Solve a problem', eyebrow: 'AI workspace · Solve',
    description: 'Understand, plan, work step by step, verify with Python, then get an independent follow-up.',
    placeholder: 'e.g. Solve 3x² − 12x + 9 = 0 and explain each step.',
    icon: <Lightbulb size={15} />, deep: true,
  },
  research: {
    capability: 'research_local', title: 'Research your library', eyebrow: 'AI workspace · Local research',
    description: 'Decomposes your question, retrieves local sources, and writes a cited report with disagreements and gaps.',
    placeholder: 'e.g. How do the documents I uploaded define attention masking?',
    icon: <BookOpen size={15} />, deep: true,
  },
  visualize: {
    capability: 'visualize', title: 'Visualise an idea', eyebrow: 'AI workspace · Visualize',
    description: 'Safe diagrams, tables, timelines and charts. No generated HTML or JavaScript is executed.',
    placeholder: 'e.g. Draw a concept map of how backpropagation flows through a network.',
    icon: <Workflow size={15} />, deep: false,
  },
}

function sanitizeSvg(svg: string): string {
  const parsed = new DOMParser().parseFromString(svg, 'image/svg+xml')
  parsed.querySelectorAll('script, foreignObject, iframe, object, embed').forEach((element) => element.remove())
  parsed.querySelectorAll('*').forEach((element) => {
    for (const attribute of Array.from(element.attributes)) {
      if (/^on/i.test(attribute.name) || /javascript:/i.test(attribute.value)) {
        element.removeAttribute(attribute.name)
      }
    }
  })
  return new XMLSerializer().serializeToString(parsed.documentElement)
}

export function Mermaid({ code, className }: { code: string; className?: string }) {
  const { theme } = useApp()
  const [svg, setSvg] = useState('')
  const [error, setError] = useState('')
  const rawId = useId().replace(/[^a-zA-Z0-9]/g, '')
  useEffect(() => {
    let cancelled = false
    setError('')
    import('mermaid')
      .then(async ({ default: mermaid }) => {
        mermaid.initialize({ startOnLoad: false, securityLevel: 'strict', theme: theme === 'light' ? 'default' : 'dark' })
        const rendered = await mermaid.render(`mermaid${rawId}`, code)
        return rendered.svg
      })
      .then((output) => { if (!cancelled) setSvg(sanitizeSvg(output)) })
      .catch((err) => { if (!cancelled) setError(String(err).slice(0, 300)) })
    return () => { cancelled = true }
  }, [code, rawId, theme])
  if (error) {
    return (
      <div className={cn('rounded-xl border border-warning/30 bg-warning/5 p-3 text-[11px] leading-5 text-muted', className)}>
        <p className="font-medium text-warning">Diagram could not be rendered safely.</p>
        <pre className="mt-1 overflow-x-auto whitespace-pre-wrap text-[10px]">{code}</pre>
      </div>
    )
  }
  if (!svg) return <div className="flex items-center gap-2 py-6 text-xs text-muted"><Loader2 size={13} className="animate-spin" /> Rendering diagram…</div>
  return <div className={cn('overflow-auto rounded-xl border border-border bg-surface p-3', className)} dangerouslySetInnerHTML={{ __html: svg }} />
}

function SolveView({ output }: { output: Record<string, unknown> }) {
  const verification = (output.verification ?? {}) as Record<string, unknown>
  const steps = (output.steps ?? []) as { title: string; work: string }[]
  const status = String(verification.status ?? '')
  return (
    <div className="space-y-4">
      <Card className="p-5">
        <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Understanding</p>
        <p className="mt-1 text-[13px] leading-6 text-ink">{String(output.understanding ?? '')}</p>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <div className="rounded-xl border border-border p-3">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Known</p>
            <ul className="mt-1 list-disc pl-4 text-[11px] leading-5 text-muted">{((output.knowns ?? []) as string[]).map((item, index) => <li key={index}>{item}</li>)}</ul>
          </div>
          <div className="rounded-xl border border-border p-3">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">To establish</p>
            <ul className="mt-1 list-disc pl-4 text-[11px] leading-5 text-muted">{((output.unknowns ?? []) as string[]).map((item, index) => <li key={index}>{item}</li>)}</ul>
          </div>
        </div>
      </Card>
      <Card className="p-5">
        <SectionHeading title="Plan" description="Committed before the steps are executed." />
        <ol className="list-decimal space-y-1 pl-5 text-[12px] leading-6 text-muted">{((output.plan ?? []) as string[]).map((item, index) => <li key={index}>{item}</li>)}</ol>
      </Card>
      <div className="space-y-2">
        {steps.map((step, index) => (
          <Card key={index} className="p-4">
            <p className="text-xs font-semibold text-ink">{index + 1}. {step.title}</p>
            <p className="mt-1 whitespace-pre-wrap text-[12px] leading-6 text-muted">{step.work}</p>
          </Card>
        ))}
      </div>
      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Final answer</p>
            <p className="mt-1 font-display text-xl font-semibold text-ink">{String(output.final_answer ?? '')}</p>
          </div>
          <Badge tone={status === 'verified' ? 'success' : status === 'mismatch' ? 'danger' : 'warning'}>
            {status === 'verified' ? <CheckCircle2 size={10} /> : <TriangleAlert size={10} />} Python verification: {status}
          </Badge>
        </div>
        {status === 'mismatch' && (
          <p className="mt-2 text-[11px] leading-5 text-danger">
            The model's verification expression evaluates to {String(verification.value)} but the final answer claims {String(verification.claimed)}. Treat the answer as suspect.
          </p>
        )}
        {verification.expression ? <p className="mt-2 font-mono text-[10px] text-muted">{String(verification.expression)}</p> : null}
      </Card>
      <Card className="p-5">
        <SectionHeading title="Your turn" description="An independent follow-up of the same kind." />
        <p className="text-[13px] leading-6 text-ink">{String(output.follow_up_problem ?? '')}</p>
        <details className="mt-2 text-[11px] text-muted"><summary className="cursor-pointer">Show answer after trying</summary><p className="mt-1 text-ink">{String(output.follow_up_answer ?? '')}</p></details>
      </Card>
    </div>
  )
}

function ResearchView({ output }: { output: Record<string, unknown> }) {
  const findings = (output.findings ?? []) as { claim: string; sources: { marker: string; title: string; citation: string }[] }[]
  const sources = (output.sources ?? []) as { marker: string; title: string; citation: string }[]
  return (
    <div className="space-y-4">
      <Card className="p-5">
        <h2 className="font-display text-xl font-semibold">{String(output.title ?? '')}</h2>
        <p className="mt-1 text-[13px] leading-6 text-muted">{String(output.executive_summary ?? '')}</p>
        <div className="mt-2 flex flex-wrap gap-1">{((output.subquestions ?? []) as string[]).map((item) => <Badge key={item} tone="outline">{item}</Badge>)}</div>
      </Card>
      <Card className="p-5">
        <SectionHeading title="Findings" description="Every finding names the sources it came from." />
        {findings.length === 0 ? <p className="text-xs text-muted">No cited findings were produced.</p> : (
          <ul className="space-y-3">
            {findings.map((finding, index) => (
              <li key={index} className="rounded-xl border border-border p-3">
                <p className="text-[12px] leading-6 text-ink">{finding.claim}</p>
                <div className="mt-1.5 flex flex-wrap gap-1">{finding.sources.map((source) => <Badge key={source.marker} tone="accent">{source.marker} · {source.citation}</Badge>)}</div>
              </li>
            ))}
          </ul>
        )}
      </Card>
      <div className="grid gap-3 md:grid-cols-2">
        <Card className="p-5">
          <SectionHeading title="Disagreements" />
          {((output.disagreements ?? []) as string[]).length === 0 ? <p className="text-xs text-muted">No conflicts detected in the retrieved sources.</p> : <ul className="list-disc space-y-1 pl-4 text-[11px] leading-5 text-muted">{((output.disagreements ?? []) as string[]).map((item, index) => <li key={index}>{item}</li>)}</ul>}
        </Card>
        <Card className="p-5">
          <SectionHeading title="Gaps" />
          <ul className="list-disc space-y-1 pl-4 text-[11px] leading-5 text-muted">{((output.gaps ?? []) as string[]).map((item, index) => <li key={index}>{item}</li>)}</ul>
        </Card>
      </div>
      <Card className="p-5">
        <SectionHeading title="Sources" description="Validated against what was actually retrieved." />
        <ul className="space-y-1 text-[11px]">{sources.map((source) => <li key={source.marker}><span className="font-mono text-accent">{source.marker}</span> {source.citation}</li>)}</ul>
      </Card>
      <Card className="p-4"><p className="text-[12px] leading-6 text-muted">{String(output.conclusion ?? '')}</p></Card>
    </div>
  )
}

function VisualView({ output }: { output: Record<string, unknown> }) {
  const type = String(output.type ?? 'mermaid')
  const table = (output.table ?? {}) as { columns: string[]; rows: string[] }
  const timeline = (output.timeline ?? []) as string[]
  const chart = (output.chart ?? {}) as { labels: string[]; values: number[] }
  const concept = (output.concept_map ?? {}) as { nodes: string[]; edges: string[] }
  const warnings = (output.warnings ?? []) as string[]

  let mermaidCode = String(output.mermaid ?? '')
  if (type === 'concept_map') {
    const lines = ['graph TD']
    concept.nodes.forEach((raw) => {
      const [id, label] = raw.split('|').map((part) => part.trim())
      if (id) lines.push(`  ${id.replace(/[^A-Za-z0-9_]/g, '_')}["${(label || id).replace(/"/g, "'")}"]`)
    })
    concept.edges.forEach((raw) => {
      const [edge, label] = raw.split('|')
      const [from, to] = edge.split('->').map((part) => part.trim())
      if (from && to) lines.push(`  ${from.replace(/[^A-Za-z0-9_]/g, '_')} -->${label ? `|${label.replace(/\|/g, '')}|` : ''} ${to.replace(/[^A-Za-z0-9_]/g, '_')}`)
    })
    mermaidCode = lines.join('\n')
  }

  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-display text-xl font-semibold">{String(output.title ?? '')}</h2>
        <Badge tone="accent">{type}</Badge>
      </div>
      <p className="mt-1 text-[12px] leading-6 text-muted">{String(output.explanation ?? '')}</p>
      <div className="mt-3">
        {(type === 'mermaid' || type === 'concept_map') && mermaidCode && <Mermaid code={mermaidCode} />}
        {type === 'table' && (
          <div className="overflow-x-auto rounded-xl border border-border">
            <table className="w-full text-left text-[11px]">
              <thead className="bg-surface-2/50"><tr>{table.columns.map((column) => <th key={column} className="px-3 py-2 font-semibold">{column}</th>)}</tr></thead>
              <tbody>{table.rows.map((row, index) => <tr key={index} className="border-t border-border">{row.split('|').map((cell, cellIndex) => <td key={cellIndex} className="px-3 py-1.5 text-muted">{cell.trim()}</td>)}</tr>)}</tbody>
            </table>
          </div>
        )}
        {type === 'timeline' && (
          <ol className="relative space-y-3 border-l border-border pl-5">
            {timeline.map((entry, index) => {
              const [date, label, detail] = entry.split('|').map((part) => part.trim())
              return (
                <li key={index} className="relative">
                  <span className="absolute -left-[25px] top-1.5 h-2 w-2 rounded-full bg-accent" />
                  <p className="text-[10px] font-medium text-accent">{date}</p>
                  <p className="text-xs font-medium text-ink">{label}</p>
                  {detail && <p className="text-[11px] leading-5 text-muted">{detail}</p>}
                </li>
              )
            })}
          </ol>
        )}
        {type === 'chart' && chart.labels?.length > 0 && (
          <BarChart data={chart.labels.map((label, index) => ({ label, value: chart.values[index] ?? 0 }))} height={180} />
        )}
      </div>
      {warnings.length > 0 && (
        <div className="mt-3 rounded-xl border border-warning/30 bg-warning/5 p-3 text-[10px] leading-4 text-muted">
          {warnings.map((warning, index) => <p key={index}>• {warning}</p>)}
        </div>
      )}
      <p className="mt-3 flex items-center gap-1.5 text-[10px] text-muted"><ShieldCheck size={11} /> {String(output.render_note ?? '')}</p>
    </Card>
  )
}

export default function Workspace() {
  const { projectId } = useParams()
  const id = Number(projectId)
  const location = useLocation()
  const segment = location.pathname.split('/').filter(Boolean).pop() as Mode
  const mode: Mode = segment === 'research' || segment === 'visualize' ? segment : 'solve'
  const settings = CONFIG[mode]
  const [text, setText] = useState('')
  const [reasoning, setReasoning] = useState<'fast' | 'deep'>('fast')
  const [preferredType, setPreferredType] = useState('')
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<CapabilityRun | null>(null)

  useEffect(() => { setResult(null); setText(''); setError(null) }, [mode])

  const run = async () => {
    setRunning(true)
    setError(null)
    try {
      const input: Record<string, unknown> = { reasoning_mode: reasoning }
      if (mode === 'solve') input.problem = text
      else if (mode === 'research') input.question = text
      else { input.request = text; input.preferred_type = preferredType }
      const data = await api.post<CapabilityRun>(`/projects/${id}/capabilities/${settings.capability}/run`, input)
      setResult(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'The capability failed')
    } finally {
      setRunning(false)
    }
  }

  return (
    <div>
      <PageHeader
        eyebrow={settings.eyebrow}
        title={settings.title}
        description={settings.description}
        actions={<div className="flex items-center gap-2 text-[10px] text-muted"><Compass size={12} /> Capability: <span className="font-mono text-ink">{settings.capability}</span></div>}
      />
      <Card className="p-5">
        <div className="grid gap-3 lg:grid-cols-[1fr_220px]">
          <Field label={mode === 'solve' ? 'Problem' : mode === 'research' ? 'Research question' : 'What should the diagram show?'}>
            <Textarea rows={4} value={text} onChange={(event) => setText(event.target.value)} placeholder={settings.placeholder} />
          </Field>
          <div className="space-y-3">
            <Field label="Reasoning" hint={settings.deep ? 'Deep is recommended for this capability.' : 'Fast is usually enough.'}>
              <Select value={reasoning} onChange={(event) => setReasoning(event.target.value as 'fast' | 'deep')}>
                <option value="fast">Fast</option>
                <option value="deep">Deep</option>
              </Select>
            </Field>
            {mode === 'visualize' && (
              <Field label="Preferred type">
                <Select value={preferredType} onChange={(event) => setPreferredType(event.target.value)}>
                  <option value="">Let the model choose</option>
                  {['mermaid', 'table', 'timeline', 'chart', 'concept_map'].map((type) => <option key={type} value={type}>{type}</option>)}
                </Select>
              </Field>
            )}
            <Button variant="primary" className="w-full" loading={running} disabled={text.trim().length < 3} onClick={() => void run()}>
              <Sparkles size={14} /> Run
            </Button>
          </div>
        </div>
        {running && (
          <div className="mt-3 flex items-center gap-2 rounded-lg border border-border bg-surface-2/40 px-3 py-2 text-[11px] text-muted">
            <Loader2 size={13} className="animate-spin" /> Working locally ({reasoning} mode). {settings.deep && reasoning === 'fast' ? 'Deep would reason longer.' : ''}
          </div>
        )}
        {error && <ErrorNotice className="mt-3" message={error} />}
      </Card>

      <div className="mt-4">
        {running && !result ? (
          <Card className="flex items-center justify-center gap-3 p-10 text-xs text-muted"><Loader2 size={16} className="animate-spin" /> Running {settings.capability}…</Card>
        ) : !result ? (
          <EmptyState icon={settings.icon} title="Nothing run yet" description="Describe the task above. Results are saved in the local capability history." />
        ) : mode === 'solve' ? (
          <SolveView output={result.output} />
        ) : mode === 'research' ? (
          <ResearchView output={result.output} />
        ) : (
          <VisualView output={result.output} />
        )}
      </div>
      {result && (
        <p className="mt-3 flex flex-wrap items-center gap-2 text-[10px] text-muted">
          <Boxes size={11} /> run #{result.run_id} · {(result.duration_ms / 1000).toFixed(1)}s · stages: {result.stages.join(' → ')}
        </p>
      )}
    </div>
  )
}
