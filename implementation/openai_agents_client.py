from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

from agents import Agent, Runner
from agents.mcp import MCPServerStdio
from agents.model_settings import ModelSettings
from dotenv import load_dotenv
from openai import OpenAI

from init_db import create_database


ROOT_DIR = Path(__file__).resolve().parents[1]
SERVER_PATH = ROOT_DIR / "implementation" / "mcp_server.py"
load_dotenv(ROOT_DIR / ".env")
DEFAULT_DB_PATH = Path(os.getenv("SQLITE_LAB_DB_PATH", "C:/tmp/day26_lab.db"))
DEFAULT_MODEL = os.getenv("OPENAI_MCP_MODEL", "gpt-4.1")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="OpenAI Agents SDK client for the SQLite Lab MCP server."
    )
    parser.add_argument(
        "--db-path",
        default=str(DEFAULT_DB_PATH),
        help="Path to the SQLite database file used by the MCP server.",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help="OpenAI model to use for the agent run. Default: gpt-4.1",
    )
    parser.add_argument(
        "--mode",
        choices=["orchestrated", "agentic"],
        default="orchestrated",
        help=(
            "Use 'orchestrated' to fetch data through MCP first and then ask the OpenAI model "
            "to summarize it. Use 'agentic' to let the model call MCP tools itself."
        ),
    )
    parser.add_argument(
        "--prompt",
        default=(
            "Use the sqlite_lab MCP server to list the students in cohort A1 "
            "and report the average score by semester."
        ),
        help="Prompt sent to the OpenAI agent.",
    )
    parser.add_argument(
        "--probe-only",
        action="store_true",
        help="Verify MCP connectivity through the OpenAI Agents SDK without calling the OpenAI API.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON output.",
    )
    return parser


def ensure_database(db_path: Path) -> None:
    if db_path.exists():
        return
    create_database(db_path)


def server_params(db_path: Path) -> dict[str, Any]:
    return {
        "command": sys.executable,
        "args": [str(SERVER_PATH), "--db-path", str(db_path)],
        "cwd": str(ROOT_DIR),
    }


async def probe_mcp_server(db_path: Path) -> dict[str, Any]:
    async with MCPServerStdio(
        name="sqlite_lab",
        params=server_params(db_path),
        cache_tools_list=True,
    ) as server:
        tools = await server.list_tools()
        resources = await server.list_resources()
        templates = await server.list_resource_templates()
        student_schema = await server.read_resource("schema://table/students")
        student_rows = await server.call_tool(
            "search",
            {
                "table": "students",
                "filters": [{"column": "cohort", "op": "=", "value": "A1"}],
            },
        )
        averages = await server.call_tool(
            "aggregate",
            {
                "table": "enrollments",
                "metric": "avg",
                "column": "score",
                "group_by": "semester",
            },
        )

    return {
        "tools": [tool.name for tool in tools],
        "resources": [str(resource.uri) for resource in resources.resources],
        "resource_templates": [
            template.uriTemplate for template in templates.resourceTemplates
        ],
        "student_schema_preview": student_schema.contents[0].text[:200],
        "search_result": student_rows.structuredContent,
        "aggregate_result": averages.structuredContent,
    }


async def run_openai_agent(db_path: Path, model: str, prompt: str) -> dict[str, Any]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Use --probe-only to verify MCP wiring without an API call."
        )

    async with MCPServerStdio(
        name="sqlite_lab",
        params=server_params(db_path),
        cache_tools_list=True,
    ) as server:
        agent = Agent(
            name="SQLite Lab Assistant",
            model=model,
            instructions=(
                "You are a database assistant. Use the sqlite_lab MCP server whenever "
                "the answer depends on database rows or schema. Keep answers concise."
            ),
            mcp_servers=[server],
            mcp_config={"convert_schemas_to_strict": True},
            model_settings=ModelSettings(tool_choice="auto"),
        )
        result = await Runner.run(agent, prompt)

    return {
        "model": model,
        "mode": "agentic",
        "prompt": prompt,
        "final_output": result.final_output,
    }


def run_openai_orchestrated(
    model: str,
    prompt: str,
    probe_payload: dict[str, Any],
) -> dict[str, Any]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Use --probe-only to verify MCP wiring without an API call."
        )

    client = OpenAI(api_key=api_key)
    response = client.responses.create(
        model=model,
        input=[
            {
                "role": "developer",
                "content": [
                    {
                        "type": "input_text",
                        "text": (
                            "You are a concise database assistant. "
                            "You are given trusted outputs from an MCP-backed SQLite server. "
                            "Use only the provided data to answer."
                        ),
                    }
                ],
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": (
                            f"Original user request: {prompt}\n\n"
                            f"MCP data:\n{json.dumps(probe_payload, ensure_ascii=False, indent=2)}"
                        ),
                    }
                ],
            },
        ],
    )
    return {
        "model": model,
        "mode": "orchestrated",
        "prompt": prompt,
        "final_output": response.output_text,
    }


def render_output(payload: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return

    for key, value in payload.items():
        if isinstance(value, (dict, list)):
            print(f"{key}:")
            print(json.dumps(value, indent=2, ensure_ascii=False))
        else:
            print(f"{key}: {value}")


async def async_main() -> int:
    args = build_arg_parser().parse_args()
    db_path = Path(args.db_path)
    ensure_database(db_path)

    if args.probe_only:
        render_output(await probe_mcp_server(db_path), args.json)
        return 0

    probe_payload = await probe_mcp_server(db_path)

    try:
        if args.mode == "agentic":
            payload = await run_openai_agent(db_path, args.model, args.prompt)
        else:
            payload = run_openai_orchestrated(args.model, args.prompt, probe_payload)
    except RuntimeError as error:
        render_output(
            {
                "status": "missing_api_key",
                "message": str(error),
                "next_step": (
                    "Set OPENAI_API_KEY, then rerun this script without --probe-only."
                ),
                "probe": probe_payload,
            },
            args.json,
        )
        return 1

    render_output(payload, args.json)
    return 0


def main() -> None:
    raise SystemExit(asyncio.run(async_main()))


if __name__ == "__main__":
    main()
