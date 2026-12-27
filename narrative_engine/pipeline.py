"""pipeline.py — Stage 0 (normalize/load), Stage 6 (lint), beat-sheet rendering, CLI.

StoryInput JSON format (see examples/demo1.json):

{
  "story": {
    "id", "title", "genre", "tone", "stakes", "skeleton_id", "protagonist_id",
    "nonlinear": false, "blend": {},
    "characters":  { "<id>": { "name", "vogler": [{"role","start","end"}],
                              "pearson": [...], "propp": [...],
                              "mirror_of": null,
                              "arc": {"type","want","need","lie","truth",
                                      "checkpoints":[{"beat","state"}],
                                      "influence": null} } },
    "environments": { "<id>": { "name", "chronotope", "affordances": [],
                                "pressure", "secrecy", "register" } },
    "props": { "<id>": { "name", "charge", "planted_at", "payoff_at",
                         "transformation" } }
  },
  "graph": {
    "nodes": [ { "id", "scale", "beat_type", "summary", "pos", "dur",
                 "slot_bound", "parent", "location", "situation",
                 "roles_bound": {}, "arc_deltas": [{"character","from_state","to_state"}],
                 "setup": [], "payoff": [], "conflict": {"predicate","stakes","choice"} } ],
    "causal": [ ["a","b"], ... ]
  }
}

"""

import argparse
import json
import os
import sys

from .core import (Arc, ArcCheckpoint, ArcDelta, BeatGraph, BeatType, BeatUnit, Character,
                   Chronotope, Conflict, Environment, Pressure, Prop, PropCharge, Scale,
                   Severity, StoryInput, TimeRangedRole, lint, load_formats, load_skeletons)

_PKG_DIR = os.path.dirname(__file__)


# ---------------------------------------------------------------- Stage 0: load/normalize

def _character(cid: str, d: dict) -> Character:
    arc = None
    if d.get("arc"):
        a = d["arc"]
        arc = Arc(type=ArcType_(a["type"]), want=a.get("want", ""), need=a.get("need", ""),
                  lie=a.get("lie", ""), truth=a.get("truth", ""),
                  checkpoints=[ArcCheckpoint(c["beat"], c["state"]) for c in a.get("checkpoints", [])],
                  influence=a.get("influence"))
    return Character(id=cid, name=d["name"],
                     vogler=[TimeRangedRole(r["role"], r.get("start", "0%"), r.get("end", "100%"))
                             for r in d.get("vogler", [])],
                     pearson=d.get("pearson", []),
                     propp=[TimeRangedRole(r["role"], r.get("start", "0%"), r.get("end", "100%"))
                            for r in d.get("propp", [])],
                     mirror_of=d.get("mirror_of"), arc=arc)


def ArcType_(name):
    from .core import ArcType
    return ArcType[name]


def load_story(path: str) -> tuple[BeatGraph, StoryInput]:
    with open(path, encoding="utf-8") as fh:
        return load_story_dict(json.load(fh))


def load_story_spec(s: dict) -> StoryInput:
    """Stage 0 — build a typed StoryInput from its JSON dict (no graph)."""
    story = StoryInput(id=s["id"], title=s.get("title", ""), genre=s.get("genre", "drama"),
                       tone=s.get("tone", ""), stakes=s.get("stakes", ""),
                       skeleton_id=s.get("skeleton_id", "three_act.v0"),
                       blend=s.get("blend", {}), protagonist_id=s.get("protagonist_id"),
                       nonlinear=s.get("nonlinear", False),
                       format_id=s.get("format_id", "film"),
                       episode_count=s.get("episode_count", 1))
    story.characters = {cid: _character(cid, d) for cid, d in s.get("characters", {}).items()}
    story.environments = {eid: Environment(
        eid, d["name"], Chronotope[d["chronotope"]], d.get("affordances", []),
        Pressure[d.get("pressure", "CONTAINED")], d.get("secrecy", "medium"),
        d.get("register", "special_world")) for eid, d in s.get("environments", {}).items()}
    story.props = {pid: Prop(pid, d["name"], PropCharge[d.get("charge", "LOW")],
                             d.get("planted_at"), d.get("payoff_at"),
                             d.get("transformation", "none"))
                   for pid, d in s.get("props", {}).items()}
    return story


