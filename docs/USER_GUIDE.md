# Learner Agent user guide

A local-first learning OS. Everything runs on your Mac against local Ollama models; no account, cloud model or telemetry exists.

## How the app is organised

- **Home** – Dashboard, Today's learning, Projects.
- **Learning** – Curriculum, Mastery Paths, Interactive books, IELTS Academic.
- **Practice** – Question Bank, Practice centre, Review centre, Flashcards, Simulations.
- **Knowledge** – Library, Mistake journal, Memory & profile.
- **AI workspace** – Teaching room, Research, Solve, Visualize, Skills & personas.
- **Insights** – Analytics. **System** – Help, Settings.

The project switcher at the top of the sidebar chooses the active learning project. Project-scoped pages are disabled until one is selected. The right context panel is collapsible.

## Projects

Create a project with a real objective ("hold a 20-minute German conversation"), a start level, a target, a deadline and weekly minutes. The app checks the timeline and warns you when it looks unrealistic. Each project owns its curriculum, memories, mistakes, reviews and IELTS framework; nothing leaks between projects unless you link them explicitly.

## Curriculum and diagnostics

Curriculum holds the editable roadmap. Run a diagnostic first if you want the plan to target real gaps: it stores your original answers and confidence, gives progressive hints, and classifies independent / with-help / unsolved in Python. Generate a roadmap from the objective or from a finished diagnostic. Lessons are written on demand and can be edited.

## Mastery Paths

A prerequisite graph of knowledge points. See [MASTERY_PATH_GUIDE.md](MASTERY_PATH_GUIDE.md). Evidence from practice, FSRS reviews and independent assessments drives status; a single lucky answer is capped.

## Books and immersive reading

- **Interactive books** turn selected library documents into chapters and sections, generated one section at a time with validated citations. Sections are editable; each has its own chat.
- **Immersive reading** opens a document in a split view. Select or paste a passage, then use Little Tutor for explanations, analogies, tests, misconceptions or flashcards. Highlights and reading position are saved. The first question starts a saved tutoring session.

## Question Bank

Complex questions with reference answers, explanations, tags, attempts and review status. Create them manually, generate them with the local model, or import from lessons, mistakes, documents and sessions. Duplicates are detected by normalised text. Questions can be attempted in place, sent to the practice engine, turned into FSRS flashcards, or run as a timed exam.

## Practice, flashcards and review

Practice generates exercises by kind (quiz, math, coding, languages, IELTS/GRE-style tasks, case studies, interviews, teach-back). Numbers are checked by Python, code runs in the sandbox, prose is graded against a rubric. Flashcard review uses FSRS-6; rate Again / Hard / Good / Easy. The Review centre shows what is due; the Question Bank is separate from flashcards by design.

## Mistake journal

Every serious error keeps your answer, confidence, reasoning, correction, hint level, category, concepts and a retest. Mark a mistake resolved with a note, make a flashcard, or export CSV/JSON.

## Teaching room

Nine modes (Socratic, First Principles, Active Recall, Practice, Teach Back, Exam, Simulation, Research from Library, Spaced Review), four hint levels, streaming replies with a Stop button, tool-activity badges and Fast/Deep reasoning per message. Exam mode disables tools and hints. Ending a session summarises it into episodic memory.

## AI workspace

- **Research** works only over your library and returns cited findings, disagreements and gaps.
- **Solve** works a problem explicitly and verifies numeric answers in Python.
- **Visualize** returns safe Mermaid diagrams, tables, timelines or charts – never executable HTML.
- **Skills & personas** are local Markdown instructions. Imported skills stay unapproved until you approve them; only approved and enabled skills influence teaching.

## Memory & profile

See every memory by project and layer, edit, export or delete it, and open **Memory evidence** to see the origin (direct observation vs AI synthesis), linked records and how retrieval ranks it. The retrieval inspector shows FTS, vector, recency and importance components.

## Analytics

Separates self-reported confidence, observed accuracy, AI-estimated mastery and independently verified assessment. It never claims mastery from completed lessons.

## IELTS Academic

Create an IELTS project from Projects → Start IELTS. See [IELTS_ACADEMIC_WALKTHROUGH.md](IELTS_ACADEMIC_WALKTHROUGH.md). All bands are AI estimates; the app never claims an official score.

## Planning, XP and streaks

The daily plan is deterministic: due reviews, open mistakes, the next lesson, missing roadmap/diagnostic, first practice and independent assessment, fitted to your minutes. XP comes from reviews, independent practice, simulations and corrected mistakes – never from chat volume.

## Backups and privacy

Settings → Backup & restore creates a complete archive (database + uploaded documents + manifest/checksums), verifies it, rotates old ones and restores with a safety backup after confirmation. The app binds to 127.0.0.1 only; see [BACKUP_RESTORE.md](BACKUP_RESTORE.md).

## Keyboard

- ⌘K / Ctrl+K – command palette.
- Space – reveal a flashcard; 1–4 – rate it.
- Enter – send a teaching message; Shift+Enter – new line.
- Esc – close dialogs and tours; ←/→ – move through a tour.

## Fast vs Deep

Fast disables hidden reasoning for quick replies. Deep enables it for hard analysis and gets a larger output budget; it is much slower. Switch globally in Settings or per message in the teaching room. Deep is recommended (never forced) for planning, first principles, research and exams.
