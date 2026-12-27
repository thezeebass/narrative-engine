# Narrative Engine — Architecture v0.2
## Object Model · Skeleton Library · Pipeline · Validation Linter

> Foundation document for the GitHub repo. Builds on `narrative_engine_research_brief.md` (v0.1).
> Status: specification + reference implementation (`core.py`) in this commit.

---

## 1. Design Principles

| # | Principle | Consequence |
|---|---|---|
| P1 | **Fractality** — one unit type recurses beat → scene → sequence → act → film | Single `BeatUnit` schema at every scale; composition is recursion, not special-casing |
| P2 | **Fabula ≠ discourse** — events vs. their telling are separate layers | Non-linear outputs (mystery, Rashomon) are discourse operations on one beat-graph |
| P3 | **Skeletons are swappable constraint packs** — never averaged | A story selects one skeleton (or a declared blend); conflicting philosophies stay intact |
| P4 | **Characters typed on three orthogonal systems** | Vogler (plot function), Pearson (motivation), Propp (event-grammar role) coexist, time-ranged |
| P5 | **Arcs are first-class parallel tracks** with validated checkpoints | Arc movement is a *requirement* of specific beat slots, validated like plot logic |
| P6 | **Locations are constraint-bearing objects** | Chronotope class + affordances + pressure dynamics determine what beats a location can host |
| P7 | **Deterministic structure, generative surface, validated output** | Engine builds skeleton; LLM (or human) fills prose; linter verifies the prose hit its beat |
| P8 | **Extensibility by data** | New skeletons, situations, genre packs are declarative data loaded at runtime — never code forks |

---

## 2. System Overview

```
STORY INPUT (variables)                SKELETON LIBRARY        SITUATION LIBRARY      GENRE PACKS
├─ characters  [typed]                 ├─ three_act.v0         ├─ polti.36 (subset)   ├─ promise
├─ props       [setup/payoff]          ├─ save_the_cat.v0      ├─ propp.31            ├─ situation filter
├─ environments[chronotyped]           ├─ hero_journey.v0      └─ custom             ├─ timing modifiers
├─ genre, tone, stakes                 ├─ story_circle.v0                            ├─ arc expectations
└─ skeleton_id (+ blend weights)       ├─ kishotenketsu.v0                           └─ tone register
                                       └─ ...
        │                                    │                    │                    │
        ▼                                    ▼                    ▼                    ▼
   [STAGE 0] NORMALIZE ──► [STAGE 1] SELECT SKELETON ──► [STAGE 2] SLOT-FILL (roles, situations)
        │
        ▼
   [STAGE 3] BUILD FRACTAL BEAT-GRAPH (DAG of BeatUnits, causal edges, arc deltas)
        │
        ▼
   [STAGE 4] THREAD ARCS (bind checkpoints; validate arc↔skeleton coupling)
        │
        ▼
   [STAGE 5] DISCOURSE LAYER (ordering, analepsis/prolepsis, focalization, duration ops)
        │
        ▼
   [STAGE 6] VALIDATION LINTER (R1–R12) ──► pass? ──► [STAGE 7] SURFACE GENERATION (LLM adapter)
        │ fail                                     │
        ▼                                        ▼
   repair loop (targeted)              OUTPUT: beat sheet → scene list → per-scene breakdown → prose
```

---

## 3. Core Object Model

### 3.1 The Fractal Unit (`BeatUnit`)

The only structural node. Every story object — a beat, a scene, an act, a whole film — is a `BeatUnit`
at a different `Scale`. The film is a `FILM`-scale unit whose children are `ACT`s, whose children are
`SEQUENCE`s, whose children are `SCENE`s, whose children are `BEAT`s.