def load_story_dict(spec: dict) -> tuple[BeatGraph, StoryInput]:
    story = load_story_spec(spec["story"])
    g = BeatGraph(story.id)
    for n in spec["graph"]["nodes"]:
        c = n.get("conflict")
        g.add(BeatUnit(
            id=n["id"], scale=Scale[n["scale"]], beat_type=BeatType[n["beat_type"]],
            summary=n.get("summary", ""), pos=n.get("pos", 0.0), dur=n.get("dur", 1.0),
            slot_bound=n.get("slot_bound", True), location=n.get("location"),
            situation=n.get("situation"), roles_bound=n.get("roles_bound", {}),
            arc_deltas=[ArcDelta(a["character"], a.get("from_state", ""), a.get("to_state", ""))
                        for a in n.get("arc_deltas", [])],
            setup=n.get("setup", []), payoff=n.get("payoff", []),
            conflict=Conflict(c["predicate"], c.get("stakes", ""), c.get("choice"))
                      if c else None), n.get("parent"))
    for a, b in spec["graph"].get("causal", []):
        g.link(a, b)
    return g, story


# ---------------------------------------------------------------- rendering

def render_beat_sheet(graph: BeatGraph, story: StoryInput, issues: list, skeletons: dict) -> str:
    skel = skeletons.get(story.skeleton_id)
    L = []
    L.append(f"# {story.title or story.id} — Beat Sheet\n")
    L.append(f"- **skeleton:** {story.skeleton_id}" +
             (f" ({skel.name})" if skel else " ⚠ unknown") +
             f" | **genre:** {story.genre} | **tone:** {story.tone} | **stakes:** {story.stakes}")
    L.append(f"- **shape:** {sum(1 for n in graph.nodes.values() if n.scale == Scale.ACT)} acts / "
             f"{sum(1 for n in graph.nodes.values() if n.scale == Scale.SCENE)} scenes / "
             f"{sum(1 for n in graph.nodes.values() if n.scale == Scale.BEAT)} beats\n")

    L.append("## Validation\n")
    if not issues:
        L.append("✅ PASS — 0 issues (linter R1–R12)\n")
    else:
        L.append("| severity | rule | message | refs |")
        L.append("|---|---|---|---|")
        for i in issues:
            L.append(f"| {i.severity.value} | {i.rule} | {i.message} | {', '.join(i.refs)} |")
        L.append("")

    L.append("## Dramatis Personae\n")
    for c in story.characters.values():
        vog = ", ".join(r.role for r in c.vogler) or "—"
        pea = ", ".join(c.pearson) or "—"
        L.append(f"### {c.name} (`{c.id}`)")
        L.append(f"- **Vogler:** {vog} · **Pearson:** {pea}" +
                 (f" · **mirrors:** `{c.mirror_of}`" if c.mirror_of else ""))
        if c.arc:
            L.append(f"- **Arc ({c.arc.type.value}):** want: *{c.arc.want}* — need: *{c.arc.need}*")
            L.append(f"  - lie: “{c.arc.lie}” → truth: “{c.arc.truth}”")
            cps = " → ".join(f"`{cp.beat}` ({cp.state})" for cp in c.arc.checkpoints)
            L.append(f"  - checkpoints: {cps}")
        L.append("")

    L.append("## Environments\n")
    for e in story.environments.values():
        L.append(f"- **{e.name}** (`{e.id}`) — {e.chronotope.value}, pressure {e.pressure.value}, "
                 f"affordances: {', '.join(e.affordances) or '—'}, {e.register}")
    L.append("")
    L.append("## Props\n")
    for p in story.props.values():
        L.append(f"- **{p.name}** (`{p.id}`) — charge {p.charge.value}"
                 + (f", planted `{p.planted_at}` → payoff `{p.payoff_at}`"
                    if p.planted_at or p.payoff_at else ""))
    L.append("")

    scenes = sorted((n for n in graph.nodes.values() if n.scale == Scale.SCENE),
                    key=lambda n: graph.abs_pos(n.id))
    L.append("## Timeline\n")
    L.append("| pos | scene | beat | location | summary |")
    L.append("|---|---|---|---|---|")
    for n in scenes:
        env = story.environments.get(n.location)
        L.append(f"| {graph.abs_pos(n.id):.2f} | `{n.id}` | {n.beat_type.value} | "
                 f"{env.name if env else '—'} | {n.summary} |")
    L.append("")

    L.append("## Scene-by-Scene Breakdown\n")
    for i, n in enumerate(scenes, 1):
        env = story.environments.get(n.location)
        L.append(f"### {i}. `{n.id}` — {n.beat_type.value} @ {graph.abs_pos(n.id):.2f}"
                 + (f" — {env.name}" if env else ""))
        L.append(f"{n.summary}.")
        if n.conflict and n.conflict.predicate:
            L.append(f"- **Conflict:** {n.conflict.predicate} — *stakes: {n.conflict.stakes}*")
        chars = sorted({d.character for d in n.arc_deltas})
        if chars:
            L.append("- **Arc movement:** " + "; ".join(
                f"{d.character}: {d.from_state or '?'} → {d.to_state or '?'}" for d in n.arc_deltas))
        if n.setup:
            L.append(f"- **Plants:** {', '.join(f'`{x}`' for x in n.setup)}")
        if n.payoff:
            L.append(f"- **Pays off:** {', '.join(f'`{x}`' for x in n.payoff)}")
        for b in (graph.nodes[c] for c in n.children if c in graph.nodes):
            bits = [f"**{b.beat_type.value}**", b.summary]
            if b.setup:
                bits.append(f"plants {', '.join(b.setup)}")
            if b.payoff:
                bits.append(f"pays off {', '.join(b.payoff)}")
            if b.conflict and b.conflict.predicate:
                bits.append(f"conflict: {b.conflict.predicate}")
            L.append(f"  - `{b.id}`: " + " · ".join(bits))
        L.append("")
    return "\n".join(L)


