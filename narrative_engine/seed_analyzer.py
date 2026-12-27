"""seed_analyzer — Stage 1: deep-read the writer's seed.

LLM-first (OpenAI-compatible endpoint, stdlib urllib) with a deterministic
keyword fallback so the conference never hard-fails. Output: hypotheses in a
fixed JSON schema the deterministic engine can consume and the UI can card-ify.
"""
import json
import os
import re
import urllib.request

KIMI_BASE = "https://api.moonshot.ai/v1"
KIMI_MODEL = "kimi-k2.6"
_MODEL_CANDIDATES = [m for m in (os.environ.get("NARRATIVE_ENGINE_LLM_MODEL"),
                                 "openai/gpt-oss-20b", "kimi-k2.6", "kimi-k3",
                                 "kimi-k2.7-code", "moonshot-v1-32k") if m]
_RESOLVED = None
_DEAD_MODELS: set = set()

SCHEMA_HINT = {
    "logline": "one sentence",
    "genres": [{"id": "thriller|romance|mystery|...", "promise": "what the genre promises here", "fit": "why it fits the seed"}],
    "skeleton_candidates": [{"id": "three_act.v0|hero_journey.v0|kishotenketsu.v0|...", "reason": "..."}],
    "world": {"reading": "the seed's space-time as a narrative engineer sees it",
              "chronotope_guess": "HOME|ROAD|THRESHOLD|ENCLOSURE|MEETING|LABYRINTH|FRONTIER",
              "environments": [{"name": "...", "chronotope": "...", "affordances": ["..."],
                                "pressure": "CONTAINED|ESCALATING|EXPOSED|COLLAPSING",
                                "register": "ordinary_world|special_world"}]},
    "characters": [{"name": "...", "vogler": "HERO|MENTOR|SHADOW|HERALD|THRESHOLD_GUARDIAN|SHAPESHIFTER|TRICKSTER",
                    "pearson": "INNOCENT|ORPHAN|HERO|CAREGIVER|EXPLORER|REBEL|LOVER|CREATOR|JESTER|SAGE|MAGICIAN|RULER",
                    "arc_type": "POSITIVE|FLAT|DISILLUSIONMENT|FALL|CORRUPTION",
                    "hypothesis": "what this character wants, in story terms",
                    "lie_hint": "their misbelief", "want_hint": "external goal"}],
    "stakes_guess": "what can be lost", "tone_guess": "register of the telling",
    "situation_hypotheses": ["polti.05.pursuit", "..."]}

_GENRE_KW = {"thriller": ["chase", "run", "secret", "conspiracy", "agent", "escape", "hunt", "bomb", "witness"],
             "romance": ["love", "heart", "wedding", "affair", "kiss", "couple", "divorce", "reunion"],
             "mystery": ["murder", "detective", "vanished", "clue", "alibi", "killer", "case", "body", "suspect"],
             "horror": ["fear", "dark", "monster", "ghost", "blood", "curse", "haunt", "night"],
             "tragedy": ["fall", "ruin", "ambition", "doom", "dynasty", "throne", "destiny"]}
_CHRONO_KW = [("road", "ROAD"), ("journey", "ROAD"), ("trail", "ROAD"), ("voyage", "ROAD"),
              ("house", "ENCLOSURE"), ("castle", "ENCLOSURE"), ("bunker", "ENCLOSURE"),
              ("mansion", "ENCLOSURE"), ("hotel", "ENCLOSURE"), ("ship", "ENCLOSURE"),
              ("border", "THRESHOLD"), ("bridge", "THRESHOLD"), ("gate", "THRESHOLD"), ("door", "THRESHOLD"),
              ("city", "LABYRINTH"), ("streets", "LABYRINTH"), ("alley", "LABYRINTH"), ("maze", "LABYRINTH"),
              ("home", "HOME"), ("village", "HOME"), ("farm", "HOME"),
              ("frontier", "FRONTIER"), ("wilderness", "FRONTIER"), ("colony", "FRONTIER"),
              ("salon", "MEETING"), ("bar", "MEETING"), ("boardroom", "MEETING"), ("court", "MEETING")]