```json
{
  "id": "act1",
  "scale": "ACT",                       // FILM | ACT | SEQUENCE | SCENE | BEAT
  "beat_type": "ESCALATION",            // see BeatType vocabulary (§3.1.1)
  "summary": "one-line statement of what changes",
  "window": [0.0, 0.33],                // normalized position within parent
  "children": ["seq1a", "seq1b"],       // ids, one scale down
  "causal_in": ["beat_inciting"],       // DAG edges: what must be true before this fires
  "causal_out": ["beat_midpoint"],
  "situation": "polti.pursuit",         // optional: bound SituationTemplate
  "roles_bound": {"avenger": "char_mara", "criminal": "char_dane"},
  "location": "env_dockyard",           // optional: where it plays
  "arc_deltas": [                       // REQUIRED arc movements expressed here
    {"character": "char_mara", "from": "hesitant", "to": "committed"}
  ],
  "discourse": {                        // how to tell it (Stage 5 may rewrite)
    "order": "linear",                  // linear | analepsis | prolepsis
    "focalization": "char_mara",        // whose eyes
    "duration": "scene",                // scene | summary | ellipsis | pause
    "frequency": "singulative"
  },
  "setup": ["prop_locket"],             // elements planted here…
  "payoff": [],                         // …and resolved here
  "conflict": {                         // required at SCENE scale and below
    "predicate": "must choose between X and Y",
    "stakes": "what is lost either way",
    "choice": null                      // filled at generation time
  }
}
```

**Fractal invariant (structural):** every unit except `BEAT` must contain ≥1 child; a child is exactly
one scale below its parent; every leaf unit is `BEAT`-scale. (Linter R5.)

**Semantic invariant:** every unit encodes a *change of state* — stasis → disruption → escalation →
reversal → crisis → resolution → new state. A unit that changes nothing fails validation (R9).

#### 3.1.1 BeatType vocabulary (extensible)
`STASIS, SETUP, INCITING, ESCALATION, COMPLICATION, MIDPOINT, REVERSAL, CRISIS, CLIMAX, RESOLUTION,
PAYOFF, B_STORY, FUN_GAMES, DARK_NIGHT, TWIST (Ten), DEVELOPMENT (Shō), RECONCILIATION (Ketsu),
THRESHOLD, ORDEAL, RETURN, ELIXIR`

### 3.2 Character

Three orthogonal typing systems, all **time-ranged** (a character can be Herald in act 1 and Mentor in
act 3; one function can be split across characters):

```json
{
  "id": "char_mara",
  "name": "Mara Voss",
  "vogler":  [{"role": "HERO", "from": "0%", "to": "100%"}],
  "pearson": ["REBEL", "EXPLORER"],           // motivations (drives: mastery + independence)
  "propp":   [{"role": "HERO", "from": "departure", "to": "wedding"}],
  "mirror_of": "char_dane",                   // Shadow↔Hero thematic mirror
  "arc": { ... }                              // see §3.3
}
```

**Schema rules:** Vogler roles answer *what they do in the plot*; Pearson *what drives them*; Propp
*what event-grammar slots they fill*. `mirror_of` is mandatory when a character holds `SHADOW` (R8).

### 3.3 Arc

```json
{
  "type": "POSITIVE",              // POSITIVE | FLAT | DISILLUSIONMENT | FALL | CORRUPTION
  "want": "what the character pursues externally",
  "need": "what the story argues they actually need",
  "lie": "the misbelief they hold (or the world holds, for FLAT)",
  "truth": "the thematic counterweight",
  "checkpoints": [
    {"beat": "beat_inciting", "state": "lie_intact"},
    {"beat": "beat_midpoint", "state": "lie_shaken"},
    {"beat": "beat_climax",   "state": "lie_rejected"}
  ],
  "influence": "char_dane"        // the interlocking arc partner (FLAT: they change instead)
}
```

**Checkpoint law:** arc states must be *monotonic per type* — POSITIVE moves lie_intact → shaken →
rejected; FALL moves intact → reinforced → triumphant-lie; FLAT holds truth while the *influence*
character moves (R4, R10).

### 3.4 Environment (chronotope-typed)

