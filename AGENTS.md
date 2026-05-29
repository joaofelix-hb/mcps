# AGENTS.md — MCP Servers

> Personal MCP servers for Cursor. Each subdirectory is a standalone server registered in `~/.cursor/mcp.json`.

## Servers

### `code_review/`

GitHub code review tools. Runs via `uv run --with fastmcp` (stdio transport).

| Tool | Description |
|------|-------------|
| `review_pr` | Fetch PR data (metadata, diff, files, comments, reviews, style guide) to perform a code review. Supports Jedi Council mode. |
| `receive_review` | Fetch unresolved review comments on a PR to triage and address. Auto-detects PR from current branch. |
| `submit_review` | Submit a review (APPROVE / REQUEST_CHANGES / COMMENT) with inline comments to GitHub. |
| `reply_to_comment` | Reply to an inline review comment thread. |
| `push_changes` | Stage, commit, and push code changes to the PR branch. Use after implementing review fixes, before replying. |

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
