"""Split the agent's big build steps into small manual steps (at most MAX_NEW_PARTS new parts each).

Parts never move across the agent's steps. Inside a big step they go lowest layer first (then row by row), and
every small step must stand on what is built so far: a part that would float waits for a later small step (it
leans on a part that comes later in the same agent step).
"""

from __future__ import annotations

import bricklayer as bl

MAX_NEW_PARTS = 6


def _key(p: bl.Placement) -> tuple[float, float, float]:
    t = p.pose.translation
    return (round(t.z, 3), round(t.y, 3), round(t.x, 3))


def _floating(model: bl.LegoBuild, keep: set[int], chunk: list[bl.Placement]) -> list[bl.Placement]:
    """The parts of `chunk` that float in the model holding only the placements whose id is in `keep`."""
    sub = model.copy()  # every placement stays until removed, so joints stay valid
    for i in range(len(sub.placements) - 1, -1, -1):
        if id(sub.placements[i]) not in keep:
            sub.remove(i)
    ids = {id(q) for q in sub.floating_placements}
    if not ids:
        return []
    found = [p for p in chunk if id(p) in ids]
    if len(found) < len(ids):  # leaves of a sub-model (a minifig) float: they are not top-level placements
        found += [p for p in chunk if isinstance(p.content, bl.LegoBuild) and p not in found]
    return found or chunk[-1:]


def split_steps(model: bl.LegoBuild, bags: tuple[int, ...],
                max_new: int = MAX_NEW_PARTS) -> tuple[bl.LegoBuild, tuple[int, ...]]:
    """A new model with every step of more than `max_new` parts cut into buildable sub-steps, and `bags`
    (start step of each bag, in the agent's steps) remapped to the new step numbers. Empty steps (an extra
    add_step) are dropped: a bag that starts on one starts with the next step that has parts. The input is untouched."""
    steps = model.steps
    if all(len(g) <= max_new for g in steps):
        if all(steps):
            return model, tuple(bags)
        return _finish(model, [list(g) for g in steps], list(range(len(steps))), bags)
    groups: list[list[bl.Placement]] = []  # the new steps, in order
    first: list[int] = []  # first new step of each agent step
    built: set[int] = set()  # ids of the placements in `groups`
    for g in steps:
        first.append(len(groups))
        pending = sorted(g, key=_key) if len(g) > max_new else list(g)
        if not pending:  # an empty step: dropped in _finish
            groups.append([])
        while pending:
            if len(pending) <= max_new:  # the gate passed the whole agent step, so its last part stands
                groups.append(pending)
                break
            chunk: list[bl.Placement] = []
            waiting: list[bl.Placement] = []
            i = 0
            while True:
                while len(chunk) < max_new and i < len(pending):
                    chunk.append(pending[i])
                    i += 1
                if not chunk:
                    break
                fl = _floating(model, built | {id(p) for p in chunk}, chunk)
                if not fl:
                    break
                waiting += fl
                chunk = [p for p in chunk if p not in fl]
            if not chunk:  # nothing stands on its own yet: the rest of the agent step is one small step
                groups.append(pending)
                break
            groups.append(chunk)
            built |= {id(p) for p in chunk}
            pending = sorted(waiting + pending[i:], key=_key)
        for grp in groups[first[-1]:]:  # everything this agent step placed is built now
            built |= {id(p) for p in grp}
    return _finish(model, groups, first, bags)


def _finish(model: bl.LegoBuild, groups: list[list[bl.Placement]], first: list[int],
            bags: tuple[int, ...]) -> tuple[bl.LegoBuild, tuple[int, ...]]:
    """The model of these step groups without the empty ones, and each bag's start step in the new numbers."""
    new_index, kept = [], 0  # new_index[g]: the new number of group g, or of the next group with parts
    for grp in groups:
        new_index.append(kept)
        kept += bool(grp)
    new_index.append(kept)
    groups = [g for g in groups if g]
    order = [p for grp in groups for p in grp]
    markers, n = [], 0
    for grp in groups:
        n += len(grp)
        markers.append(n)
    out = bl.LegoBuild(order, model.names, markers, joints=model.joints)
    return out, tuple(new_index[first[b]] if b < len(first) else len(groups) for b in bags)
