# Mastery Path guide

A Mastery Path is a prerequisite graph of knowledge points for one learning objective. It answers: *what exactly should I master, in what order, and what evidence do I have?*

## Concepts

Each **knowledge point** (node) has a name, explanation, kind (memory / concept / procedure / design), objectives, related concepts, resources, a diagnostic question, prerequisites and dependents. The path stores directed edges from prerequisite to node. Edges that would create a cycle are rejected in Python.

## Creating a path

**Where:** Learning → Mastery Paths → **Generate path** (or a capability `mastery_path`).

The local model drafts 10–30 nodes from your objective, project memories and library excerpts. Python then:
- validates and de-duplicates names,
- caps the size,
- maps prerequisite names to real nodes,
- drops self-edges, unknown names and any edge that closes a cycle.

The graph is editable afterwards: add/delete nodes, change explanations, and rewrite prerequisites with checkboxes.

## Statuses

| Status | Meaning |
|---|---|
| not_started | No evidence yet |
| learning | Evidence exists, mastery estimate below the demonstrated threshold |
| needs_revision | Recent evidence is weak after earlier success |
| demonstrated | Strong recent evidence, but no independent assessment |
| verified | An independent assessment passed |

A point is **locked** when any prerequisite is not yet demonstrated or verified. Locking is a guide, not a hard block: you can still open and read a locked point.

## How mastery is computed

Python uses a recency-weighted accuracy over the latest attempts (older attempts weigh less), then applies a confidence cap: one lucky answer cannot exceed 0.5, two cannot exceed 0.8. Only independent assessment evidence can set the verified flag. A learner override can change the displayed status, but it is labelled and never counts as verified.

## Recording evidence

Open a node and use any of these:
- **Generate practice** – an exercise tied to this node; submitting it records evidence automatically.
- **Create review cards** – cards tagged `mastery:<id>`; FSRS ratings later become review evidence automatically.
- **Diagnostic session** – opens a teaching session focused on this node's diagnostic question.
- **Record evidence** – manual evidence with kind, score and an "independent" flag.
- **Edit / prerequisites** – correct the graph; add a manual node.

The evidence history shows every event with its score, independence and timestamp.

## Reading the graph

Nodes are grouped by prerequisite depth, left to right. Colour shows status, the bar shows the mastery estimate, a check mark means verified, and dashed borders mean locked. Click any node to open its workspace.

## IELTS blueprint

An IELTS project gets a deterministic nine-branch path: Listening, Reading, Writing Task 1, Writing Task 2, Speaking, Grammar foundations, Vocabulary foundations, Exam strategy and Full mock examination. Grammar and vocabulary are prerequisites of the four skills; Exam strategy follows the skills; the full mock follows strategy.

## Limitations

- The model drafts the graph; it can be conceptually wrong. You are expected to edit it.
- Mastery is an estimate from limited evidence, not measurement. Verified means an independent assessment passed, not that the skill is permanently mastered.
- Reviews use FSRS-6 for card scheduling; the mastery estimate itself is a separate simple policy.
