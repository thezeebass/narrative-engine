"""generator.py — Stage 2/3: slot-filling. Turns typed variables into a full BeatGraph.

Pipeline within this module:
  1. select situations   — genre pack filters Polti-36; cast compatibility scores
  2. bind roles          — situation role slots -> characters via archetype keywords
  3. place structure     — skeleton slots grouped into acts; sequences at slot windows
  4. assign locations    — pressure discipline (R11): ordinary early, escalating late
  5. weave props         — charged props planted early, paid off at climax (R1)
  6. thread arcs         — arc_progression() assigns monotonic deltas to required slots
                           (R2/R3/R10); FLAT arcs invert to the influence character (R4)
"""
import json
import os

from .core import (Arc, ArcCheckpoint, ArcDelta, ArcType, BeatGraph, BeatType, BeatUnit,
                   Character, Conflict, Environment, Chronotope, Pressure, Prop, PropCharge,
                   Scale, SituationTemplate, StoryInput, TimeRangedRole, lint,
                   resolve_format)

_PKG = os.path.dirname(os.path.abspath(__file__))

# ------------------------------------------------------------------ data loading

def load_packs(directory: str | None = None) -> dict:
    directory = directory or os.path.join(_PKG, "genre_packs")
    out = {}
    for fn in sorted(os.listdir(directory)):
        if fn.endswith(".json"):
            with open(os.path.join(directory, fn), encoding="utf-8") as fh:
                d = json.load(fh)
            out[d["id"]] = d
    return out


def load_situations(path: str | None = None) -> list[SituationTemplate]:
    path = path or os.path.join(_PKG, "situations", "polti.json")
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    return [SituationTemplate(s["id"], s["name"], s["roles"], s["predicate"],
                              Scale[s.get("default_scale", "SEQUENCE")],
                              s.get("genre_tags", []))
            for s in d["situations"]]


# ------------------------------------------------------------------ role binding

VILLAINOUS = {"criminal", "persecutor", "tyrant", "adversary", "punishment",
              "master_of_misfortune", "betrayed", "deceived_spouse", "jealous_one",
              "victorious_enemy", "immortal", "hateful_kin", "distress"}
HELPER = {"rescuer", "power", "guardian", "interrogator", "arbitrator", "messenger",
          "revealer", "discoverer", "helper"}
HEROISH = {"suppliant", "avenger", "fugitive", "unfortunate", "conspirator",
           "bold_leader", "hero", "lover", "solicitor", "madman", "imprudent",
           "ambitious_one", "mistaken_one", "culprit", "kinsman", "seeker", "adventurer"}


def _vogler_set(c: Character) -> set:
    return {r.role.upper() for r in c.vogler}


def bind_roles(sit: SituationTemplate, story: StoryInput) -> dict:
    """Bind situation role slots to cast. Priority: SHADOW characters take villainous
    slots, the protagonist takes a hero-ish slot, mentors take helper slots."""
    cast = list(story.characters.values())
    protag = story.characters.get(story.protagonist_id or "", None)
    bound, used = {}, set()

    def claim(c, r):
        if c.id not in used:
            bound[r] = c.id
            used.add(c.id)
            return True
        return False

    shadows = [c for c in cast if "SHADOW" in _vogler_set(c)]
    mentors = [c for c in cast if "MENTOR" in _vogler_set(c)]
    for role in sit.roles:
        rl = role.lower()
        if any(k in rl for k in VILLAINOUS):
            for c in shadows:
                if claim(c, role):
                    break
    for role in sit.roles:
        rl = role.lower()
        if role not in bound and any(k in rl for k in HELPER):
            for c in mentors:
                if claim(c, role):
                    break
    for role in sit.roles:
        rl = role.lower()
        if role not in bound and any(k in rl for k in HEROISH):
            if protag and claim(protag, role):
                pass
    for role in sit.roles:
        if role not in bound:
            cands = [c for c in cast if c.id not in used] or cast
            bound[role] = cands[0].id if cands else (protag.id if protag else "")
    return bound


