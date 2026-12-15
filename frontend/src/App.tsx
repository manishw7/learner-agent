import { Link, Route, Routes } from 'react-router-dom'
import { Compass } from 'lucide-react'
import { AppShell } from './components/layout/AppShell'
import { Button } from './components/ui/Button'
import Dashboard from './pages/Dashboard'
import Today from './pages/Today'
import Projects from './pages/Projects'
import ProjectWorkspace from './pages/ProjectWorkspace'
import CurriculumPage from './pages/Curriculum'
import TeachingRoom from './pages/TeachingRoom'
import Practice from './pages/Practice'
import ReviewCentre from './pages/ReviewCentre'
import Flashcards from './pages/Flashcards'
import Knowledge from './pages/Knowledge'
import Mistakes from './pages/Mistakes'
import Simulations from './pages/Simulations'
import Analytics from './pages/Analytics'
import Settings from './pages/Settings'
import MemoryPage from './pages/Memory'
import Mastery from './pages/Mastery'
import Books from './pages/Books'
import BookReader from './pages/BookReader'
import Questions from './pages/Questions'
import Skills from './pages/Skills'
import Ielts from './pages/Ielts'
import Reading from './pages/Reading'
import Workspace from './pages/Workspace'
import Help from './pages/Help'

function NotFound() {
  return (
    <div className="flex min-h-[50vh] flex-col items-center justify-center text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-surface-2 text-accent"><Compass size={22} /></div>
      <h1 className="mt-4 font-display text-2xl font-semibold">This page does not exist</h1>
      <p className="mt-1 max-w-sm text-xs leading-5 text-muted">The route may have moved. Use the command palette (⌘K) or go back to the dashboard.</p>
      <Link to="/" className="mt-4"><Button variant="primary">Back to dashboard</Button></Link>
    </div>
  )
}

export default function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/today" element={<Today />} />
        <Route path="/projects" element={<Projects />} />
        <Route path="/projects/:projectId" element={<ProjectWorkspace />} />
        <Route path="/projects/:projectId/curriculum" element={<CurriculumPage />} />
        <Route path="/projects/:projectId/teach" element={<TeachingRoom />} />
        <Route path="/projects/:projectId/practice" element={<Practice />} />
        <Route path="/projects/:projectId/review" element={<ReviewCentre />} />
        <Route path="/projects/:projectId/flashcards" element={<Flashcards />} />
        <Route path="/projects/:projectId/library" element={<Knowledge />} />
        <Route path="/projects/:projectId/mistakes" element={<Mistakes />} />
        <Route path="/projects/:projectId/simulations" element={<Simulations />} />
        <Route path="/projects/:projectId/analytics" element={<Analytics />} />
        <Route path="/projects/:projectId/mastery" element={<Mastery />} />
        <Route path="/projects/:projectId/books" element={<Books />} />
        <Route path="/books/:bookId" element={<BookReader />} />
        <Route path="/projects/:projectId/questions" element={<Questions />} />
        <Route path="/projects/:projectId/ielts" element={<Ielts />} />
        <Route path="/projects/:projectId/reading/:documentId" element={<Reading />} />
        <Route path="/projects/:projectId/solve" element={<Workspace />} />
        <Route path="/projects/:projectId/research" element={<Workspace />} />
        <Route path="/projects/:projectId/visualize" element={<Workspace />} />
        <Route path="/analytics" element={<Analytics />} />
        <Route path="/memory" element={<MemoryPage />} />
        <Route path="/skills" element={<Skills />} />
        <Route path="/help" element={<Help />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
