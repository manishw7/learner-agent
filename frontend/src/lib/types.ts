export interface Project {
  id: number
  name: string
  description: string
  objective: string
  start_level: string
  target_level: string
  deadline: string | null
  weekly_minutes: number
  status: 'active' | 'archived' | 'completed'
  created_at: string
  updated_at: string
}

export interface ProjectStats {
  lessons_total: number
  lessons_completed: number
  modules_total: number
  modules_completed: number
  mastery: number
  cards_total: number
  cards_due: number
  cards_mature: number
  mistakes_total: number
  mistakes_open: number
  attempts: number
  accuracy: number
  xp: number
  progress_pct: number
  last_session_at: string | null
}

export interface ProjectSummary extends Project {
  stats: ProjectStats
  links: { id: number; name: string; note: string }[]
}

export interface Lesson {
  id: number
  module_id: number
  project_id: number
  title: string
  summary: string
  content?: string
  objectives?: string[]
  kind: 'lesson' | 'practice' | 'assessment'
  status: 'not_started' | 'in_progress' | 'completed'
  order_index: number
  completed_at: string | null
  module_title?: string
}

export interface Module {
  id: number
  curriculum_id: number
  project_id: number
  title: string
  description: string
  objectives: string[]
  prerequisites: string[]
  order_index: number
  status: 'not_started' | 'in_progress' | 'completed'
  mastery: number
  mastery_source: string
  lessons: Lesson[]
}

export interface Curriculum {
  id: number
  project_id: number
  title: string
  summary: string
  rationale: string
  source: string
  version: number
  active: number
  created_at: string
  modules: Module[]
}

export interface ContextPanel {
  project: Project
  stats: ProjectStats
  active_module: { id: number; title: string; status: string; mastery: number } | null
  upcoming_reviews: { count: number; next_due: string | null }
  weak_concepts: { concept: string; count: number }[]
  recent_notes: { id: number; title: string; kind: string; updated_at: string }[]
  next_lesson: { id: number; title: string; module_id: number } | null
  feasibility: { available_hours: number | null; estimated_hours: number | null; warnings: string[] }
}

export interface PlanItem {
  type: string
  project_id: number
  title: string
  reason: string
  estimated_minutes: number
  path: string
  card_count?: number
  mistake_id?: number
  lesson_id?: number
}

export interface DailyPlan {
  date: string
  minutes_requested: number
  minutes_planned: number
  items: PlanItem[]
  notes: string[]
}

export interface Gamification {
  level: number
  xp: number
  level_floor: number
  next_level_at: number
  progress: number
  streak: number
  reviews_total: number
  today: { day: string; reviews: number; practice: number; minutes: number }
  activity: { day: string; reviews: number; practice: number; minutes: number }[]
  achievements: { id: string; title: string; description: string; unlocked: boolean }[]
}

export interface DashboardData {
  date: string
  minutes: number
  projects: {
    project: Project
    stats: ProjectStats
    due_reviews: number
    days_left: number | null
    on_track: boolean | null
    next_lesson: { id: number; title: string; module_title: string } | null
  }[]
  due_reviews: number
  next_review_at: string | null
  plan: DailyPlan
  gamification: Gamification
  recent_sessions: { id: number; project_id: number; mode: string; title: string; started_at: string; ended_at: string | null; project_name: string }[]
  recent_mistakes: { id: number; project_id: number; task: string; error_category: string; created_at: string; project_name: string }[]
  recommendations: PlanItem[]
}

export interface Message {
  id: number
  session_id: number
  project_id: number
  role: 'user' | 'assistant' | 'system' | 'tool'
  content: string
  meta: Record<string, unknown>
  created_at: string
}

export interface Session {
  id: number
  project_id: number
  mode: string
  title: string
  started_at: string
  ended_at: string | null
  summary: string | null
  lesson_id: number | null
  project_name?: string
  message_count?: number
  messages?: Message[]
}

export interface DiagnosticItem {
  id: number
  run_id: number
  question: string
  expected_answer?: string
  answer: string | null
  confidence: number | null
  outcome: 'independent' | 'with_hint' | 'unsolved' | null
  hint_level: number
  feedback: string | null
  misconception: string | null
  similarity?: number
}

export interface DiagnosticRun {
  id: number
  project_id: number
  status: 'in_progress' | 'completed' | 'abandoned'
  summary: string | null
  weaknesses: string[]
  strengths: string[]
  created_at: string
  completed_at: string | null
  items: DiagnosticItem[]
  progress: { answered: number; total: number }
  scores: { total: number; independent: number; with_hint: number; unsolved: number; accuracy: number; hint_dependence: number }
}

