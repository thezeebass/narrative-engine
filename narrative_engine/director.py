"""director.py — the Story Conference (M4): a theory-guided choose-your-own-adventure
for feature films. The writer seeds; the engine hypothesizes; every step presents
grounded option cards (source, demands, enables, example); the linter whispers as
editorial notes, never gates. Feature films first (other formats: future stage).
"""
from __future__ import annotations

import uuid

from .core import (Arc, ArcCheckpoint, ArcDelta, ArcType, BeatGraph, BeatType, BeatUnit,
                   Character, Conflict, Environment, Chronotope, Pressure, Prop, PropCharge,
                   Scale, StoryInput, TimeRangedRole, lint)
from .generator import (arc_progression, bind_roles, load_packs, load_situations,
                        _weave_props, _assign_location)
from .seed_analyzer import analyze_seed

_id = lambda: uuid.uuid4().hex[:8]
STAGES = ["genre", "skeleton", "cast", "world", "props", "beats", "review"]

_ALT_ARCS = {"POSITIVE": [("DISILLUSIONMENT", "the truth arrives, and it costs her"),
                          ("FALL", "the seed's corruption reading")],
             "DISILLUSIONMENT": [("POSITIVE", "she metabolizes the loss into power"),
                                 ("CORRUPTION", "the disillusion curdles")],
             "FALL": [("CORRUPTION", "she chooses the lie, eyes open"),
                      ("DISILLUSIONMENT", "she sees clearly — too late to rise")],
             "CORRUPTION": [("FALL", "a slow slide rather than a choice")],
             "FLAT": [("POSITIVE", "let her change after all")]}

_ALT_PEARSON = {"REBEL": ["CAREGIVER", "EXPLORER"], "RULER": ["SAGE", "MAGICIAN"],
                "LOVER": ["CREATOR", "JESTER"], "SAGE": ["MAGICIAN", "INNOCENT"],
                "CAREGIVER": ["REBEL", "RULER"], "EXPLORER": ["REBEL", "SAGE"],
                "HERO": ["ORPHAN", "INNOCENT"], "INNOCENT": ["ORPHAN", "LOVER"]}


