"""Split the agent's big build steps into small manual steps (at most MAX_NEW_PARTS new parts each).

Parts never move across the agent's steps. Inside a big step they go lowest layer first, neighbours together,
and every small step must stand on what is built so far: a chunk that would float merges into the next one.
"""

from __future__ import annotations

import bricklayer as bl

MAX_NEW_PARTS = 6


def _key(p: bl.Placement) -> tuple[float, float, float]:
    t = p.pose.translation
    return (round(t.z, 3), round(t.y, 3), round(t.x, 3))


def _stands(order: list[bl.Placement], upto: int, model: bl.LegoBuild) -> bool:
    """True when the first `upto` placements of `order` have no floating part."""
    sub = bl.LegoBuild(order, model.names, joints=model.joints)
    for i in range(len(order) - 1, upto - 1, -1):
        sub.remove(i)
    return not sub.floating_placements


def split_steps(model: bl.LegoBuild, bags: tuple[int, ...],
                max_new: int = MAX_NEW_PARTS) -> tuple[bl.LegoBuild, tuple[int, ...]]:
    """A new model with every step of more than `max_new` parts cut into buildable sub-steps, and `bags`
    (start step of each bag, in the agent's steps) remapped to the new step numbers. The input is untouched."""
    steps = model.steps
    if all(len(g) <= max_new for g in steps):
        return model, tuple(bags)
    groups: list[list[bl.Placement]] = []  # the new steps, built up in order
    first: list[int] = []  # first new step of each agent step
    order: list[bl.Placement] = []  # every placement, in the new order
    rest = [p for g in steps for p in g]
    for g in steps:
        first.append(len(groups))
        if len(g) <= max_new:
            groups.append(list(g))
            order += g
            continue
        todo = sorted(g, key=_key)
        done = len(order)
        order += todo
        tail = order + rest[len(order):]  # every part (later steps last), so joints stay valid
        chunk: list[bl.Placement] = []
        for k, p in enumerate(todo):
            chunk.append(p)
            if k == len(todo) - 1:  # the gate already passed the whole step: it stands
                groups.append(chunk)
            elif len(chunk) >= max_new:
                start = done + k + 1 - len(chunk)  # where this chunk begins in `tail`
                # the longest head of the chunk that stands closes a step; the rest carries over
                j = next((j for j in range(min(len(chunk), max_new), 0, -1) if _stands(tail, start + j, model)), 0)
                if j:
                    groups.append(chunk[:j])
                    chunk = chunk[j:]
    markers, n = [], 0
    for grp in groups:
        n += len(grp)
        markers.append(n)
    out = bl.LegoBuild(order, model.names, markers, joints=model.joints)
    return out, tuple(first[b] if b < len(first) else len(groups) for b in bags)
