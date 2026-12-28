"""Post the review agent's report on its pull request and fail unless it is ready to merge."""

import json
import os
import subprocess
import sys

MAX_COMMENT_CHARACTERS = 60_000  # GitHub rejects comments over 65,536.


def is_ready(report: dict) -> bool:
    """Require passing tests and no blocking finding, whatever the agent's own verdict says."""
    return (
        report.get("verdict") == "ready"
        and report.get("tests_passed") is True
        and not any(finding["blocking"] for finding in report["findings"])
    )


def format_comment(report: dict | None, owner: str, head_sha: str, run_url: str, problem: str = "") -> str:
    if report is None:
        reason = f"Claude stopped with: `{problem}`. " if problem else ""
        return (
            f"@{owner} **The review did not finish**, so this pull request has not been checked. {reason}"
            f"See the [run log]({run_url})."
        )
    title = "Ready to merge" if is_ready(report) else "Not ready to merge"
    lines = [f"@{owner} **{title}** (reviewed `{head_sha[:7]}`)", "", report["summary"]]
    for heading, blocking in (("Must fix", True), ("Suggestions", False)):
        findings = [finding for finding in report["findings"] if finding["blocking"] is blocking]
        if findings:
            lines += ["", f"### {heading}"]
            lines += [f"- **{f['location']}**: {f['problem']} {f['suggestion']}" for f in findings]
    lines += ["", "### What I ran", f"Tests passed: {'yes' if report['tests_passed'] else 'no'}"]
    lines += ["", *(f"- `{check['command']}`: {check['result']}" for check in report["checks"])]
    if report["not_checked"]:
        lines += ["", "### Not checked", *(f"- {item}" for item in report["not_checked"])]
    comment = "\n".join(lines)
    if len(comment) > MAX_COMMENT_CHARACTERS:
        comment = comment[:MAX_COMMENT_CHARACTERS] + "\n\n(The report was cut off here.)"
    return f"{comment}\n\n[Run log]({run_url})"


def main() -> int:
    raw = os.environ["REPORT"]
    report = json.loads(raw) if raw else None
    comment = format_comment(
        report, os.environ["GITHUB_REPOSITORY_OWNER"], os.environ["HEAD_SHA"], os.environ["RUN_URL"],
        os.environ.get("PROBLEM", ""),
    )
    subprocess.run(
        ["gh", "pr", "comment", os.environ["PR_NUMBER"], "--repo", os.environ["GITHUB_REPOSITORY"],
         "--body-file", "-"],
        input=comment, encoding="utf-8", check=True,
    )
    return 0 if report is not None and is_ready(report) else 1


if __name__ == "__main__":
    sys.exit(main())
