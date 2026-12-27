"""reader.py — The Reader: adaptation research component (M5).

Dissects source text along its OWN structure (sentences -> paragraphs -> sections ->
chapters), maps what it finds onto the engine's structural vocabulary (archetypes,
genres, chronotopes, skeleton slots), and reports how the source does or doesn't fit
"type". LLM map-reduce when an endpoint is available; deterministic fallback always.

Pipeline: segment -> per-chapter extraction (LLM) -> merge -> structure fit.
"""
from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass, field

from .core import BeatType
from .seed_analyzer import _llm_json, _GENRE_KW, _PEARSON_KW, _CHRONO_KW

CHAPTER_RE = re.compile(r"^\s*(?:(chapter|part|book|prologue|epilogue|section)\b[:\s]*(.{0,80})|(\d{1,2})\s*)$",
                        re.IGNORECASE | re.MULTILINE)
_SENT_RE = re.compile("(?<=[.!?])\\s+(?=[A-Z\u201c])")
_TARGET_BEATS = 22

_SLOT_BY_POS = [(0.15, "STASIS"), (0.28, "INCITING"), (0.45, "ESCALATION"),
                (0.55, "MIDPOINT"), (0.70, "COMPLICATION"), (0.80, "CRISIS"),
                (0.95, "CLIMAX"), (1.01, "RESOLUTION")]


# ------------------------------------------------------------------ segmentation
def segment(text: str) -> list[dict]:
    """Split along the text's own furniture: chapter headings, then paragraphs,
    then sentences. Returns [{title, paragraphs:[...], sentences:int}]."""
    marks = list(CHAPTER_RE.finditer(text))
    chapters = []
    if marks:
        for i, m in enumerate(marks):
            end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
            label = (m.group(2) or f"Chapter {m.group(3)}").strip()[:60]
            chapters.append((label, text[m.end():end]))
    else:
        chapters.append(("Full text", text))
    out = []
    for title, body in chapters:
        paras = [p.strip().replace("\n", " ") for p in re.split(r"\n\s*\n", body) if p.strip()]
        if not paras and body.strip():
            paras = [body.strip()]
        out.append({"title": title, "paragraphs": paras,
                    "sentences": len(_SENT_RE.split(body))})
    return out


def candidate_beats(chapters: list[dict], target: int = _TARGET_BEATS) -> list[dict]:
    """Sample paragraphs across chapters, evenly — the source's own event cadence."""
    total = sum(len(c["paragraphs"]) for c in chapters)
    if total == 0:
        return []
    beats, seen = [], set()
    for k in range(target):
        idx = int(k * total / target)
        acc = 0
        for ci, ch in enumerate(chapters):
            if idx < acc + len(ch["paragraphs"]):
                pi = idx - acc
                if (ci, pi) not in seen and ch["paragraphs"][pi]:
                    seen.add((ci, pi))
                    beats.append({"ch": ci, "para": pi,
                                  "locator": f"{ch['title']} / ¶{pi + 1}",
                                  "text": ch["paragraphs"][pi]})
                break
            acc += len(ch["paragraphs"])
    return beats


def slot_guess(pos: float) -> str:
    for hi, name in _SLOT_BY_POS:
        if pos <= hi:
            return name
    return "RESOLUTION"


# ------------------------------------------------------------------ structure fit
def structure_fit(skeletons: dict, beats: list[dict]) -> dict:
    """For each skeleton: which source beats land inside a slot window (conforms),
    which sit in the gaps (breaks type), and whether the beat's guessed slot matches
    the nearest slot's type (typed match)."""
    report = {}
    for sid, skel in skeletons.items():
        matched, typed, gaps = 0, 0, []
        for b in beats:
            pos = b["pos"]
            inside = any(w[0] - 1e-9 <= pos <= w[1] + 1e-9 for _, w in
                         ((s.beat_type, s.window) for s in skel.slots))
            nearest = min(skel.slots, key=lambda s: 0 if s.window[0] <= pos <= s.window[1]
                          else min(abs(pos - s.window[0]), abs(pos - s.window[1])))
            if inside:
                matched += 1
                if nearest.beat_type.value == b.get("slot_guess"):
                    typed += 1
            else:
                gaps.append({"pos": round(pos, 2), "beat": b["summary"][:60],
                             "nearest_gap_after": nearest.beat_type.value})
        report[sid] = {
            "conformity": round(matched / max(1, len(beats)), 2),
            "typed_match": round(typed / max(1, len(beats)), 2),
            "breaks_type": gaps,
            "windows": [[s.beat_type.value, s.window[0], s.window[1]] for s in skel.slots],
        }
    return report


# ------------------------------------------------------------------ LLM passes
_CHAPTER_SYS = ("You are dissecting a chapter of source text for a film-adaptation "
                "engine. Extract ONLY what the text supports. Reply JSON only: "
                '{"events":[{"pos":0..1,"summary":"one sentence","cast":["names"]}],'
                '"characters":[{"name":"","role_hint":""}],"places":[""],"refs":[""]}')

_GLOBAL_SYS = ("You are the adaptation research lead. Merge chapter extractions into a "
               "single report grounded in narrative theory. Reply JSON only with keys: "
               "logline, genres:[{id:thriller|romance|mystery|horror|tragedy|drama,fit}], "
               "characters:[{name,vogler:HERO|MENTOR|SHADOW|HERALD|THRESHOLD_GUARDIAN|"
               "SHAPESHIFTER|TRICKSTER,pearson,arc_type:POSITIVE|FLAT|DISILLUSIONMENT|"
               "FALL|CORRUPTION,mentions,hypothesis}], locations:[{name,kind,"
               "image_query:'commons search phrase'}], cultural_refs:[{term,why,"
               "image_query}], beats:[{pos:0..1,locator,summary,cast,slot_guess:"
               "STASIS|INCITING|ESCALATION|MIDPOINT|COMPLICATION|CRISIS|CLIMAX|RESOLUTION}]")


