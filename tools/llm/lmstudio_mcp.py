#!/usr/bin/env python3
"""MCP server that exposes LM Studio delegation to Claude Code as tools.

Registered for this repo by .mcp.json. Needs the official Model Context
Protocol Python SDK (`python3 -m pip install mcp`; works with 1.x and 2.x).
If that isn't installed, Claude Code can call tools/llm/delegate.py directly
instead; both do the same thing.
"""

from __future__ import annotations

import pathlib
import sys
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import delegate as d

try:  # mcp >= 2.0 renamed FastMCP to MCPServer
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server  # type: ignore[no-redef,attr-defined]

mcp = _Server("lmstudio")


@mcp.tool()
def list_local_models() -> list[str]:
    """List the model ids the local LM Studio server can serve."""
    try:
        return d.list_models()
    except d.DelegationError as e:
        return [f"ERROR: {e}"]


@mcp.tool()
def delegate_task(
    task: str,
    *,
    context_paths: list[str] | None = None,
    output_path: str = "",
    task_id: str = "",
    model: str = "",
    extract_code: bool = True,
    max_tokens: int = 8192,
    temperature: float = 0.2,
) -> dict[str, Any]:
    """Hand a bounded, well-specified coding task to a local model in LM Studio.

    The answer is written to output_path (default .delegation/out/<task_id>.txt),
    never into the source tree. Review, build and test it before using it.
    Follow docs/LOCAL_LLM.md for what to delegate and how to write the task.

    Args:
        task: Full task spec: goal, target file(s), constraints, acceptance checks.
        context_paths: Repo-relative text files the model needs to see.
        output_path: Where to save the answer.
        task_id: Stable id for logs (e.g. "0007-guardian-gi-yaml").
        model: LM Studio model id; empty uses $LMSTUDIO_MODEL.
        extract_code: Keep only fenced code blocks from the answer.
        max_tokens: Answer length limit.
        temperature: Sampling temperature; keep low for code.
    """
    try:
        return d.delegate(
            task,
            context_paths=context_paths or [],
            model=model or None,
            out_path=output_path or None,
            task_id=task_id or None,
            temperature=temperature,
            max_tokens=max_tokens,
            extract=extract_code,
        )
    except d.DelegationError as e:
        return {"error": str(e)}


if __name__ == "__main__":
    mcp.run()