export interface Mistake {
  id: number
  project_id: number
  task: string
  learner_answer: string
  confidence: number | null
  reasoning: string
  correct_explanation: string
  hint_level: number
  error_category: string
  related_concepts: string[]
  retest_question: string
  review_date: string | null
  resolved: number
  resolution_note: string | null
  source: string
  created_at: string
  updated_at: string
}

export interface Flashcard {
  id: number
  project_id: number
  front: string
  back: string
  card_type: string
  source: string
  tags: string[]
  due: string
  state: 'learning' | 'review' | 'relearning'
  reps: number
  lapses: number
  stability: number | null
  difficulty: number | null
  last_review: string | null
  created_at: string
}

export interface ReviewCounts {
  total: number
  due: number
  overdue: number
  learning: number
  mature: number
  new: number
}

export interface Document {
  id: number
  project_id: number
  title: string
  filename: string
  ext: string
  size_bytes: number
  pages: number | null
  status: 'pending' | 'processing' | 'ready' | 'text_only' | 'partial' | 'error'
  error: string | null
  chunk_count?: number
  embedded_chunks?: number
  total_chunks?: number
  indexed_chunks?: number
  progress?: number
  created_at: string
  indexed_at: string | null
}

export interface Note {
  id: number
  project_id: number
  document_id: number | null
  title: string
  content: string
  kind: string
  created_at: string
  updated_at: string
}

export interface Simulation {
  id: number
  project_id: number
  title: string
  setting: string
  briefing: string
  decision_prompt: string
  evaluation_criteria: string[]
  basis: 'fictional' | 'source'
  difficulty: string
  created_at: string
  attempt_count?: number
  attempts?: { id: number; score: number; created_at: string }[]
}

export interface AssessmentSpec {
  key: string
  label: string
  description: string
  criteria: { id: string; label: string; description: string; weight: number }[]
  verifier: string
  official: boolean
  disclaimer: string
  levels: string[]
}

export interface Exercise {
  id: number
  project_id: number
  kind: string
  difficulty: string
  prompt: string
  verification: { type: 'none' | 'numeric' | 'code'; starter_code?: string; concepts?: string[] }
  assessment?: AssessmentSpec | null
  calibration_warning?: string | null
  created_at: string
}

export interface Attempt {
  id: number
  exercise_id: number
  project_id: number
  answer: string
  score: number
  feedback: string
  error_category: string | null
  misconception: string | null
  hint_level: number
  independent: number
  created_at: string
  kind?: string
  prompt?: string
}

export interface Memory {
  id: number
  project_id: number | null
  layer: string
  content: string
  importance: number
  source: string
  meta: Record<string, unknown>
  created_at: string
  last_used_at: string | null
  score?: number
  match?: string
  explain?: {
    fts: number
    vector: number
    recency: number
    importance: number
    weights: Record<string, number>
    project_scope: string
    match: string
    score: number
  }
}

export interface SearchResult {
  type: string
  id: number
  title: string
  subtitle: string
  project_id: number | null
  path: string
}

export interface ToolInfo {
  name: string
  description: string
  permission: string
  exposed_to_model: boolean
}

export interface TeachingMode {
  id: string
  label: string
  description: string
  instruction: string
  suggestions: string[]
}

export interface SystemStatus {
  app: { name: string; version: string }
  ollama: {
    url: string
    reachable: boolean
    models: { name: string; size: number; modified_at: string }[]
    chat_model: string
    embedding_model: string
    chat_model_available: boolean
    embedding_model_available: boolean
    error: string | null
  }
  python: string
  platform: string
  data_dir: string
  database: string
  bind_address: string
  cloud_llm_configured: boolean
  telemetry: boolean
}

export interface SettingsData {
  settings: Record<string, string>
  editable_keys: string[]
  ollama_url: string
  data_dir: string
  database: string
  privacy: Record<string, boolean | string>
}

// ---------------------------------------------------------------------------
// Iteration 3: mastery paths, books, reading, question bank, skills, IELTS
// ---------------------------------------------------------------------------

export interface MasteryPrerequisite { id: number; name: string; status: string }

export interface MasteryEvidence {
  id: number
  node_id: number
  kind: string
  score: number
  independent: number
  source_type: string
  source_id: number | null
  note: string
  created_at: string
}