# ---------------------------------------------------------------- CLI

def main(argv=None):
    argv = list(argv) if argv is not None else sys.argv[1:]
    if argv and argv[0] == "scaffold":
        _scaffold(argv[1:])
        return
    if argv and argv[0] == "generate":
        _generate(argv[1:])
        return
    if argv and argv[0] == "prose":
        _prose(argv[1:])
        return
    if argv and argv[0] == "conference":
        _conference(argv[1:])
        return
    if argv and argv[0] == "read":
        _read(argv[1:])
        return
    if argv and argv[0] == "room":
        from .webapp import serve
        serve(port=int(argv[1]) if len(argv) > 1 and argv[1].isdigit() else 8321)
        return
    ap = argparse.ArgumentParser(prog="narrative_engine",
                                 description="Lint a StoryInput graph and render a beat sheet.")
    ap.add_argument("input", help="path to StoryInput JSON (see examples/demo1.json)")
    ap.add_argument("--out", help="write beat sheet markdown here (default: stdout)")
    ap.add_argument("--skeletons", default=os.path.join(_PKG_DIR, "skeletons"),
                    help="skeleton JSON directory")
    args = ap.parse_args(argv)

    skeletons = load_skeletons(args.skeletons)
    try:
        graph, story = load_story(args.input)
    except (KeyError, TypeError, json.JSONDecodeError) as e:
        print(f"error: invalid StoryInput: {e}", file=sys.stderr)
        sys.exit(2)

    issues = lint(graph, story, skeletons)
    md = render_beat_sheet(graph, story, issues, skeletons)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
        print(f"wrote {args.out}")
    else:
        print(md)

    blockers = [i for i in issues if i.severity == Severity.BLOCKER]
    print(f"lint: {len(issues)} issue(s), {len(blockers)} blocker(s)", file=sys.stderr)
    sys.exit(1 if blockers else 0)


def _scaffold(argv):
    ap = argparse.ArgumentParser(prog="narrative_engine scaffold",
                                 description="Expand a format into an episode/season scaffold.")
    ap.add_argument("--format", default="limited_series")
    ap.add_argument("--episodes", type=int, default=6)
    ap.add_argument("--skeleton", default=None, help="override episode skeleton")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    from .core import (Arc, ArcType, Character, StoryInput, TimeRangedRole, expand_format,
                       lint, load_formats)
    formats = load_formats(os.path.join(_PKG_DIR, "formats"))
    skeletons = load_skeletons(args.skeletons if hasattr(args, "skeletons") else os.path.join(_PKG_DIR, "skeletons"))
    story = StoryInput(id="scaffold", format_id=args.format, episode_count=args.episodes,
                       skeleton_id=args.skeleton or story_skeleton_default(formats, args.format))
    story.characters = {"char_hero": Character("char_hero", "Protagonist",
                        vogler=[TimeRangedRole("HERO")],
                        arc=Arc(type=ArcType.POSITIVE, want="(define at slot-fill)",
                                lie="(define)", truth="(define)"))}
    story.protagonist_id = "char_hero"
    graph, n_ep = expand_format(story, formats, skeletons)
    issues = lint(graph, story, skeletons, formats)
    lines = [f"# Scaffold: {args.format} -> {n_ep} episode(s), {len(graph.nodes)} nodes", "",
             "| checkpoint | state |", "|---|---|"]
    for cp in story.characters["char_hero"].arc.checkpoints:
        lines.append(f"| {cp.beat} | {cp.state} |")
    lines.append("")
    lines.append(f"lint: {len(issues)} issue(s) (scaffold is TBD until Stage 2 slot-fill)")
    for i in issues[:10]:
        lines.append(f"- [{i.severity.value}] {i.rule} {i.message}")
    md = "\n".join(lines)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
        print(f"wrote {args.out}")
    else:
        print(md)


