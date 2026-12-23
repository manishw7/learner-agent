export type TourId = 'app' | 'ielts'

export interface TourStep {
  route: string
  selector?: string
  title: string
  body: string
}

export interface TourDefinition {
  title: string
  description: string
  steps: TourStep[]
}

export const TOURS: Record<TourId, TourDefinition> = {
  app: {
    title: 'Welcome to Learner Agent',
    description: 'A short tour of the whole learning OS.',
    steps: [
      { route: '/', selector: '[data-tour="sidebar"]', title: 'One workspace for every subject', body: 'The sidebar groups everything by purpose: your projects, learning, practice, knowledge, AI tools and insights. You can collapse the right-hand context panel at any time.' },
      { route: '/', selector: '[data-tour="nav-home"]', title: 'Home', body: 'Dashboard gives you the big picture, Today\'s learning gives you a realistic plan for the time you have, and Projects holds every independent subject with its own memory and curriculum.' },
      { route: '/', selector: '[data-tour="nav-learning"]', title: 'Learning structures', body: 'Curriculum is the linear roadmap. Mastery Paths are prerequisite graphs of knowledge points. Books turn your own documents into structured study material.' },
      { route: '/', selector: '[data-tour="nav-practice"]', title: 'Practice', body: 'The Question Bank stores complex questions, Practice generates exercises, Flashcards use FSRS scheduling, Review centre runs the daily queue, and Simulations put you inside decisions.' },
      { route: '/', selector: '[data-tour="nav-knowledge"]', title: 'Knowledge', body: 'The Library holds your documents with page references. The Mistake Journal keeps errors with corrections and retests. Memory & profile shows everything the system remembers about you.' },
      { route: '/', selector: '[data-tour="nav-ai"]', title: 'AI workspace', body: 'The Teaching room is the main tutor. Research works only over your library, Solve works problems step by step with Python verification, Visualize makes safe diagrams, and Skills & personas let you shape the teacher.' },
      { route: '/', selector: '[data-tour="nav-insights"]', title: 'Insights', body: 'Analytics separates what you reported, what was observed, what the AI estimates, and what was independently verified. Those are never conflated.' },
      { route: '/', selector: '[data-tour="dashboard-plan"]', title: 'Your daily plan', body: 'This is the answer to "what should I learn today, and why?". It is computed in Python from due reviews, unfinished lessons, open mistakes and your available minutes. Each item explains its reason.' },
      { route: '/projects', selector: 'main h1', title: 'Learning projects', body: 'Every subject is an independent project: German, IELTS, GRE, deep learning, programming. Curriculum, memories, mistakes and reviews stay isolated unless you explicitly link projects.' },
      { route: '/projects', selector: '[data-tour="projects-create"]', title: 'Creating a project', body: 'Describe a real ability you want, not just a topic. Set the starting level, the target, a deadline and weekly time. The app checks whether the timeline is plausible and warns you instead of flattering you.' },
      { route: '/projects', selector: 'main h1', title: 'Goals and diagnostics', body: 'After creating a project, run a cold-start diagnostic in Curriculum. It preserves your original answers and confidence, then classifies independent / with-hint / unsolved in Python.' },
      { route: '/projects', selector: 'main h1', title: 'Curriculum generation', body: 'The local model proposes modules and lessons from your objective and diagnostic; Python validates and stores them. You can edit or regenerate the roadmap without losing the old version.' },
      { route: '/', selector: '[data-tour="nav-learning"]', title: 'Mastery Paths', body: 'A Mastery Path is a dependency graph: linear algebra before backpropagation, grammar before writing. Each node accumulates evidence from practice, reviews and assessments. A single lucky answer cannot master it.' },
      { route: '/', selector: '[data-tour="nav-ai"]', title: 'Teaching room and Socratic dialogue', body: 'Nine teaching modes change the teacher\'s behaviour, from Socratic questioning to closed-book exam. It asks one question at a time and waits for your answer.' },
      { route: '/', selector: '[data-tour="nav-ai"]', title: 'Progressive hints', body: 'Four hint levels: direction, guided reasoning, a simpler example, then a full explanation with a fresh check question. The level you use is recorded, so analytics can see hint dependence.' },
      { route: '/', selector: '[data-tour="nav-practice"]', title: 'Practice and simulations', body: 'Exercises are graded honestly: numbers by Python, code in the sandbox, prose against a rubric. Simulations withhold the outcome until you commit to a decision, a prediction, the risks and the missing information.' },
      { route: '/', selector: '[data-tour="nav-practice"]', title: 'Flashcards and review', body: 'FSRS-6 decides when a card returns based on your own ratings. Python computes every date. Cards come from lessons, mistakes and questions, not every sentence you read.' },
      { route: '/', selector: '[data-tour="nav-knowledge"]', title: 'Mistake journal', body: 'Each mistake keeps your original answer, confidence, reasoning, the correction, the hint level and a retest. Patterns across mistakes drive what the teacher focuses on next.' },
      { route: '/', selector: '[data-tour="nav-insights"]', title: 'Learning analytics', body: 'Accuracy, hint dependence, reviews per day, confidence calibration and module mastery estimates are shown with their sources. Verified assessment is shown separately from AI estimates.' },
      { route: '/', selector: '[data-tour="nav-knowledge"]', title: 'Memory inspector', body: 'You can see what is remembered, why, which attempt or session supports it, which project owns it, and whether it is an observation or an AI synthesis. You can edit, export or delete anything.' },
      { route: '/settings', selector: '[data-tour="settings-backup"]', title: 'Backups and ownership', body: 'Backups are complete local archives: the database plus uploaded documents, a manifest and SHA-256 checksums. Restore verifies everything first and keeps a safety backup. Your data never leaves this machine.' },
      { route: '/settings', selector: 'main h1', title: 'Local model management', body: 'Check Ollama and model availability, choose models, adjust the context window for 16 GB of memory, and switch between Fast and Deep reasoning. Nothing is ever downloaded silently.' },
      { route: '/help', selector: 'main h1', title: 'You are ready', body: 'The written guides live in Help. Start with a project, run a diagnostic, then let the daily plan drive your sessions. You can restart this tour from Help at any time.' },
    ],
  },
  ielts: {
    title: 'IELTS Academic getting started',
    description: 'A practical tour of the IELTS workspace inside this project.',
    steps: [
      { route: '/projects/:projectId/ielts', selector: '[data-tour="ielts-overview"]', title: 'Your IELTS workspace', body: 'This is your IELTS home: target band, test date, baseline, the nine-branch Mastery Path and recent evidence. Every band shown is an AI estimate, never an official score.' },
      { route: '/projects/:projectId/ielts', selector: '[data-tour="ielts-tabs"]', title: 'Five work areas', body: 'Overview tracks the plan. Writing and Speaking give criterion-based feedback. Reading & Listening generate practice from original passages or your transcripts. Plan & Mock holds the weekly plan and timed mock.' },
      { route: '/projects/:projectId/ielts?tab=writing', selector: '[data-tour="ielts-writing"]', title: 'Writing Task 1 and 2', body: 'Choose the task, keep or replace the prompt, and write your own response. The feedback gives an estimated band per criterion with evidence, grammar corrections, vocabulary upgrades and a next exercise. It never rewrites the essay for you.' },
      { route: '/projects/:projectId/ielts?tab=speaking', selector: '[data-tour="ielts-speaking"]', title: 'Speaking', body: 'Practise all three parts with a transcript. You can attach local audio for playback, but pronunciation is explicitly NOT assessed from text. The app will not pretend otherwise.' },
      { route: '/projects/:projectId/ielts?tab=reading', selector: '[data-tour="ielts-reading"]', title: 'Reading practice', body: 'Generate an original passage with mixed IELTS question types. The passage is saved as a note and every question goes into your Question Bank with a page-referenced explanation.' },
      { route: '/projects/:projectId/ielts?tab=reading', selector: '[data-tour="ielts-listening"]', title: 'Listening practice', body: 'Attach a local audio file for playback, paste the transcript, and generate questions from the transcript. No cloud speech service is involved.' },
      { route: '/projects/:projectId/ielts?tab=plan', selector: '[data-tour="ielts-plan"]', title: 'The weekly plan', body: 'Time is weighted by evidence: weaker skills get more, but every skill keeps a floor. Reviews and mock exams get reserved time. No band is ever derived from an accuracy percentage.' },
      { route: '/projects/:projectId/ielts?tab=plan', selector: '[data-tour="ielts-mock"]', title: 'Timed mock examination', body: 'Start a mock to assemble reading questions from your bank, writing prompts and speaking prompts with a countdown. Submitting reports reading accuracy as accuracy, not as a fake IELTS band.' },
      { route: '/projects/:projectId/mastery', selector: '[data-tour="mastery-graph"]', title: 'The IELTS Mastery Path', body: 'Nine branches: Listening, Reading, Writing Task 1, Writing Task 2, Speaking, Grammar, Vocabulary, Exam Strategy and Full Mock. Click any node to practise, create review cards, start a diagnostic session or record evidence.' },
      { route: '/projects/:projectId/teach', selector: '[data-tour="teaching-composer"]', title: 'The AI teaching room', body: 'This is where you ask questions, get Socratic help and use hints. In an IELTS project, try: "Mark my Task 2 introduction against the four criteria, but do not rewrite it."' },
      { route: '/projects/:projectId/library', selector: 'main h1', title: 'Your own study material', body: 'Upload IELTS books, your notes or official-style practice material. Everything is parsed locally, page references are preserved, and generated answers can cite your own documents.' },
      { route: '/projects/:projectId/questions', selector: 'main h1', title: 'Question Bank', body: 'All complex questions live here: generated reading and listening items, questions from documents, lessons, mistakes and tutoring sessions. Filter, attempt, convert to flashcards or practice.' },
      { route: '/projects/:projectId/flashcards', selector: 'main h1', title: 'Revision', body: 'Grammar and vocabulary errors from writing, weak reading items and speaking problems become flashcards. FSRS schedules them, and the Review centre shows what is due.' },
      { route: '/projects/:projectId/mistakes', selector: 'main h1', title: 'Mistake journal', body: 'Every serious IELTS error keeps its correction and retest. Patterns here feed your weekly plan and the teacher\'s context.' },
      { route: '/projects/:projectId/analytics', selector: 'main h1', title: 'Check your progress', body: 'Compare your baseline, observed accuracy, hint dependence and AI-estimated mastery. Independent assessment stays separate. Then return to the IELTS Overview to regenerate your plan.' },
    ],
  },
}