```json
{
  "id": "env_dockyard",
  "name": "Kestrel Dockyard",
  "chronotope": "ENCLOSURE",      // ROAD | THRESHOLD | ENCLOSURE | MEETING | LABYRINTH | FRONTIER | HOME
  "affordances": ["concealment", "verticality", "restricted_access"],
  "pressure": "ESCALATING",       // CONTAINED | ESCALATING | EXPOSED | COLLAPSING
  "secrecy": "high",              // who-can-see-whom information topology
  "register": "special_world"     // ordinary_world | special_world (HJ requires both to exist, R7)
}
```

Rules: a beat's `conflict.predicate` must be satisfiable by its location's affordances (R11). Escalating/
collapsing pressures are reserved for act 2→3 territory unless the genre pack overrides.

### 3.5 Prop

```json
{
  "id": "prop_locket",
  "name": "The brass locket",
  "planted_at": "beat_setup_2",   // required if charge > LOW
  "payoff_at": "beat_climax",
  "charge": "HIGH",               // LOW | MEDIUM | HIGH (Chekhov weight)
  "transformation": "physical"    // none | physical | symbolic | ironic
}
```

Rule: `charge ≥ MEDIUM` ⇒ `planted_at` and `payoff_at` both set, and `payoff_at` position >
`planted_at` position (R1). Ironic transformations (the gun jams) satisfy payoff with subverted
expectation — recorded, not penalized.

### 3.6 SituationTemplate (Polti library)

```json
{
  "id": "polti.pursuit",
  "name": "Pursuit",
  "roles": {"punishment": "...", "fugitive": "..."},
  "predicate": "fugitive evades or is captured by punishment",
  "default_scale": "SEQUENCE",
  "genre_tags": ["thriller", "action", "horror"],
  "arc_pressure": "raises stakes; tests commitment"
}
```

Binding rule: every role slot must be filled by a cast member *whose current Vogler/Propp roles are
compatible* (e.g., Polti `fugitive` binds naturally to Vogler HERO; `punishment` to SHADOW or
Threshold Guardian). Compatibility matrix is genre-pack data (Stage 2).

### 3.7 StoryInput

Characters, props, environments, plus **story dials**: `genre` (pack id), `tone`, `stakes`,
`skeleton_id` or `blend: {skeleton_id: weight}` (blend = declared overlay, applied by priority rules in
Stage 1 — never silent averaging, per P3), `nonlinear: bool`, `language/locale`.

### 3.8 BeatGraph semantics

Nodes = BeatUnits; causal edges = partial order ("must occur after"). The graph must be acyclic (R6) and
weakly connected. Timing `window`s are constraints on linearization, not on causal order — a prolepsis
beat can be *told* early but must be *caused* late. Discourse operations (Stage 5) permute presentation,
never causality (P2).

---

## 4. Skeleton Library

### 4.1 Skeleton definition format (data, per P8)

```json
{
  "id": "three_act.v0",
  "name": "Three-Act (Field)",
  "origin": "Field 1979; Aristotelian substrate",
  "philosophy": "conflict-driven, reversal-centred",
  "scales": ["FILM", "ACT", "SEQUENCE", "SCENE", "BEAT"],
  "slots": [
    {"beat_type": "STASIS",    "window": [0.00, 0.10], "required_arc_delta": false},
    {"beat_type": "INCITING",  "window": [0.08, 0.15], "required_arc_delta": true,
     "arc_coupling": "protagonist arc enters motion"},
    {"beat_type": "ESCALATION","window": [0.15, 0.45], "repeat": true},
    {"beat_type": "MIDPOINT",  "window": [0.45, 0.55], "required_arc_delta": true,
     "arc_coupling": "arc reverses or deepens (false victory/defeat)"},
    {"beat_type": "CRISIS",    "window": [0.70, 0.80], "required_arc_delta": true},
    {"beat_type": "CLIMAX",    "window": [0.80, 0.95], "required_arc_delta": true,
     "arc_coupling": "lie accepted or rejected — decides ending polarity"},
    {"beat_type": "RESOLUTION","window": [0.90, 1.00]}
  ],
  "invariants": ["midpoint_must_reverse", "darkest_before_dawn",
                 "opening_final_image_mirror_optional"]
}
```

