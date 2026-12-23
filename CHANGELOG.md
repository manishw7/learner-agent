# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/) and the project uses semantic
versioning once a license and public release exist.

## [Unreleased]

## [1.0.0] - 2026-12-22

First stabilized local release.

### Added
- Capability registry with 11 declarative capabilities, persisted runs and exam submission.
- Mastery Paths: prerequisite graphs, evidence-derived status, independent verification, graph UI and FSRS-linked reviews.
- Interactive books generated incrementally from local documents with validated citations.
- Immersive reading with highlights, saved position and a selection-aware Little Tutor.
- Question Bank distinct from flashcards, with deduplication, attempts and routing into practice, cards and exams.
- Solve, Local Research and Visualize capabilities with Python verification and safe structured rendering.
- Skills and personas as local Markdown with explicit approval gating.
- Memory evidence inspector with origin, linked records and retrieval score explanations.
- IELTS Academic workspace: nine-branch mastery path, criterion-based writing/speaking feedback, reading/listening generation, revision cards, weekly plan and timed mock structure.
- Guided application and IELTS tours, first-run welcome and in-app help guides.
- Document indexing progress, retry, duplicate detection and portable relative storage.
- Complete verified backups including uploaded documents, with rotation and confirmed restore.
- MIT license and third-party notices.
- CI workflow, Playwright suite and teaching-quality evaluation harness.

### Changed
- React Router upgraded to 7.x.
- Startup script refuses foreign port owners, refreshes dependencies and supports a local `.env`.
- Runtime and development Python dependencies are separated.
- Version metadata is centralized.

### Fixed
- Uploaded HTML/Markdown/CSV files are no longer served with executable content types.
- Missing resources return 404 instead of 400.
- Book reading advances across chapter boundaries.
- IELTS feedback uses the standard toast system.
- Connectivity failures are surfaced in the UI.
- Removed dead imports/locals and enforced unused-symbol checks.

### Security
- Hardened macOS sandbox denies personal files and the network outside the run workdir.
- Archived backups validate paths, symlinks, checksums and database integrity before restore.
- Resolved the react-router ReDoS advisory (GHSA-x8j4-g9rr-8j87).

## Earlier history

Iterations 1–3 were developed before this changelog existed; their commits are
in the git history.
