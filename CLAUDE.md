@AGENTS.md

## Claude Code workflow

**Read `docs/architecture.md` before looking for any file.** Use it to pick which files to open, and search the repository only if it does not answer the question. If it turns out to be wrong or incomplete, fix it in the same change.

Use the shared rules above and open the relevant phase of `docs/project_plan.md` and `docs/training_playbook.md` before changing a pipeline stage. In your handoff, explain the design choice, the check you ran, and how to interpret the result. Put shared project rules in AGENTS.md so both coding assistants follow the same guidance.

For pull requests, report the fast checks used to verify the code. For model candidates, report the run ID and evaluation or replay evidence separately. Follow [Code review and model promotion](AGENTS.md#code-review-and-model-promotion) for both workflows.