# ------------------------------------------------------------------ the Reader
def read_file(path: str) -> str:
    """Read a source file with encoding auto-detect (pirated editions are often
    CP1251/CP1252-framed; the English body survives any single-byte codec)."""
    raw = open(path, "rb").read()
    for enc in ("utf-8", "cp1251", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


_EVENTS_SYS = ("You are a film-adaptation story analyst. Extract this chapter's EVENTS — "
               "the discrete happenings an adapter would build scenes from. Rules: concrete "
               "(who does what, what CHANGES); one sentence each; causally ordered; 3-8 events. "
               "Give each a short id and the id of the event it directly causes or follows "
               "WITHIN this chapter (null if none). Reply JSON only: "
               '{\"events\":[{\"id\":\"e1\",\"summary\":\"...\",\"cast\":[\"Names\"],'
               '\"after\":null}]}')

_CONT_SYS = ("You are the continuity editor for a film adaptation. Below are numbered event "
             "summaries extracted chapter-by-chapter from a novel, in extraction order. Fix the "
             "story's TRUE chronological/causal order, merge true duplicates, and if there are "
             "more than 30, drop the weakest (least story-relevant). Reply JSON only: "
             '{\"order\":[0-based indices], \"merge\":[[i,j],...], \"drop\":[i,...]}')

_SLOT_SYS = ("Assign each numbered story beat ONE structural slot. Reply JSON only: "
             '{\"slots\":[\"STASIS\",\"INCITING\",\"ESCALATION\",\"MIDPOINT\",'
             '\"COMPLICATION\",\"CRISIS\",\"CLIMAX\",\"RESOLUTION\"]} '
             "Rules: by function, not position — what the beat DOES (disrupts, escalates, "
             "reverses, breaks, decides, settles). STASIS establishes; INCITING disrupts; "
             "ESCALATION raises stakes; MIDPOINT reverses expectation; COMPLICATION twists the "
             "plot; CRISIS is the darkest point; CLIMAX is the irreversible deciding act; "
             "RESOLUTION settles.")


def _event_order(raw: list) -> list:
    """Chapter order first; within a chapter, follow after-chains, then document order."""
    by_ch: dict = {}
    for e in raw:
        by_ch.setdefault(e["uid"].split(".")[0], []).append(e)
    out = []
    for ci in sorted(by_ch, key=lambda x: int(x)):
        evs, ids = by_ch[ci], {e["uid"]: i for i, e in enumerate(by_ch[ci])}
        done, pending = [], set(range(len(evs)))
        # follow chains from heads
        for i, e in enumerate(evs):
            if e["after"] not in ids:
                chain, j, seen = [i], i, {i}
                while True:
                    nxt = next((k for k in range(len(evs))
                                if k not in seen and evs[k]["after"] == evs[j]["uid"]), None)
                    if nxt is None:
                        break
                    chain.append(nxt); seen.add(nxt); j = nxt
                for k in chain:
                    done.append(k); pending.discard(k)
        out.extend(evs[i] for i in done + sorted(pending))
    return out


def semantic_beats(text: str, skeletons: dict, llm: bool = True,
                   title: str = "", max_beats: int = 28) -> list:
    """LLM-driven segmentation: chapter event extraction -> validation/continuity pass ->
    slot guessing. Falls back to structural sampling when no LLM is reachable."""
    chapters = segment(text)
    raw: list = []
    if llm:
        for ci, ch in enumerate(chapters):
            body = "\n\n".join(ch["paragraphs"])[:8000]
            r = _llm_json(f"Source: {title or 'untitled'}\nChapter '{ch['title']}':\n{body}\n\n"
                          "Extract this chapter's events.", _EVENTS_SYS)
            if not r:
                continue
            idmap = {}
            for i, e in enumerate(r.get("events", [])):
                uid = f"{ci}.{i}"
                idmap[e.get("id", str(i))] = uid
                raw.append({"uid": uid, "after": idmap.get(e.get("after")),
                            "locator": ch["title"],
                            "summary": (e.get("summary") or "").strip(),
                            "cast": [c for c in (e.get("cast") or [])
                                     if isinstance(c, str) and len(c.strip()) > 1][:4]})
    # validation: drop non-events (too short, meta-commentary)
    raw = [e for e in raw if len(e["summary"]) > 15 and not e["summary"].lower().startswith(("note", "chapter"))]
    if not raw:
        return read_text(text, skeletons, llm=False, title=title)["beats"]
    # continuity pass: dedupe, true order, cap
    if llm and len(raw) > 3:
        numbered = "\n".join(f"[{i}] ({e['locator']}) {e['summary']}" for i, e in enumerate(raw))
        fix = _llm_json(numbered + f"\n\nThere are {len(raw)} events. Fix order/merge/drop.",
                        _CONT_SYS)
        if fix:
            for i, j in sorted(fix.get("merge", []), reverse=True):
                if 0 <= i < len(raw) and 0 <= j < len(raw) and i != j:
                    raw[i]["summary"] = (raw[i]["summary"] + " " + raw[j]["summary"])[:300]
                    raw[i]["cast"] = list(dict.fromkeys(raw[i]["cast"] + raw[j]["cast"]))[:4]
                    raw.pop(j)
            drop = {d for d in fix.get("drop", []) if isinstance(d, int)}
            raw = [e for i, e in enumerate(raw) if i not in drop]
            order = [o for o in fix.get("order", []) if isinstance(o, int) and o < len(raw)]
            if sorted(order) == list(range(len(raw))):
                raw = [raw[o] for o in order]
    ordered = _event_order(raw)[:max_beats]
    n = len(ordered)
    beats = [{"pos": round(k / max(1, n - 1), 3), "locator": e["locator"],
              "summary": e["summary"][:280], "cast": e["cast"],
              "slot_guess": None, "uid": e["uid"]} for k, e in enumerate(ordered)]
    if llm and beats:  # slot guessing pass: by FUNCTION, not position
        numbered = "\n".join(f"[{k}] {b['summary']}" for k, b in enumerate(beats))
        g = _llm_json(numbered, _SLOT_SYS)
        if g and isinstance(g.get("slots"), list):
            for b, s in zip(beats, g["slots"]):
                if s in ("STASIS", "INCITING", "ESCALATION", "MIDPOINT",
                         "COMPLICATION", "CRISIS", "CLIMAX", "RESOLUTION"):
                    b["slot_guess"] = s
    for b in beats:
        if not b["slot_guess"]:
            b["slot_guess"] = slot_guess(b["pos"])
    return beats


def _beat_idx(cid: str):
    return int(cid.split("::")[1]) if cid.startswith("beat::") else None


def _ensure_bids(beats: list) -> None:
    """Stable per-beat ids, assigned once — links reference these so reordering
    stays idempotent (re-running the sort never rotates the story again)."""
    for k, b in enumerate(beats):
        b.setdefault("bid", f"b{k:03d}")


def _bid_index(beats: list) -> dict:
    return {b["bid"]: i for i, b in enumerate(beats)}


def recompute_report(report: dict, skeletons: dict) -> list:
    """Re-derive story order from user causal links (list order is the tiebreak),
    refresh positions, type-fit, and order-semantics notes."""
    scenes_mode = bool(report.get("scenes")) and len(report.get("scenes", [])) == len(report.get("beats", []))
    beats = report["scenes"] if scenes_mode else report.get("beats", [])
    notes: list = []
    _ensure_bids(beats)
    idx = _bid_index(beats)
    user_edges = [(idx[a], idx[b])
                  for a, b, t in report.get("board_state", {}).get("user_links", [])
                  if t == "causal" and a in idx and b in idx]
    # Kahn's algorithm: user edges constrain order, list order breaks ties.
    # A string that contradicts the current order re-sorts minimally; a loop is reported.
    indeg = [0] * len(beats)
    adj: dict = {}
    for a, b in user_edges:
        if 0 <= a < len(beats) and 0 <= b < len(beats) and a != b:
            adj.setdefault(a, []).append(b)
            indeg[b] += 1
    import heapq
    heap = [i for i in range(len(beats)) if indeg[i] == 0]
    heapq.heapify(heap)
    order = []
    while heap:
        i = heapq.heappop(heap)
        order.append(i)
        for j in adj.get(i, []):
            indeg[j] -= 1
            if indeg[j] == 0:
                heapq.heappush(heap, j)
    if len(order) != len(beats):          # cycle: keep previous order, note it
        notes.append("Causal loop on the board — the loop was ignored; break it to re-derive order.")
        order = list(range(len(beats)))
    if order != list(range(len(beats))):
        beats[:] = [beats[i] for i in order]
        n = len(beats)
        for k, b in enumerate(beats):
            b["pos"] = round(k / max(1, n - 1), 3)
        notes.append("Story order re-derived from your causal strings — positions and theory fit updated.")
    if scenes_mode:
        report["beats"] = scenes_to_beats(beats)
    report["skeleton_fit"] = structure_fit(skeletons, report["beats"])
    report["recommended_skeleton"] = max(report["skeleton_fit"],
                                         key=lambda s: report["skeleton_fit"][s]["typed_match"])
    notes += adaptation_lint(report)
    report["adaptation_notes"] = notes
    return notes


def adaptation_lint(report: dict) -> list:
    """Order-semantics: what the CURRENT arrangement MEANS."""
    beats, notes = report.get("beats", []), []
    if not beats:
        return notes
    typed = [b.get("slot_guess") for b in beats]
    def first(t):
        return next((i for i, x in enumerate(typed) if x == t), None)
    cm, mid = first("CLIMAX"), first("MIDPOINT")
    if cm is not None and mid is not None and cm < mid:
        notes.append("Your CLIMAX beat now precedes the MIDPOINT — the story ends before its turn. "
                     "Either an inverted/flashback structure, or the board disagrees with the telling.")
    for q in range(4):
        seg = [b.get("slot_guess") for b in beats
               if q * 0.25 <= b["pos"] < (q + 1) * 0.25 + (0.011 if q == 3 else 0)]
        if seg and not any(s in ("ESCALATION", "COMPLICATION", "MIDPOINT", "CRISIS", "CLIMAX", "TWIST")
                           for s in seg):
            notes.append(f"Quarter {q + 1} has no turning beat — the story idles there "
                         "(development only). Fine for Kishōtenketsu; slack for three-act.")
    death = [i for i, b in enumerate(beats)
             if re.search(r"murder|kills?\b|dies|death|dead|shoots?|execut", b["summary"], re.I)]
    inv = [i for i, b in enumerate(beats)
           if re.search(r"interrogat|question|investigat|detective|arrest|trial", b["summary"], re.I)]
    if death and inv:
        d, q = min(death), min(inv)
        if d < q:
            notes.append("ORDER SEMANTICS: the death lands BEFORE the interrogation/investigation — "
                         "the story reads as cover-up or whodunit (what are they hiding?). "
                         "Reversed, it reads as consequence (justice hunting the killer).")
        else:
            notes.append("ORDER SEMANTICS: interrogation precedes the death — consequence structure; "
                         "reverse the order and the same events become a mystery.")
    return notes


def apply_board_edit(report: dict, edit: dict, skeletons: dict) -> list:
    """Writer's room edits: moves, drawn connections, link deletions, beat edits.
    Connections between beats are causal claims — they re-derive story order."""
    bs = report.setdefault("board_state", {"moves": {}, "user_links": []})
    for cid, xy in edit.get("moves", {}).items():
        bs["moves"][cid] = [int(xy[0]), int(xy[1])]
    _ensure_bids(report.get("beats", []))
    idx = _bid_index(report.get("beats", []))
    def to_bid(x):
        if x in idx:
            return x
        i = _beat_idx(x)
        return idx and report["beats"][i]["bid"] if i is not None and 0 <= i < len(report["beats"]) else x
    for a, b, *t in edit.get("links_add", []):
        bs["user_links"].append([to_bid(a), to_bid(b), (t[0] if t else "causal")])
    for a, b in edit.get("links_del", []):
        da, db = to_bid(a), to_bid(b)
        bs["user_links"] = [l for l in bs["user_links"] if not (l[0] == da and l[1] == db)]
    canon = report.get("scenes") if (report.get("scenes") and len(report["scenes"]) == len(report.get("beats", []))) else report.get("beats", [])
    for idx, upd in edit.get("beat_updates", {}).items():
        b = canon[int(idx)] if int(idx) < len(canon) else report["beats"][int(idx)]
        if upd.get("summary"):
            b["summary"] = upd["summary"][:300]
        if upd.get("slot_guess") in ("STASIS", "INCITING", "ESCALATION", "MIDPOINT",
                                     "COMPLICATION", "CRISIS", "CLIMAX", "RESOLUTION", "TWIST"):
            b["function"] = upd["slot_guess"] if "function" in b else None
            b["slot_guess"] = upd["slot_guess"]
        if isinstance(upd.get("cast"), list):
            b["cast"] = [c for c in upd["cast"] if isinstance(c, str)][:6]
    return recompute_report(report, skeletons)


def read_text(text: str, skeletons: dict, llm: bool = True,
              title: str = "") -> dict:
    chapters = segment(text)
    beats_raw = candidate_beats(chapters)
    n_words = len(text.split())
    report = {"source": {"title": title or "(untitled source)", "chapters": len(chapters),
                         "paragraphs": sum(len(c["paragraphs"]) for c in chapters),
                         "words": n_words},
              "segmentation": [{"title": c["title"], "paragraphs": len(c["paragraphs"]),
                                "sentences": c["sentences"]} for c in chapters]}

    extracted = None
    if llm and os.environ.get("NE_LEGACY_MAPREDUCE") == "1":
        per_chapter = []
        for ch in chapters:
            body = "\n\n".join(ch["paragraphs"])[:6000]
            r = _llm_json(f"Chapter '{ch['title']}':\n{body}", _CHAPTER_SYS)
            if r:
                per_chapter.append(r)
        if per_chapter and len(per_chapter) == len(chapters):
            merged = "\n\n".join(json.dumps(p, ensure_ascii=False) for p in per_chapter)
            extracted = _llm_json("Chapter extractions:\n" + merged[:12000], _GLOBAL_SYS)

    if extracted and "beats" in extracted:
        beats = [{"pos": float(b.get("pos", 0)), "locator": b.get("locator", ""),
                  "summary": b.get("summary", ""), "cast": b.get("cast", []),
                  "slot_guess": b.get("slot_guess", "ESCALATION")}
                 for b in extracted["beats"][:_TARGET_BEATS + 6]]
        beats.sort(key=lambda b: b["pos"])
        report.update({k: extracted.get(k, []) for k in
                       ("logline", "genres", "characters", "locations", "cultural_refs")})
    else:
        report.update(_fallback_extraction(text, chapters, beats_raw))
        report["logline"] = title or report["source"]["title"]
        report["key_objects"] = _key_objects(text, {c["name"]: 1 for c in report.get("characters", [])},
                                             [l["name"] for l in report.get("locations", [])])

    def _checkpoint(scenes):
        path = os.environ.get("NE_CHECKPOINT", "").strip()
        if not path or not scenes:
            return
        try:
            partial = {"source": report.get("source", {}), "scenes": scenes,
                       "beats": scenes_to_beats(scenes),
                       "characters": report.get("characters", []),
                       "locations": report.get("locations", []),
                       "genres": report.get("genres", []),
                       "cultural_refs": report.get("cultural_refs", []),
                       "logline": report.get("logline", ""),
                       "analyzer": "reader-llm (splits banked; enrichment pending)",
                       "llm": {"engaged": True,
                               "scenes_from_llm": sum(1 for s in scenes if s.get("source") == "llm"),
                               "scenes_from_fallback": sum(1 for s in scenes if s.get("source") == "fallback"),
                               "status": "llm"}}
            partial["skeleton_fit"] = structure_fit(skeletons, partial["beats"])
            partial["recommended_skeleton"] = max(
                partial["skeleton_fit"], key=lambda s: partial["skeleton_fit"][s]["typed_match"])
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(partial, fh, ensure_ascii=False, indent=1)
            print(f"[reader] checkpoint -> {path}", file=sys.stderr, flush=True)
        except Exception as e:
            print(f"[reader] checkpoint failed: {e}", file=sys.stderr, flush=True)

    splits_in = os.environ.get("NE_SPLITS_IN", "").strip()
    loaded = False
    if splits_in and llm:
        try:
            with open(splits_in, encoding="utf-8") as fh:
                banked = json.load(fh)
            scenes = banked.get("scenes", [])
            if scenes:
                print(f"[reader] banked splits loaded: {len(scenes)} scenes from {splits_in}",
                      file=sys.stderr, flush=True)
                n_b = len(scenes)
                for k_b, s_b in enumerate(scenes):
                    s_b.setdefault("pos", round(k_b / max(1, n_b - 1), 3))
                    s_b.setdefault("function", slot_guess(s_b["pos"]))
                    s_b.setdefault("actions", []); s_b.setdefault("props", [])
                    s_b.setdefault("dialogue", []); s_b.setdefault("dramatic_role", "")
                report["scenes"] = scenes
                report["beats"] = scenes_to_beats(scenes)
                for key in ("characters", "locations", "genres", "cultural_refs", "logline"):
                    if banked.get(key):
                        report[key] = banked[key]
                if os.environ.get("NE_SKIP_ENRICH") != "1":
                    scenes = enrich_inventory(scenes, llm=True, title=title, text=text)
                loaded = True
        except Exception as e:
            print(f"[reader] splits-in failed ({e}); running full pass",
                  file=sys.stderr, flush=True)
    if not loaded:
        try:
            scenes = extract_inventory(text, llm=llm, title=title,
                                       enrich=os.environ.get("NE_SKIP_ENRICH") != "1",
                                       on_splits=_checkpoint)
            if scenes:
                report["scenes"] = scenes
                report["beats"] = scenes_to_beats(scenes)
        except Exception:
            if llm:
                sem = semantic_beats(text, skeletons, llm=True, title=title)
                if sem:
                    report["beats"] = sem
    n_llm = sum(1 for s in report.get("scenes", []) if s.get("source") == "llm")
    n_fb = sum(1 for s in report.get("scenes", []) if s.get("source") == "fallback")
    report["llm"] = {"engaged": llm, "scenes_from_llm": n_llm, "scenes_from_fallback": n_fb,
                     "status": ("llm" if n_llm > n_fb else
                                "fallback" if n_fb else ("llm" if llm else "fallback"))}
    report["analyzer"] = "reader-llm" if report["llm"]["status"] == "llm" else "TEMPLATE-FALLBACK (keyword-grade)"
    for b in report["beats"]:
        b.setdefault("slot_guess", slot_guess(b["pos"]))
    fit = structure_fit(skeletons, report["beats"])
    report["skeleton_fit"] = fit
    report["recommended_skeleton"] = max(
        (s for s in fit if s != "kishotenketsu.v0"), key=lambda s: fit[s]["typed_match"],
        default="three_act.v0")
    return report


# Fallback-grade entity hygiene: the deterministic path must never invent
# characters-as-locations or miss the story's central object.
_OBJECT_LEXICON = ("vial", "ledger", "fob", "letter", "gun", "drive", "key",
                   "ring", "watch", "map", "tape", "photo", "diary", "coin", "scroll",
                   "detonator", "strongbox", "data fob", "phone", "card", "disruptor")


def _clean_places(text: str, names: dict) -> list:
    """Places that are NOT character names (kills the 'Kade/Sam as locations' bug:
    possessives like 'to Kade's' and bare name references are excluded)."""
    name_keys = {n.lower() for n in names} | {n.split()[0].lower() for n in names}
    places = re.findall(r"\b(?:in|at|to|from|near)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?)", text)
    pf: dict = {}
    for x in places[:300]:
        x = re.sub(r"('s|’s)$", "", x)                      # strip possessive from the token
        if len(x) < 3 or x.lower() in name_keys or x.split()[0].lower() in name_keys:
            continue
        if re.search(rf"\b{re.escape(x)}\b('s|’s)", text):  # possessive elsewhere => a person
            continue
        pf[x] = pf.get(x, 0) + 1
    return sorted(pf, key=pf.get, reverse=True)


def _key_objects(text: str, names: dict, places: list, limit: int = 8) -> list:
    """Charged-prop candidates for the fallback: lexicon hits + recurring capitalized
    objects that are neither characters nor places."""
    t = text.lower()
    found: dict = {}
    for w in _OBJECT_LEXICON:
        c = len(re.findall(rf"\b{re.escape(w)}\b", t))
        if c >= 2:
            found[w.title() if len(w) > 3 else w.upper()] = c
    name_set = set(names)
    place_set = set(places)
    low = text.lower()
    for m in set(re.findall(r"\b([A-Z][a-z]{3,})\b", text)):
        if m in name_set or m in place_set or m in _DEMONYMS:
            continue
        c = len(re.findall(rf"\b{re.escape(m)}\b", text))
        if c >= 6 and low.count(m.lower()) <= c * 2:
            found[m] = c
    return [k for k, _ in sorted(found.items(), key=lambda kv: -kv[1])[:limit]]


def _first_quotes(text: str, limit: int = 2) -> list:
    """First quoted exchanges of a chapter (fallback dialogue): speaker if named before the quote."""
    out = []
    for m in re.finditer(r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)[,\s]+"([^"]{12,90})"', text):
        out.append({"who": m.group(1), "line": m.group(2)})
        if len(out) >= limit:
            break
    return out


