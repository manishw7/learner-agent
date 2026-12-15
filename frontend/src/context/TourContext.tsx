import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react'
import { TOURS, type TourId } from '../data/tours'

interface ActiveTour {
  id: TourId
  index: number
}

interface TourContextValue {
  active: ActiveTour | null
  startTour: (id: TourId, options?: { restart?: boolean }) => void
  stopTour: () => void
  next: () => void
  previous: () => void
  completed: (id: TourId) => boolean
  savedIndex: (id: TourId) => number | null
}

const TourContext = createContext<TourContextValue | null>(null)
const INDEX_KEY = (id: TourId) => `learner.tour.${id}.index`
const DONE_KEY = (id: TourId) => `learner.tour.${id}.done`

export function TourProvider({ children }: { children: ReactNode }) {
  const [active, setActive] = useState<ActiveTour | null>(null)

  const startTour = useCallback((id: TourId, options?: { restart?: boolean }) => {
    const steps = TOURS[id].steps.length
    let index = 0
    if (!options?.restart) {
      const saved = Number(localStorage.getItem(INDEX_KEY(id)) ?? 0)
      if (Number.isFinite(saved) && saved > 0 && saved < steps) index = saved
    }
    localStorage.removeItem(DONE_KEY(id))
    localStorage.setItem(INDEX_KEY(id), String(index))
    setActive({ id, index })
  }, [])

  const stopTour = useCallback(() => {
    setActive(null)
  }, [])

  const next = useCallback(() => {
    setActive((current) => {
      if (!current) return null
      const steps = TOURS[current.id].steps.length
      if (current.index + 1 >= steps) {
        localStorage.setItem(DONE_KEY(current.id), '1')
        localStorage.removeItem(INDEX_KEY(current.id))
        return null
      }
      localStorage.setItem(INDEX_KEY(current.id), String(current.index + 1))
      return { ...current, index: current.index + 1 }
    })
  }, [])

  const previous = useCallback(() => {
    setActive((current) => {
      if (!current || current.index === 0) return current
      localStorage.setItem(INDEX_KEY(current.id), String(current.index - 1))
      return { ...current, index: current.index - 1 }
    })
  }, [])

  const completed = useCallback((id: TourId) => localStorage.getItem(DONE_KEY(id)) === '1', [])
  const savedIndex = useCallback((id: TourId) => {
    const raw = localStorage.getItem(INDEX_KEY(id))
    if (!raw || localStorage.getItem(DONE_KEY(id)) === '1') return null
    const index = Number(raw)
    return Number.isFinite(index) && index > 0 ? index : null
  }, [])

  const value = useMemo<TourContextValue>(
    () => ({ active, startTour, stopTour, next, previous, completed, savedIndex }),
    [active, startTour, stopTour, next, previous, completed, savedIndex],
  )
  return <TourContext.Provider value={value}>{children}</TourContext.Provider>
}

export function useTour(): TourContextValue {
  const context = useContext(TourContext)
  if (!context) throw new Error('useTour must be used inside TourProvider')
  return context
}
