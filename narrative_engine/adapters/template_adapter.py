"""template_adapter — deterministic mad-libs surface (zero cost, tests the structure layer)."""
from ..core import Scale


def generate_beat(beat, context: dict) -> dict:
    names = context["names"]
    loc = context["envs"].get(getattr(beat, "location", None), {})
    loc_name = loc.get("name", "an unnamed place")
    sit = context["situations"].get(getattr(beat, "situation", None), {})
    sit_name = sit.get("name", beat.beat_type.value.title())
    predicate = sit.get("predicate", beat.summary)
    roles = ", ".join(f"{r} = {names.get(cid, cid)}" for r, cid in
                      (getattr(beat, "roles_bound", None) or {}).items()) or "the cast"
    arcs = "; ".join(f"{names.get(d.character, d.character)} moves from {d.from_state} to {d.to_state}"
                     for d in getattr(beat, "arc_deltas", []) if d.to_state)
    conflict = beat.conflict.predicate if getattr(beat, "conflict", None) else "events unfold"
    stakes = beat.conflict.stakes if getattr(beat, "conflict", None) else ""

    focal = beat.discourse.focalization if hasattr(beat, "discourse") else None
    pov = f"Through {names.get(focal, focal)}'s eyes: " if focal else ""

    if beat.scale == Scale.SCENE:
        prose = (f"{pov}At {loc_name}, {sit_name} — {predicate}. "
                 f"The players: {roles}. The pressure: {conflict}"
                 + (f" (what hangs in the balance: {stakes})" if stakes else ".")
                 + (f" By the scene's end, {arcs}." if arcs else ""))
    else:
        prose = (f"{pov}{beat.summary}. {conflict.capitalize()}"
                 + (f" — {stakes}." if stakes else "."))

    elements = [names.get(cid, cid) for cid in
                (getattr(beat, "roles_bound", None) or {}).values()] + [loc_name, sit_name]
    return {"beat_id": beat.id, "prose": prose, "elements": elements,
            "dialogue_chars": sorted({names.get(cid, cid) for cid in
                                      (getattr(beat, "roles_bound", None) or {}).values()})}