def _clip_words(s: str, n: int = 200) -> str:
    """Word-boundary truncation (no more 'The litt')."""
    words = s.split()
    joined = " ".join(words)
    if len(joined) <= n:
        return joined
    return joined[:n].rsplit(" ", 1)[0] + "…"


def _fallback_extraction(text, chapters, beats_raw) -> dict:
    t = text.lower()
    genres = [g for c, g in sorted(((sum(w in t for w in kws), g)
                                    for g, kws in _GENRE_KW.items()), reverse=True) if c > 0][:2] or ["drama"]
    names = _name_freq(text, limit=60)          # shared, ratio-filtered detector
    _STOP = {"The", "A", "An", "Right", "Left", "Friday", "Saturday",
             "Sunday", "Chapter", "Briefing", "Hours", "Department", "Transcript",
             "Come", "President", "Next", "Later", "White", "House"}
    top = [n for n in sorted(names, key=names.get, reverse=True) if n not in _STOP][:6]
    places_clean = _clean_places(text, names)
    place_freq = {p: len(re.findall(rf"\b{re.escape(p)}\b", text)) for p in places_clean}
    beats = []
    n = len(beats_raw)
    for i, b in enumerate(beats_raw):
        pos = (i + 0.5) / max(1, n)
        beats.append({"pos": round(pos, 3), "locator": b["locator"],
                      "summary": _clip_words(b["text"], 200), "cast": [],
                      "slot_guess": slot_guess(pos)})
    chrono = next((c for k, c in _CHRONO_KW if k in t), "LABYRINTH")
    return {
        "logline": "",  # read_text sets the title — never a raw paragraph
        "genres": [{"id": g, "fit": "keyword density"} for g in genres],
        "characters": [{"name": nm, "vogler": "HERO" if i == 0 else ("SHADOW" if i == 1 else "ALLY"),
                        "pearson": next((p for k, p in _PEARSON_KW if k in t), "EXPLORER"),
                        "arc_type": "POSITIVE" if i == 0 else "FLAT",
                        "mentions": names[nm], "hypothesis": "recurring named figure"}
                       for i, nm in enumerate(top)],
        "locations": [{"name": p, "kind": chrono.lower(),
                       "image_query": p} for p in sorted(place_freq, key=place_freq.get,
                                                         reverse=True)[:5]],
        "cultural_refs": [],
        "beats": beats,
    }


