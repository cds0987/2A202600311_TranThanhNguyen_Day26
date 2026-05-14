# Day 26 Lab Report

## Student Lab

Build a Database MCP Server with FastMCP and SQLite.

## Objective

The goal of this lab is to build a local MCP server backed by SQLite that exposes:

- `search`
- `insert`
- `aggregate`

The server must also expose schema resources, validate unsafe input, and provide repeatable verification steps.

## Implementation Summary

The solution is implemented in the `implementation/` folder:

- `db.py`: SQLite adapter, identifier validation, filter translation, parameterized SQL
- `init_db.py`: schema creation and seed data
- `mcp_server.py`: FastMCP server with tools and resources
- `verify_server.py`: repeatable smoke verification script
- `tests/test_server.py`: automated tests
- `start_inspector.ps1`: helper to start MCP Inspector

## Data Model

The SQLite schema contains three related tables:

- `students`
- `courses`
- `enrollments`

The dataset is seeded with sample students, courses, and course scores so the tools can be demonstrated immediately.

## Implemented MCP Features

### Tools

1. `search`

- supports validated table access
- supports validated column selection
- supports filters with `=`, `!=`, `>`, `>=`, `<`, `<=`, `like`, `in`
- supports ordering, `limit`, and `offset`

2. `insert`

- inserts one row into a validated table
- rejects empty payloads
- returns inserted row data including generated ID when available

3. `aggregate`

- supports `count`, `avg`, `sum`, `min`, `max`
- supports optional `filters`
- supports optional `group_by`

### Resources

- `schema://database`
- `schema://table/{table_name}`

These resources return the full database schema or one table schema as JSON.

## OpenAI Client Integration

Because Claude Code was not the target client, the lab was also integrated with an official OpenAI client stack using the OpenAI Agents SDK.

Added file:

- `implementation/openai_agents_client.py`

This client uses:

- `agents.mcp.MCPServerStdio` to start the local FastMCP server as a subprocess
- `Agent` and `Runner` from the official OpenAI Agents SDK
- the official OpenAI Python SDK for final response generation in orchestrated mode
- an OpenAI Responses-compatible model such as `gpt-4o-mini`

The OpenAI documentation used for this integration:

- Agents SDK MCP guide: `https://openai.github.io/openai-agents-python/mcp/`
- OpenAI MCP/connectors guide: `https://developers.openai.com/api/docs/guides/tools-connectors-mcp`

Key points from the official docs:

- the Agents Python SDK supports local stdio MCP servers
- OpenAI Responses models such as `gpt-4.1` and `gpt-5.5` support MCP directly
- local MCP subprocess integration is appropriate for proofs of concept and command-line MCP servers
- `gpt-4o-mini` is available in the Responses API and is suitable as a low-cost summarization model

## Validation And Safety

The server rejects unsafe or invalid requests such as:

- unknown table names
- unknown column names
- unsupported filter operators
- invalid aggregate metrics
- empty inserts
- invalid pagination values

SQL values are passed through parameterized queries. Table names and column names are never accepted blindly; they are checked against the live schema before SQL is built.

## Execution Environment

- Date: 2026-05-14
- OS: Windows
- Python: `3.14.4`
- pip: `26.0.1`
- FastMCP installed: `3.2.4`
- pytest installed: `9.0.3`

## Commands Executed

### Dependency installation

```powershell
python -m pip install fastmcp
python -m pip install openai-agents
```

### Smoke verification

```powershell
python implementation/verify_server.py
```

### Automated tests

```powershell
python -m pytest -p no:cacheprovider implementation/tests/test_server.py
```

### Database initialization check

```powershell
python implementation/mcp_server.py --init-db --db-path C:\tmp\day26_lab.db
```

### OpenAI Agents SDK MCP probe

```powershell
python implementation/openai_agents_client.py --probe-only --json
```

### Real OpenAI model execution

```powershell
python implementation/openai_agents_client.py --model gpt-4o-mini --mode orchestrated --json
```

## Observed Results

### 1. Smoke verification

The verification script completed successfully and confirmed:

