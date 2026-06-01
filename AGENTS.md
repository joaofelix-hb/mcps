# AGENTS.md — MCP Servers

> Personal MCP servers for Cursor. Each subdirectory is a standalone server registered in `~/.cursor/mcp.json`.

## Servers

### `code_review/`

GitHub code review tools. Runs via `uv run --with fastmcp` (stdio transport).

| Tool | Description |
|------|-------------|
| `review_pr` | Fetch PR data (metadata, diff, files, comments, reviews, style guide) to perform a code review. Supports Jedi Council mode. |
| `review_own_pr` | Self-review your own PR — fetches PR data like `review_pr` but instructs the agent to fix issues directly in code instead of posting comments. Auto-detects PR from current branch. |
| `receive_review` | Fetch unresolved review comments on a PR to triage and address. Auto-detects PR from current branch. |
| `submit_review` | Submit a review (APPROVE / REQUEST_CHANGES / COMMENT) with inline comments to GitHub. |
| `reply_to_comment` | Reply to an inline review comment thread. |
| `push_changes` | Stage, commit, and push code changes to the PR branch. Use after implementing review fixes, before replying. |

Every body submitted via `submit_review` / `reply_to_comment` is automatically prefixed with an AI-attribution marker (a quoted line) so GitHub readers know the content came from the assistant. Override the wording with the `CODE_REVIEW_AI_MARKER` env var.

**Resource**: `review-style://guide` — the review style guide for `joaofelix-hb`.

## Adding a new server

1. Create a subdirectory: `mkdir ~/workspace/mcps/{server_name}/`
2. Add a `server.py` using FastMCP (`from fastmcp import FastMCP`)
3. Register in `~/.cursor/mcp.json`:
   ```json
   "{server_name}": {
     "command": "uv",
     "args": ["run", "--with", "fastmcp", "fastmcp", "run", "/Users/joaofelix/workspace/mcps/{server_name}/server.py"]
   }
   ```
4. Restart Cursor or reload MCP servers
5. Update this file