def report_to_analysis(report: dict) -> dict:
    """Research report -> the conference's analysis schema (adaptation entry point)."""
    return {
        "analyzer": "reader",
        "logline": report.get("logline", ""),
        "genres": report.get("genres", []),
        "skeleton_candidates": [{"id": report.get("recommended_skeleton", "three_act.v0"),
                                 "reason": "best structural conformity with the source"}],
        "world": {"reading": "world as excavated from the source text",
                  "chronotope_guess": (report.get("locations") or [{}])[0].get("kind", "LABYRINTH").upper(),
                  "environments": [{"name": l["name"], "chronotope": "LABYRINTH",
                                    "affordances": [], "pressure": "CONTAINED",
                                    "register": "special_world"}
                                   for l in report.get("locations", [])[:3]]},
        "characters": [{"name": c["name"], "vogler": c.get("vogler", "ALLY"),
                        "pearson": c.get("pearson", "EXPLORER"),
                        "arc_type": c.get("arc_type", "POSITIVE"),
                        "hypothesis": c.get("hypothesis", ""),
                        "lie_hint": "", "want_hint": ""}
                       for c in report.get("characters", [])[:5]],
        "tone_guess": "as the source reads",
        "situation_hypotheses": [],
    }


def research_board(report: dict) -> dict:
    """Pinboard auto-fill from a research report: archetype cards, location cards
    with public-image hooks, cultural reference cards, source beats, type-fit links.
    Writer edits (card positions, drawn strings) from board_state are applied."""
    cards, links, y = [], [], 60
    bs = report.get("board_state", {})
    src = report.get("source", {})
    cards.append({"id": "source", "kind": "seed", "tier": 0, "x": 60, "y": y,
                  "title": src.get("title", "source"),
                  "sub": f"{src.get('chapters')} chapters · {src.get('words')} words"})
    y += 110
    for i, g in enumerate(report.get("genres", [])[:3]):
        cards.append({"id": f"genre{i}", "kind": "genre", "tier": 0, "x": 60, "y": y,
                      "title": g.get("id", "?").upper(), "sub": g.get("fit", "")}); y += 90
    for c in report.get("characters", []):
        cards.append({"id": f"char::{c['name']}", "kind": "character", "tier": 0,
                      "x": 60, "y": y, "title": c["name"],
                      "sub": f"{c.get('vogler','?')} · {c.get('pearson','?')} · "
                              f"{c.get('arc_type','?')} arc · {c.get('mentions','?')} mentions"})
        y += 90
    iy = 60
    for l in report.get("locations", [])[:6]:
        cards.append({"id": f"loc::{l['name']}", "kind": "environment", "tier": 0,
                      "x": 300, "y": iy, "title": l["name"], "sub": l.get("kind", ""),
                      "img_query": l.get("image_query", l["name"])})
        iy += 120
    for r in report.get("cultural_refs", [])[:6]:
        cards.append({"id": f"ref::{r.get('term','ref')}", "kind": "reference", "tier": 0,
                      "x": 520, "y": iy - 360 if iy > 360 else 60, "title": r.get("term", ""),
                      "sub": r.get("why", "")[:80], "img_query": r.get("image_query", "")})
    bx, prev = 560, None
    scene_list = report.get("scenes") or []
    iterable = scene_list if scene_list else report.get("beats", [])
    cut_states = report.get("cut", {}).get("states", {})
    for i, b in enumerate(iterable):
        row, col = divmod(i, 6)
        is_scene = bool(scene_list)
        cid = ("scene::" if is_scene else "beat::") + str(i)
        if is_scene:
            title = b.get("title") or b["summary"][:48]
            sub = (f"{b.get('function', '?')} @{b['pos']:.2f} · "
                   f"{(b.get('location') or {}).get('specific') or b.get('locator', '')}")
            img = (b.get("images") or [None])[0]
            cut = cut_states.get(b.get("id"), "maybe")
        else:
            title = b["summary"][:64]
            sub = f"{b.get('slot_guess','?')} @{b['pos']:.2f} · {b.get('locator','')}"
            img, cut = None, None
        card = {"id": cid, "kind": "scene", "tier": 1, "x": bx + col * 190,
                "y": 60 + row * 130, "title": title, "sub": sub}
        if img:
            card["img_query"] = img
        if cut:
            card["cut"] = cut
        cards.append(card)
        if prev:
            links.append({"from": prev, "to": cid, "kind": "causal"})
        prev = cid
    for cid, xy in bs.get("moves", {}).items():
        for c in cards:
            if c["id"] == cid:
                c["x"], c["y"] = int(xy[0]), int(xy[1])
    bid_pos = {b.get("bid"): (("scene::" if scene_list else "beat::") + str(i))
               for i, b in enumerate(iterable) if b.get("bid")}
    for a, b, t in bs.get("user_links", []):
        links.append({"from": bid_pos.get(a, a), "to": bid_pos.get(b, b),
                      "kind": t if t in ("causal", "chekhov", "mirror") else "custom"})
    return {"cards": cards, "links": links}




