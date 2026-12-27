# Narrative Engine

**A theory-guided co-creative environment for adapting prose fiction to film.**

Paste your novel (or pitch an original seed) into the Writers' Room, and the engine
reads it the way a story department would: it splits chapters into sub-scenes, maps
characters to archetypes, separates charged props from set dressing, grounds dialogue
in verbatim quotes, and places every scene against seven narrative-structure theories —
then lets you *cut* the adaptation on a pinboard that reasons back.

Adaptation is mostly an editing process. A novel and a film are vastly different lengths.
This tool is built for the selection: every scene gets an In / Maybe / Out verdict, the
engine re-assesses pace, slot coverage, antagonist pressure and prop integrity live, and
a "needs" query engine answers questions like *"we need an antagonist scene before the
midpoint — what are my candidates?"*

---

## The pipeline

```
your text ──► READER (LLM semantic segmentation)
                chapters → sub-scenes → entities (locations both levels,
                on-page vs mentioned cast, charged/dressing props,
                verbatim dialogue, dramatic function, structural slot)
                    │
                    ▼
              RESEARCH REPORT (JSON) ──► Writers' Room pinboard
                    │                       (draggable cards, causal strings,
                    ▼                        validated reference imagery / image
              TYPE-FIT ANALYSIS              prompts, seven-theory browser)
              which structure does           │
              the source actually follow?    ▼
                    │                     THE CUT (In/Maybe/Out per scene)
                    ▼                        │
              CUTTING-ROOM ASSESSMENT        ▼
              pace · unserved slots ·     export / conference / prose
              antagonist pressure ·
              prop integrity
```

Every layer is fractal: beats compose into scenes, scenes into acts, acts into
features, series and games — and the same validation rules run at every level.

## Quickstart

Requires Python 3.10+. No dependencies beyond the standard library.

```bash
# 1) any OpenAI-compatible LLM endpoint (local or cloud):
export NARRATIVE_ENGINE_LLM_URL="https://api.openai.com/v1"   # or your endpoint
export NARRATIVE_ENGINE_LLM_KEY="sk-..."
export NARRATIVE_ENGINE_LLM_MODEL="gpt-4o-mini"               # or your model

# 2) read a manuscript (~15-40 min depending on provider):
python -m narrative_engine read mynovel.txt --out report.json

# 3) open the Writers' Room and load it:
python -m narrative_engine room
#    browser opens → "Load research JSON" → report.json
#    (or: python load_into_room.py report.json, then refresh)
```

Everything degrades gracefully without a key: deterministic keyword fallbacks keep
the tool usable (clearly labelled as such in the UI and in the report header).

## The Writers' Room

A local web app (stdlib server, zero installs) styled as a writers'-room pinboard:

- **Scene stickies** in story order, red strings for causality — drag them, and
  **draw new strings**: a causal claim between scenes re-derives story order and every
  theory re-reads the cut (a murder placed before an interrogation is a different film
  than after it — the engine says so, and why).
- **Click any card** for a full dossier: summary, location (geographic + specific),
  call sheet (on-page vs referenced), charged vs dressing props, action beats,
  verbatim key exchanges, dramatic role, *"reads as"* across all seven methods,
  prev/next navigation, In/Maybe/Out.
- **Narrative theory browser**: every method presented holistically (philosophy,
  history, stage-by-stage demands) with your story mapped into each stage; switch
  between Three-Act, Save the Cat, Hero's Journey, Story Circle, Kishōtenketsu,
  Truby's Seven Key Steps, and Seven-Point.
- **Validated reference imagery** from Wikimedia Commons — a result only counts if
  its title matches the query; otherwise the card carries an image-generation prompt.
- **The Need** query box: character × slot × timeline region × dramatic role →
  ranked candidate scenes with reasons.
- **Type-fit chart**: your scenes as dots on each theory's band structure — green
  inside a matching stage, amber inside a different one, red in the gaps.

## Also included

- **Story Conference** (`python -m narrative_engine conference --seed "your idea"`):
  a choose-your-own-adventure walk through genre → skeleton → cast readings → world →
  beat-by-beat option cards, each grounded in narrative theory (source, demands,
  enables, example), ending in a validated beat sheet.
