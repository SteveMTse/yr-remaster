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
    temperature: float = 0.2,
    reasoning_effort: str = "max",
    expect_code_blocks: int = 0,
    expect_regex: list[str] | None = None,
    fresh: bool = False,
) -> dict[str, Any]:
    """Hand a bounded, well-specified coding task to a local model in LM Studio, and run it to a valid answer.

    The model may reason past its token limit and its window: the reply is continued, and the reasoning
    condensed into notes, until the answer is complete and valid. The answer is written to output_path
    (default .delegation/out/<task_id>.txt), never into the source tree. Review, build and test it before
    using it. Follow docs/LOCAL_LLM.md for what to delegate and how to write the task.

    Returns the run's summary: "validated" says whether there is an answer; without one, "diagnostic" says
    why.

    Args:
        task: Full task spec: goal, target file(s), constraints, acceptance checks.
        context_paths: Repo-relative text files the model needs to see.
        output_path: Where to save the answer.
        task_id: Stable id for logs and the checkpoint (e.g. "0007-guardian-gi-yaml"); the same id resumes.
        model: LM Studio model id; empty uses $LMSTUDIO_MODEL.
        extract_code: Keep only fenced code blocks from the answer.
        temperature: Sampling temperature; keep low for code.
        reasoning_effort: "max" takes the highest option the model offers.
        expect_code_blocks: Fenced code blocks the answer must have.
        expect_regex: Regular expressions the answer must match.
        fresh: Start over instead of resuming the task id's checkpoint.
    """
    try:
        return d.delegate(
            task,
            context_paths=context_paths or [],
            model=model or None,
            out_path=output_path or None,
            task_id=task_id or None,
            temperature=temperature,
            extract=extract_code,
            reasoning_effort=reasoning_effort,
            expect_code_blocks=expect_code_blocks,
            expect_regex=expect_regex or [],
            fresh=fresh,
        )
    except d.DelegationError as e:
        return {"error": str(e)}


if __name__ == "__main__":
    mcp.run()