export interface MasteryNode {
  id: number
  path_id: number
  project_id: number
  name: string
  explanation: string
  kind: 'memory' | 'concept' | 'procedure' | 'design'
  objectives: string[]
  related: string[]
  resources: string[]
  diagnostic_question: string
  status: 'not_started' | 'learning' | 'needs_revision' | 'demonstrated' | 'verified'
  mastery_estimate: number
  verified: number
  learner_override: number
  order_index: number
  prerequisites: MasteryPrerequisite[]
  dependents: MasteryPrerequisite[]
  locked: boolean
  evidence?: MasteryEvidence[]
  cards?: { id: number; front: string; back: string; due: string; state: string; tags: string }[]
  questions?: { id: number; question: string; question_type: string; difficulty: string; review_status: string }[]
}

export interface MasteryPath {
  id: number
  project_id: number
  title: string
  objective: string
  status: string
  created_at: string
  updated_at: string
  nodes: MasteryNode[]
  edges: { from: number; to: number }[]
  stats: Record<string, number>
}

export interface MasteryPathSummary {
  id: number
  project_id: number
  title: string
  objective: string
  status: string
  created_at: string
  node_count: number
  verified_count: number
  average_mastery: number
}

export interface BookCitation {
  document_id: number
  title: string
  page: number | null
  section: string | null
  location: string
}

export interface BookSection {
  id: number
  chapter_id: number
  book_id: number
  project_id: number
  title: string
  content?: string
  citations: BookCitation[]
  status: 'pending' | 'generating' | 'ready' | 'error'
  order_index: number
  updated_at: string
}

export interface BookChapter {
  id: number
  book_id: number
  project_id: number
  title: string
  summary: string
  order_index: number
  sections: BookSection[]
}

export interface Book {
  id: number
  project_id: number
  title: string
  description: string
  status: 'outline' | 'generating' | 'ready'
  source_document_ids: number[]
  toc: string[]
  created_at: string
  updated_at: string
  chapters: BookChapter[]
  progress: { sections_read: number; last_section_id: number | null; total_sections: number; ready_sections: number; ratio: number }
  section_count?: number
  ready_count?: number
  sections_read?: number
}

export interface QuestionItem {
  id: number
  project_id: number
  question: string
  question_type: string
  difficulty: string
  subject: string
  topic: string
  reference_answer: string
  explanation: string
  tags: string[]
  source_kind: string
  source_id: number | null
  source_document_id: number | null
  review_status: 'new' | 'learning' | 'review' | 'mastered'
  created_at: string
  updated_at: string
  attempt_count?: number
  average_score?: number
  last_attempt_at?: string | null
  duplicate?: boolean
  attempts?: {
    id: number; answer: string; score: number; correctness: number | null
    confidence: number | null; feedback: string; hint_level: number; created_at: string
  }[]
}

export interface Skill {
  id: number
  name: string
  description: string
  content: string
  persona: number
  approved: number
  enabled: number
  builtin: number
  created_at: string
  updated_at: string
}

export interface CapabilityManifest {
  name: string
  label: string
  description: string
  purpose: string
  required_context: string[]
  tools: string[]
  stages: string[]
  input_schema: Record<string, unknown>
  output_schema: Record<string, unknown>
  persistence: string
  error_recovery: string
  permissions: string[]
  reasoning: 'fast' | 'deep' | 'either'
}

export interface CapabilityRun {
  run_id: number
  capability: string
  output: Record<string, unknown>
  stages: string[]
  duration_ms: number
}

export interface CapabilityRunSummary {
  id: number
  capability: string
  status: string
  stages: string[]
  duration_ms: number
  error: string | null
  created_at: string
  completed_at: string | null
}

export interface IeltsAttempt {
  id: number
  kind: string
  prompt: string
  scores: {
    bands?: Record<string, number | null>
    overall_estimated?: number | null
    official?: boolean
    word_count?: number
    [key: string]: unknown
  }
  created_at: string
}

export interface IeltsView {
  project: Project
  config: {
    target_overall: number
    target_bands: Record<string, number>
    test_date: string | null
    weekly_hours: number
    current_ability: string
    previous_results: Record<string, unknown>[]
    intensity: string
    note: string
  }
  baseline: Record<string, unknown>
  mastery_path: MasteryPath | null
  attempts: IeltsAttempt[]
  question_stats: Record<string, number>
  flashcards: { total: number; due: number }
  disclaimer: string
}
