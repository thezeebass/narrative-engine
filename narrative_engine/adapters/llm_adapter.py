"""llm_adapter — provider-agnostic LLM surface (OpenAI-compatible endpoint via env vars).

Config (all optional; falls back to template if unset):
    NARRATIVE_ENGINE_LLM_URL   e.g. http://localhost:1234/v1   (or https://api.example.com/v1)
    NARRATIVE_ENGINE_LLM_KEY   API key (may be empty for local servers)
    NARRATIVE_ENGINE_LLM_MODEL model name (default: "default")

Contract (ARCHITECTURE.md §9): returns {"beat_id", "prose", "elements", "dialogue_chars"}.
Stdlib only (urllib) — no pip installs.
"""
import json
import os
import urllib.request

from .template_adapter import generate_beat as _fallback


def generate_beat(beat, context: dict) -> dict:
    url = os.environ.get("NARRATIVE_ENGINE_LLM_URL", "")
    if not url:
        out = _fallback(beat, context)
        out["note"] = "no LLM endpoint configured (NARRATIVE_ENGINE_LLM_URL) — template fallback"
        return out

    key = os.environ.get("NARRATIVE_ENGINE_LLM_KEY", "")
    model = os.environ.get("NARRATIVE_ENGINE_LLM_MODEL", "default")
    names = context["names"]
    spec = {
        "beat_id": beat.id,
        "beat_type": beat.beat_type.value,
        "summary": beat.summary,
        "situation": context["situations"].get(getattr(beat, "situation", None), {}),
        "roles_bound": {r: names.get(cid, cid) for r, cid in
                        (getattr(beat, "roles_bound", None) or {}).items()},
        "location": (context["envs"].get(getattr(beat, "location", None), {}) or {}).get("name"),
        "conflict": getattr(beat.conflict, "predicate", None) if getattr(beat, "conflict", None) else None,
        "stakes": getattr(beat.conflict, "stakes", None) if getattr(beat, "conflict", None) else None,
        "arc_deltas": [{"character": names.get(d.character, d.character),
                        "from": d.from_state, "to": d.to_state}
                       for d in getattr(beat, "arc_deltas", [])],
        "focalization": names.get(getattr(beat.discourse, "focalization", None))
                        if hasattr(beat, "discourse") else None,
        "tone": context.get("tone", ""),
    }
    system = ("You are the prose surface of a narrative structure engine. You receive one "
              "beat's structural spec (JSON) and write its scene/beat prose in the given tone. "
              "You MUST express: the conflict, every named character's arc movement (if any), "
              "and the focalization POV (if given). Reply with JSON only: "
              '{"beat_id": <echo>, "prose": <string>, "elements": [<names/places mentioned>], '
              '"dialogue_chars": [<names speaking or addressed>]}')
    user = ("Beat spec:\n" + json.dumps(spec, ensure_ascii=False)
            + "\n\nContext (prior summaries):\n" + "\n".join(context.get("prior", [])[-5:]))
    req = urllib.request.Request(
        url.rstrip("/") + "/chat/completions",
        data=json.dumps({"model": model, "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user}], "temperature": 0.8}).encode(),
        headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {key}"} if key else {})})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            content = json.loads(resp.read())["choices"][0]["message"]["content"]
        start, end = content.find("{"), content.rfind("}")
        out = json.loads(content[start:end + 1])
        out.setdefault("beat_id", beat.id)
        return out
    except Exception as e:  # noqa — network/parse failure: degrade to template
        out = _fallback(beat, context)
        out["note"] = f"LLM call failed ({e.__class__.__name__}) — template fallback"
        return out
