import { useEffect } from 'react'
import { useParams } from 'react-router-dom'
import { useApp } from '../context/AppContext'
import type { Project } from '../lib/types'

export function useCurrentProject(): { projectId: number | null; project: Project | null } {
  const { projectId: routeId } = useParams()
  const { projects, currentProjectId, setCurrentProjectId } = useApp()
  const parsed = routeId ? Number(routeId) : null
  const id = parsed ?? currentProjectId

  useEffect(() => {
    if (parsed && parsed !== currentProjectId) setCurrentProjectId(parsed)
  }, [parsed, currentProjectId, setCurrentProjectId])

  const project = id ? projects.find((item) => item.id === id) ?? null : null
  return { projectId: id, project }
}
