# Tool registry

Defined in `backend/app/tools/`. Each tool has a Pydantic input schema, a permission level and a handler. Only model-exposed tools are sent to Qwen. Every call is validated, executed and written to `tool_logs` with duration and status.

| Tool | Permission | Exposed to model | Purpose |
|---|---|---|---|
| `get_project_context` | read | yes | Objective, progress, mastery, reviews, weak concepts |
| `list_projects` | read | no | Overview used by the API/UI, not needed by the teacher |
| `update_project` | write | yes | Refine objective/description/target level |
| `search_memory` | read | yes | Hybrid memory search for this project |
| `save_memory` | write | yes | Store a durable insight or strategy |
| `save_mistake` | write | yes | Record an error with correction and retest |
| `update_learner_profile` | write | yes | Display name or a stable preference |
| `get_related_notes` | read | yes | Find notes/memories around a concept |
| `get_next_learning_task` | read | yes | Next lesson, due reviews, open mistake |
| `get_lesson_content` | read | yes | Read stored lesson material |
| `evaluate_answer` | read | yes | Deterministic text/numeric comparison |
| `generate_flashcards` | write | yes | Create cards from a topic |
| `run_python` | execute | yes | Short sandboxed Python check |
| `get_due_reviews` | read | yes | Due counts and card fronts (answers withheld) |
| `schedule_reassessment` | write | yes | Add a retest card; Python sets the date |
| `search_documents` | read | yes | Cited library excerpts |
| `read_document_section` | read | yes | Specific pages/sections of one document |
| `create_study_note` | write | yes | Save a note or study guide |
| `calculate` | read | yes | Safe arithmetic evaluation |
| `verify_numeric_answer` | read | yes | Compute and compare a learner's number |

## Execution loop

`llm.agent_loop` sends tool schemas with the chat request, appends the assistant tool-call message, executes each call, and returns a `role=tool` message containing the JSON result. Invalid JSON, schema violations and handler errors are returned to the model as explicit errors instead of crashing the turn. The loop is capped (default 4 iterations) and then asks for a final answer without tools.

## Safety

- No tool accepts a project id argument: project-scoped tools use the session's project from server state, so the model cannot address another project.
- Destructive operations (project deletion, module/lesson deletion) are **not** exposed to the model; they are UI actions requiring confirmation.
- The database is never exposed as a free-form SQL tool, and there is no unrestricted shell tool.
- `run_python` executes in a separate process:

```
temp cwd → isolated interpreter (-I) → rlimits (CPU, file size, open files, best-effort memory)
→ wall-clock timeout → process-group kill → network denied by sandbox-exec on macOS when available
→ output capped at 20 KB
```

If `sandbox-exec` is unavailable, the run is still resource-limited but network isolation is reported as unavailable in the result (and the UI shows it).

## Adding a tool

1. Create a Pydantic input model and a handler `(ctx, args) -> dict` in the relevant module.
2. Register a `ToolSpec` with a permission and `model_exposed` flag.
3. Keep the description short; tool schemas consume context on a 9B model.
4. Test it through `registry.execute(...)` (the registry logs to the DB).
