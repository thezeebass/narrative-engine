"""adaptation.py — the cutting room (M7).

Adaptation is an editing process: the novel is the dailies, the film is the selection.
Selection state (in / maybe / out) per scene + critical assessment against the
structural methods: runtime pace, slot coverage, antagonist pressure, prop integrity,
and a needs-driven scene recommender ("we need an antagonist scene before the midpoint").
"""
from __future__ import annotations

SCENE_MINUTES = 1.5


def new_cut(target_minutes: int = 115) -> dict:
    return {"states": {}, "target_minutes": target_minutes}


def set_state(cut: dict, scene_id: str, state: str) -> None:
    if state in ("in", "maybe", "out"):
        cut["states"][scene_id] = state


def state_of(cut: dict, scene_id: str) -> str:
    return cut.get("states", {}).get(scene_id, "maybe")


def selected(scenes: list, cut: dict) -> list:
    """in + maybe — the working cut."""
    return [s for s in scenes if state_of(cut, s["id"]) != "out"]


def cut_stats(scenes: list, cut: dict) -> dict:
    n = len(selected(scenes, cut))
    mins = round(n * SCENE_MINUTES)
    t = cut.get("target_minutes", 115)
    return {"scenes_kept": n, "scenes_total": len(scenes),
            "estimated_minutes": mins, "target_minutes": t,
            "pace": "under" if mins < t * 0.9 else ("over" if mins > t * 1.15 else "on target")}


def coverage(scenes: list, cut: dict, skeleton) -> dict:
    """Slots of the chosen method vs the working cut: how many selected scenes serve each."""
    sel = selected(scenes, cut)
    out = {}
    for slot in skeleton.slots:
        out.setdefault(slot.beat_type.value, {"window": list(slot.window), "n": 0,
                                              "arc_coupled": slot.required_arc_delta})
    for s in sel:
        f = s.get("function")
        if f in out:
            out[f]["n"] += 1
    return out


def antagonist_pressure(scenes: list, cut: dict, antagonist: str) -> dict:
    """Longest run of selected scenes without the antagonist on-page."""
    sel = selected(scenes, cut)
    runs, cur = [], 0
    for s in sel:
        on = any(c["name"] == antagonist and c.get("presence") == "on-page"
                 for c in s.get("characters", []))
        cur = 0 if on else cur + 1
        runs.append(cur)
    longest = max(runs) if runs else 0
    present = sum(1 for s in sel if any(c["name"] == antagonist for c in s.get("characters", [])))
    return {"antagonist": antagonist, "scenes_present": present, "scenes_total": len(sel),
            "longest_absence": longest,
            "flag": longest >= 4 or (sel and present / len(sel) < 0.2)}


def prop_integrity(scenes: list, cut: dict) -> list:
    """Charged props whose plant/payoff chain the cut breaks."""
    notes = []
    by_prop: dict = {}
    for s in scenes:
        for p in s.get("props", []):
            if p.get("kind") == "charged":
                by_prop.setdefault(p["name"].lower(), []).append(s)
    for name, chain in by_prop.items():
        if len(chain) < 2:
            continue
        kept = [s for s in chain if state_of(cut, s["id"]) != "out"]
        cut_s = [s for s in chain if state_of(cut, s["id"]) == "out"]
        if kept and cut_s:
            first_kept = min(kept, key=lambda s: s["pos"])
            any_cut_before = any(s["pos"] < first_kept["pos"] for s in cut_s)
            if any_cut_before and len(kept) < len(chain):
                notes.append(f"Charged prop “{chain[0]['props'][0]['name']}”: some setups are cut "
                             f"while later payoffs remain — the audience meets the gun after it fires.")
            elif cut_s:
                notes.append(f"Charged prop “{chain[0]['props'][0]['name']}”: the payoff scene is cut "
                             f"but the setup remains — a planted gun that never fires.")
    return notes


