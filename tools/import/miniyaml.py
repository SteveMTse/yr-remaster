"""MiniYaml trees, the form of the engine's rule and sequence files, and how importers write them.

A tree maps keys to nodes; a node has an optional value and children of its own, as `Key: value` lines
whose children are indented by one more tab. MiniYaml has no quoting, so `render` refuses text it
can't hold rather than write a file the engine would read differently.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias


class MiniYamlError(ValueError):
    """Text MiniYaml can't hold."""


@dataclass(frozen=True)
class Node:
    """One node: its value and its children by key."""

    value: str | None
    nodes: dict[str, Node]


Tree: TypeAlias = dict[str, Node]


def _check_writable(text: str, *, is_key: bool = False) -> None:
    """Raise unless `text` can be written as a MiniYaml key or value. Only a value's hash can be escaped."""
    unwritable = "\n\r:#" if is_key else "\n\r"
    if not text or text != text.strip() or any(c in text for c in unwritable):
        raise MiniYamlError(f"cannot write {text!r} as MiniYaml")


def _render_children(nodes: Tree, depth: int, out: list[str]) -> None:
    """Append the MiniYaml lines of `nodes`' entries, indented by `depth` tabs."""
    indent = "\t" * depth
    for key, node in nodes.items():
        _check_writable(key, is_key=True)
        line = f"{indent}{key}:"
        if node.value is not None:
            _check_writable(node.value)
            line += " " + node.value.replace("#", "\\#")
        out.append(f"{line}\n")
        _render_children(node.nodes, depth + 1, out)


def render(tree: Tree, header: str, *, keeps_order: bool = False) -> str:
    """Render `tree` after `header`, its top-level keys in ordinal order, each after a blank line.

    Sorting makes an import that changes nothing rewrite its file byte for byte. With `keeps_order` they stay
    in the tree's own order, for a list that the player gets to see in it.
    """
    out = [header]
    for key in tree if keeps_order else sorted(tree):
        out.append("\n")
        _render_children({key: tree[key]}, 0, out)
    return "".join(out)
