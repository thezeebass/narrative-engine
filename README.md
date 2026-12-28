# Narrative Engine

**A theory-guided co-creative environment for adapting prose fiction to film.**

You wrote a novel. A film is 100 minutes; your book is 400 pages. Adaptation is not
translation — it is *selection*: which scenes carry the story, in which order, told
whose way. The Narrative Engine is built for that editing problem. It reads your
manuscript the way a story department would, lays every sub-scene out on a pinboard
with red strings, places your story against seven classic narrative structures, and
then reasons back as you make the cut.

Everything runs locally — your manuscript never leaves your machine except to the
LLM provider you choose.

![The Writers' Room pinboard, loaded with the engine's sample story](docs/02_board.png)

---

## Table of contents

- [Why this exists](#why-this-exists)
- [Quickstart: five steps](#quickstart-five-steps)
- [The guided tour](#the-guided-tour)
- [How it works, and why](#how-it-works-and-why)
- [The seven story systems](#the-seven-story-systems)
- [The other tools](#the-other-tools)
- [Configuration](#configuration)
- [Troubleshooting](#troubleshooting)
- [Project layout](#project-layout)
- [Status & roadmap](#status--roadmap)
- [License](#license)
- [Acknowledgments](#acknowledgments)

---

## Why this exists

Novels and films fail differently. A novel can hold twenty subplots because reading
is cheap — you carry a world in your head for weeks. A film spends its budget by the
minute, so it must choose. Every adaptation faces the same quiet questions:

- Which of my 120 scenes are the film?
- If I move this revelation earlier, what does the midpoint become?
- My antagonist disappears for 40 minutes — where can she return?
- This gun goes off in chapter 30. Which scenes establish it?

The engine answers these as *search queries over your own text*, with narrative
theory as the judge. Not "does my story fit the Hero's Journey" — but "which of the
seven structures does my story already follow, where does it break type, and what
does that cost me?"

## Quickstart: five steps

**0 · Install.** Python 3.10+. Nothing else — the server and UI are standard library.

```bash
git clone https://github.com/thezeebass/narrative-engine.git
cd narrative-engine
```

**1 · Point the engine at an OpenAI-compatible LLM** (pick one row; all three are
optional — without a key the engine runs on labelled keyword fallbacks, fine for a
first look, weak for real adaptation):

| Provider | Set these |
|---|---|
| OpenAI | `NARRATIVE_ENGINE_LLM_KEY`, `NARRATIVE_ENGINE_LLM_MODEL=gpt-4o-mini` |
| Groq (fast, generous free tier) | `NARRATIVE_ENGINE_LLM_URL=https://api.groq.com/openai/v1`, `NARRATIVE_ENGINE_LLM_KEY=gsk_...`, `NARRATIVE_ENGINE_LLM_MODEL=openai/gpt-oss-120b` |
| OpenRouter | `NARRATIVE_ENGINE_LLM_URL=https://openrouter.ai/api/v1`, `NARRATIVE_ENGINE_LLM_KEY=sk-or-...`, `NARRATIVE_ENGINE_LLM_MODEL=<model>` |
| Local (Ollama / LM Studio) | `NARRATIVE_ENGINE_LLM_URL=http://localhost:11434/v1` |

On Windows PowerShell, set an env var with:

```powershell
$env:NARRATIVE_ENGINE_LLM_KEY = "gsk_..."
```

**2 · Read your manuscript.** Expect 15–40 minutes on a free tier — the engine paces
itself to your rate limits and checkpoints after every chapter, so an interrupted run
resumes where it stopped (see [Troubleshooting](#troubleshooting)).

```bash
python -m narrative_engine read mynovel.txt --out report.json
```

**3 · Open the Writers' Room.** A browser tab appears at `http://127.0.0.1:8321`.

```bash
python -m narrative_engine room
```

![The welcome stage — adapt a manuscript or pitch an original seed](docs/01_welcome.png)

**4 · Load the report.** Click *Load research JSON* and choose `report.json` — or from
another terminal:

```bash
python load_into_room.py report.json
```

Then refresh the room tab. The pinboard fills with your story: every sub-scene a
sticky note, in story order, red strings for causality.

**5 · Work the cut.** Click any scene for its dossier; mark it **In / Maybe / Out**.
Every verdict re-runs the cutting-room assessment: pace, slot coverage, antagonist
pressure, prop integrity (Chekhov's guns must pay off).

New to the tool and want a safe first run? `examples/` contains an original sample
story (*The Brass Locket*) the engine's own demo was built on — the screenshots above
show it loaded.

## The guided tour

**The pinboard.** Scenes arrive as stickies in story order. Drag them; draw causal
strings with *Draw connection*. Order is meaning: a murder placed *before* an
interrogation is a different film than after it — so when you draw a string, the
engine re-derives story order and every theory below re-reads your cut.

**Scene dossiers.** Click any sticky:

![A scene dossier: summary, call sheet, props, verbatim dialogue, reads-as](docs/03_dossier.png)

Each dossier carries: the scene's summary, its location (both geographic region and
specific place), the call sheet split into *on-page* and *referenced-only* cast,
**charged props** (Chekhov items) versus set **dressing**, the action chain,
**verbatim dialogue exchanges**, its dramatic role, and — the point of the whole
tool — how it *reads* under each of the seven structures (or "in the gaps of every
method: a break, or your move").

**The theory browser.** *Narrative theories* opens every method whole — philosophy,
history, stage-by-stage demands — with your scenes mapped into each stage:

![The narrative-theory browser](docs/04_theory.png)

**The Need engine.** Adaptation is constraint-satisfaction: "we need an antagonist
scene before the midpoint." Pick character × structural slot × timeline region ×
dramatic role and *Find scenes* ranks candidates with reasons:

![The Need query: candidates for "Mara Voss, any slot, whole film"](docs/05_need.png)

**The type-fit chart.** Your scenes as dots over each skeleton's stage bands —
green inside a matching stage, amber inside a different one (still plays, but
against type), red in the gaps (the form is broken here — which may be exactly what
you want).

![The seven structures as slot windows over story position](docs/00_story_systems.png)

*(If you cloned before this chart existed: run `python make_chart.py` in the repo root
to render it from the skeleton data into `docs/`.)*

## How it works, and why

```
your text ──► THE READER (LLM semantic segmentation)
                chapters → sub-scenes → entities (locations on two levels,
                on-page vs mentioned cast, charged vs dressing props,
                verbatim dialogue, dramatic function, structural slot)
                    │
                    ▼
              RESEARCH REPORT (JSON) ──► THE WRITERS' ROOM
                    │                     (pinboard, strings, theory browser,
                    ▼                      validated imagery, the cut)
              TYPE-FIT ANALYSIS               │
              which structure does        THE CUT (In/Maybe/Out)
              the source follow?              │
                    │                     CUTTING-ROOM ASSESSMENT
                    ▼                     (pace, slots, pressure, props)
              optional: prose, beat
              sheets, scripts, formats
```

**Why an LLM, not regex?** Because scene boundaries are semantic. Chapter 7 ends
mid-conversation; a flashback opens inside a sentence; "the bridge" is a location
in one paragraph and a metaphor in the next. No pattern matches that. The Reader
asks a language model to split each chapter into sub-scenes and extract a strict
JSON dossier per scene — then *validates* the reply, repairs it if malformed, and
falls back to deterministic keyword extraction if the model is unreachable. The
report records which mode produced each scene, so you always know how much to trust
it.

**Why a strict JSON contract?** This is machine-to-machine conversation. Free-form
prose would be unparsable; a fixed schema makes every downstream tool — the
pinboard, the Need engine, the type-fit chart — simple and testable.

**Why separate fabula from discourse?** Narratology's oldest insight (Genette): the
story (*what* happens) is not the telling (*how* it's ordered). The engine keeps
them apart so it can reason about reordering — flashbacks, parallel strands, the
murder-before-or-after question — without corrupting the underlying story.

**Why seven skeletons instead of one?** Templates are usually used backwards: the
writer bends the story to fit the template. The engine inverts this. Skeletons are
swappable *constraint packs* — plain JSON in `skeletons/` — and the type-fit
analysis measures which one your text already follows, and where it breaks type on
purpose. You add a structure by adding a data file, not by patching code.

**Why validated imagery?** Reference images help you *see* a location while
editing. But an image that doesn't match the text is worse than none: it plants a
false memory of your own story. So every picture comes from Wikimedia Commons with
a title-token match against the query — and when nothing verifies, the card shows
an **IMAGE PROMPT** instead of a picture. The tool never lies to you about what it
found.

**Why the cutting-room assessment?** Every In/Maybe/Out verdict ripples. Cut the
scene that establishes the antagonist and the engine flags the pressure gap; cut
the scene where the locket appears and the prop-integrity check reminds you the
payoff now dangles. This is the adaptation-specific half of the tool: editing
support, not writing support.

**Why standard library only?** Authors should not fight dependencies. The HTTP
server is `http.server`; the UI is one HTML file with vanilla JS; there is no
build step, no `npm install`, no Docker. If Python runs, the room opens.

**Why checkpoints everywhere?** Reading a novel is 50–150 LLM calls. Free tiers
rate-limit; laptops sleep. Every stage writes a checkpoint; `read` resumes with
`--splits-in report.splits.json`.

## The seven story systems

Every skeleton below is stored as a JSON file in `skeletons/` and reduced to
generic beat types (`STASIS`, `INCITING`, `ESCALATION`, `MIDPOINT`, `CRISIS`,
`CLIMAX`, `RESOLUTION`, `ELIXIR`...) so the engine can compare and mix them.

### 1 · Three-Act Structure — the spine everything else hangs on
*Aristotle's Poetics, via Syd Field's 1979 screenwriting paradigm.*

A story in three movements: setup (~25%), confrontation (~50%), resolution (~25%),
with a midpoint that locks the protagonist in. **In plain terms:** audiences arrive
with a fixed patience budget. Act One spends goodwill establishing who to care
about; Act Two spends the middle testing them; Act Three spends the climax. The
midpoint is the point of no return — after it, quitting is no longer an option for
the hero. **Why the engine includes it:** it is the least controversial map of a
Western story; most of your scenes will land somewhere sensible on it, which makes
it the default backbone for the type-fit chart.

### 2 · Save the Cat — the commercial checklist
*Blake Snyder, 2005. Fifteen beats, one page.*

Named for the moment the hero does something small and likable early (literally
saving a cat). Beats include the Opening Image (which must bookend the Final
Image), Theme Stated, the Catalyst, the Debate, Break Into Two, the B-Story, Fun and
Games, Midpoint, Bad Guys Close In, All Is Lost, Dark Night of the Soul, Break Into
Three, Finale. **In plain terms:** Hollywood's shared shorthand. When a producer
says "where's your fun and games?", this is the map they mean. The B-Story exists
because theme can't be argued in the plot alone — you need a relationship running
beside it. **Why the engine includes it:** it is the most *production-shaped*
structure; when your adaptation's audience is an executive, this is the dialect.

### 3 · The Hero's Journey — the myth machine
*Joseph Campbell's monomyth (1949), distilled for writers by Christopher Vogler.*

Twelve stages from the Ordinary World through the Call, the Refusal, the Mentor, the
Threshold, Trials, the Ordeal, the Reward, the Road Back, the Resurrection, and the
Return with the Elixir. **In plain terms:** humans have told stories the same way
for millennia — leave home, be transformed, come back with something worth the
journey. Vogler's version maps those stages onto character roles (Hero, Mentor,
Threshold Guardian, Shadow...), which is why the engine also types your characters
on Vogler roles: structure and cast are the same pattern seen at two zoom levels.
**Why the engine includes it:** franchise architecture, quest stories, and anything
where the protagonist must be *changed* by the middle of the film.

### 4 · The Story Circle — change accounting
*Dan Harmon (Community, Rick and Morty). Eight steps.*

You (comfort) → need something → go to an unfamiliar place → adapt → get it →
pay the price → return → changed. **In plain terms:** a story is a circle because
the character who comes home is not the one who left — and the tool forces you to
prove the difference. Its greatest strength is brutality: if your protagonist could
return home unchanged, you don't have a story yet. **Why the engine includes it:**
television-shaped brains will recognize its rhythm instantly; it's the smallest
complete structure in the library and an excellent diagnostic.

### 5 · Kishōtenketsu — structure without a villain
*Classical Chinese and Japanese four-part form: ki (introduction), shō
(development), ten (twist), ketsu (conclusion).*

**In plain terms:** Western structures run on conflict — someone wants, something
blocks. Kishōtenketsu runs on *contrast*. The third act doesn't escalate; it *twists*,
reframing everything that came before so the ending reads as inevitable but
unpredicted. No antagonist required. **Why the engine includes it:** because half
the world's storytelling doesn't need a villain — slice-of-life, ensemble drama,
quiet films, many anime and game narratives. If your adaptation is being squeezed
into a fight it doesn't have, this is the escape hatch, and the type-fit chart will
show your story prefers it.

### 6 · The Seven-Point Structure — the two-turn skeleton
*Dan Wells, from the plotting system of the original Star Wars RPG.*

Hook, Plot Turn 1, Pinch 1, Midpoint, Pinch 2, Plot Turn 2, Resolution. **In plain
terms:** if you can only afford two hinges, put them at 25% and 75%: the first
introduces the conflict, the second moves the conflict to the hero's hands. The
pinched midpoints keep pressure applied between turns. Seven points is the minimum
that still bends. **Why the engine includes it:** outliners can hang a whole novel
on it; pantsers can retrofit it. It's the lightest structure that still survives
contact with a feature film.

### 7 · Truby's Seven Key Steps — the moral engine
*John Truby, The Anatomy of Story (22 steps total; the seven-key core).*

Weakness and need → desire → opponent → plan → battle → self-revelation → new
equilibrium. **In plain terms:** plot as pressure on a flaw. The hero's *moral*
weakness creates the need; the desire sets the goal; an opponent (not a villain —
someone competing for the same thing) forces a plan; the plan fails into a battle;
the battle breaks the hero open; the revelation is what the story was *about* all
along. **Why the engine includes it:** when a draft feels episodic — things happen,
but nothing *means* — Truby's chain locates the missing moral argument. Arc-typing in
the engine (positive, corruption, flat) is checked against this chain by the linter.

## The other tools

**The Story Conference** — `python -m narrative_engine conference --seed "your idea"`.
A choose-your-own-adventure pitch session: genre → skeleton → cast readings → world
→ beat-by-beat option cards, each grounded in theory (what it demands, what it
enables, where it's been used), ending in a validated beat sheet. *Pin up the beat
sheet* moves it to the room.

**Prose adapter** — `python -m narrative_engine prose report.json --adapter template|llm`.
Turns a beat sheet into scene prose. The template adapter is free and instant;
`--adapter llm` uses your configured provider.

**Scaffold** — `python -m narrative_engine scaffold --format film`. Format containers:
film, limited series (`--episodes N`), TV series, animation, video game. The game's
format stores branching causal graphs and validates branch convergence — every path
must rejoin.

**Desktop wizard** — `python gui.py`. A tkinter front end over the same pipeline.

**Polti's 36 Dramatic Situations** — `situations/`. The 19th-century attempt to list
every story that exists (supplication, deliverance, vengeance, fatal imprudence...),
stored as role-bindable templates. Genre packs (`thriller`, `romance`, `mystery`)
select the subsets each genre actually uses and set pacing and arc expectations.

**The linter (R1–R14)** — `core.py`. Chekhov tracking, arc-coupled beats, fractal
nesting (acts inside features inside series), causal-graph integrity, branch
convergence, format containers. Run as hard gates during generation, or as whispered
editorial notes inside the room.

## Configuration

| Env var | Default | Purpose |
|---|---|---|
| `NARRATIVE_ENGINE_LLM_URL` | OpenAI | OpenAI-compatible endpoint |
| `NARRATIVE_ENGINE_LLM_KEY` | — | API key |
| `NARRATIVE_ENGINE_LLM_MODEL` | auto-negotiated | model id |
| `NARRATIVE_ENGINE_ENRICH_MODEL` | same as above | cheaper model for per-scene enrichment |
| `NARRATIVE_ENGINE_LLM_PAUSE` | `1.0` | seconds between calls |
| `NARRATIVE_ENGINE_LLM_SLOW` | `0` | patient mode for tight rate limits |

## Troubleshooting

- **Rate limits (HTTP 429):** expected on free tiers. The engine parses the provider's
  wait hint, backs off, and retries. For very tight limits: `NARRATIVE_ENGINE_LLM_SLOW=1`.
- **Content filters (HTTP 400):** some providers refuse raw chapters with mature content.
  The engine halves and retries at temperature 0; if still refused, that chapter gets the
  keyword fallback and the report says so.
- **"Model not found" (404):** the engine probes fallback model ids automatically; set
  `NARRATIVE_ENGINE_LLM_MODEL` to one listed by your provider to skip probing.
- **Interrupted run:** resume with `python -m narrative_engine read mynovel.txt --out report.json --splits-in report.splits.json`.
- **No key at all:** add `--no-llm` for a fully deterministic run. Entity extraction is
  keyword-grade and labelled as such — the structure of the tool is still explorable.
- **Room tab stuck on the load screen after `load_into_room.py`:** hard refresh (Ctrl+F5).

## Project layout

```
narrative_engine/
├── core.py            # object model: fractal BeatGraph, arcs, archetypes, linter R1–R14
├── reader.py          # the Reader: semantic scene inventory + entity extraction
├── adaptation.py      # the cutting room: selection state + critical assessment
├── director.py        # the Story Conference (theory-guided option cards)
├── seed_analyzer.py   # LLM-first seed analysis with keyword fallback
├── generator.py       # slot-filling generation from typed variables
├── discourse.py       # analepsis/prolepsis/focalization; presentation order
├── pipeline.py        # CLI: read · room · conference · generate · prose · scaffold
├── webapp.py          # stdlib HTTP server for the Writers' Room
├── web/               # the pinboard UI (single-file, vanilla JS)
├── skeletons/         # 7 narrative structures as JSON (add your own)
├── situations/        # Polti's 36 Dramatic Situations
├── genre_packs/       # thriller / romance / mystery
├── formats/           # film / limited series / TV / animation / video game
└── adapters/          # prose surface: template + LLM (provider-agnostic)
gui.py                 # desktop wizard (tkinter)
load_into_room.py      # CLI → room bridge
examples/              # an original sample story ("The Brass Locket") + outputs
docs/                  # this README's images + research briefs + architecture notes
tests/                 # linter smoke tests
```

## Status & roadmap

Working today, verified end-to-end on full-length contemporary fiction: semantic
scene inventory, cutting-room assessment, theory browser, Need engine, type-fit.
Roadmap, in rough order: multi-provider fallback chains, session persistence for
cuts (the board forgets your In/Out marks on reload — coming first), split-screen
manuscript view, Fountain screenplay export, real-time collaboration.

## License

MIT — adapt your own work freely; adapt others' with their permission.

## Acknowledgments

Standing on: Aristotle's *Poetics* · Propp's *Morphology of the Folktale* ·
Campbell & Vogler · Field · Snyder · Truby · Dan Wells · Dan Harmon · Genette ·
Bakhtin · Polti. The engine implements none of them perfectly — it implements all
of them honestly, as swappable constraint packs, and lets your story vote.