- **Prose adapter** (`python -m narrative_engine prose report.json`): beat specs →
  scene prose via your LLM, with a verification pass (template adapter included,
  zero-cost).
- **Formats**: film, limited series, TV series, animation, video game (branching
  causal graphs with convergence validation) — data-driven format packs.
- **Skeleton library**: seven structures as declarative JSON; add your own as data.
- **Situation library**: Polti's 36 Dramatic Situations as role-bindable scene
  templates; genre packs select subsets and set pacing/arc expectations.
- **The linter** (R1–R14): Chekhov tracking, arc-coupled beats, fractal nesting,
  causal-graph integrity, branch convergence, format containers — run as gates in
  generation or as whispered editorial notes in the room.

## Configuration

| Env var | Default | Purpose |
|---|---|---|
| `NARRATIVE_ENGINE_LLM_URL` | — | OpenAI-compatible endpoint |
| `NARRATIVE_ENGINE_LLM_KEY` | — | API key |
| `NARRATIVE_ENGINE_LLM_MODEL` | — | model id (auto-negotiates if unset) |
| `NARRATIVE_ENGINE_ENRICH_MODEL` | same as above | separate (cheaper) model for enrichment |
| `NARRATIVE_ENGINE_LLM_PAUSE` | `1.0` | seconds between calls |
| `NARRATIVE_ENGINE_LLM_SLOW` | `0` | patient mode for tight rate limits |

Provider notes: the engine is provider-agnostic and survives wrong model ids
(auto-negotiation), rate limits (backoff + circuit breakers), content filters
(chapter-halving retries), and mid-run interruptions (checkpoints at every stage;
resume with `--splits-in report.splits.json`).

## Project layout

```
narrative_engine/
├── core.py            # object model: fractal BeatGraph, arcs, archetypes, linter R1–R14
├── reader.py          # the Reader: semantic scene inventory + entity extraction
├── adaptation.py      # the cutting room: selection state + critical assessment
├── director.py        # the Story Conference (theory-guided option cards)
├── seed_analyzer.py   # LLM-first seed analysis with keyword fallback
├── generator.py       # slot-filling generation from typed variables
├── discourse.py       # Stage 5: analepsis/prolepsis/focalization, presentation order
├── pipeline.py        # CLI: read · room · conference · generate · prose · scaffold
├── webapp.py          # stdlib HTTP server for the Writers' Room
├── web/               # the pinboard UI (single-file, vanilla JS)
├── skeletons/         # 7 narrative structures as JSON
├── situations/        # Polti's 36 Dramatic Situations
├── genre_packs/       # thriller / romance / mystery (add your own)
├── formats/           # film / limited series / TV / animation / video game
└── adapters/          # prose surface: template + LLM (provider-agnostic)
gui.py                 # desktop wizard (tkinter)
load_into_room.py      # CLI → room bridge
examples/              # an original sample story ("The Brass Locket") + outputs
docs/                  # research brief (v1) + architecture (v2)
tests/                 # linter smoke tests
```

## How it thinks (30 seconds of theory)

The engine separates **fabula** (what happens) from **discourse** (how it's told),
keeps a library of **skeletons** as swappable constraint packs (never averaged),
types characters on three orthogonal systems (Vogler's plot functions, Pearson's
motivations, Propp's event-grammar roles), treats locations as Bakhtinian
chronotopes (constraint-bearing, not decoration), and enforces arc progressions
with monotonic checkpoints validated against the chosen skeleton. The full
landscape analysis — from Aristotle to Genette to computational story generation —
is in `docs/research_brief.md`.

## Status & roadmap

Working today: the full pipeline above, verified end-to-end on a contemporary
science-fiction novel (scene inventory, cutting-room assessment, theory browser).
Roadmap: multi-provider fallback chains, session persistence for cuts, split-screen
manuscript view, fountain export, collaboration.

## License

MIT. Adapt your own work, adapt others' with their permission, and credit the
engine if it earns it.

## Acknowledgments

Standing on: Aristotle's *Poetics* · Propp's *Morphology of the Folktale* ·
Genette's *Narrative Discourse* · Bakhtin's chronotope · Campbell/Vogler ·
Field · Snyder · Truby · Coyne · Weiland · Naam-free since v1.0.
