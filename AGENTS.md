# RecSys project instructions

## Project goals

- Build a reproducible, CPU-first short-video recommender. Use KuaiRand-Pure for the first benchmark and KuaiRand-27K for the scale experiment.
- Let viewers go straight to a usable feed or type and confirm editable interests. Use popularity when both interests and history are empty. Carry both paths through replay and browser checks. See `docs/design/optional_interests.md`.
- Compare topic-aware and global popularity in simulated onboarding, exact and HNSW retrieval on the same content vectors, two-tower pre-ranking versus scoring the full retrieved pool, and long-view ranking with and without the like prediction head.
- Deliver a runnable benchmark, a report with baselines and uncertainty, and a local top-10 feed with replay and latency measurements. A well-supported null result completes the research milestone.
- Start with one small end-to-end slice. Pin Pure, split the standard log chronologically, and evaluate a popularity baseline that counts only strictly earlier long views before adding learned models.
- Use `docs/project_plan.md` for scope and phase exit criteria, `docs/training_playbook.md` for experiment decisions and diagnostics, and `docs/design/system_design.md` for the production architecture exercise.

## Software engineering

- Keep a single installable Python package under `src/recsys`. Use the CLI for repeatable runs and keep argument parsing separate from pipeline logic.
- Start with `docs/architecture.md` to find code instead of searching the whole repository. Update it in the same change, without being asked, whenever you add, rename, move, or remove a file or folder, or change what one does. A test fails if it misses a source file, a source folder, or a settings file.
- Name a file after what it holds, such as `light_gbm.py` or `merge_channels.py`. Avoid names that could fit any folder, such as `benchmark.py`, `utils.py`, or `features.py`.
- Place code with the stage that owns it. The request stages are retrieval, filtering, pre-ranking, ranking, and re-ranking, with one folder each once they have code. Shared code goes in `data`, `models`, `evaluation`, or `serving`, and shared folders never import from a stage. Tests mirror the package folders.
- Give a model its data and objective from outside, so another stage can train its own copy. See the [repository layout](README.md#repository-layout) for the pattern.
- Keep shared interfaces for catalog eligibility, profile context, evaluation, and serving, and reuse feature transforms across offline and online scoring.
- Prefer small changes with clear inputs and outputs. Use type hints on interfaces and explicit names for time units, splits, and metrics. Pass paths, seeds, and settings explicitly. Keep experiment settings and tuning ranges in YAML files under `configs/`, not in Python. Keep Windows and CPU execution working.
- Validate external files and schema at the boundary. Report failed joins, missing IDs, and dropped rows with counts. Preserve legitimate repeat impressions. When a run can fail partway, publish outputs only after validation and keep retries from silently mixing artifacts.
- Keep raw data, virtual environments, checkpoints, and generated run outputs out of Git. The plan, journal, playbook, designs, and research notes in `docs/` are public. Keep personal details out of them, including people's employment or résumé history, email addresses, paths containing a username, and chat or session IDs. Use small fixtures where needed for reproducible checks.
- Verify through the normal CLI or API. For split boundaries, as-of joins, metrics, and artifact compatibility, add targeted regression checks as the behavior lands. Record the command used, the result, and consequential gaps. Use `recsys --help` as the scaffold smoke check.

## Code review and model promotion

- Keep `main` as the permanent integration branch. Start changes on short-lived `codex/<task>` branches and merge through pull requests after review and relevant checks. Add a long-lived `dev` branch only if a coordinated release needs its own integration branch.
- Keep pull-request checks fast and repeatable. Use small fixtures for the CLI, chronological split, exposure-policy isolation, and metrics as they land. Run full training and benchmark jobs separately.
- Train model candidates from an identified Git commit. Record the dataset and feature versions, training configuration, seed, metrics, and artifact IDs. Code review approves the implementation. Model evaluation determines which version the feed serves.
- Once the local feed exists, compare each candidate with the current benchmark or serving baseline. Replay fixed requests to check feature and score parity, eligibility, and latency. A staging replay can run a bundle built from `main`. Promote the exact compatible bundle that passed, including its retriever and index when applicable. Keep the previous compatible bundle available for rollback.

## Machine learning engineering

- Use the global chronological split in the plan. Fit on standard training data and select models on standard validation. Evaluate frozen choices on the separate standard and randomized test logs. Construct features and catalog eligibility from information available before prediction time.
- Keep labels and post-impression feedback out of model inputs. Fit encoders and preprocessing on training data. Treat unknown IDs and missing metadata explicitly. Audit feature availability and split isolation with small hand-worked examples.
- Start from simple reproducible baselines. Change one hypothesis at a time and match evaluation rows, available candidates, feature sets where appropriate, training budgets, and seeds. Log the dataset, split, feature and catalog versions, configuration, seeds, artifacts, and validation metric used for selection.
- Use exact eligible-catalog Recall@100 for the Pure retrieval benchmark. For ranking, compare GAUC and nDCG@5 on shared logged impressions and report exposure policies separately. Preserve denominators, label coverage, and uncertainty. Keep sampled retrieval negatives distinct from observed negative ranking labels.
- Check duration, prior exposure, and history-length slices as appropriate. Report sample sizes and uncertainty, including inconclusive results. Require external evidence before claiming online gains from offline replay.
- Verify batch and serving parity on fixed requests. Compare HNSW with exact search and compare the pre-ranking cascade with fine-ranking the full candidate pool. Record the quality and latency tradeoffs before promoting a bundle.

## Project journal

Update `docs/project_journal.md` after meaningful decisions, experiments, failed attempts, and milestones. Use Singapore time and include the reason, outcome or open question, and links to relevant runs or commits. Use date-only precision when the recorded time is unknown.

## Shared workspace

At the start of work, read `C:\Agents\AGENTS.md`, `C:\Agents\context\about-sean.md`, and `C:\Agents\context\recent.md` if the shared workspace is available. Follow its record and commit guidance. Keep project facts in this repository. Explain the reasons for material SWE and ML choices in handoffs.

## Browser demo page

- The page in `src/recsys/demo/static` is plain HTML, CSS, and JavaScript with no build step, framework, or downloaded assets. Keep the text-poster design and refine it instead of restyling it.
- For visual work, invoke the `frontend-design` skill by name (`/frontend-design` in Claude Code, `$frontend-design` in Codex). Check each change in a real browser at phone and desktop sizes before keeping it.
- The skill is a reviewed copy of [anthropics/skills](https://github.com/anthropics/skills/tree/41bbe19d1a1a7eaab5e7bb9050a417e5c6cffc8f/skills/frontend-design) at commit `41bbe19`, kept in `.claude/skills/` and `.agents/skills/`. Update both copies by hand after reading the upstream diff. Read every file of any other skill before adding it the same way, and skip any that bundles scripts, hooks, or an installer.