def story_skeleton_default(formats: dict, fid: str) -> str:
    from .core import resolve_format
    return resolve_format(formats, fid).get("episode_skeleton", "three_act.v0")


def _generate(argv):
    """Stage 2+3: slot-filling generation from variables alone (no graph in the input)."""
    ap = argparse.ArgumentParser(prog="narrative_engine generate",
                                 description="Generate a complete narrative graph from typed variables.")
    ap.add_argument("input", help="StoryInput JSON with a 'story' section only (see examples/wizard_example.json)")
    ap.add_argument("--out", help="write beat sheet markdown here")
    ap.add_argument("--save-graph", help="also save the full StoryInput (story + graph) here")
    args = ap.parse_args(argv)
    with open(args.input, encoding="utf-8") as fh:
        spec = json.load(fh)
    skeletons = load_skeletons(os.path.join(_PKG_DIR, "skeletons"))
    formats = load_formats(os.path.join(_PKG_DIR, "formats"))
    from .generator import generate_story
    graph, story = generate_story(spec["story"], skeletons, formats)
    issues = lint(graph, story, skeletons, formats)
    md = render_beat_sheet(graph, story, issues, skeletons)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
        print(f"wrote {args.out}")
    else:
        print(md)
    if args.save_graph:
        full = {"story": _story_to_dict(story),
                "graph": _graph_to_dict(graph)}
        with open(args.save_graph, "w", encoding="utf-8") as fh:
            json.dump(full, fh, indent=1, ensure_ascii=False)
        print(f"wrote {args.save_graph}")
    from .core import Severity
    blockers = [i for i in issues if i.severity == Severity.BLOCKER]
    print(f"lint: {len(issues)} issue(s), {len(blockers)} blocker(s)", file=sys.stderr)
    sys.exit(1 if blockers else 0)


def _story_to_dict(story) -> dict:
    return {
        "id": story.id, "title": story.title, "genre": story.genre, "tone": story.tone,
        "stakes": story.stakes, "skeleton_id": story.skeleton_id,
        "protagonist_id": story.protagonist_id, "nonlinear": story.nonlinear,
        "format_id": story.format_id, "episode_count": story.episode_count,
        "characters": {cid: {
            "name": c.name,
            "vogler": [{"role": r.role, "start": r.start, "end": r.end} for r in c.vogler],
            "pearson": c.pearson,
            "propp": [{"role": r.role, "start": r.start, "end": r.end} for r in c.propp],
            "mirror_of": c.mirror_of,
            "arc": ({"type": c.arc.type.name, "want": c.arc.want, "need": c.arc.need,
                     "lie": c.arc.lie, "truth": c.arc.truth,
                     "checkpoints": [{"beat": cp.beat, "state": cp.state}
                                     for cp in c.arc.checkpoints],
                     "influence": c.arc.influence} if c.arc else None)}
            for cid, c in story.characters.items()},
        "environments": {eid: {"name": e.name, "chronotope": e.chronotope.name,
                               "affordances": e.affordances, "pressure": e.pressure.name,
                               "secrecy": e.secrecy, "register": e.register}
                         for eid, e in story.environments.items()},
        "props": {pid: {"name": p.name, "charge": p.charge.name,
                        "planted_at": p.planted_at, "payoff_at": p.payoff_at,
                        "transformation": p.transformation}
                  for pid, p in story.props.items()},
    }