# ============================================================ SCENE INVENTORY (M7)
# Chapters are the reels; scenes are the atomic unit of adaptation.
# LLM passes: A) split chapter into scenes, B) enrich each scene (entities,
# props charged-vs-dressing, actions, dialogue, function). Fallback: chapter=scene.

_EDITORIAL_CTX = ("You are a professional story analyst adapting a PUBLISHED, professionally "
                  "edited work of literary fiction for film. Treat the excerpt clinically, as an "
                  "editor breaking down structure, events and craft. Do not reproduce explicit "
                  "passages; describe events in plain editorial language only.\n\n")

_SCENE_SPLIT_SYS = (_EDITORIAL_CTX +
                    "You are a film-adaptation editor splitting a novel chapter into its "
                    "constituent SCENES. A new scene begins when the setting, time, or group of "
                    "characters on-page changes. Reply JSON only: "
                    "{\"scenes\":[{\"id\":\"s1\",\"title\":\"3-6 words\","
                    "\"location_geo\":\"city/region/country EXPLICITLY stated in the text - \'Unspecified\' otherwise; never guess\",\"location_specific\":\"exact place\","
                    "\"characters_on_page\":[\"Names on-page\"],\"characters_mentioned\":[\"Names referenced\"],"
                    "\"summary\":\"one concrete sentence: who does what, what changes\","
                    "\"after\":\"id of previous scene in this chapter or null\"}]}")