**Slot fields:** `beat_type`, `window` (normalized), `required_arc_delta`, `arc_coupling` (which arc
movement this slot *forces*), `repeat`, `min_children`, `situation_hints` (genre-filtered).

### 4.2 Launch skeletons (v0.2)

| id | Scale feel | Notes |
|---|---|---|
| `three_act.v0` | 3 acts | Substrate; default |
| `hero_journey.v0` | 12 stages → mapped to 3 acts / 5 seqs | Ordinary/special world duality enforced (R7) |
| `save_the_cat.v0` | 15 beats with % positions | Industry-standard; opening/final image mirror |
| `story_circle.v0` | 8 steps | Minimal; explicitly fractal-friendly |
| `kishotenketsu.v0` | 4 acts (Ki/Shō/Ten/Ketsu) | First-class non-Western; no-conflict structures legal; twist at ~0.72–0.78 |
| `truby_7key.v0` | 7 steps + character web | Moral-argument driven; opponent slot mandatory |
| `seven_point.v0` | 7 points + pinches | Lightweight alternative |

**Blending rule:** a `blend` declares a primary skeleton and at most one overlay skeleton; overlay slots
may *add* beats but never move or delete primary slots. Log every overlay application.

### 4.3 Worked skeleton: `kishotenketsu.v0`

```
ACT 1 起 KI   [0.00–0.25] STASIS → characters, world, relationships introduced
              → arc delta: none required (stasis is the baseline the twist will recontextualize)
ACT 2 承 SHŌ  [0.25–0.55] DEVELOPMENT → deepening, no major disruption; tone-setting incidents
              → arc delta: optional, must NOT resolve want/need tension
ACT 3 転 TEN  [0.72–0.82] TWIST → withheld element revealed; recontextualizes Acts 1–2
              → arc delta: REQUIRED (world-model break)
ACT 4 結 KETSU[0.82–1.00] RECONCILIATION → new equilibrium integrating the twist
              → arc delta: REQUIRED (acceptance or refusal of new model)
invariants: ["no_early_disruption", "twist_recontextualizes_prior_acts",
             "reconciliation_not_conquest"]
```

Note the structural mirror with Western skeletons: the West spends its disruption budget at ~10% and its
recognition at the end; Kishōtenketsu hoards it for ~75%. Same algebra, different allocation — proof the
engine's slot/window model generalizes.

---

### 4.4 Format Layer — expansion & contraction (§4.4)

Formats are data packs in `formats/*.json` that place the story unit (FILM scale = feature/episode/
campaign) inside containers and define instantiation policy:

| Format | Containers | Episodes | Branching | Notes |
|---|---|---|---|---|
| `film` | — | 1 | no | skeleton at feature scope |
| `limited_series` | SEASON | 4–10 | no | each episode = mini-film; season thread via arc checkpoints at episode climaxes |
| `tv_series` | SERIES > SEASON | 6–24 | no | pilot uses full skeleton; episodes use story_circle (episode engine); serial + episodic threads |
| `animation` | inherits base (film/series) | — | no | modifiers: runtime band, segment-friendly set-pieces |
| `video_game` | — | 1 | **yes** | branching causal graph: choice nodes (`branch_group`) must declare `converges_to` and reach it (R14); missions are THRESHOLD beats |

Key mechanism: **series formats recurse the fractal unit** — the episode is a FILM-scale unit with its
own skeleton instance; `expand_format()` (Stage 3a) builds containers, instantiates per-episode slot
scaffolds, and distributes the protagonist's arc checkpoints across episode climaxes
(`_SEASON_STATES` per ArcType). Slot windows are evaluated **episode-relative** (`BeatGraph.unit_pos`),
so the same skeleton works identically at feature and episode scope. Scaffolds are `auto=True`:
they must respect windows (R12) but arc-coupling rules (R2/R3) bind only after Stage 4 assigns deltas.

CLI: `python -m narrative_engine scaffold --format limited_series --episodes 6 [--out scaffold.md]`.
GUI: `python gui.py` — question-driven wizard (format -> genre/skeleton -> tone -> characters ->
environments -> props) with scaffold expansion, beat-sheet rendering, and JSON/MD export.