class Conference:
    """One story conference = one feature film. Writer makes every choice."""

    def __init__(self, skeletons: dict, formats: dict | None = None,
                 packs: dict | None = None, situations: list | None = None,
                 llm: bool = True):
        self.skeletons = skeletons
        self.packs = packs or load_packs()
        self.situations = situations or load_situations()
        self.llm = llm
        self.sessions: dict[str, dict] = {}

    # ------------------------------------------------------------------ lifecycle
    def start(self, seed_text: str) -> dict:
        analysis = analyze_seed(seed_text, llm=self.llm)
        sid = _id()
        story = StoryInput(id=f"conf_{sid}", title=analysis.get("logline", "Untitled")[:60],
                           genre="drama", format_id="film", episode_count=1)
        self.sessions[sid] = {
            "sid": sid, "seed": seed_text, "analysis": analysis, "stage": "genre",
            "story": story, "graph": BeatGraph(story.id),
            "slot_queue": [], "slot_idx": 0, "req_idx": 0, "prev": None,
            "notes": [], "log": [],
        }
        return self._state(sid)

    def choose(self, sid: str, option) -> dict:
        s = self.sessions[sid]
        stage = s["stage"]
        getattr(self, f"_apply_{stage}")(s, option)
        if stage != "beats":
            s["stage"] = STAGES[STAGES.index(stage) + 1]
            if s["stage"] == "beats":
                self._queue_beats(s)
        return self._state(sid)

    def finish(self, sid: str) -> dict:
        from .pipeline import render_beat_sheet
        s = self.sessions[sid]
        story, graph = s["story"], s["graph"]
        if story.protagonist_id and story.characters[story.protagonist_id].arc:
            story.characters[story.protagonist_id].arc.checkpoints = s.get("cps", [])
        _weave_props(graph, story)
        issues = lint(graph, story, self.skeletons)
        story.title = story.title or "Untitled"
        return {"beat_sheet": render_beat_sheet(graph, story, issues, self.skeletons),
                "issues": [str(i) for i in issues],
                "graph": graph, "story": story}

    # ------------------------------------------------------------------ state/options
    def _state(self, sid: str) -> dict:
        s = self.sessions[sid]
        if s["stage"] == "beats" and s["slot_idx"] >= len(s["slot_queue"]):
            s["stage"] = "review"
        st = {"sid": sid, "stage": s["stage"], "seed": s["seed"],
              "analysis": s["analysis"], "notes": s["notes"], "log": s["log"][-6:]}
        if s["stage"] != "review":
            st["options"] = getattr(self, f"_options_{s['stage']}")(s)
        st["board"] = self._board(s)
        st["progress"] = f"{STAGES.index(s['stage'])}/{len(STAGES) - 1}"
        return st

    def _card(self, title, source, demands, enables, example, **kw) -> dict:
        return {"title": title, "source": source, "demands": demands,
                "enables": enables, "example": example, **kw}

    # ------------------------------------------------------------------ stage: genre
    def _options_genre(self, s) -> list:
        seen, cards = set(), []
        for g in s["analysis"].get("genres", []):
            gid = g.get("id", "drama")
            if gid in seen:
                continue
            seen.add(gid)
            pack = self.packs.get(gid, {})
            cards.append(self._card(
                gid.upper(), f"seed analysis — {g.get('fit', '')}",
                [f"promises the audience: {pack.get('promise', g.get('promise', '?'))}"],
                [f"opens the situation pool: {len(pack.get('situation_filter', [])) or 'all 36'} Polti situations"],
                g.get("fit", ""), kind="genre", genre=gid))
        for gid, pack in sorted(self.packs.items()):
            if gid not in seen:
                cards.append(self._card(
                    gid.upper(), "genre canon — not in the seed's first reading",
                    [f"promises: {pack.get('promise', '?')}"],
                    [f"opens {len(pack.get('situation_filter', []))} situations"],
                    "consider if the seed has a second genre heartbeat", kind="genre", genre=gid))
        return cards

    def _apply_genre(self, s, opt):
        gid = opt.get("genre", "drama") if isinstance(opt, dict) else str(opt)
        s["story"].genre = gid
        s["log"].append(f"genre set to {gid}")

    # ------------------------------------------------------------------ stage: skeleton
    def _options_skeleton(self, s) -> list:
        cards, seen = [], set()
        logline = s["analysis"].get("logline", s["seed"])
        for c in s["analysis"].get("skeleton_candidates", []):
            sk = self.skeletons.get(c["id"])
            if not sk:
                continue
            seen.add(sk.id)
            cards.append(self._card(
                sk.name, f"seed analysis — {c.get('reason', '')}",
                [f"philosophy: {sk.philosophy}", f"invariants: {', '.join(sk.invariants)}"],
                [f"{len(sk.slots)} slots; {sum(1 for x in sk.slots if x.required_arc_delta)} arc-coupled"],
                f"\u201c{logline}\u201d told as a {sk.name} story: "
                + ("disruption budget spent at ~10%." if "act" in sk.id else
                   "disruption hoarded for ~75% — the twist re-reads everything before it." if "kisho" in sk.id
                   else "a mythic cycle of departure and return."),
                kind="skeleton", skeleton=sk.id))
        for sk in sorted(self.skeletons.values(), key=lambda x: x.id):
            if sk.id not in seen:
                cards.append(self._card(
                    sk.name, "skeleton library",
                    [f"philosophy: {sk.philosophy}"],
                    [f"{len(sk.slots)} slots"],
                    "an alternate spine for the same seed", kind="skeleton", skeleton=sk.id))
        return cards

    def _apply_skeleton(self, s, opt):
        s["story"].skeleton_id = opt.get("skeleton", "three_act.v0") if isinstance(opt, dict) else str(opt)
        s["log"].append(f"skeleton: {s['story'].skeleton_id}")

    # ------------------------------------------------------------------ stage: cast
    def _options_cast(self, s) -> list:
        cards = []
        for ch in s["analysis"].get("characters", []):
            name = ch.get("name", "Figure")
            v, p, a = ch.get("vogler", "HERO"), ch.get("pearson", "EXPLORER"), ch.get("arc_type", "POSITIVE")
            endstate = arc_progression(ArcType[a], 2)[-1] if a in ArcType.__members__ else "?"
            cards.append(self._card(
                f"{name} — {p.title()} {v.title()}, {a} arc", "seed analysis",
                [f"Vogler: {v} · Pearson: {p}",
                 f"lie: {ch.get('lie_hint') or 'to be discovered in the room'}"],
                [f"arc end-state: {endstate}"],
                ch.get("hypothesis", ""), kind="cast",
                character={"name": name, "vogler": v, "pearson": p, "arc_type": a,
                           "want": ch.get("want_hint", ""), "lie": ch.get("lie_hint", ""),
                           "truth": "", "need": ""}))
            for alt_a, why in _ALT_ARCS.get(a, []):
                cards.append(self._card(
                    f"{name} — {p.title()} {v.title()}, {alt_a} arc", f"alternate reading — {why}",
                    [f"Vogler: {v} · Pearson: {p}", "arc direction re-threads every arc-coupled beat"],
                    [f"arc end-state: {arc_progression(ArcType[alt_a], 2)[-1]}"], why,
                    kind="cast", character={"name": name, "vogler": v, "pearson": p,
                                            "arc_type": alt_a, "want": ch.get("want_hint", ""),
                                            "lie": ch.get("lie_hint", ""), "truth": "", "need": ""}))
            for alt_p in _ALT_PEARSON.get(p, [])[:1]:
                cards.append(self._card(
                    f"{name} — {alt_p.title()} {v.title()}, {a} arc", f"alternate drive — {alt_p.title()}",
                    [f"Vogler: {v} · Pearson: {alt_p}"], ["changes the want, not the plot"],
                    "same figure, different engine", kind="cast",
                    character={"name": name, "vogler": v, "pearson": alt_p, "arc_type": a,
                               "want": ch.get("want_hint", ""), "lie": ch.get("lie_hint", ""),
                               "truth": "", "need": ""}))
        return cards

    def _apply_cast(self, s, opt):
        c = opt.get("character", {}) if isinstance(opt, dict) else {}
        name = c.get("name", "Figure")
        cid = "char_" + name.lower().replace(" ", "_")
        story = s["story"]
        story.characters[cid] = Character(
            cid, name, vogler=[TimeRangedRole(c.get("vogler", "HERO"))],
            pearson=[c.get("pearson", "EXPLORER")],
            arc=Arc(type=ArcType[c.get("arc_type", "POSITIVE")], want=c.get("want", ""),
                    need=c.get("need", ""), lie=c.get("lie", ""), truth=c.get("truth", "")))
        if not story.protagonist_id:
            story.protagonist_id = cid
        if c.get("vogler") == "SHADOW" and not story.characters[cid].mirror_of:
            story.characters[cid].mirror_of = story.protagonist_id
        s["analysis"]["characters"] = [x for x in s["analysis"].get("characters", [])
                                       if x.get("name") != name]
        s["log"].append(f"cast: {name} as {c.get('vogler')}/{c.get('pearson')} on {c.get('arc_type')}")

    # ------------------------------------------------------------------ stage: world
    def _options_world(self, s) -> list:
        cards = []
        world = s["analysis"].get("world", {})
        for e in world.get("environments", []):
            cards.append(self._card(
                f"{e.get('name')} — {e.get('chronotope', '?')}", "seed analysis — world reading",
                [f"chronotope: {e.get('chronotope')} (Bakhtin: this shape permits certain events)"],
                [f"pressure: {e.get('pressure')}",
                 f"affordances: {', '.join(e.get('affordances', [])) or '—'}"],
                world.get("reading", ""), kind="world", env=e))
        cards.append(self._card(
            "Split world — ordinary + special", "conference craft note",
            ["feature skeletons want both registers (HJ demands it; three-act wants the ordinary world destabilized)"],
            ["gives the story a 'home' and a 'deep water'"],
            "Anchor the character somewhere safe, then take it from them.", kind="world",
            env={"name": "Home", "chronotope": "HOME", "affordances": ["intimacy"],
                 "pressure": "CONTAINED", "register": "ordinary_world"},
            env2={"name": "The Deep Water", "chronotope": "ROAD", "affordances": ["pursuit", "encounters"],
                  "pressure": "ESCALATING", "register": "special_world"}))
        return cards

    def _apply_world(self, s, opt):
        story = s["story"]
        for e in ([opt.get("env"), opt.get("env2")] if isinstance(opt, dict) else []):
            if not e:
                continue
            eid = "env_" + e["name"].lower().replace(" ", "_")
            story.environments[eid] = Environment(
                eid, e["name"], Chronotope[e.get("chronotope", "LABYRINTH")],
                e.get("affordances", []), Pressure[e.get("pressure", "CONTAINED")],
                register=e.get("register", "special_world"))
        s["log"].append(f"world: {', '.join(story.environments)}")

    # ------------------------------------------------------------------ stage: props
    def _options_props(self, s) -> list:
        obj = s["analysis"].get("charged_object")
        cards = []
        if obj:
            cards.append(self._card(
                f"{obj.get('name')} — Chekhov's gun", "seed analysis — charged object",
                ["must be planted early and paid off late (linter R1)",
                 f"charge: {obj.get('charge', 'HIGH')} — the audience will wait for it"],
                ["gives the climax a physical trigger"], "bind it to the ending.",
                kind="props", prop={"name": obj.get("name"), "charge": obj.get("charge", "HIGH"),
                                    "transformation": obj.get("transformation", "symbolic")}))
        cards.append(self._card(
            "No charged object", "minimalism",
            ["nothing hangs on the wall"],
            ["the climax must be paid off by character, not object"],
            "people over props", kind="props", prop=None))
        return cards

    def _apply_props(self, s, opt):
        p = opt.get("prop") if isinstance(opt, dict) else None
        if p:
            pid = "prop_" + p["name"].lower().replace(" ", "_")
            s["story"].props[pid] = Prop(pid, p["name"], PropCharge[p.get("charge", "HIGH")],
                                         transformation=p.get("transformation", "symbolic"))
        s["log"].append(f"props: {list(s['story'].props) or 'none'}")

    # ------------------------------------------------------------------ stage: beats
    def _queue_beats(self, s):
        skel = self.skeletons[s["story"].skeleton_id]
        slots = []
        for slot in skel.slots:
            for _ in range(3 if slot.repeat else 1):
                slots.append(slot)
        slots.sort(key=lambda x: x.window[0])
        groups = [[x for x in slots if x.window[1] <= 0.28],
                  [x for x in slots if x.window[0] < 0.72 and x.window[1] > 0.28],
                  [x for x in slots if x.window[0] >= 0.72]]
        queue, g = [], s["graph"]
        story = s["story"]
        protag = story.characters.get(story.protagonist_id)
        if protag and protag.arc and protag.arc.type == ArcType.FLAT and not protag.arc.influence:
            other = next((c for c in story.characters.values() if c.id != protag.id), None)
            if other:
                protag.arc.influence = other.id
                other.arc = other.arc or Arc(type=ArcType.POSITIVE)
        for ci, grp in enumerate([x for x in groups if x], 1):
            lo, hi = min(x.window[0] for x in grp), max(x.window[1] for x in grp)
            aid = f"act{ci}"
            g.add(BeatUnit(aid, Scale.ACT, grp[len(grp) // 2].beat_type, f"act {ci}",
                           pos=lo, dur=max(hi - lo, 0.05), slot_bound=False), None)
            if s["prev"] and s["prev"] != aid:
                g.link(s["prev"], aid)
            s["prev"] = aid
            for si, slot in enumerate(grp, 1):
                queue.append({"slot": slot, "act": aid, "i": si,
                              "act_lo": lo, "act_span": max(hi - lo, 0.05)})
        s["slot_queue"], s["slot_idx"] = queue, 0
        s["cps"] = []

    def _sit_pool(self, s) -> list:
        pack = self.packs.get(s["story"].genre)
        filt = set(pack["situation_filter"]) if pack else set()
        return [x for x in self.situations if not filt or x.id in filt] or self.situations

    def _options_beats(self, s) -> list:
        if s["slot_idx"] >= len(s["slot_queue"]):
            return []
        item = s["slot_queue"][s["slot_idx"]]
        slot, story = item["slot"], s["story"]
        pool = self._sit_pool(s)
        protag = story.characters.get(story.protagonist_id)
        names = {cid: c.name for cid, c in story.characters.items()}
        cards = []
        for k in range(3):
            sit = pool[(s["slot_idx"] * 2 + k) % len(pool)]
            bound = bind_roles(sit, story)
            missing = [r for r, cid in bound.items() if not cid]
            role_line = ", ".join(f"{r} = {names.get(cid, cid or '?')}" for r, cid in bound.items())
            env = _assign_location(story, slot.window[0])
            env_name = story.environments[env].name if env else "an unnamed place"
            demands = [f"lands at {slot.window[0]:.0%}–{slot.window[1]:.0%} of the story"]
            if slot.required_arc_delta:
                demands.append("arc-coupled: must move the protagonist's inner state")
            if missing:
                demands.append(f"needs a new character for: {', '.join(missing)}")
            nxt = (s["slot_queue"][s["slot_idx"] + 1]["slot"].beat_type.value
                   if s["slot_idx"] + 1 < len(s["slot_queue"]) else "the ending")
            example = (f"At {env_name}: {role_line}. {sit.predicate.capitalize()} — "
                       f"the {slot.beat_type.value.lower()} beat turns on this.")
            cards.append(self._card(
                f"{sit.name} — {slot.beat_type.value}",
                f"Polti · {story.genre} canon · {self.skeletons[story.skeleton_id].name}",
                demands, [f"sets up: {nxt}"], example,
                kind="beat", situation=sit.id, roles=bound, env=env, slot_idx=s["slot_idx"]))
        if slot.beat_type == BeatType.MIDPOINT and protag and protag.arc \
                and protag.arc.type == ArcType.POSITIVE:
            cards.append(self._card(
                "DARK INVERSION — the midpoint breaks her", "craft option — arc inversion",
                ["re-threads the remaining arc-coupled beats as a FALL"],
                ["the ending is no longer healing; it is verdict"],
                "The midpoint doesn't shake the lie — it cashes it. Everything after is consequence.",
                kind="inversion"))
        cards.append(self._card("Writer's own beat", "the room is yours",
                                ["say it in your words"], ["the engine will still validate it"],
                                "(describe the beat as you see it)", kind="custom"))
        return cards

    def _apply_beats(self, s, opt):
        story, g, item = s["story"], s["graph"], s["slot_queue"][s["slot_idx"]]
        slot = item["slot"]
        if isinstance(opt, dict) and opt.get("kind") == "inversion":
            story.characters[story.protagonist_id].arc.type = ArcType.FALL
            s["req_idx"] = 0
            s["log"].append("MIDPOINT INVERSION: arc re-threaded as FALL")
            s["notes"] = ["Editorial: the arc is now a FALL — the climax must be a verdict, not a rescue."]
            return
        prefix = f"a{s['slot_idx']:02d}"
        sq = f"{prefix}_seq"
        rel = (slot.window[0] - item["act_lo"]) / item["act_span"]
        g.add(BeatUnit(sq, Scale.SEQUENCE, slot.beat_type, f"{slot.beat_type.value}",
                       pos=min(rel, 0.97), dur=0.03, slot_bound=False), item["act"])
        scid = f"{prefix}_sc"
        if isinstance(opt, dict) and opt.get("kind") == "custom":
            sit_name, sit_pred = "Writer's beat", opt.get("text", "as the writer described")
            bound, env = {}, _assign_location(story, slot.window[0])
            sit_id = None
        else:
            sit = next(x for x in self.situations if x.id == opt["situation"])
            sit_name, sit_pred = sit.name, sit.predicate
            bound = opt.get("roles", bind_roles(sit, story))
            env = opt.get("env") or _assign_location(story, slot.window[0])
            sit_id = sit.id
        deltas = []
        if slot.required_arc_delta:
            n_req = sum(1 for it in s["slot_queue"] if it["slot"].required_arc_delta)
            prog = arc_progression(story.characters[story.protagonist_id].arc.type, n_req + 1)
            i = s["req_idx"]
            deltas.append(ArcDelta(story.protagonist_id, prog[i], prog[i + 1]))
            s["cps"].append(ArcCheckpoint(scid, prog[i + 1]))
            for c in story.characters.values():
                if any(r.role == "SHADOW" for r in c.vogler) and c.arc:
                    sp = arc_progression(c.arc.type, 8)
                    deltas.append(ArcDelta(c.id, sp[i], sp[i + 1]))
                    break
            s["req_idx"] += 1
        g.add(BeatUnit(scid, Scale.SCENE, slot.beat_type, f"{sit_name}: {slot.beat_type.value}",
                       pos=0.0, dur=1.0, slot_bound=True, situation=sit_id,
                       roles_bound=bound, location=env, arc_deltas=deltas,
                       conflict=Conflict(sit_pred, story.stakes or "TBD")), sq)
        for bi in (1, 2):
            g.add(BeatUnit(f"{scid}_b{bi}", Scale.BEAT, slot.beat_type,
                           ("approach: " if bi == 1 else "turn: ") + sit_pred,
                           pos=(bi - 1) * 0.5, dur=0.5,
                           conflict=Conflict(("investigate/approach" if bi == 1 else "confront/turn")
                                             + f" — {sit_pred}", story.stakes or "TBD"),
                           arc_deltas=deltas if (bi == 2 and deltas) else []), scid)
        for nid in (sq, scid, f"{scid}_b1", f"{scid}_b2"):
            if s["prev"] and s["prev"] != nid:
                g.link(s["prev"], nid)
            s["prev"] = nid
        s["slot_idx"] += 1
        s["log"].append(f"beat {s['slot_idx']}/{len(s['slot_queue'])}: {sit_name} as {slot.beat_type.value}")
        s["notes"] = [self._editorialize(i) for i in lint(g, story, self.skeletons)][:4]

    @staticmethod
    def _editorialize(issue) -> str:
        q = {"R1": "You have planted something unpaid — where should it go off?",
             "R9": "A beat currently changes nothing — want to sharpen its turn?",
             "R11": "A scene has no home yet — which space should hold it?",
             "R2": "The midpoint must move the protagonist — which way?",
             "R6": "The causal chain has a gap or loop."}.get(issue.rule)
        return f"Editorial ({issue.rule}): {q or issue.message}"

    # ------------------------------------------------------------------ board (UI)
    def _board(self, s) -> dict:
        story, g = s["story"], s["graph"]
        cards, links = [], []
        x, y = 60, 60
        cards.append({"id": "seed", "kind": "seed", "title": s["seed"][:90],
                      "sub": "the seed", "x": x, "y": y, "tier": 0})
        y += 110
        if s["stage"] != "genre":
            cards.append({"id": "genre", "kind": "genre", "title": story.genre.upper(),
                          "sub": self.packs.get(story.genre, {}).get("promise", ""),
                          "x": x, "y": y, "tier": 0}); y += 100
        for cid, c in story.characters.items():
            cards.append({"id": cid, "kind": "character", "title": c.name,
                          "sub": f"{', '.join(r.role for r in c.vogler)} · "
                                 f"{c.arc.type.value if c.arc else '?'} arc",
                          "x": x, "y": y, "tier": 0}); y += 90
            if c.mirror_of and c.mirror_of in story.characters:
                links.append({"from": cid, "to": c.mirror_of, "kind": "mirror"})
        for eid, e in story.environments.items():
            cards.append({"id": eid, "kind": "environment", "title": e.name,
                          "sub": f"{e.chronotope.value} · {e.pressure.value}",
                          "x": x, "y": y, "tier": 0}); y += 90
        bx = 420
        prev_sc = None
        for i, n in enumerate(sorted((n for n in g.nodes.values() if n.scale == Scale.SCENE),
                                     key=lambda n: g.unit_pos(n.id))):
            row, col = divmod(i, 6)
            cards.append({"id": n.id, "kind": "scene", "title": n.summary[:64],
                          "sub": f"{n.beat_type.value} @{g.unit_pos(n.id):.2f}",
                          "x": bx + col * 190, "y": 80 + row * 130, "tier": 1})
            if prev_sc:
                links.append({"from": prev_sc, "to": n.id, "kind": "causal"})
            prev_sc = n.id
        for pid, p in story.props.items():
            if p.planted_at and p.payoff_at and p.planted_at in g.nodes and p.payoff_at in g.nodes:
                links.append({"from": p.planted_at, "to": p.payoff_at, "kind": "chekhov"})
        return {"cards": cards, "links": links}