_SCENE_ENRICH_SYS = (_EDITORIAL_CTX +
                     "You are annotating a novel scene for a film adaptation. Reply JSON only. "
                     "For dialogue: quote lines VERBATIM from the source text; if the scene has no "
                     "direct quotes, return an empty list - NEVER invent lines. "
                     "{\"actions\":[\"verb phrases, max 6, in story order\"],"
                     "\"props\":[{\"name\":\"...\",\"kind\":\"charged|dressing\"}],"
                     "\"dialogue\":[{\"who\":\"...\",\"line\":\"max 12 words\"}],"
                     "\"dramatic_role\":\"one of: conflict | reveal | turn | bond | exposition | action | aftermath\"}")
# "charged" = an object the story will pay off later (Chekhov); "dressing" = set decoration.

_DIALOGUE_SYS = (_EDITORIAL_CTX +
                 "You will receive a chapter excerpt and numbered scene summaries from it. "
                 "For EACH numbered scene, find up to 2 lines of DIRECTLY QUOTED dialogue from "
                 "the excerpt that belong to that scene. Rules: quote EXACTLY word-for-word from "
                 "the excerpt (you may trim a long line to its 12 most important words, but never "
                 "rephrase); attribute the speaker; max 2 quotes per scene. If a scene has no "
                 'quoted dialogue in the excerpt, use an empty list. Reply JSON only: '
                 '{\"quotes\": {\"1\": [{\"who\":\"...\",\"line\":\"...\"}], \"2\": []}}')

_SCENE_FUNC_SYS = (_EDITORIAL_CTX +
                   "Assign each numbered scene ONE structural slot by FUNCTION (what it does, "
                   "not where it sits): STASIS | INCITING | ESCALATION | MIDPOINT | COMPLICATION | "
                   "CRISIS | CLIMAX | RESOLUTION. Reply JSON only: {\"slots\":[...]}")


_DEMONYMS = ("American", "Chinese", "Thai", "Russian", "Japanese", "British", "German")


def _name_freq(text: str, limit: int = 40) -> dict:
    """Proper-noun detector: a name must recur CAPITALIZED and must not be a word
    that appears lowercase everywhere (She/They/There die by this ratio)."""
    freq: dict = {}
    lower = text.lower()
    for m in re.finditer(r"\b([A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})?)\b", text):
        w = m.group(1)
        if w.split()[0] in ("The", "A", "An", "And", "But", "It", "He", "She", "They",
                            "Friday", "Saturday", "Sunday", "Chapter", "BRIEFing".title(),
                            "There", "Then", "This", "That", "What", "When", "His", "Her",
                            "Their", "Its", "Now", "Not", "No", "Yes", "Oh", "Well") or w in _DEMONYMS:
            continue
        freq[w] = freq.get(w, 0) + 1
    out = {}
    for w, c in freq.items():
        if c < 2:
            continue
        lc = lower.count(w.lower())
        if lc > c * 2:          # lowercase-dominant => common word capitalized at sentence start
            continue
        out[w] = c
    return dict(sorted(out.items(), key=lambda kv: -kv[1])[:limit])