- tools present: `search`, `insert`, `aggregate`
- resources present: `schema://database`, `schema://table/{table_name}`
- valid `search` returned 2 students in cohort `A1`
- valid `insert` inserted `Eva Hoang` with generated ID `5`
- valid `aggregate` returned average semester score `85.58333333333333`
- invalid requests returned clear errors

Observed invalid error messages included:

- `unknown table: missing_table`
- `unknown columns for students: ['bad_column']`
- `unsupported filter operator: contains`
- `metric must be one of ['avg', 'count', 'max', 'min', 'sum']`
- `values must be a non-empty object`

### 2. Automated tests

Pytest result:

- `12 passed in 0.11s`

### 3. Server CLI verification

The server CLI was verified successfully with:

- `python implementation/mcp_server.py --help`
- `python implementation/mcp_server.py --init-db --db-path C:\tmp\day26_lab.db`

The `--init-db` command created the SQLite database successfully at:

- `C:\tmp\day26_lab.db`

### 4. OpenAI client SDK verification

The official OpenAI Agents SDK was installed and used to connect to the local MCP server through `MCPServerStdio`.

Verified through a real SDK subprocess check:

- discovered tools: `search`, `insert`, `aggregate`
- discovered resource: `schema://database`
- discovered resource template: `schema://table/{table_name}`
- successfully read `schema://table/students`
- successfully called MCP tool `search` through the SDK and received structured student rows

Observed MCP tool-call result through the OpenAI client SDK:

- searching `students` with `cohort = A1` returned 2 rows

### 5. OpenAI model execution status

The repository now supports two OpenAI execution modes:

- `agentic`: the model calls MCP tools directly
- `orchestrated`: the client calls MCP tools first, then sends the trusted tool outputs to the OpenAI model

For `gpt-4o-mini`, the orchestrated mode is the recommended production path for this lab because it is more reliable than free-form tool planning on a smaller model.

However:

- the official OpenAI client library `openai` was already installed
- the official OpenAI Agents SDK was installed successfully
- the local MCP server was verified to work through the OpenAI SDK transport layer
- the repository now includes a ready-to-run script for live OpenAI execution using `gpt-4o-mini`

Live execution was completed successfully with:

- model: `gpt-4o-mini`
- mode: `orchestrated`
- prompt: `Use the sqlite_lab MCP server to list the students in cohort A1 and report the average score by semester.`

Observed final model output:

`In cohort A1, the students are Alice Nguyen and Bao Tran. The average score for 2026-Spring is 85.58.`

## Rubric Mapping

### 1. Server Foundation

- FastMCP server file implemented
- project structure organized under `implementation/`
- SQLite schema and seed data are reproducible
- database logic separated from server logic

### 2. Required Tools

- `search` implemented with filters, ordering, pagination
- `insert` implemented and returns inserted payload
- `aggregate` implemented for `count`, `avg`, `sum`, `min`, `max`

### 3. MCP Resources

- full schema resource implemented
- single-table schema resource template implemented

### 4. Safety And Error Handling

- table and column validation implemented
- operator and aggregate validation implemented
- parameterized SQL used for values

### 5. Verification

- repeatable smoke verification script added
- automated tests added and executed
- invalid request behavior verified
- OpenAI Agents SDK local MCP probe executed successfully

### 6. Client Integration And Documentation

- README includes setup and test steps
- README includes Codex, Claude Code, Gemini, and OpenAI Agents SDK examples
- Inspector helper script added

## Notes

During local execution inside the sandbox, creating SQLite files in some locations was restricted. To verify the real `--init-db` flow end to end, the command was executed outside the sandbox and succeeded. The main application logic, verification script, and automated tests all ran successfully.

During verification of the OpenAI Agents SDK integration, local subprocess pipes were also restricted inside the sandbox. The SDK-based MCP probe was therefore executed outside the sandbox and succeeded.

## Conclusion

The lab requirements have been completed for the implementation, validation, testing, and documentation portions. The remaining item outside this report is only the demo recording or screenshots, which were intentionally deferred.
