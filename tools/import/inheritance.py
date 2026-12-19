"""What reaches an actor through its parents once the rules import has changed them (D-129).

The import writes `-Trait:` overrides into a file the engine loads after the hand-written rules. An actor
inherits its parents' overrides as it inherits their traits, so the engine refuses a child's removal of a
trait its parent's removal already took, and a parent's removal takes the trait from a child whose own
flags keep it. The engine's rules index gives each actor's and template's own children in the order of the
rules' files, its shape; this module follows the shapes as the engine resolves Inherits, to write each
removal only where the trait is still there, and to refuse a removal that would reach a child that keeps
the trait. A template that the import gives an actor reaches its children the same way, so the module also
tells whom an actor inherits.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

# An actor's or template's own children, in the order of the rules' files: each child's key, and the parent
# it names if it is an `Inherits` or `Inherits@<name>`.
Shape = tuple[tuple[str, str | None], ...]


class InheritanceError(ValueError):
    """The shapes contradict the index, or a removal would reach an actor that keeps the trait."""


def shapes_from_json(data: object) -> dict[str, Shape]:
    """Read the index's shapes: an object of names, each an array of `[key, parent]` pairs, where the
    parent is a string for an `Inherits` key and null for any other."""
    if not isinstance(data, dict):
        raise InheritanceError("shapes: not an object")

    shapes: dict[str, Shape] = {}
    for name, children in data.items():
        if not isinstance(children, list):
            raise InheritanceError(f"shapes: {name}: not an array of [key, parent] pairs")

        shape: list[tuple[str, str | None]] = []
        for child in children:
            match child:
                case [str() as key, parent]:
                    shape.append((key, _parent(name, key, parent)))
                case _:
                    raise InheritanceError(f"shapes: {name}: not an array of [key, parent] pairs")

        shapes[name] = tuple(shape)

    return shapes


def _parent(name: str, key: str, parent: object) -> str | None:
    """A shape child's parent: the one an Inherits key names, and none for any other key."""
    if _is_inherits(key):
        if not isinstance(parent, str):
            raise InheritanceError(f"shapes: {name}: {key} names no parent")
        return parent
    if parent is not None:
        raise InheritanceError(f"shapes: {name}: {key} names a parent, but isn't an Inherits")
    return None


def _is_inherits(key: str) -> bool:
    """Whether a shape's key names a parent, as the engine reads `Inherits` and `Inherits@<name>`."""
    return key == "Inherits" or key.startswith("Inherits@")


def _listed(names: frozenset[str]) -> str:
    """The names as the error messages show them, or "nothing" for none."""
    return ", ".join(sorted(names)) if names else "nothing"


def _merged(shape: Shape) -> list[tuple[str, str | None]]:
    """A shape's children as the engine merges the files: a later Inherits with an earlier one's key names the
    parent in its place.

    Every other child keeps each of its places: the engine merges a repeated trait into its first place only
    when no removal of it comes between, so whether the trait is there at the end is the same either way.
    """
    merged: list[tuple[str, str | None]] = []
    places: dict[str, int] = {}
    for key, parent in shape:
        if parent is None:
            merged.append((key, parent))
        elif key in places:
            merged[places[key]] = (key, parent)
        else:
            places[key] = len(merged)
            merged.append((key, parent))
    return merged


def ancestors(shapes: Mapping[str, Shape], name: str) -> frozenset[str]:
    """Every actor and template that `name` inherits, straight or through others."""
    found: set[str] = set()
    waiting = [name]
    while waiting:
        for _, parent in _merged(shapes.get(waiting.pop(), ())):
            if parent is not None and parent not in found:
                found.add(parent)
                waiting.append(parent)
    return frozenset(found)


class _Resolver:
    """Resolves each name's traits before and after the import's removals, memoized per name."""

    def __init__(
        self,
        shapes: Mapping[str, Shape],
        traits: Mapping[str, frozenset[str]],
        wanted: Mapping[str, Sequence[str]],
    ) -> None:
        self._shapes = shapes
        self._traits = traits
        self._wanted = wanted
        self._memo: dict[str, tuple[frozenset[str], frozenset[str]]] = {}
        self._writes: dict[str, tuple[str, ...]] = {}
        self._resolving: set[str] = set()

    def _shape(self, name: str) -> Shape:
        """The name's own children: its shape, or one plain child per trait."""
        if name in self._shapes:
            return self._shapes[name]
        if name in self._traits:
            return tuple((key, None) for key in sorted(self._traits[name]))
        raise InheritanceError(f"{name}: wants removals, but neither a shape nor the index describes it")

    def resolve(self, name: str) -> tuple[frozenset[str], frozenset[str]]:
        """The traits the name has before the import's removals and after them."""
        if name in self._memo:
            return self._memo[name]
        if name in self._resolving:
            raise InheritanceError(f"{name}: inherits itself")

        self._resolving.add(name)
        before: set[str] = set()
        after: set[str] = set()
        for key, parent in _merged(self._shape(name)):
            if _is_inherits(key):
                if parent is None or (parent not in self._shapes and parent not in self._traits):
                    raise InheritanceError(f"{name}: inherits {parent}, which no shape describes")
                parent_before, parent_after = self.resolve(parent)
                before |= parent_before
                after |= parent_after
            elif key.startswith("-"):
                before.discard(key[1:])
                after.discard(key[1:])
            else:
                before.add(key)
                after.add(key)
        self._resolving.discard(name)

        if name in self._traits and before != self._traits[name]:
            raise InheritanceError(
                f"{name}: its shape resolves to {_listed(frozenset(before))}, "
                f"but the index has {_listed(self._traits[name])}"
            )

        own = self._wanted.get(name, ())
        if name in self._traits:
            leaked = frozenset(before - after - set(own))
            if leaked:
                raise InheritanceError(
                    f"{name}: a parent's removal takes {_listed(leaked)}, which its own flags keep"
                )

        writes = tuple(trait for trait in dict.fromkeys(own) if trait in after)
        for trait in writes:
            after.discard(trait)
        self._writes[name] = writes
        self._memo[name] = (frozenset(before), frozenset(after))
        return (frozenset(before), frozenset(after))

    def written(self, name: str) -> tuple[str, ...]:
        """The removals a resolved name writes."""
        return self._writes[name]


def removals_to_write(
    shapes: Mapping[str, Shape],
    traits: Mapping[str, frozenset[str]],
    wanted: Mapping[str, Sequence[str]],
) -> dict[str, tuple[str, ...]]:
    """The removals the import writes, for each actor in `wanted`, in `wanted`'s order.

    `traits` are each actor's traits as the index resolves them, before the import; `wanted` are the traits
    each actor's own flags ask the import to remove, each one of its traits, so an actor that neither
    `shapes` nor `traits` describes is refused. An actor without a shape is taken to inherit nothing. A
    wanted trait is written only if the actor still has it once its parents' removals are made.
    """
    resolver = _Resolver(shapes, traits, wanted)
    for name in traits:
        resolver.resolve(name)
    for name in wanted:
        resolver.resolve(name)
    return {name: resolver.written(name) for name in wanted}