## 5. Genre Packs (initial set)

Each pack: `promise`, `situation_filter` (subset of Polti/Propp), `timing_modifiers` (window
adjustments), `arc_expectations`, `tone_register`, `forbidden_moves`.

| Pack | Promise | Situation filter (Polti) | Signature modifiers |
|---|---|---|---|
| `romance` | "will they?" | 25 Obstacles, 26 Enemy Loved, 27 Ambition, 28 Conflict-with-God(no), 29 Mistaken Jealousy, 30 Erroneous Judgment | B-story promoted to co-A-plot; two interlocking arcs mandatory |
| `mystery` | "whodunit, fairly" | 11 Enigma, 33 Erroneous Judgment, 17/18/19 kin-crime | `nonlinear` defaults on (clue analepsis); detective arc FLAT-legal |
| `thriller` | "outrun it" | 5 Pursuit, 6 Disaster, 3 Vengeance | clock props auto-HIGH charge; midpoint must be reversal |
| `horror` | "survive or be consumed" | 8 Falling Prey, 6 Disaster, 15 Madness | ENCLOSURE/COLLAPSING pressures preferred; negative arcs legal endings |
| `heist` | "watch the plan fail beautifully" | 9 Daring Enterprise, 12 Obtaining | plan-stated-then-broken invariant; ensemble binding; silent centerpiece scene |
| `tragedy` | "watch them fall" | 27 Ambition, 22 Fatal Imprudence, 35 Loss of Loved Ones | CLIMAX arc_coupling forced to FALL/CORRUPTION |

---

## 6. Discourse Layer (Stage 5 operations)

| Op | Genette anchor | Engine effect |
|---|---|---|
| `analepsis(beat, anchor)` | flashback | retell prior beat at a later story position; fill/reveal |
| `prolepsis(beat, anchor)` | flashforward | promise a future beat early (thriller signature) |
| `focalize(scene, char)` | internal focalization | rewrite scene POV; Rashomon = multiple focalizations of one scene node |
| `compress(beats, mode)` | duration: summary/ellipsis | collapse connective tissue |
| `stretch(beat)` | duration: scene/pause | slow-time for set-pieces |
| `repeat(beat, n)` | frequency: repetitive | ritual/obsession scenes |

Constraint: discourse ops reorder/retell but never alter causal edges (R6 post-condition check).

---

## 7. Pipeline Responsibilities

| Stage | In → Out | Key logic |
|---|---|---|
| 0 Normalize | raw variables → typed objects | defaults, charge assignment, chronotope inference from description |
| 1 Select skeleton | StoryInput → skeleton instance(+overlay log) | blend rules; genre window modifiers applied |
| 2 Slot-fill | skeleton + cast/env/props → bound slots | Polti binding w/ role compatibility; env hosts chosen by affordance match |
| 3 Build graph | bound slots → BeatGraph DAG | fractal instantiation (scale recursion); causal edges; SETUP/PAYOFF pairing |
| 4 Thread arcs | graph + arcs → checkpoint-bound graph | assign arc_deltas to required slots; interlock partner arcs |
| 5 Discourse | linear graph → presentation order | nonlinear dials, focalization, duration |
| 6 Lint | graph+arcs+props → Issue[] | rules R1–R12; severities BLOCKER/MAJOR/MINOR |
| 7 Surface | validated graph → text | LLM adapter contract (§9); per-beat prompt w/ beat spec; output must name its beat_id |
| 8 Verify (optional) | prose → re-lint | NLI-style check that generated scene contains its beat's required elements; repair loop |

---

## 8. Validation Linter (R1–R12)