# ------------------------------------------------------------------ arcs

_PROGRESSION = {
    "POSITIVE": ("lie_intact", "lie_shaken", "truth_accepted"),
    "FLAT": ("truth_held", "truth_tested", "truth_upheld"),
    "DISILLUSIONMENT": ("lie_intact", "lie_shaken", "painful_truth_accepted"),
    "FALL": ("lie_intact", "lie_shaken", "lie_triumphant"),
    "CORRUPTION": ("truth_held", "truth_tested", "corrupted"),
}


def arc_progression(arc_type: ArcType, n: int) -> list[str]:
    """n monotonic arc states from opening to ending position."""
    base = _PROGRESSION[arc_type.name]
    if n <= 0:
        return []
    if n == 1:
        return [base[-1]]
    return [base[min(2, round(2 * i / (n - 1)))] for i in range(n)]


# ------------------------------------------------------------------ the generator

def _slot_instances(skel) -> list:
    """Expand skeleton slots: repeats become 3 instances."""
    out = []
    for slot in skel.slots:
        reps = 3 if slot.repeat else 1
        for _ in range(reps):
            out.append(slot)
    return sorted(out, key=lambda s: s.window[0])


def _build_unit(g: BeatGraph, story: StoryInput, skel, prefix: str, parent: str | None,
                situations: list, sit_offset: int, checkpoint_sink: list) -> list[str]:
    """Build one story unit (film or episode): acts <- slot groups <- situations <- scenes <- beats.
    Returns the ordered node ids for causal chaining."""
    slots = _slot_instances(skel)
    # group slots into acts by window position
    groups = [[s for s in slots if s.window[1] <= 0.28],
              [s for s in slots if s.window[1] > 0.28 and s.window[0] < 0.72],
              [s for s in slots if s.window[0] >= 0.72]]
    groups = [grp for grp in groups if grp]

    flat: list[str] = []
    sit_i = sit_offset
    req_idx = 0
    n_req = sum(1 for s in slots if s.required_arc_delta)
    protag = story.characters.get(story.protagonist_id or "", None)
    prog = (arc_progression(protag.arc.type, n_req + 1)
            if protag and protag.arc else [])
    for ai, grp in enumerate(groups, 1):
        lo, hi = min(s.window[0] for s in grp), max(s.window[1] for s in grp)
        aid = f"{prefix}_act{ai}"
        g.add(BeatUnit(aid, Scale.ACT, grp[len(grp) // 2].beat_type,
                       f"act {ai}", pos=lo, dur=max(hi - lo, 0.05), slot_bound=False), parent)
        flat.append(aid)
        for si, slot in enumerate(grp, 1):
            sq = f"{prefix}_a{ai}s{si:02d}_{slot.beat_type.value}"
            span = max(hi - lo, 0.05)
            rel = (slot.window[0] - lo) / span
            g.add(BeatUnit(sq, Scale.SEQUENCE, slot.beat_type,
                           f"{slot.beat_type.value}" + (f" ({slot.arc_coupling})" if slot.arc_coupling else ""),
                           pos=min(rel, 0.97), dur=0.03, slot_bound=False), aid)
            scid = sq + "_sc"
            sit = situations[sit_i % len(situations)]
            sit_i += 1
            unit_pos = slot.window[0]
            loc = _assign_location(story, unit_pos)
            bound = bind_roles(sit, story)

            # arc deltas for required slots: progression spans exactly the required slots,
            # so the final required slot (CLIMAX) lands on the arc's end state (R3)
            deltas = []
            if slot.required_arc_delta and prog:
                if protag.arc.type != ArcType.FLAT:
                    deltas.append(ArcDelta(protag.id, prog[req_idx], prog[req_idx + 1]))
                    checkpoint_sink.append((protag.id, scid, prog[req_idx + 1]))
                    _shadow_delta(story, deltas, req_idx, n_req)
                else:
                    infl = story.characters.get(protag.arc.influence or "", None)
                    if infl and infl.arc:
                        ip = arc_progression(infl.arc.type, n_req + 1)
                        deltas.append(ArcDelta(infl.id, ip[req_idx], ip[req_idx + 1]))
                        checkpoint_sink.append((infl.id, scid, ip[req_idx + 1]))
                req_idx += 1

            g.add(BeatUnit(scid, Scale.SCENE, slot.beat_type,
                           f"{sit.name}: {slot.beat_type.value}",
                           pos=0.0, dur=1.0, slot_bound=True,
                           situation=sit.id, roles_bound=bound, location=loc,
                           arc_deltas=deltas,
                           conflict=Conflict(sit.predicate, story.stakes or "TBD")), sq)
            flat.append(sq); flat.append(scid)
            for bi in (1, 2):
                bid = f"{scid}_b{bi}"
                g.add(BeatUnit(bid, Scale.BEAT, slot.beat_type,
                               ("approach: " if bi == 1 else "turn: ") + sit.predicate,
                               pos=(bi - 1) * 0.5, dur=0.5,
                               conflict=Conflict(("investigate/approach" if bi == 1 else "confront/turn")
                                                 + f" — {sit.predicate}",
                                                 story.stakes or "TBD"),
                               arc_deltas=deltas if (bi == 2 and deltas) else []), scid)
                flat.append(bid)
    return flat, sit_i


def _shadow_delta(story: StoryInput, deltas: list, req_idx: int, n_req: int) -> None:
    """Mirror the protagonist's movement with the Shadow's own arc progression."""
    for c in story.characters.values():
        if "SHADOW" in _vogler_set(c) and c.arc:
            sp = arc_progression(c.arc.type, n_req + 1)
            deltas.append(ArcDelta(c.id, sp[req_idx], sp[req_idx + 1]))
            return


def _assign_location(story: StoryInput, unit_pos: float) -> str | None:
    envs = list(story.environments.values())
    if not envs:
        return None
    ordinary = [e for e in envs if e.register == "ordinary_world"]
    hot = [e for e in envs if e.pressure in (Pressure.ESCALATING, Pressure.COLLAPSING)]
    if unit_pos < 0.2 and ordinary:
        return ordinary[0].id
    if unit_pos > 0.5 and hot:
        return hot[0].id
    return envs[0].id


def _weave_props(g: BeatGraph, story: StoryInput) -> None:
    """Plant charged props in an early beat, pay them off at the climax (R1)."""
    scenes = sorted((n for n in g.nodes.values() if n.scale == Scale.SCENE),
                    key=lambda n: g.unit_pos(n.id))
    beats = sorted((n for n in g.nodes.values() if n.scale == Scale.BEAT),
                   key=lambda n: g.unit_pos(n.id))
    if not beats:
        return
    for p in story.props.values():
        if p.charge == PropCharge.LOW:
            continue
        plant = next((b for b in beats if g.unit_pos(b.id) < 0.25), beats[0])
        pay = next((b for b in reversed(beats) if g.unit_pos(b.id) > 0.8), beats[-1])
        p.planted_at, p.payoff_at = plant.id, pay.id
        g.nodes[plant.id].setup.append(p.id)
        g.nodes[pay.id].payoff.append(p.id)


def _default_envs(story: StoryInput) -> None:
    """Fallback environments so R11 never fails on an empty world."""
    if story.environments:
        return
    story.environments["env_home"] = Environment(
        "env_home", "Home", Chronotope.HOME, ["intimacy", "concealment"],
        Pressure.CONTAINED, register="ordinary_world")
    story.environments["env_road"] = Environment(
        "env_road", "The Road", Chronotope.ROAD, ["pursuit", "encounters"],
        Pressure.ESCALATING, register="special_world")


def generate_story(story_spec: dict, skeletons: dict, formats: dict,
                   packs: dict | None = None,
                   situations: list | None = None) -> tuple[BeatGraph, StoryInput]:
    """Stage 2+3 — input variables -> complete BeatGraph. `story_spec` is the
    'story' section of a StoryInput JSON (no graph needed)."""
    from .pipeline import load_story_spec
    packs = packs or load_packs()
    situations = situations or load_situations()
    story = load_story_spec(story_spec)
    if not story.characters:
        raise ValueError("at least one character is required")
    if not story.protagonist_id:
        story.protagonist_id = next(iter(story.characters))
    if story.protagonist_id not in story.characters:
        raise ValueError(f"protagonist_id '{story.protagonist_id}' not found in characters")
    protag = story.characters[story.protagonist_id]
    if not protag.arc:
        protag.arc = Arc(type=ArcType.POSITIVE, want="(want)", need="(need)",
                         lie="(lie)", truth="(truth)")
    if protag.arc.type == ArcType.FLAT and not protag.arc.influence:
        other = next((c for c in story.characters.values() if c.id != protag.id), None)
        if other:
            protag.arc.influence = other.id
            if not other.arc:
                other.arc = Arc(type=ArcType.POSITIVE)
    for c in story.characters.values():
        if "SHADOW" in _vogler_set(c) and not c.mirror_of:
            c.mirror_of = story.protagonist_id
    _default_envs(story)

    pack = packs.get(story.genre)
    filt = set(pack["situation_filter"]) if pack else set()
    pool = [s for s in situations if not filt or s.id in filt] or situations

    skel_id = story.skeleton_id
    pack_fmt = resolve_format(formats, story.format_id)
    if pack_fmt.get("episode_skeleton") and story.format_id != "film":
        skel_id = pack_fmt["episode_skeleton"]
    skel = skeletons.get(skel_id)
    if skel is None:
        raise ValueError(f"unknown skeleton '{skel_id}'")

    g = BeatGraph(story.id)
    checkpoint_sink: list = []
    containers = pack_fmt.get("containers", [])
    chain, prev = [], None
    for sc in containers:
        nid = sc.lower()
        g.add(BeatUnit(nid, Scale[sc], BeatType.STASIS, f"{sc.title()} container",
                       pos=0.0, dur=1.0, slot_bound=False, auto=True), prev)
        chain.append(nid); prev = nid

    lo, hi = pack_fmt.get("episodes", [1, 1])
    n_ep = max(lo, min(hi, story.episode_count or lo))
    flat = list(chain)
    sit_i = 0
    ep_ids: list[str] = []
    for k in range(n_ep):
        eid = f"ep{k+1}"
        ep_ids.append(eid)
        g.add(BeatUnit(eid, Scale.FILM, BeatType.ESCALATION,
                       f"episode {k+1}" if n_ep > 1 else story.title or "story",
                       pos=k / n_ep, dur=1 / n_ep, slot_bound=False), prev)
        unit_flat, sit_i = _build_unit(g, story, skel, eid, eid, pool, sit_i,
                                       checkpoint_sink)
        flat.append(eid)
        flat.extend(unit_flat)
    for a, b in zip(flat, flat[1:]):
        g.link(a, b)

    _weave_props(g, story)

    # record arc checkpoints from the sink (monotonic by construction)
    if n_ep == 1:
        for cid, ref, st in checkpoint_sink:
            c = story.characters[cid]
            if c.arc:
                c.arc.checkpoints.append(ArcCheckpoint(ref, st))
    else:
        # series: per-episode mini-arcs reset (episodic engine); the macro movement
        # lives in season-level checkpoints — one per episode, at its CLIMAX scene
        season_prog = arc_progression(protag.arc.type, n_ep) if protag.arc else []
        anchor = protag.arc.influence if (protag.arc and protag.arc.type == ArcType.FLAT
                                          and protag.arc.influence) else protag.id
        ac = story.characters[anchor]
        if ac.arc:
            ac.arc.checkpoints = []
            for k, eid in enumerate(ep_ids):
                mine = [e for e in checkpoint_sink
                        if e[0] == anchor and e[1].startswith(eid + "_")]
                if mine:
                    _, ref, _ = mine[-1]
                    st = season_prog[k] if k < len(season_prog) else "lie_shaken"
                    ac.arc.checkpoints.append(ArcCheckpoint(ref, st))

    return g, story
