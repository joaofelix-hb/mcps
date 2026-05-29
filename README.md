# MCP Servers

Personal [Model Context Protocol](https://modelcontextprotocol.io/) servers for [Cursor](https://cursor.com). Each subdirectory is a standalone MCP server that runs locally via stdio transport.

## Servers

### `code_review/` — GitHub Code Review

Full code review workflow as MCP tools: review PRs, triage received feedback, submit reviews, push fixes, and reply to comment threads.

| Tool | What it does |
|------|-------------|
| `review_pr` | Fetches PR metadata, diff, files, comments, and reviews. Returns everything needed to analyze a PR — including a personal review style guide. Supports an optional **Jedi Code Review Council** mode with Star Wars personas (architecture, security, correctness, pragmatism, requirements). |
| `receive_review` | Fetches review comments on a PR, separates unresolved from resolved, and returns them for triage. Auto-detects the PR from the current git branch when no URL is given. |
| `submit_review` | Posts a review (APPROVE / REQUEST_CHANGES / COMMENT) with inline comments to GitHub. |
| `reply_to_comment` | Replies to an individual inline review comment thread. |
| `push_changes` | Stages, commits, and pushes code changes to the PR branch. Designed for the receive-review workflow: implement fix, push, then reply. |

**Resource**: `review-style://guide` — serves the review style guide content.

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (Python package runner)
- [gh](https://cli.github.com/) CLI, authenticated (`gh auth login`)

No virtual environment or manual install needed — `uv run --with fastmcp` handles the dependency at runtime.

## Setup

Add a server to `~/.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "code-review": {
      "command": "uv",
      "args": [
        "run", "--with", "fastmcp",
        "fastmcp", "run",
        "/Users/joaofelix/workspace/mcps/code_review/server.py"
      ]
    }
  }
}
```

Restart Cursor (or reload MCP servers in settings) to pick it up.

## Adding a new server

1. Create a subdirectory: `mkdir code_review_new/`
2. Add a `server.py` using [FastMCP](https://gofastmcp.com/)
3. Register it in `~/.cursor/mcp.json`
4. Restart Cursor
5. Update `AGENTS.md`