_PEARSON_KW = [("rebel", "REBEL"), ("outlaw", "REBEL"), ("king", "RULER"), ("queen", "RULER"),
               ("boss", "RULER"), ("joker", "JESTER"), ("fool", "JESTER"), ("sage", "SAGE"),
               ("priest", "SAGE"), ("witch", "MAGICIAN"), ("wizard", "MAGICIAN"), ("mother", "CAREGIVER"),
               ("father", "CAREGIVER"), ("nurse", "CAREGIVER"), ("artist", "CREATOR"), ("writer", "CREATOR"),
               ("explorer", "EXPLORER"), ("sailor", "EXPLORER"), ("orphan", "ORPHAN"), ("child", "INNOCENT")]


def _llm_json(prompt: str, system: str, model: str | None = None) -> dict | None:
    """Model auto-negotiation + 429 backoff + 400 payload-degradation.
    Some models reject extra params or the system role: on 400 we retry with a
    minimal payload before giving up. 404-with-model marks a candidate dead."""
    global _RESOLVED
    import time as _time
    url = os.environ.get("NARRATIVE_ENGINE_LLM_URL", KIMI_BASE).strip()
    key = os.environ.get("NARRATIVE_ENGINE_LLM_KEY", "").strip()
    pause = float(os.environ.get("NARRATIVE_ENGINE_LLM_PAUSE",
                                  "6" if os.environ.get("NARRATIVE_ENGINE_LLM_SLOW", "0").strip() == "1"
                                  else "1.0").strip() or "1.0")
    primary = [model] if model else ([_RESOLVED] if _RESOLVED else [])
    candidates = primary + [m for m in _MODEL_CANDIDATES
                            if m not in _DEAD_MODELS and m not in primary]
    errors = []
    for model in dict.fromkeys(candidates):
        minimal = False
        for attempt in range(6):
            msgs = ([{"role": "user", "content": system + "\n\n" + prompt}] if minimal else
                    [{"role": "system", "content": system},
                     {"role": "user", "content": prompt}])
            req = urllib.request.Request(
                url.rstrip("/") + "/chat/completions",
                data=json.dumps({"model": model, "messages": msgs}).encode(),
                headers={"Content-Type": "application/json",
                         "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                                        "Chrome/126.0 Safari/537.36"),
                         **({"Authorization": f"Bearer {key}"} if key else {})})
            try:
                with urllib.request.urlopen(req, timeout=240) as resp:
                    content = json.loads(resp.read())["choices"][0]["message"]["content"]
                _RESOLVED = model
                _time.sleep(pause)
                st, en = content.find("{"), content.rfind("}")
                return json.loads(content[st:en + 1])
            except urllib.error.HTTPError as e:
                body = e.read()[:300].decode("utf-8", "replace")
                if e.code == 429:
                    slow = os.environ.get("NARRATIVE_ENGINE_LLM_SLOW", "0").strip() == "1"
                    if attempt >= 1 and not slow:      # rate-limited twice: failover, don't storm
                        errors.append(f"{model}: 429 (failover)")
                        break
                    if slow and attempt >= 3:          # slow mode: patient backoff, no storm
                        errors.append(f"{model}: 429 (slow mode, giving up after {attempt + 1})")
                        break
                    m = re.search(r"try again after (\d+)", body)
                    wait = min(int(m.group(1)) if m else 2 ** attempt, 20) + 0.5
                    m = re.search(r"try again after (\d+)", body)
                    wait = min(int(m.group(1)) if m else 2 ** attempt, 20) + 0.5
                    errors.append(f"{model}: 429 (wait {wait:.0f}s)")
                    _time.sleep(wait * (3 if slow else 1))   # slow mode: triple patience
                    continue
                if e.code == 400 and not minimal:
                    errors.append(f"{model}: 400 -> minimal payload ({body[:100]})")
                    minimal = True
                    continue
                errors.append(f"{model}: HTTP {e.code}: {body[:160]}")
                if e.code == 404 and "model" in body.lower():
                    _DEAD_MODELS.add(model)
                break
            except Exception as e:
                errors.append(f"{model}: {e.__class__.__name__}")
                break
    import sys as _sys
    print(f"[llm] call failed ({'; '.join(errors) or 'no candidate models left'})",
          file=_sys.stderr)
    return None


