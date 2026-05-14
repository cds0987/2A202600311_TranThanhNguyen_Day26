# SQLite Lab MCP Server

FastMCP + SQLite reference implementation for Day 26. This project exposes three MCP tools:

- `search`
- `insert`
- `aggregate`

It also exposes two MCP resources:

- `schema://database`
- `schema://table/{table_name}`

## Project Structure

```text
implementation/
  db.py
  init_db.py
  mcp_server.py
  verify_server.py
  start_inspector.ps1
  tests/
    test_server.py
pseudocode/
requirements.txt
README.md
Rubric.md
Tips.md
REPORT.md
```

## Dataset

The seeded SQLite database contains:

- `students`
- `courses`
- `enrollments`

The default database file is [implementation/lab.db](/d:/Lab/Lab26/Day26-Track3-MCP-tool-integration/implementation/lab.db).

## Setup

1. Create and activate a virtual environment.
2. Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

3. Initialize the database:

```powershell
python implementation/mcp_server.py --init-db
```

## Run The Server

Start the MCP server over stdio:

```powershell
python implementation/mcp_server.py
```

Notes:

- `stdio` is the default transport for local classroom demos.
- You can override the database path with `SQLITE_LAB_DB_PATH` or `--db-path`.

## Tools

### `search`

Supports:

- validated table names
- validated selected columns
- safe filters with `=`, `!=`, `>`, `>=`, `<`, `<=`, `like`, `in`
- ordering
- limit and offset pagination

Example request body:

```json
{
  "table": "students",
  "filters": [
    { "column": "cohort", "op": "=", "value": "A1" }
  ],
  "columns": ["id", "name", "email"],
  "order_by": "name",
  "limit": 10,
  "offset": 0
}
```

### `insert`

Supports inserting one validated row into a known table.

Example request body:

```json
{
  "table": "students",
  "values": {
    "name": "Eva Hoang",
    "cohort": "C3",
    "email": "eva.hoang@example.com",
    "age": 23
  }
}
```

### `aggregate`

Supported metrics:

- `count`
- `avg`
- `sum`
- `min`
- `max`

Supports validated `group_by` and optional filters.

Example request body:

```json
{
  "table": "enrollments",
  "metric": "avg",
  "column": "score",
  "group_by": "semester"
}
```

## Resources

### Full Schema

- URI: `schema://database`
- Returns the full database schema as formatted JSON

### Single Table Schema

- URI: `schema://table/{table_name}`
- Example: `schema://table/students`

## Validation And Safety

The server rejects:

- unknown table names
- unknown column names
- unsupported filter operators
- invalid aggregate metrics
- empty inserts
- invalid pagination values

All SQL values are passed through SQLite parameter binding. Table and column names are validated against the live schema before any SQL string is assembled.

## Verification

### Automated tests

Run unit tests:

```powershell
python -m pytest -p no:cacheprovider implementation/tests/test_server.py
```

### Repeatable smoke verification

Run the local verification script:

```powershell
python implementation/verify_server.py
```

This script demonstrates:

- valid `search`
- valid `insert`
- valid `aggregate`
- full schema resource output
- single table schema output
- clear error messages for invalid requests

## MCP Inspector

PowerShell helper:

```powershell
./implementation/start_inspector.ps1
```

Equivalent manual command:

```powershell
npx -y @modelcontextprotocol/inspector python implementation/mcp_server.py
```

Inspector checklist:

- verify `search`, `insert`, and `aggregate` appear
- verify `schema://database` appears
- verify `schema://table/students` resolves
- run one successful tool call
- run one failing tool call such as an unknown table

## MCP Client Configuration

### Codex

Example `~/.codex/config.toml` entry:

```toml
[mcp_servers.sqlite_lab]
command = "python"
args = ["D:/Lab/Lab26/Day26-Track3-MCP-tool-integration/implementation/mcp_server.py"]
```

Suggested test prompt:

```text
Use the sqlite_lab MCP server. Show the A1 students and the average score by semester.
```

### Claude Code

Example `.mcp.json`:

```json
{
  "mcpServers": {
    "sqlite-lab": {
      "type": "stdio",
      "command": "python",
      "args": [
        "D:/Lab/Lab26/Day26-Track3-MCP-tool-integration/implementation/mcp_server.py"
      ],
      "env": {}
    }
  }
}
```

### Gemini CLI

Example command:

```powershell
gemini mcp add sqlite-lab python D:/Lab/Lab26/Day26-Track3-MCP-tool-integration/implementation/mcp_server.py --description "SQLite lab FastMCP server" --timeout 10000
```

Then verify:

```powershell
gemini mcp list
gemini --allowed-mcp-server-names sqlite-lab --yolo -p "Use the sqlite-lab MCP server. Count students and show the students in cohort A1."
```

### OpenAI Agents SDK

OpenAI's official Agents SDK documents local stdio MCP support via `MCPServerStdio`, and OpenAI's Responses models such as GPT-4.1 and GPT-5.5 support MCP according to the official docs:

- Agents SDK MCP guide: `https://openai.github.io/openai-agents-python/mcp/`
- OpenAI MCP/connectors guide: `https://developers.openai.com/api/docs/guides/tools-connectors-mcp`

Install the SDK if needed:

```powershell
python -m pip install openai-agents
```

Run a local MCP wiring probe without calling the OpenAI API:

```powershell
python implementation/openai_agents_client.py --probe-only --json
```

Run a real OpenAI agent call after setting `OPENAI_API_KEY`:

```powershell
$env:OPENAI_API_KEY = "sk-..."
python implementation/openai_agents_client.py --model gpt-4o-mini --mode orchestrated
```

Recommended modes:

- `--mode orchestrated`: the client fetches data from the MCP server through the OpenAI Agents SDK, then asks the OpenAI model to summarize the trusted MCP results. This is the most reliable option for smaller models such as `gpt-4o-mini`.
- `--mode agentic`: the model calls MCP tools directly through the Agents SDK. This is better suited to stronger MCP-capable models.

The client script always starts the local MCP server as a subprocess through `MCPServerStdio`.

## Demo Flow Suggestion

Use this order for a short demo video or live check:

1. Run `python implementation/mcp_server.py --init-db`
2. Start Inspector with `./implementation/start_inspector.ps1`
3. Show tool discovery
4. Call `search` on `students`
5. Call `insert` to add a student
6. Call `aggregate` on `enrollments`
7. Open `schema://database`
8. Open `schema://table/students`
9. Show one failing request such as `table = "hackers"`

## Files To Highlight In Submission

- [implementation/mcp_server.py](/d:/Lab/Lab26/Day26-Track3-MCP-tool-integration/implementation/mcp_server.py)
- [implementation/db.py](/d:/Lab/Lab26/Day26-Track3-MCP-tool-integration/implementation/db.py)
- [implementation/init_db.py](/d:/Lab/Lab26/Day26-Track3-MCP-tool-integration/implementation/init_db.py)
- [implementation/verify_server.py](/d:/Lab/Lab26/Day26-Track3-MCP-tool-integration/implementation/verify_server.py)
- [implementation/tests/test_server.py](/d:/Lab/Lab26/Day26-Track3-MCP-tool-integration/implementation/tests/test_server.py)

## Remaining Manual Deliverable

The only thing not produced inside this repo is the short demo video or screenshots. Everything else needed for the lab submission is now scaffolded and documented.
