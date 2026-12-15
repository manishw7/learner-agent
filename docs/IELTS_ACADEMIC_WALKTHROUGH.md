# IELTS Academic walkthrough

End-to-end guide for using Learner Agent as an IELTS Academic teacher. All bands in the app are **AI-estimated practice feedback from a local model**, never official IELTS scores.

## Step 1 – Create the IELTS project

**Where:** Projects → **Start IELTS** (or the first-run welcome → "Start learning IELTS Academic", or `http://127.0.0.1:8000/projects?ielts=1`).

Fill in:
- Project name (default "IELTS Academic").
- Target overall band (a goal, not a prediction).
- Test date (used for the weekly plan and mock cadence).
- Weekly study hours.
- Intensity (light / balanced / intensive).
- Current ability, self-declared (e.g. "comfortable with B2 reading").
- Optional target bands per skill.
- Optional previous results, one per line (history only).

Creating it makes a normal learning project, an IELTS framework record and a **nine-branch Mastery Path**: Listening, Reading, Writing Task 1, Writing Task 2, Speaking, Grammar foundations, Vocabulary foundations, Exam strategy and Full mock examination. Your baseline is **not** taken from these fields; it comes from the diagnostic.

## Step 2 – Run the baseline assessment

**Where:** IELTS project → Curriculum → **Run diagnostic**.

Why: the diagnostic asks you to attempt tasks before any teaching, stores your exact answers and confidence, and classifies each outcome in Python (independent / with help / unsolved). When it finishes, click **Generate a roadmap from this diagnostic**.

To record the baseline in the IELTS workspace, the diagnostic run id can be attached through the API (`POST /api/projects/{id}/ielts/baseline`); the Overview shows "Baseline pending diagnostic" until then.

## Step 3 – Understand the roadmap

**Where:** IELTS Academic → Overview → Mastery Path, and Learning → Curriculum.

- The Mastery Path is a prerequisite graph; each of the nine branches is a node with objectives, a diagnostic question and its own evidence.
- The Curriculum is the linear lesson plan generated from the diagnostic. It is separate and complementary.
- Priorities come from the diagnostic weaknesses, your mistakes and your evidence, not from an equal split.

## Step 4 – Upload study materials

**Where:** Knowledge → Library → drop files or **Choose file**.

Supported: PDF, DOCX, PPTX, Markdown, TXT, CSV, HTML and code. Audio files (MP3/WAV/M4A/OGG/WebM) are stored for playback in listening practice. Everything is parsed locally; page and section references are preserved. Duplicate files are detected by content hash. Large documents index incrementally with a progress bar and a retry button if the embedding model is unavailable.

Generated answers can cite your documents as `[Document, p.N]`; the app never invents a citation.

## Step 5 – First lesson and the teaching room

**Where:** Curriculum → lesson → **Write this lesson**, then AI workspace → **Teaching room**.

- Pick a mode. For IELTS, use Socratic or Research from Library.
- The hint selector has four levels: direction, guided reasoning, simpler example, full explanation. Request a hint when you are stuck, not before trying.
- Ask for the full explanation when a hint chain is not converging; the app records the level used.

Useful prompts:

> "Ask me five IELTS True/False/Not Given questions based on this passage, one at a time. Do not reveal the answer until I answer."

> "Explain the difference between False and Not Given using my uploaded reading material, with two examples."

## Step 6 – Writing Task 2

**Where:** IELTS Academic → **Writing** tab.

1. Choose Task 2 (or Task 1).
2. Keep the sample prompt or paste your own.
3. Write your own essay (minimum 250 words shown for Task 2; under-length is flagged).
4. Click **Get criterion feedback**.

You receive an estimated band per criterion – Task Response, Coherence & Cohesion, Lexical Resource, Grammatical Range & Accuracy – with evidence, grammar corrections, vocabulary upgrades, argument weaknesses and one next exercise. The app does **not** rewrite your essay. Grammar errors become flashcards and a mistake-journal entry.

## Step 7 – Speaking

**Where:** IELTS Academic → **Speaking** tab.

Choose Part 1/2/3, the cue/question, optionally attach a local audio file (playback only) and paste the transcript of what you said. You get estimated bands for Fluency & Coherence, Lexical Resource and Grammatical Range & Accuracy. **Pronunciation is not assessed**: the app says "Not assessed: text only" because it has no local speech analysis. Speak aloud first, then transcribe.

## Step 8 – Immersive reading and Little Tutor

**Where:** Knowledge → Library → a document → **Read** (or `/projects/{id}/reading/{docId}`).

Select a paragraph on the left (or paste it), then use the right-hand Little Tutor: Explain simply, Explain mathematically, Analogy, Real-world example, Test me, Connect to what I know, Find misconceptions, Make flashcards. Highlights and your reading position are saved. Save a valuable answer with **Save as note**.

## Step 9 – Question Bank

**Where:** Practice → **Question Bank**.

Filter by topic/status, create questions manually, generate them, or import from a lesson, mistake, document or tutoring session. Attempt a question in place, convert it into a practice exercise, make an FSRS flashcard, or start a timed exam. Reading and listening items generated in the IELTS page land here with their explanations.

## Step 10 – Mistakes and flashcards

**Where:** Knowledge → Mistake journal; Practice → Flashcards / Review centre.

- Mistakes keep the original answer, correction and retest. Resolve them with a note when you have actually fixed them.
- Flashcards are scheduled by FSRS-6. Rate **Again** (forgot), **Hard** (effort), **Good** (recalled), **Easy** (immediate). Python computes the next date; the model never does.
- IELTS revisions can be generated from writing/speaking attempts, mistakes and weak questions in Overview → **Generate revision cards**.

## Step 11 – Daily planner

**Where:** Home → Today's learning (or the Dashboard plan).

Set the time you actually have (15/30/45/60 minutes). The plan prioritises due reviews, open mistakes, the next lesson, missing roadmap/diagnostic, first practice and independent assessment, and explains every item. It is recalculated when you open it.

## Step 12 – Mock examination

**Where:** IELTS Academic → Plan & Mock → **Start mock**.

The mock assembles reading/listening questions from your bank plus writing and speaking prompts with a countdown. Submitting reading answers reports **accuracy**, never a converted band. Writing and speaking are practised separately with their criterion feedback. A full official-format four-skill mock is not claimed.

## Step 13 – Check progress

**Where:** Insights → Analytics / IELTS Overview.

Keep these apart:
- **Self-reported** – your confidence.
- **Observed** – graded attempts and reviews.
- **AI-estimated** – criterion bands and module mastery estimates.
- **Verified** – independent assessment.

Also visible: hint dependence, calibration (confidence vs observed success), mistakes by category and the review load.

## Step 14 – Plan the next week

**Where:** IELTS Academic → Plan & Mock → This week's plan.

The allocation weights skills by evidence (weak accuracy or lower bands get more), keeps a floor for every skill, and reserves time for reviews and mocks. It explains each allocation and never derives a band from a percentage. Adjust your available hours in the project settings if life changes.

## Honest limitations

- No official band score is produced, ever.
- Writing/speaking bands are local-model estimates and can be miscalibrated; the evidence quotes are there for you to judge.
- Pronunciation cannot be assessed without speech analysis.
- Task 1 image/chart interpretation is prompt-based; there is no vision model.
- Reading/listening items are AI-generated originals, not official Cambridge past papers.
- Timed mocks are practice structures, not an official exam simulation.