def analyze_seed(seed_text: str, llm: bool = True) -> dict:
    """Deep-read the seed. LLM hypotheses if an endpoint is reachable, else keyword fallback."""
    if llm:
        out = _llm_json(
            "The writer's seed:\n" + seed_text +
            "\n\nAnalyze it as a narrative engineer. Reply with JSON ONLY matching this schema:\n" +
            json.dumps(SCHEMA_HINT),
            "You are the seed analyst inside a narrative theory engine (Polti's 36 situations, "
            "Vogler archetypes, Pearson drives, Campbell/Field/Snyder/Kishotenketsu structures, "
            "Bakhtin's chronotopes). Extract concrete, storyable hypotheses — names, places, "
            "drives, lies. Ground every hypothesis in the seed's actual words.")
        if out and "genres" in out and "characters" in out:
            out["analyzer"] = "llm"
            return out
    return _fallback_analysis(seed_text)


def _fallback_analysis(seed_text: str) -> dict:
    t = seed_text.lower()
    genres = sorted(((sum(w in t for w in kws), g) for g, kws in _GENRE_KW.items()),
                    reverse=True)
    top = [g for c, g in genres if c > 0][:2] or ["drama"]
    chrono = next((c for k, c in _CHRONO_KW if k in t), "LABYRINTH")
    names = re.findall(r"\b([A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})?)\b", seed_text)
    pearson = next((p for k, p in _PEARSON_KW if k in t), "EXPLORER")
    out = {
        "analyzer": "template",
        "logline": seed_text.strip()[:160],
        "genres": [{"id": g, "promise": f"seed leans {g}", "fit": "keyword match"} for g in top],
        "skeleton_candidates": [{"id": "hero_journey.v0" if "journey" in t or "quest" in t
                                 else "three_act.v0", "reason": "default for seed shape"}],
        "world": {"reading": f"a {chrono.lower()} story-world", "chronotope_guess": chrono,
                  "environments": [{"name": f"The {chrono.title()}", "chronotope": chrono,
                                    "affordances": ["concealment", "encounters"],
                                    "pressure": "ESCALATING", "register": "special_world"}]},
        "characters": ([{"name": n, "vogler": "HERO" if i == 0 else "SHADOW",
                         "pearson": pearson if i == 0 else "RULER",
                         "arc_type": "POSITIVE" if i == 0 else "FALL",
                         "hypothesis": "seed figure", "lie_hint": "", "want_hint": ""}
                        for i, n in enumerate(names[:3])]
                       or [{"name": "Protagonist", "vogler": "HERO", "pearson": pearson,
                            "arc_type": "POSITIVE", "hypothesis": "the seed's center of gravity",
                            "lie_hint": "", "want_hint": ""}]),
        "stakes_guess": "what the seed stands to lose",
        "tone_guess": "grounded",
        "situation_hypotheses": [],
    }
    m = re.search(r"\b(ledger|letter|key|gun|locket|diary|map|tape|photo(?:graph)?|"
                  r"necklace|ring|document|scroll|drive|watch|coin)\b", t)
    if m:
        out["charged_object"] = {"name": "the " + m.group(1), "charge": "HIGH",
                                 "transformation": "symbolic"}
    return out