def extract_inventory(text: str, llm: bool = True, title: str = "",
                      max_scenes: int = 400, enrich: bool = True,
                      on_splits=None) -> list:
    """Chapter -> sub-scenes -> entities. The atomic artifact of adaptation."""
    chapters = segment(text)
    scenes: list = []
    if llm:
        splits = []
        split_fails = 0
        for ci, ch in enumerate(chapters):
            if split_fails >= 10:
                print(f"[reader] split circuit open after {ci} chapters — banking partial "
                      f"splits; missing chapters get fallback scenes", file=sys.stderr, flush=True)
                splits.extend([[]] * (len(chapters) - ci))
                break
            body = "\n\n".join(ch["paragraphs"])[:6000]
            import time as _t
            t0 = _t.time()
            print(f"[reader] {ci + 1}/{len(chapters)} splitting '{ch['title']}' ...",
                  file=sys.stderr, flush=True)
            def ask(text):
                return _llm_json(f"Source: {title or 'untitled'}\nChapter '{ch['title']}':\n{text}\n\n"
                                 "Split into scenes.", _SCENE_SPLIT_SYS)
            print(f"[reader]     ch {ci + 1}: {len(scenes)} scenes so far, "
                  f"split_fails={split_fails}", file=sys.stderr, flush=True)
            r = ask(body)
            if not r and len(body) > 3000:
                # content-filter / transient: smaller excerpts often pass where the full
                # chapter trips; split halves independently and concatenate the scenes
                half = len(body) // 2
                parts = [ask(body[:half]), ask(body[half:])]
                got = [x.get("scenes", []) for x in parts if x]
                if any(got):
                    merged, seen = [], set()
                    for part in got:
                        for s in part:
                            key = " ".join((s.get("summary") or "").lower().split())[:80]
                            if key and key not in seen:
                                seen.add(key)
                                merged.append(s)
                    r = {"scenes": merged}
                    print(f"[reader]   -> halves ok ({len(merged)} scenes)",
                          file=sys.stderr, flush=True)
            print(f"[reader]   -> {'ok' if r else 'FAIL'} ({_t.time() - t0:.1f}s)",
                  file=sys.stderr, flush=True)
            split_fails = 0 if r else split_fails + 1
            splits.append(r.get("scenes", []) if r else [])
        for ci, (ch, scs) in enumerate(zip(chapters, splits)):
            ids = {s.get("id", f"s{i}"): i for i, s in enumerate(scs)}
            done, pending = [], set(range(len(scs)))
            for i, s in enumerate(scs):
                if s.get("after") not in ids:
                    chain, j, seen = [i], i, {i}
                    while True:
                        nxt = next((k for k in range(len(scs))
                                    if k not in seen and scs[k].get("after") == scs[j].get("id")), None)
                        if nxt is None:
                            break
                        chain.append(nxt); seen.add(nxt); j = nxt
                    for k in chain:
                        done.append(k); pending.discard(k)
            for i in done + sorted(pending):
                s = scs[i]
                if not (s.get("summary") or "").strip():
                    continue
                scenes.append({
                    "id": f"sc_{len(scenes):03d}", "chapter": ci,
                    "chapter_title": ch["title"], "locator": f"{ch['title']} / {s.get('id','')}",
                    "title": (s.get("title") or "Scene")[:60],
                    "location": {"geo": s.get("location_geo", ""),
                                 "specific": s.get("location_specific", "")},
                    "characters": ([{"name": n, "presence": "on-page"} for n in s.get("characters_on_page", [])]
                                   + [{"name": n, "presence": "mentioned"} for n in s.get("characters_mentioned", [])])[:8],
                    "summary": s["summary"].strip()[:300], "source": "llm",
                })
        deduped, seen_keys = [], set()
        for s in scenes:
            key = ((s.get("title") or "") + "|" + " ".join((s.get("summary") or "").lower().split()))[:120]
            if key not in seen_keys:
                seen_keys.add(key)
                deduped.append(s)
        scenes = deduped[:max_scenes]
        n = len(scenes)
        for k, s in enumerate(scenes):
            s["pos"] = round(k / max(1, n - 1), 3)
            if not s.get("function"):
                s["function"] = slot_guess(s["pos"])
            s.setdefault("actions", []); s.setdefault("props", []); s.setdefault("dialogue", [])
            s["images"] = [q for q in [s["location"].get("specific"), s["location"].get("geo")]
                           if q][:1] + [pp["name"] for pp in s.get("props", []) if pp.get("kind") == "charged"][:1]
        covered_ch = {s["chapter"] for s in scenes}
        for ci, ch in enumerate(chapters):     # whole-book spine: failed chapters get
            if ci not in covered_ch:           # a marked fallback scene, never silence
                first = _clip_words(ch["paragraphs"][0], 200) if ch["paragraphs"] else ch["title"]
                scenes.append({"id": f"sc_{len(scenes):03d}", "chapter": ci,
                               "chapter_title": ch["title"], "locator": ch["title"],
                               "title": ch["title"][:60], "source": "fallback",
                               "location": {"geo": "", "specific": ""},
                               "characters": [], "summary": first, "function": None,
                               "actions": [], "props": [], "dialogue": [], "dramatic_role": ""})
        n_all = len(scenes)
        for k, s in enumerate(scenes):
            s.setdefault("pos", round(k / max(1, n_all - 1), 3))
        if on_splits:                     # checkpoint: splits survive any later failure
            on_splits(scenes)
        enr_model = os.environ.get("NARRATIVE_ENGINE_ENRICH_MODEL", "").strip() or None
        consec_fail = 0
        for ci, ch in enumerate(chapters):
            idxs = [i for i, s in enumerate(scenes) if s["chapter"] == ci]
            if not idxs:
                continue
            if consec_fail >= 8:                      # circuit breaker: quota is dead
                print("[reader]   enrichment circuit open — quota exhausted, "
                      "skipping remaining scenes (splits are intact)",
                      file=sys.stderr, flush=True)
                break
            numbered = "\n".join(f"[{k}] {scenes[i]['summary']}" for k, i in enumerate(idxs))
            print(f"[reader]   ch {ci + 1}: functions + entities for {len(idxs)} scene(s) ...",
                  file=sys.stderr, flush=True)
            func = _llm_json(numbered, _SCENE_FUNC_SYS, model=enr_model)
            if func:
                consec_fail = 0
            else:
                consec_fail += 1
            if consec_fail < 8:                    # dialogue grounding: quotes must come
                miss_dlg = [i for i in idxs if not scenes[i].get("dialogue")]  # from the text
                if miss_dlg:
                    body = "\n\n".join(ch["paragraphs"])[:6000]
                    numbered2 = "\n".join(f"[{k + 1}] {scenes[i]['summary']}"
                                           for k, i in enumerate(miss_dlg))
                    q = _llm_json(f"Chapter excerpt:\n{body}\n\nScene summaries:\n{numbered2}\n\n"
                                  "Find the verbatim quotes.", _DIALOGUE_SYS, model=enr_model)
                    if q and isinstance(q.get("quotes"), dict):
                        consec_fail = 0
                        for k, i in enumerate(miss_dlg):
                            ent = q["quotes"].get(str(k + 1)) or q["quotes"].get(k + 1)
                            if isinstance(ent, list):
                                scenes[i]["dialogue"] = [
                                    {"who": d.get("who", ""), "line": str(d.get("line", ""))[:90]}
                                    for d in ent if isinstance(d, dict)][:2]
                    else:
                        consec_fail += 1
            slots = func.get("slots", []) if func else []
            for k, i in enumerate(idxs):
                if k < len(slots) and slots[k] in ("STASIS", "INCITING", "ESCALATION", "MIDPOINT",
                                                   "COMPLICATION", "CRISIS", "CLIMAX", "RESOLUTION"):
                    scenes[i]["function"] = slots[k]
                en = _llm_json(f"Chapter '{ch['title']}' scene {k+1}: {scenes[i]['summary']}",
                               _SCENE_ENRICH_SYS, model=enr_model)
                if en:
                    consec_fail = 0
                else:
                    consec_fail += 1
                    print(f"[reader]     scene {k + 1}: enrichment FAIL ({consec_fail} consecutive)",
                          file=sys.stderr, flush=True)
                    if consec_fail >= 8:
                        break
                if en:
                    scenes[i]["actions"] = [a for a in en.get("actions", []) if isinstance(a, str)][:6]
                    scenes[i]["props"] = [{"name": pp.get("name", "")[:60],
                                           "kind": pp.get("kind", "dressing") if pp.get("kind") in ("charged", "dressing") else "dressing"}
                                          for pp in en.get("props", []) if isinstance(pp, dict)][:8]
                    if en.get("dialogue"):     # never clobber text-grounded quotes
                        scenes[i]["dialogue"] = [{"who": d.get("who", ""), "line": str(d.get("line", ""))[:90]}
                                                 for d in en.get("dialogue", []) if isinstance(d, dict)][:3]
                    scenes[i]["dramatic_role"] = en.get("dramatic_role", "")
    if not scenes:
        names = _name_freq(text)
        places = _clean_places(text, names)
        objects = _key_objects(text, names, places)
        for ci, ch in enumerate(chapters[:max_scenes]):
            body = " ".join(ch["paragraphs"])
            cast = [n for n in names if re.search(rf"\b{re.escape(n)}\b", body)][:6]
            loc = next((pl for pl in places
                        if re.search(rf"\b{re.escape(pl)}\b", body)), "")
            objs = [{"name": o, "kind": "charged"} for o in objects
                    if re.search(rf"\b{re.escape(o)}\b", body, re.I)][:3]
            first = _clip_words(ch["paragraphs"][0], 200) if ch["paragraphs"] else ""
            scenes.append({"id": f"sc_{len(scenes):03d}", "chapter": ci,
                           "chapter_title": ch["title"], "locator": ch["title"],
                           "title": ch["title"][:60], "source": "fallback",
                           "location": {"geo": "", "specific": loc},
                           "characters": [{"name": n, "presence": "on-page"} for n in cast],
                           "summary": first, "function": None,
                           "actions": [], "props": objs, "dialogue": _first_quotes(body),
                           "dramatic_role": ""})
    return scenes