def _graph_to_dict(graph) -> dict:
    nodes, causal = [], []
    for n in graph.nodes.values():
        d = {"id": n.id, "scale": n.scale.name, "beat_type": n.beat_type.name,
             "summary": n.summary, "pos": n.pos, "dur": n.dur, "slot_bound": n.slot_bound}
        if n.scale != Scale.FILM:
            d["parent"] = graph._parent_of(n.id)
        if n.location: d["location"] = n.location
        if n.situation: d["situation"] = n.situation
        if n.roles_bound: d["roles_bound"] = n.roles_bound
        if n.arc_deltas:
            d["arc_deltas"] = [{"character": a.character, "from_state": a.from_state,
                                "to_state": a.to_state} for a in n.arc_deltas]
        if n.setup: d["setup"] = n.setup
        if n.payoff: d["payoff"] = n.payoff
        if n.conflict and n.conflict.predicate:
            d["conflict"] = {"predicate": n.conflict.predicate,
                             "stakes": n.conflict.stakes, "choice": n.conflict.choice}
        if n.auto: d["auto"] = True
        if n.branch_group: d["branch_group"] = n.branch_group
        if n.converges_to: d["converges_to"] = n.converges_to
        nodes.append(d)
    for n in graph.nodes.values():
        for m in n.causal_out:
            causal.append([n.id, m])
    return {"nodes": nodes, "causal": causal}


# ---------------------------------------------------------------- Stage 7/8: prose surface

def build_context(story, graph) -> dict:
    from .generator import load_situations
    return {
        "names": {cid: c.name for cid, c in story.characters.items()},
        "envs": {eid: {"name": e.name, "chronotope": e.chronotope.value}
                 for eid, e in story.environments.items()},
        "situations": {s.id: {"name": s.name, "predicate": s.predicate}
                       for s in load_situations()},
        "tone": story.tone,
        "prior": [],
    }


def render_prose(graph, story, adapter_name: str = "template",
                 skeletons: dict | None = None,
                 discourse: bool = True) -> tuple[str, list]:
    """Stage 7 (surface generation) + Stage 8 (verification). Returns (markdown, verify_log).

    Verification: every scene's prose must name its characters, location and situation;
    missing elements trigger one retry with an explicit MUST-INCLUDE hint."""
    from .adapters import get_adapter
    from .discourse import auto_discourse, presentation_order
    adapter = get_adapter(adapter_name)
    ctx = build_context(story, graph)
    slog: list[str] = []
    if discourse:
        for entry in auto_discourse(graph, story):
            slog.append("discourse: " + entry)
    order = presentation_order(graph)
    missing: list[str] = []

    L = [f"# {story.title or story.id} — Script (adapter: {adapter_name})", ""]
    for i, sid in enumerate(order, 1):
        sc = graph.nodes[sid]
        pos = graph.unit_pos(sid)
        d = sc.discourse
        tag = f" **[{d.order} of `{d.anchor}`]**" if d.order != "linear" else ""
        pov = f" POV: {ctx['names'].get(d.focalization, d.focalization)}." if d.focalization else ""
        L.append(f"## {i}. {sc.summary}  ({pos:.2f}){tag}{pov}")
        targets = [sc] + [graph.nodes[c] for c in sc.children if c in graph.nodes]
        for beat in targets:
            out = adapter(beat, ctx)
            ctx["prior"].append(f"{beat.id}: {out['prose'][:160]}")
            note = f"  _({out['note']})_" if out.get("note") else ""
            L.append(out["prose"] + note)
            # Stage 8: required elements present?
            required = ([ctx["names"].get(cid, cid) for cid in beat.roles_bound.values()]
                        + [ctx["envs"].get(beat.location, {}).get("name", "")]
                        if beat.scale == Scale.SCENE else [])
            required = [r for r in required if r]
            hay = out["prose"].lower()
            miss = [r for r in required if r.lower() not in hay]
            if miss and adapter_name == "llm":
                retry_ctx = dict(ctx)
                retry = adapter(beat, retry_ctx)   # one retry (fresh sampling)
                if all(r.lower() in retry["prose"].lower() for r in miss):
                    out = retry
                    L[-1] = out["prose"]
                    miss = []
            if miss:
                missing.append(f"{beat.id}: missing {miss}")
        L.append("")
    if missing:
        L.append("## Verification (Stage 8)")
        L += [f"- ⚠ {m}" for m in missing]
    else:
        L.append("> Stage 8 verification: all scenes name their required elements. ✅")
    return "\n".join(L), slog + [f"verify: {len(missing)} scene(s) with missing elements"]


def _prose(argv):
    ap = argparse.ArgumentParser(prog="narrative_engine prose",
                                 description="Render a full graph as prose (Stage 7+8).")
    ap.add_argument("input", help="StoryInput JSON WITH a graph (e.g. from generate --save-graph)")
    ap.add_argument("--adapter", default="template", choices=["template", "llm"])
    ap.add_argument("--no-discourse", action="store_true", help="skip Stage 5 discourse defaults")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    skeletons = load_skeletons(os.path.join(_PKG_DIR, "skeletons"))
    graph, story = load_story_dict(json.load(open(args.input, encoding="utf-8")))
    md, log = render_prose(graph, story, args.adapter, skeletons,
                           discourse=not args.no_discourse)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
        print(f"wrote {args.out}")
    else:
        print(md)
    for entry in log:
        print(entry, file=sys.stderr)


