"""discourse.py — Stage 5: the telling layer (Genette operations on the fabula).

Discourse ops permute PRESENTATION only; causal edges are never touched (P2).
Invariant: after any op, lint R6 (acyclic + connected) still holds on the fabula.
"""
from __future__ import annotations

from .core import BeatGraph, BeatType, Scale, StoryInput


def focalize(graph: BeatGraph, scene_id: str, character_id: str) -> None:
    graph.nodes[scene_id].discourse.focalization = character_id


def analepsis(graph: BeatGraph, scene_id: str, anchor_id: str) -> None:
    """Retell `scene_id` (a past fabula beat) at `anchor_id`'s story position."""
    _check_op(graph, scene_id, anchor_id)
    d = graph.nodes[scene_id].discourse
    d.order, d.anchor = "analepsis", anchor_id


def prolepsis(graph: BeatGraph, scene_id: str, anchor_id: str) -> None:
    """Promise `scene_id` (a future fabula beat) at `anchor_id`'s story position."""
    _check_op(graph, scene_id, anchor_id)
    d = graph.nodes[scene_id].discourse
    d.order, d.anchor = "prolepsis", anchor_id


def _check_op(graph: BeatGraph, scene_id: str, anchor_id: str) -> None:
    for nid in (scene_id, anchor_id):
        if nid not in graph.nodes:
            raise KeyError(f"unknown node '{nid}'")
    if graph.nodes[scene_id].scale != Scale.SCENE:
        raise ValueError("discourse ops target SCENE-scale nodes")
    if scene_id == anchor_id:
        raise ValueError("anchor must differ from target")


def presentation_order(graph: BeatGraph) -> list[str]:
    """Viewing order: causal order of scenes with discourse moves applied.
    analepsis -> presented just AFTER its anchor; prolepsis -> just BEFORE."""
    base = [nid for nid in graph.linear_order()
            if graph.nodes[nid].scale == Scale.SCENE]
    moved: dict[str, tuple[str, str]] = {}
    for nid in list(base):
        d = graph.nodes[nid].discourse
        if d.order in ("analepsis", "prolepsis") and d.anchor in graph.nodes:
            moved[nid] = (d.order, d.anchor)
    order = [nid for nid in base if nid not in moved]
    for nid, (op, anchor) in moved.items():
        if anchor not in order:
            order.append(nid)          # anchor itself moved/absent: keep causal slot
            continue
        pos = order.index(anchor) + (1 if op == "analepsis" else 0)
        order.insert(pos, nid)
    return order


def auto_discourse(graph: BeatGraph, story: StoryInput) -> list[str]:
    """Genre-driven discourse defaults. Returns a log of applied operations."""
    log: list[str] = []
    scenes = [n for n in graph.nodes.values() if n.scale == Scale.SCENE]
    protag = story.protagonist_id

    # default focalization: protagonist's eyes where not otherwise set
    if protag:
        for n in scenes:
            if not n.discourse.focalization:
                n.discourse.focalization = protag
                log.append(f"focalize {n.id} <- {protag}")

    if story.genre == "mystery" or story.nonlinear:
        # clue scenes retold as flashbacks, anchored at the final revelation scene
        revelation = next((n.id for n in reversed(sorted(
            scenes, key=lambda n: graph.unit_pos(n.id)))
            if n.beat_type in (BeatType.CLIMAX, BeatType.RESOLUTION)), None)
        clues = [n.id for n in scenes
                 if n.setup or any(graph.nodes[c].setup
                                   for c in n.children if c in graph.nodes)][:3]
        for cid in clues:
            if revelation and cid != revelation:
                analepsis(graph, cid, revelation)
                log.append(f"analepsis {cid} -> anchor {revelation}")

    if story.genre == "thriller":
        # cold open: promise the crisis early (flashforward)
        crisis = next((n.id for n in sorted(scenes, key=lambda n: graph.unit_pos(n.id))
                       if n.beat_type == BeatType.CRISIS), None)
        opening = next((n.id for n in sorted(scenes, key=lambda n: graph.unit_pos(n.id))), None)
        if crisis and opening and crisis != opening:
            prolepsis(graph, crisis, opening)
            log.append(f"prolepsis {crisis} -> anchor {opening}")

    return log


def rashomon(graph: BeatGraph, scene_id: str, character_ids: list[str]) -> list[str]:
    """Multi-focalization: register alternate tellings of one fabula scene.
    Returns planned focalization ids; each telling renders the same events
    through a different character (the fabula is told once, seen N times)."""
    if scene_id not in graph.nodes:
        raise KeyError(scene_id)
    graph.nodes[scene_id].discourse.frequency = f"repetitive:{len(character_ids)}"
    return character_ids