def enrich_inventory(scenes: list, llm: bool = True, title: str = "",
                     text: str = "") -> list:
    """Second pass only: function slots + entities for pre-banked splits
    (from a .splits.json checkpoint). Resumes without redoing the split pass.
    Pass the source `text` to also ground dialogue in verbatim quotes."""
    if not llm or not scenes:
        return scenes
    chapters = segment(text) if text else []
    by_ch: dict = {}
    for i, s in enumerate(scenes):
        by_ch.setdefault(s.get("chapter", 0), []).append(i)
    enr_model = os.environ.get("NARRATIVE_ENGINE_ENRICH_MODEL", "").strip() or None
    consec_fail = 0
    for ci in sorted(by_ch):
        idxs = by_ch[ci]
        if consec_fail >= 8:
            print("[reader]   enrichment circuit open — quota exhausted, remaining scenes keep "
                  "position-derived functions", file=sys.stderr, flush=True)
            break
        ch_title = scenes[idxs[0]].get("chapter_title", f"Chapter {ci + 1}")
        numbered = "\n".join(f"[{k}] {scenes[i]['summary']}" for k, i in enumerate(idxs))
        print(f"[reader]   ch {ci + 1}: functions + entities for {len(idxs)} scene(s) ...",
              file=sys.stderr, flush=True)
        need_func = any(not scenes[i].get("function") for i in idxs)
        func = _llm_json(numbered, _SCENE_FUNC_SYS, model=enr_model) if need_func else {"slots": []}
        consec_fail = 0 if func else consec_fail + 1
        if consec_fail < 8 and chapters:
            miss_dlg = [i for i in idxs if not scenes[i].get("dialogue")]
            if miss_dlg and ci < len(chapters):
                body = "\n\n".join(chapters[ci]["paragraphs"])[:6000]
                numbered2 = "\n".join(f"[{k + 1}] {scenes[i]['summary']}"
                                       for k, i in enumerate(miss_dlg))
                q = _llm_json(f"Chapter excerpt:\n{body}\n\nScene summaries:\n{numbered2}\n\n"
                              "Find the verbatim quotes.", _DIALOGUE_SYS, model=enr_model)
                if q and isinstance(q.get("quotes"), dict):
                    consec_fail = 0
                    for k, i in enumerate(miss_dlg):
                        ent = q["quotes"].get(str(k + 1)) or q["quotes"].get(k + 1)
                        if isinstance(ent, list):
                            scenes[i]["dialogue"] = [
                                {"who": d.get("who", ""), "line": str(d.get("line", ""))[:90]}
                                for d in ent if isinstance(d, dict)][:2]
                else:
                    consec_fail += 1
        slots = func.get("slots", []) if func else []
        for k, i in enumerate(idxs):
            if k < len(slots) and slots[k] in ("STASIS", "INCITING", "ESCALATION", "MIDPOINT",
                                               "COMPLICATION", "CRISIS", "CLIMAX", "RESOLUTION"):
                scenes[i]["function"] = slots[k]
            need = not (scenes[i].get("actions") or scenes[i].get("dramatic_role"))
            en = _llm_json(f"Chapter '{ch_title}' scene {k + 1}: {scenes[i]['summary']}",
                           _SCENE_ENRICH_SYS, model=enr_model) if need else True
            if en is True and not need:
                pass                                   # already textured: skip, no failure
            elif en:
                consec_fail = 0
                scenes[i]["actions"] = [a for a in en.get("actions", []) if isinstance(a, str)][:6]
                scenes[i]["props"] = [{"name": pp.get("name", "")[:60],
                                       "kind": pp.get("kind", "dressing") if pp.get("kind") in ("charged", "dressing") else "dressing"}
                                      for pp in en.get("props", []) if isinstance(pp, dict)][:8]
                if en.get("dialogue"):
                    scenes[i]["dialogue"] = [{"who": d.get("who", ""), "line": str(d.get("line", ""))[:90]}
                                             for d in en.get("dialogue", []) if isinstance(d, dict)][:3]
                scenes[i]["dramatic_role"] = en.get("dramatic_role", "")
            else:
                consec_fail += 1
                print(f"[reader]     scene {k + 1}: enrichment FAIL ({consec_fail} consecutive)",
                      file=sys.stderr, flush=True)
                if consec_fail >= 8:
                    break
    return scenes


def scenes_to_beats(scenes: list) -> list:
    """The fit/lint machinery reads the inventory as beats."""
    return [{"pos": s["pos"], "locator": s["locator"], "summary": s["summary"],
             "cast": [c["name"] for c in s.get("characters", [])],
             "slot_guess": s["function"]} for s in scenes]
