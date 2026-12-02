# LeetCode Practice Antigravity Plugin (C++23, Python, Rust & Go) and MCP Server

Automates setting up LeetCode DSA practice problems in modern **C++23** (CMake + Google Test), **Python 3.15** (pytest 9+), **Rust 1.100+** (cargo test), or
**Go 1.27.4+** (`go test -race`). The user must tell the skill which language to use (`cpp`, `python`, `rust`, or `go`).

## Architecture

The plugin bundles a custom Python MCP server (`leetcode-mcp`) and the `leetcode-setup` skill.

```text
.agents/plugins/leetcode/
├── plugin.json            # Antigravity plugin manifest
├── mcp_config.json        # MCP server declaration (launched via `pixi run leetcode-mcp`)
├── README.md
├── assets/logo.svg
├── skills/leetcode-setup/
│   ├── SKILL.md           # Language selection + shared workflow
│   └── references/
│       ├── cpp.md         # C++23 / CMake / Google Test templates
│       ├── go.md          # Go 1.27.4+ / Google Go Styleguide / go test templates
│       ├── python.md      # Python 3.15 / pytest 9+ templates
│       └── rust.md        # Rust 1.100+ / cargo test templates
├── src/leetcode_mcp/      # MCP server (client.py, models.py, server.py, exceptions.py)
└── tests/                 # Unit tests (mocked + hypothesis) & opt-in live tests (-m live)
```

There is no plugin-local environment: the server, its dependencies, and its tests live in the root Pixi workspace (`pixi.toml` / PEP 621 `pyproject.toml`).
`PYTHONPATH` is configured by Pixi activation.

## MCP tool: `get_problem`

Input:

```json
{ "problem_query": "2" }
```

Accepts a numeric ID (`2`, `"#2"`, `"LeetCode #2"`), slug (`"add-two-numbers"`), full URL, or title.

Output (`ProblemDetails`):

```json
{
  "frontend_id": 2,
  "question_id": 2,
  "title": "Add Two Numbers",
  "slug": "add-two-numbers",
  "difficulty": "Medium",
  "is_paid_only": false,
  "topic_tags": ["Linked List", "Math", "Recursion"],
  "hints": [],
  "description_markdown": "...",
  "cpp_snippet": "/** ... */ class Solution ...",
  "python_snippet": "class Solution:\n    def addTwoNumbers(...) ...",
  "rust_snippet": "impl Solution {\n    pub fn add_two_numbers(...) ...\n}",
  "go_snippet": "func addTwoNumbers(l1 *ListNode, l2 *ListNode) *ListNode {\n    ...\n}",
  "sample_test_case": "[2,4,3]\n[5,6,4]",
  "example_test_cases": ["[2,4,3]\n[5,6,4]"],
  "constraints": ["The number of nodes in each linked list is in the range [1, 100]."]
}
```

## LeetCode Premium Authentication (`~/.env` Hot-Reload)

Both free and **LeetCode Premium** (`is_paid_only: true`) problems work seamlessly when you have an active LeetCode Premium subscription. `leetcode-mcp`
resolves `(LEETCODE_SESSION, csrftoken)` on each request in priority order:

1. Process environment (`LEETCODE_SESSION` plus `LEETCODE_CSRFTOKEN`, `CSRFTOKEN`, or `csrftoken`).
2. `~/.config/leetcode/credentials.env`
3. `~/.env`

Lines support `KEY=value`, `export KEY="value"`, single or double quotes, and `#` comments. If only `LEETCODE_SESSION` is configured, `leetcode-mcp` sends
`Cookie: LEETCODE_SESSION=...`; when `LEETCODE_CSRFTOKEN` (or `csrftoken`) is also present, both `Cookie` and `x-csrftoken` headers are attached. Credentials
are **hot-reloaded automatically** whenever `~/.env` or `~/.config/leetcode/credentials.env` changes — no Antigravity or MCP server restart is required, and
secret cookie values are never written to logs or error messages.

To store or refresh your cookies safely from browser DevTools (`Application -> Cookies -> https://leetcode.com`) without echoing secrets to your terminal or
shell history:

```bash
(
  umask 077
  printf 'LEETCODE_SESSION: ' && read -rs lc_session && printf '\n'
  printf 'LEETCODE_CSRFTOKEN (optional, press Enter to skip): ' && read -rs lc_csrf && printf '\n'
  touch ~/.env && chmod 600 ~/.env
  grep -v -E '^(export[[:space:]]+)?(LEETCODE_SESSION|LEETCODE_CSRFTOKEN|CSRFTOKEN|csrftoken)=' ~/.env > ~/.env.tmp || true
  printf 'LEETCODE_SESSION="%s"\n' "$lc_session" >> ~/.env.tmp
  if [ -n "$lc_csrf" ]; then printf 'LEETCODE_CSRFTOKEN="%s"\n' "$lc_csrf" >> ~/.env.tmp; fi
  chmod 600 ~/.env.tmp && mv ~/.env.tmp ~/.env
  unset lc_session lc_csrf
)
```

## Features

- LeetCode GraphQL integration with slug/ID/title/URL resolution for both free and **LeetCode Premium** problems.
- Automatic `~/.env` / `~/.config/leetcode/credentials.env` credential resolution and live connection-pool hot-reload without restarting `leetcode-mcp`.
- Cloudflare-resilient client: pooled `httpx.AsyncClient`, PEP 814 `frozendict` headers, `asyncio.timeout`, exponential backoff on HTTP 429/5xx.
- Mathematical exponent preservation (`<sup>4</sup>` becomes `^4`) and clean HTML to Markdown conversion.
- C++23, Python 3.15, Rust 1.100+, and Go 1.27.4+ starter snippets are returned (`cpp_snippet`, `python_snippet`, `rust_snippet`, `go_snippet`).
- Strict stdio protocol compliance: `structlog` JSON logs go strictly to `stderr` (`0` bytes on `stdout`), and secret cookie values never appear in logs or
  errors.

## Development and verification

Everything runs through Pixi from the repository root:

```bash
pixi install
pixi run pytest .agents/plugins/leetcode/tests          # mocked unit + hypothesis tests (live tests deselected)
pixi run pytest .agents/plugins/leetcode/tests -m live  # live GraphQL integration tests (network required)
pixi run ruff check && pixi run typecheck               # ruff (23 families) + basedpyright & ty
pixi run leetcode-mcp                                   # start the MCP server over stdio
```
