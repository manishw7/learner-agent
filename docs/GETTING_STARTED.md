# Getting started

## 1. Install and run

```bash
cd /Users/manishwagle/Desktop/Leaner-Agent
./start.sh
```

Open http://127.0.0.1:8000. Prerequisites: Python 3.11+, Node 18+ for building the UI, and Ollama with `qwen3.5:9b` and `embeddinggemma`. The script installs missing dependencies, builds the UI when needed, checks Ollama and starts the local server. Stop it with `./stop.sh`.

## 2. First launch

You will be offered three choices:

- **Take the guided tour** – a walkthrough of the real interface. You can skip, resume later or restart it from Help.
- **Start learning IELTS Academic** – opens the IELTS project creation dialog.
- **Create my first project** – a general learning project.

If you skip, the dashboard shows what to do first.

## 3. Create a project

Projects → New project. Give it a name, a measurable objective, your starting and target level, a deadline and weekly minutes. The timeline check is honest: it warns you if the plan is implausible. Example objectives:

- "Hold a 20-minute everyday conversation in German and understand a B2 article."
- "Explain backpropagation, derive the gradients and implement a small neural network without AI help."
- "Score Band 8 in IELTS Academic."

## 4. Set up the learning loop

1. Open the project → Curriculum → **Run diagnostic** (a handful of questions; your answers are preserved).
2. After finishing, **Generate a roadmap from this diagnostic**.
3. Open a lesson and let the local model write it, or go to the Teaching room.
4. Open **Mastery Paths** and generate a prerequisite graph.
5. Practice, review flashcards, and check the Mistake journal.

## 5. A first 30-minute session

- 5 min: run or resume the diagnostic.
- 15 min: read/generate one lesson and ask the teacher two questions.
- 5 min: one practice exercise.
- 5 min: review the cards that are due.

The dashboard's daily plan does this budgeting for you.

## 6. Where things live

| Need | Go to |
|---|---|
| What to do today | Home → Today's learning |
| Roadmap and lessons | Learning → Curriculum |
| Prerequisite graph | Learning → Mastery Paths |
| Book from documents | Learning → Interactive books |
| IELTS workspace | Learning → IELTS Academic |
| Questions | Practice → Question Bank |
| Reviews | Practice → Review centre |
| Notes and documents | Knowledge → Library |
| Errors and corrections | Knowledge → Mistake journal |
| What the app remembers | Knowledge → Memory & profile |
| Solve/research/diagram | AI workspace |
| Model, backups, privacy | Settings |

## 7. Help

Help & guides renders the written guides and lets you restart either tour. The API documentation is at http://127.0.0.1:8000/api/docs.

## 8. If something is missing

- Ollama offline? Start it with `ollama serve`; the app never falls back to a cloud model.
- A model missing? Settings shows the exact `ollama pull` command.
- Slow on 16 GB? Lower the context window in Settings or use Fast reasoning.
