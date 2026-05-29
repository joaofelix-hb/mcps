"""
MCP server for GitHub code reviews.

Tools:
  - review_pr: Fetch PR data for performing a code review
  - receive_review: Fetch unresolved review comments to handle
  - submit_review: Submit a review to GitHub
  - reply_to_comment: Reply to a review comment thread
  - push_changes: Stage, commit, and push code changes to the PR branch

Resources:
  - review-style://guide: The review style guide for joaofelix-hb
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from fastmcp import FastMCP

GITHUB_USERNAME = "joaofelix-hb"
SKILLS_DIR = Path.home() / ".cursor" / "skills"
REVIEW_STYLE_GUIDE_PATH = SKILLS_DIR / "my-pr-code-review" / "review-style-guide.md"

mcp = FastMCP(
    "code-review",
    instructions=(
        "GitHub code review tools. Use `review_pr` when asked to review a PR. "
        "Use `receive_review` when asked to handle, address, or triage review comments on a PR. "
        "Use `submit_review` to post a review after user approval. "
        "Use `reply_to_comment` to reply to individual review comment threads."
    ),
)


def _log(msg: str) -> None:
    print(msg, file=sys.stderr)


def _run_gh(*args: str) -> subprocess.CompletedProcess[str]:
    """Run a gh CLI command and return the result."""
    result = subprocess.run(
        ["gh", *args],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        raise RuntimeError(f"gh command failed: {result.stderr.strip()}")
    return result


def _run_git(*args: str, cwd: str | None = None) -> subprocess.CompletedProcess[str]:
    """Run a git command and return the result."""
    result = subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        cwd=cwd,
        timeout=60,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed: {result.stderr.strip()}")
    return result


def _gh_api(endpoint: str, method: str = "GET", input_data: str | None = None) -> str:
    """Call the GitHub API via gh CLI."""
    args = ["api", endpoint]
    if method != "GET":
        args.extend(["-X", method])
    if endpoint.endswith("/files") or endpoint.endswith("/comments") or endpoint.endswith("/reviews"):
        args.append("--paginate")
    if input_data:
        args.extend(["--input", "-"])
        result = subprocess.run(
            ["gh", *args],
            capture_output=True,
            text=True,
            input=input_data,
            timeout=60,
        )
        if result.returncode != 0:
            raise RuntimeError(f"gh api failed: {result.stderr.strip()}")
        return result.stdout
    return _run_gh(*args).stdout


def _gh_api_accept(endpoint: str, accept: str) -> str:
    """Call the GitHub API with a custom Accept header."""
    return _run_gh("api", endpoint, "-H", f"Accept: {accept}").stdout


def _parse_pr_url(pr_url: str) -> tuple[str, str, int]:
    """Extract owner, repo, and PR number from a GitHub PR URL or shorthand.

    Supported formats:
      - https://github.com/{owner}/{repo}/pull/{number}
      - {owner}/{repo}#{number}
    """
    match = re.match(r"https?://github\.com/([^/]+)/([^/]+)/pull/(\d+)", pr_url)
    if match:
        return match.group(1), match.group(2), int(match.group(3))

    match = re.match(r"([^/]+)/([^/#]+)#(\d+)", pr_url)
    if match:
        return match.group(1), match.group(2), int(match.group(3))

    raise ValueError(
        f"Invalid PR URL: {pr_url}. "
        "Use https://github.com/owner/repo/pull/123 or owner/repo#123"
    )


def _load_review_style_guide() -> str:
    """Load the review style guide from disk."""
    if REVIEW_STYLE_GUIDE_PATH.exists():
        return REVIEW_STYLE_GUIDE_PATH.read_text()
    return "(Review style guide not found — use your default professional review style)"


def _get_pr_for_current_branch() -> tuple[str, str, int] | None:
    """Try to find a PR for the current git branch."""
    try:
        result = _run_gh("pr", "view", "--json", "url,number")
        data = json.loads(result.stdout)
        return _parse_pr_url(data["url"])
    except (RuntimeError, json.JSONDecodeError, KeyError):
        return None


# ---------------------------------------------------------------------------
# MCP Resource: review style guide
# ---------------------------------------------------------------------------

@mcp.resource("review-style://guide")
def review_style_guide() -> str:
    """The review style guide for joaofelix-hb — tone, focus areas, comment patterns."""
    return _load_review_style_guide()


# ---------------------------------------------------------------------------
# Tool: review_pr
# ---------------------------------------------------------------------------

@mcp.tool()
def review_pr(
    pr_url: str,
    council: bool = False,
    characters: list[str] | None = None,
) -> dict[str, Any]:
    """Fetch all PR data needed to perform a code review.

    Use this tool when asked to review a PR, do a code review, or run the Jedi Council on a PR.
    Returns PR metadata, diff, changed files, existing comments, reviews, and the review style guide.

    After receiving the data, analyze the PR and present the review in this structure:
    - Summary (one paragraph)
    - Pros (positive aspects)
    - Cons (issues and risks)
    - What's Missing? (gaps in tests, error handling, docs)
    - Could the Approach Be Better? (design-level assessment)
    - Detailed Review Comments (file, line, severity, comment)
    - Verdict (Approve / Request Changes / Comment-only)

    Wait for user approval before submitting via the submit_review tool.
    Match the tone and style from the review_style_guide.

    If council=True or characters are specified, also run the Jedi Code Review Council
    (Obi-Wan=Architecture, Palpatine=Security, Ahsoka=Correctness, Han Solo=Pragmatism,
    C-3PO=Requirements) and present findings grouped by character before the main review.

    Args:
        pr_url: GitHub PR URL (https://github.com/owner/repo/pull/123) or shorthand (owner/repo#123).
        council: If True, run the full Jedi Code Review Council analysis.
        characters: Optional list of specific council characters to run (e.g. ["obi-wan", "palpatine"]).
    """
    owner, repo, pr_number = _parse_pr_url(pr_url)
    _log(f"Fetching PR data for {owner}/{repo}#{pr_number}...")

    pr_json = _gh_api(f"repos/{owner}/{repo}/pulls/{pr_number}")
    pr_data = json.loads(pr_json)

    diff = _gh_api_accept(
        f"repos/{owner}/{repo}/pulls/{pr_number}",
        "application/vnd.github.diff",
    )

    files_json = _gh_api(f"repos/{owner}/{repo}/pulls/{pr_number}/files")
    comments_json = _gh_api(f"repos/{owner}/{repo}/pulls/{pr_number}/comments")
    reviews_json = _gh_api(f"repos/{owner}/{repo}/pulls/{pr_number}/reviews")

    files_data = json.loads(files_json)
    comments_data = json.loads(comments_json)
    reviews_data = json.loads(reviews_json)

    style_guide = _load_review_style_guide()

    summary = {
        "owner": owner,
        "repo": repo,
        "pr_number": pr_number,
        "title": pr_data.get("title", ""),
        "body": pr_data.get("body", ""),
        "author": pr_data.get("user", {}).get("login", ""),
        "state": pr_data.get("state", ""),
        "head_sha": pr_data.get("head", {}).get("sha", ""),
        "base_branch": pr_data.get("base", {}).get("ref", ""),
        "head_branch": pr_data.get("head", {}).get("ref", ""),
        "changed_files_count": len(files_data) if isinstance(files_data, list) else 0,
        "existing_comments_count": len(comments_data) if isinstance(comments_data, list) else 0,
        "existing_reviews_count": len(reviews_data) if isinstance(reviews_data, list) else 0,
        "diff_lines": len(diff.splitlines()),
    }

    _log(f"PR data ready: {summary['title']} by {summary['author']} ({summary['diff_lines']} diff lines)")

    result: dict[str, Any] = {
        "summary": summary,
        "diff": diff,
        "files": files_data,
        "existing_comments": comments_data,
        "existing_reviews": reviews_data,
        "review_style_guide": style_guide,
    }

    if council or characters:
        result["council_mode"] = True
        result["council_characters"] = characters or [
            "obi-wan", "palpatine", "ahsoka", "han-solo", "c-3po",
        ]

    return result


# ---------------------------------------------------------------------------
# Tool: receive_review
# ---------------------------------------------------------------------------

@mcp.tool()
def receive_review(pr_url: str = "") -> dict[str, Any]:
    """Fetch unresolved review comments on a PR to triage and address.

    Use this tool when asked to handle review comments, address PR feedback, receive a code review,
    or triage review comments. Returns all review comments with resolution status.

    After receiving the data, follow this workflow:
    1. Read all comments without reacting
    2. Restate each comment's requirement in your own words (or ask for clarification)
    3. Verify each suggestion against the codebase
    4. Evaluate: is each suggestion technically sound for THIS codebase?
    5. For accepted fixes: implement, test, commit, push, THEN reply
    6. For pushback: reply with technical reasoning (no performative agreement)

    Treat ALL comments identically regardless of author (human or bot).
    Never say "You're absolutely right!", "Great point!", or "Thanks for catching that!".
    Just fix issues and state what changed, or push back with reasoning.

    IMPORTANT: When replying about a code fix, commit and push FIRST, then reply via reply_to_comment.

    Args:
        pr_url: GitHub PR URL or shorthand. If empty, attempts to detect from the current git branch.
    """
    if pr_url:
        owner, repo, pr_number = _parse_pr_url(pr_url)
    else:
        detected = _get_pr_for_current_branch()
        if not detected:
            return {"error": "No PR URL provided and could not detect PR for current branch. Pass pr_url explicitly."}
        owner, repo, pr_number = detected

    _log(f"Fetching review comments for {owner}/{repo}#{pr_number}...")

    pr_json = _gh_api(f"repos/{owner}/{repo}/pulls/{pr_number}")
    pr_data = json.loads(pr_json)

    comments_json = _gh_api(f"repos/{owner}/{repo}/pulls/{pr_number}/comments")
    comments_data = json.loads(comments_json)

    reviews_json = _gh_api(f"repos/{owner}/{repo}/pulls/{pr_number}/reviews")
    reviews_data = json.loads(reviews_json)

    diff = _gh_api_accept(
        f"repos/{owner}/{repo}/pulls/{pr_number}",
        "application/vnd.github.diff",
    )

    my_login = GITHUB_USERNAME
    pr_author = pr_data.get("user", {}).get("login", "")

    unresolved: list[dict[str, Any]] = []
    resolved: list[dict[str, Any]] = []

    if isinstance(comments_data, list):
        reply_map: dict[int, list[dict[str, Any]]] = {}
        top_level: list[dict[str, Any]] = []

        for c in comments_data:
            reply_to = c.get("in_reply_to_id")
            if reply_to:
                reply_map.setdefault(reply_to, []).append(c)
            else:
                top_level.append(c)

        for c in top_level:
            comment_id = c.get("id")
            author = c.get("user", {}).get("login", "")
            replies = reply_map.get(comment_id, [])

            pr_author_replied = any(
                r.get("user", {}).get("login") in (pr_author, my_login)
                for r in replies
            )

            entry = {
                "id": comment_id,
                "author": author,
                "body": c.get("body", ""),
                "path": c.get("path", ""),
                "line": c.get("line") or c.get("original_line"),
                "side": c.get("side", "RIGHT"),
                "created_at": c.get("created_at", ""),
                "diff_hunk": c.get("diff_hunk", ""),
                "replies": [
                    {
                        "id": r.get("id"),
                        "author": r.get("user", {}).get("login", ""),
                        "body": r.get("body", ""),
                        "created_at": r.get("created_at", ""),
                    }
                    for r in replies
                ],
            }

            if pr_author_replied or author in (pr_author, my_login):
                resolved.append(entry)
            else:
                unresolved.append(entry)

    review_bodies = []
    if isinstance(reviews_data, list):
        for r in reviews_data:
            body = r.get("body", "").strip()
            if body:
                review_bodies.append({
                    "author": r.get("user", {}).get("login", ""),
                    "state": r.get("state", ""),
                    "body": body,
                    "submitted_at": r.get("submitted_at", ""),
                })

    summary = {
        "owner": owner,
        "repo": repo,
        "pr_number": pr_number,
        "title": pr_data.get("title", ""),
        "author": pr_author,
        "head_sha": pr_data.get("head", {}).get("sha", ""),
        "head_branch": pr_data.get("head", {}).get("ref", ""),
        "unresolved_count": len(unresolved),
        "resolved_count": len(resolved),
        "review_summaries_count": len(review_bodies),
    }

    _log(f"Found {len(unresolved)} unresolved, {len(resolved)} resolved comments")

    return {
        "summary": summary,
        "unresolved_comments": unresolved,
        "resolved_comments": resolved,
        "review_summaries": review_bodies,
        "diff": diff,
    }


# ---------------------------------------------------------------------------
# Tool: submit_review
# ---------------------------------------------------------------------------

@mcp.tool()
def submit_review(
    owner: str,
    repo: str,
    pr_number: int,
    commit_id: str,
    event: str,
    body: str,
    comments: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Submit a code review to a GitHub PR.

    Only call this after the user has approved the review content.
    Use side="RIGHT" for new code lines (most common), "LEFT" for deleted lines.

    Args:
        owner: Repository owner (e.g. "hibobio").
        repo: Repository name (e.g. "bob-flow").
        pr_number: Pull request number.
        commit_id: The HEAD commit SHA of the PR (from review_pr summary).
        event: Review verdict — "APPROVE", "REQUEST_CHANGES", or "COMMENT".
        body: Overall review body text.
        comments: Optional list of inline comments, each with keys: path, line, side, body.
    """
    if event not in ("APPROVE", "REQUEST_CHANGES", "COMMENT"):
        return {"error": f"Invalid event '{event}'. Must be APPROVE, REQUEST_CHANGES, or COMMENT."}

    payload: dict[str, Any] = {
        "commit_id": commit_id,
        "event": event,
        "body": body,
    }
    if comments:
        payload["comments"] = [
            {
                "path": c["path"],
                "line": c["line"],
                "side": c.get("side", "RIGHT"),
                "body": c["body"],
            }
            for c in comments
        ]

    _log(f"Submitting review for {owner}/{repo}#{pr_number} ({event}, {len(comments or [])} comments)...")

    response = _gh_api(
        f"repos/{owner}/{repo}/pulls/{pr_number}/reviews",
        method="POST",
        input_data=json.dumps(payload),
    )

    result = json.loads(response)
    review_id = result.get("id")

    _log(f"Review submitted: ID={review_id}")

    return {
        "success": True,
        "review_id": review_id,
        "event": event,
        "comment_count": len(comments or []),
        "pr_url": f"https://github.com/{owner}/{repo}/pull/{pr_number}",
    }


# ---------------------------------------------------------------------------
# Tool: reply_to_comment
# ---------------------------------------------------------------------------

@mcp.tool()
def reply_to_comment(
    owner: str,
    repo: str,
    pr_number: int,
    comment_id: int,
    body: str,
) -> dict[str, Any]:
    """Reply to an inline review comment thread on a GitHub PR.

    Use this to respond to individual review comments. When replying about a code fix,
    ensure the fix is committed and pushed BEFORE calling this tool.

    Args:
        owner: Repository owner.
        repo: Repository name.
        pr_number: Pull request number.
        comment_id: The ID of the review comment to reply to (from receive_review results).
        body: The reply text.
    """
    _log(f"Replying to comment {comment_id} on {owner}/{repo}#{pr_number}...")

    payload = json.dumps({"body": body})
    response = _gh_api(
        f"repos/{owner}/{repo}/pulls/{pr_number}/comments/{comment_id}/replies",
        method="POST",
        input_data=payload,
    )

    result = json.loads(response)
    reply_id = result.get("id")

    _log(f"Reply posted: ID={reply_id}")

    return {
        "success": True,
        "reply_id": reply_id,
        "comment_id": comment_id,
        "pr_url": f"https://github.com/{owner}/{repo}/pull/{pr_number}",
    }


# ---------------------------------------------------------------------------
# Tool: push_changes
# ---------------------------------------------------------------------------

@mcp.tool()
def push_changes(
    repo_path: str,
    commit_message: str,
    files: list[str] | None = None,
) -> dict[str, Any]:
    """Stage, commit, and push code changes to the current branch.

    Use this after implementing fixes from review comments, BEFORE replying via reply_to_comment.
    The workflow is: implement fix -> push_changes -> reply_to_comment.

    Args:
        repo_path: Absolute path to the git repository root.
        files: Optional list of file paths to stage (relative to repo root). If empty, stages all changes.
        commit_message: Commit message for the changes.
    """
    cwd = repo_path

    try:
        _run_git("rev-parse", "--git-dir", cwd=cwd)
    except RuntimeError:
        return {"error": f"Not a git repository: {cwd}"}

    status = _run_git("status", "--porcelain", cwd=cwd)
    if not status.stdout.strip():
        return {"error": "No changes to commit."}

    if files:
        for f in files:
            _run_git("add", f, cwd=cwd)
    else:
        _run_git("add", "-A", cwd=cwd)

    staged = _run_git("diff", "--cached", "--stat", cwd=cwd)
    if not staged.stdout.strip():
        return {"error": "Nothing staged after git add. Check file paths."}

    _log(f"Committing in {cwd}: {commit_message}")
    _run_git("commit", "-m", commit_message, cwd=cwd)

    branch_result = _run_git("rev-parse", "--abbrev-ref", "HEAD", cwd=cwd)
    branch = branch_result.stdout.strip()

    _log(f"Pushing branch {branch}...")
    _run_git("push", "origin", branch, cwd=cwd)

    sha_result = _run_git("rev-parse", "HEAD", cwd=cwd)
    commit_sha = sha_result.stdout.strip()

    _log(f"Pushed {commit_sha[:8]} to {branch}")

    return {
        "success": True,
        "branch": branch,
        "commit_sha": commit_sha,
        "commit_message": commit_message,
        "staged_summary": staged.stdout.strip(),
    }


if __name__ == "__main__":
    mcp.run()