| Rule | Severity | Statement | Source discipline |
|---|---|---|---|
| R1 Chekhov | MAJOR | charge≥MEDIUM props have planted_at < payoff_at, both set | craft (Chekhov; setup/payoff) |
| R2 Midpoint arc | BLOCKER | MIDPOINT slot carries required arc delta on protagonist | all Western frameworks |
| R3 Climax arc polarity | BLOCKER | CLIMAX arc_coupling matches arc.type ending state | Weiland arc taxonomy |
| R4 Flat-arc inversion | MAJOR | FLAT protagonist ⇒ influence character has ≥1 delta in act 2–3 | Weiland; Moana/Maui rule |
| R5 Fractal nesting | BLOCKER | child scale = parent−1; ≥1 child per non-BEAT unit; leaves are BEAT | P1 invariant |
| R6 Acyclic & connected | BLOCKER | causal DAG, weakly connected | graph semantics |
| R7 Ordinary/special world | MAJOR | HJ skeleton ⇒ ≥1 HOME + ≥1 non-HOME env bound | Hero's Journey |
| R8 Shadow mirror | MAJOR | SHADOW role ⇒ mirror_of set and thematically linked | Vogler |
| R9 Change-of-state | MAJOR | every unit's summary encodes a state change | Aristotle; fractal invariant |
| R10 Arc monotonicity | BLOCKER | checkpoint states monotonic per arc.type | §3.3 law |
| R11 Location affordance | MAJOR | scene conflict predicate satisfiable by host env affordances | P6; Bakhtin |
| R12 Window compliance | MAJOR | every slot beat's position within its window (unit-relative, §4.4) | §4.1 |
| R13 Format containers | BLOCKER/MAJOR | episode count within format bounds; container chain matches format; root scale matches | §4.4 |
| R14 Branch convergence | BLOCKER | branching nodes declare `converges_to` and reach it in the causal DAG | §4.4 |

Repair strategy: BLOCKERs are auto-repairable by targeted re-slotting (Stage 2 rerun with constraint
notes); MAJORs surface to the user as design warnings; MINORs are advisory.

---

## 9. Surface Generation Adapter (contract)

```
generate_beat(beat_spec: BeatUnit, context: {cast, env, prior_summaries, tone}) -> {
    "beat_id": ...,           // must echo input beat_id (verification anchor)
    "prose": ...,             // scene/beat text
    "elements": [ ... ],      // named entities & claimed beat_type expression (for R-stage-8 check)
    "dialogue_chars": [...]
}
```

Two shipped adapters: `llm_adapter` (provider-agnostic; system prompt built from beat_spec JSON) and
`template_adapter` (deterministic mad-libs surface for testing the structure layer with zero API cost).
Default in v0.2: `template_adapter`.

---

## 10. Repo Layout

```
narrative-engine/
├── README.md                     # pitch, quickstart, design principles
├── docs/
│   ├── research_brief.md         # v0.1 landscape analysis
│   └── ARCHITECTURE.md           # this document
├── narrative_engine/
│   ├── core.py                   # object model + BeatGraph + linter (reference impl)
│   ├── skeletons/                # *.json skeleton definitions (§4)
│   ├── situations/               # polti/*.json, propp/*.json
│   ├── genre_packs/              # *.json packs (§5)
│   ├── pipeline.py               # stages 0–8 orchestration
│   └── adapters/                 # template_adapter.py, llm_adapter.py
├── examples/                     # worked StoryInputs + outputs
└── tests/                        # per-rule linter tests; golden graph fixtures
```

## 11. Roadmap

- **M0 (done):** research brief + architecture + `core.py` object model, 2 skeletons, 12-rule linter + negative-control tests, demo
- **M1 (done):** full skeleton library (7), Polti-36 situation pack, 3 genre packs, beat-sheet CLI, format layer (5 formats, expansion/contraction, R13/R14), tkinter wizard GUI, scaffold CLI
- **M2:** arc threading engine (checkpoint assignment + interlock), discourse layer, full R1–R12
- **M3 (done):** discourse layer (Stage 5: focalization, analepsis/prolepsis with anchors, presentation order, genre auto-discourse, Rashomon register), prose adapters (template + provider-agnostic LLM via stdlib urllib), Stage 7 render_prose + Stage 8 verification loop, `prose` CLI, GUI prose generation
- **M4:** blend/overlay system, full Rashomon rendering, fountain export, web UI
- **M4:** blend/overlay system, Rashomon multi-focalization mode, web UI