def protagonist_presence(scenes: list, cut: dict, protagonist: str) -> dict:
    sel = selected(scenes, cut)
    n = sum(1 for s in sel if any(c["name"] == protagonist for c in s.get("characters", [])))
    return {"protagonist": protagonist, "scenes_present": n, "scenes_total": len(sel)}


def recommend(scenes: list, cut: dict, need: dict) -> list:
    """The critical-assessment query: which scenes could serve this need?
    need: {cast, slot, region:[lo,hi], role} — all optional."""
    cast = (need.get("cast") or "").strip()
    slot = need.get("slot") or ""
    region = need.get("region") or [0.0, 1.0]
    role = (need.get("role") or "").strip()
    out = []
    for s in scenes:
        if state_of(cut, s["id"]) == "out":
            continue
        names = [c["name"] for c in s.get("characters", [])]
        if cast and cast not in names:
            continue
        if slot and s.get("function") != slot:
            continue
        if not (region[0] - 1e-9 <= s["pos"] <= region[1] + 1e-9):
            continue
        if role and s.get("dramatic_role", "") != role:
            continue
        score, why = 0, []
        if slot:
            score += 3; why.append(f"serves {slot}")
        if cast:
            pres = next((c for c in s.get("characters", []) if c["name"] == cast), None)
            if pres and pres.get("presence") == "on-page":
                score += 2; why.append(f"{cast} on-page")
            else:
                score += 1; why.append(f"{cast} referenced")
        mid = (region[0] + region[1]) / 2
        score += max(0, 1 - abs(s["pos"] - mid))
        if any(p.get("kind") == "charged" for p in s.get("props", [])):
            score += 0.5; why.append("charged prop in play")
        if s.get("dramatic_role"):
            why.append(s["dramatic_role"])
        out.append({"scene": s, "score": round(score, 2),
                    "reason": "; ".join(why) or "candidate"})
    out.sort(key=lambda r: -r["score"])
    return out[:6]


def assess(report: dict, skeleton, characters: list) -> list:
    """Full critical assessment of the working cut against the chosen method."""
    scenes = report.get("scenes") or []
    cut = report.setdefault("cut", new_cut())
    if not scenes:
        return ["No scene inventory yet — run the reader with an LLM key for sub-scene segmentation."]
    notes = []
    st = cut_stats(scenes, cut)
    notes.append(f"THE CUT: {st['scenes_kept']}/{st['scenes_total']} scenes ≈ {st['estimated_minutes']} min "
                 f"(target {st['target_minutes']}) — {st['pace']}.")
    if skeleton:
        cov = coverage(scenes, cut, skeleton)
        gaps = [f"{k} ({int(v['window'][0]*100)}–{int(v['window'][1]*100)}%)" for k, v in cov.items() if v["n"] == 0]
        if gaps:
            notes.append(f"UNSERVED SLOTS under {skeleton.id}: {', '.join(gaps)} — the method wants beats here.")
    antag = next((c["name"] for c in characters if c.get("vogler") == "SHADOW"), None)
    if antag:
        ap = antagonist_pressure(scenes, cut, antag)
        if ap["flag"]:
            notes.append(f"ANTAGONIST PRESSURE: {ap['antagonist']} is absent for {ap['longest_absence']} consecutive "
                         f"selected scenes ({ap['scenes_present']}/{ap['scenes_total']} present). "
                         f"Find a scene with them — or accept the vacuum as suspense.")
    protag = report.get("protagonist") or (characters[0]["name"] if characters else None)
    if protag:
        pp = protagonist_presence(scenes, cut, protag)
        if pp["scenes_total"] and pp["scenes_present"] / pp["scenes_total"] < 0.5:
            notes.append(f"PROTAGONIST DRIFT: {protag} vanishes from {pp['scenes_total'] - pp['scenes_present']} "
                         f"selected scenes — check whose film this is.")
    notes += prop_integrity(scenes, cut)
    return notes
