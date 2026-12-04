# Code Organisation Rules

Approved at M4-R (D-047). These rules apply to M5, M6 and every later milestone. They extend `development.md`; where a global `~/.claude` rule conflicts (for example "many small files" or a fixed file-length limit), this file takes precedence for this project.

## Layout

- **Feature-first.** Product functionality lives in `backend/features/fN_<name>/` and `frontend/src/features/`, organised by the approved modules F1–F6. F0 (`backend/f0_data/`) is the offline data foundation, not a user-facing feature.
- **Create a feature folder only when it holds implemented code.** Do not add empty or placeholder folders.
- **Shared foundations** live in `backend/shared/`:
  - `cricket/`: cricket rules, match state and replay;
  - `history/`: historical queries, matching, reliability and provenance;
  - `db.py`: database access;
  - the AI provider adapter, when M6 introduces it.

  Put code in `shared/` only when more than one feature genuinely uses it. Never copy a shared algorithm into a feature folder.
- **I1–I8 are analytical responsibilities, not folders.** Map them to the feature that owns the output.
- **Next.js routing files** stay in `frontend/src/app/`. Cross-feature UI goes in `frontend/src/shared/`. API types and calls go in `frontend/src/lib/api.ts`.
- **Keep the pinned data intact:** the dataset lock, the pinned snapshot, the research scripts, licences and the git-ignored data folders stay where they are.

## Files

- **One cohesive responsibility per file.** Preparing context, selecting evidence and constructing output for one feature or algorithm belong together. For example, everything for bowling intelligence goes in `f4_player/bowling.py`.
- **When to create a new file:** only for a distinct responsibility, substantial complexity, independent reuse, or a real integration boundary. A new helper, validation, transformation or formatting step is not a reason.
- **Avoid:**
  - single-function files;
  - helper, manager, factory and wrapper layers;
  - duplicate service abstractions;
  - generic `utils` dumping grounds;
  - deep nesting without benefit;
  - circular imports;
  - files that mix unrelated responsibilities.
- **No fixed file-length limit.** Aim for readability and cohesion, not the smallest file count.

## Flow

- **Entry point:** every feature or pipeline has one clearly named entry-point function. For example:
  - `IntelligenceService.generate` for F3 and F4;
  - `f0_data.build.main` for the data build.
- **Order inside a file follows processing order:**
  1. validate inputs;
  2. prepare context;
  3. run the analysis;
  4. retrieve or evaluate evidence;
  5. build the typed output;
  6. return it.
- **Contracts:** use descriptive names and explicit, typed inputs and outputs. API contracts are Pydantic models in `app/schemas.py`.
- **Prefer plain functions.** Keep a class only where state (caches, locks) or an established interface benefits from it.
- **Orchestration:** use a small module such as `features/flow.py` only to connect features. Dependencies follow the real data flow. Do not chain F1–F6 artificially.
- **Comments:**
  - a short module docstring saying what the file owns and its entry point;
  - comments for non-obvious cricket or statistical logic;
  - no comments that restate the code.

## API

- **Routes in `app/main.py` stay thin:** validate inputs, call one feature or shared entry point, and return the result. No analytics, SQL or wording in routes.

## Changes

- **Restructuring preserves behaviour.** Keep analytical contracts, numbers, API URLs and response shapes the same. Do not rewrite working SQL, matching, scoring conventions, replay logic or reliability policy for organisational reasons. Verify by comparing outputs before and after.
- **Keep `docs/code_flow.md` current** after any meaningful implementation change: the tree, entry points, flows and the end-to-end trace.
