import { useEffect } from 'react'
import { useParams } from 'react-router-dom'
import { useApp } from '../context/AppContext'
import type { Project } from '../lib/types'

export function useCurrentProject(): { projectId: number | null; project: Project | null } {
  const { projectId: routeId } = useParams()
  const { projects, currentProjectId, setCurrentProjectId } = useApp()
  const parsed = routeId ? Number(routeId) : null

  useEffect(() => {
    if (parsed && parsed !== currentProjectId) setCurrentProjectId(parsed)
  }, [parsed, currentProjectId, setCurrentProjectId])

  // A remembered project that no longer exists (e.g. after a restore) must not
  // be treated as current. A project reached by URL is kept even if archived.
  const remembered = parsed ?? currentProjectId
  const project = remembered ? projects.find((item) => item.id === remembered) ?? null : null
  const projectId = parsed ?? (project ? project.id : null)
  return { projectId, project }
}