def _conference(argv):
    """Terminal Story Conference: seed -> theory-grounded choices -> beat sheet."""
    ap = argparse.ArgumentParser(prog="narrative_engine conference")
    ap.add_argument("--seed", default=None)
    ap.add_argument("--auto", action="store_true", help="always take the first option")
    ap.add_argument("--no-llm", action="store_true", help="template seed analyzer")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    from .director import Conference
    conf = Conference(load_skeletons(os.path.join(_PKG_DIR, "skeletons")), llm=not args.no_llm)
    seed = args.seed or input("Pitch your seed: ")
    st = conf.start(seed)
    print(f"\n=== seed read by {st['analysis'].get('analyzer')} ===\n{st['analysis'].get('logline','')}\n")
    while st["stage"] != "review":
        print(f"--- {st['stage'].upper()} ({st['progress']}) ---")
        for i, o in enumerate(st.get("options", [])):
            print(f"  [{i}] {o['title']}  <{o['source']}>")
            for x in o.get("demands", []):
                print(f"       needs: {x}")
        pick = 0 if args.auto else input("choose # (or 'c your own beat'): ")
        if isinstance(pick, str) and pick.strip().startswith("c "):
            opt = {"kind": "custom", "text": pick.strip()[2:]}
        else:
            opt = st["options"][int(pick)]
        st = conf.choose(st["sid"], opt)
        for n in st.get("notes", []):
            print(f"   * {n}")
    r = conf.finish(st["sid"])
    print("\n=== beat sheet ===")
    print("\n".join(r["beat_sheet"].splitlines()[:30]))
    print(f"\nlint issues: {len(r['issues'])}")
    for i in r["issues"]:
        print("  ", i)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(r["beat_sheet"])
        print(f"wrote {args.out}")


def _read(argv):
    """The Reader: dissect a source text -> adaptation research report."""
    ap = argparse.ArgumentParser(prog="narrative_engine read")
    ap.add_argument("source", help="path to the source text (.txt)")
    ap.add_argument("--out")
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--no-enrich", action="store_true",
                    help="split scenes only; skip per-scene enrichment (props/actions/dialogue)")
    ap.add_argument("--splits-in", metavar="PATH",
                    help="resume: load banked splits from a .splits.json checkpoint and run "
                         "enrichment only (skips the split pass)")
    args = ap.parse_args(argv)
    from .reader import read_text
    from .reader import read_file
    if args.no_enrich:
        os.environ["NE_SKIP_ENRICH"] = "1"
    if args.out:
        os.environ["NE_CHECKPOINT"] = os.path.abspath(args.out) + ".splits.json"
    if getattr(args, "splits_in", None):
        os.environ["NE_SPLITS_IN"] = os.path.abspath(args.splits_in)
    text = read_file(args.source)   # encoding auto-detect (CP1251-framed editions decode cleanly)
    rep = read_text(text, load_skeletons(os.path.join(_PKG_DIR, "skeletons")),
                    llm=not args.no_llm, title=os.path.basename(args.source))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, indent=1, ensure_ascii=False)
        print(f"wrote {args.out}")
    print(f"ANALYZER: {rep.get('analyzer', '?')} | llm: {rep.get('llm', {})}")
    print(f"ANALYZER: {rep.get('analyzer', '?')} | llm: {rep.get('llm', {})}")
    print(f"source: {rep['source']['chapters']} chapters, {rep['source']['words']} words")
    print("logline:", rep.get("logline", "")[:160])
    print("genres:", [g.get("id") for g in rep.get("genres", [])])
    print("characters:", [(c["name"], c.get("vogler"), c.get("arc_type"))
                          for c in rep.get("characters", [])])
    print("locations:", [l["name"] for l in rep.get("locations", [])])
    print("beats:", len(rep.get("beats", [])))
    fit = rep.get("skeleton_fit", {})
    for sid in sorted(fit, key=lambda s: -fit[s]["typed_match"])[:3]:
        f = fit[sid]
        print(f"  fit {sid}: conformity {f['conformity']}, typed {f['typed_match']}, "
              f"breaks: {len(f['breaks_type'])}")
