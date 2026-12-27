# Narrative Engine — Research Brief v0.1
## Landscape Analysis of Narrative Structure, Archetypes, Genres, Locations & Computational Approaches

> Purpose: comprehensive grounding for the Narrative Engine project before architecture.
> Scope: narrative structures (fractal), character archetypes & arcs, plot units, genre conventions,
> location/setting as narrative function, and the computational story-generation literature.
> Status: research synthesis for GitHub hosting. Not yet an architecture document — that follows.

---

## 1. Executive Summary

The narrative-structure landscape has two distinct layers that our engine must keep separate:

1. **The theory layer (narratology)** — what narratives *are*: story vs. discourse (Russian Formalists,
   Genette), event functions (Propp), time/focalization mechanics (Genette), space-time matrices (Bakhtin).
   This layer gives us the **vocabulary and algebra** of the engine.
2. **The craft layer (screenwriting/story structure)** — what narratives *should do*: three-act, Hero's
   Journey, Save the Cat, Kishōtenketsu, etc. These are **templates/constraints**, not laws. They disagree
   with each other in philosophy and must be modeled as swappable skeletons, not averaged together.

Key architectural conclusions:

- The engine's core should be a **fractal beat-graph** (a DAG of story-units that recurses from beat →
  scene → sequence → act → film). All major craft frameworks are themselves fractal; several sources
  explicitly note that acts and scenes share the same rising-action/climax/falling-action shape.
- **Archetypes are two orthogonal systems** — Vogler's 7 *narrative functions* and Pearson's 12
  *personality motivations* — plus Propp's 7 dramatis personae roles. Our character schema should support
  all three simultaneously, because they answer different questions (what the character does in the plot
  vs. what drives them).
- **Polti's 36 Dramatic Situations** are, structurally, the closest existing artifact to what our engine
  needs at the slot-filling level: each situation is defined by named character *roles* (suppliant,
  persecutor, power; criminal; avenger...) that can be bound to user-supplied characters. Combined with
  Propp's 31 functions, this gives us a validated library of plot units.
- **Locations are not decoration.** Bakhtin's *chronotope* (road, threshold, castle, meeting-room) shows
  that time-space configurations determine what kinds of events are possible. Locations should be typed
  by affordance and dramatic charge, not just named.
- The **computational literature** (TALE-SPIN → MEXICA → planning systems → LLM era) confirms our design:
  deterministic structure layer + generative surface layer. The 2026 EACL survey identifies exactly the
  problems our engine addresses (coherence, character consistency, plot controllability) and finds that
  *structured representations* are the key lever for control.
- **Genre = promise.** Each genre has structural conventions (romance: meet → attraction → conflict →
  reunion; mystery: investigation-revelation; heist: assembly → plan → complications → execution; horror:
  safe → violation → escalation). The engine should model genre as a constraint pack layered on the
  skeleton, not as a separate skeleton.

---

## 2. The Theory Layer: Narratology (the engine's algebra)

### 2.1 Story vs. Discourse — the master distinction
Russian Formalists (Šklovskij) split narrative into **fabula** (the chronological totality of events) and
**syuzhet** (the order in which the reader receives them). Todorov relabeled these *histoire* and
*discours*; Genette, *histoire* and *récit*. (EBSCO / Living Handbook of Narratology)

**Engine implication:** our beat-graph is the *fabula*; scene ordering, flashbacks, reveals, and POV are
*discourse* operations on top of it. Keeping them separate is what allows non-linear outputs (mysteries,
heist films) from the same skeleton.

### 2.2 Aristotle — the atomic concepts
From *Poetics*: plot as "organization of incidents"; **hamartia** (error/flaw), **anagnorisis**
(recognition), **peripeteia** (reversal). Aristotle argued for a *two-act* structure (complication /
dénouement) split by a peripeteia — the popular three-act attribution is a later misreading (Donatus →
Syd Field). (Wikipedia: Story structure; Arc Studio)

**Engine implication:** reversal and recognition are first-class beat types in our algebra, and the
"midpoint reversal" of modern frameworks is Aristotle's peripeteia recurring at a smaller scale.

### 2.3 Propp — Morphology of the Folktale (1928)
- **31 narrative functions** (e.g., absentation, interdiction, violation, reconnaissance, delivery,
  trickery, complicity, villainy/lack, mediation, counteraction, departure... wedding/punishment at the end).
- Functions are *sequential and constrained*: not every tale has all 31, but the order of those present is
  fixed (e.g., interdiction always precedes violation).
- **7 spheres of action** → dramatis personae: villain, donor (provider), helper, princess (sought-for
  person) & her father, dispatcher, hero, false hero.

**Engine implication:** this is the ur-example of a **formal grammar with role binding** — exactly the
mechanism our engine needs. Functions = beat types; spheres = character role slots. Propp's grammar has
already been used computationally (Gervás's CBR system generates plots by selecting functions and
binding author-supplied characters). (Kybartas & Bidarra survey)

### 2.4 Genette — Narrative Discourse (1972/1980)
Three domains, all machine-relevant:
- **Tense (time):** *Order* (anachrony: analepsis/flashback, prolepsis/flashforward; ab ovo vs. in medias
  res vs. in ultimas res points of attack); *Duration* (scene vs. summary vs. pause; stretch vs. ellipsis);
  *Frequency* (singulative, repetitive, iterative telling).
- **Mood (focalization):** zero (omniscient), internal (through a character — fixed / variable /
  multiple), external (behavior only, "The Killers").
- **Voice (narration):** homodiegetic (narrator in story) vs. heterodiegetic; overt vs. covert.

**Engine implication:** Genette gives us the discourse-level operations the engine can apply to any
fabula: "render this beat as analepsis", "focalize this scene through character X", "compress these three
beats into summary". These are the dials for genre and tone. (Jahn, Narratology 3.01)

### 2.5 Bakhtin — the Chronotope (time-space as narrative engine)
The **chronotope** is the inseparability of time and space in narrative: the *road* (encounters unfold
linearly), the *threshold* (decisive moments at boundaries), the *castle* (suspended time, condensed
history), the *meeting/salon*, the *parlour*, the *town*. "The chronotope is the place where the knots of
narrative are tied and untied." Changing chronotope changes what events are possible and how they feel.
(Cambridge Handbook; Living Handbook; Bakhtin, *The Dialogic Imagination*)

**Engine implication:** environments are typed by **chronotope class + affordances + pressure dynamics**:
- *Road* → journey structures, episodic encounters, pursuit logic
- *Threshold* (door, border, bridge, gate) → decision beats, crossings, guardian encounters
- *Enclosed interior* (castle, house, bunker) → compression, secrets, trapped escalation
- *Meeting-place* (salon, bar, boardroom) → alliance, negotiation, revelation beats
- *Labyrinth* → investigation, disorientation, tests

### 2.6 Cognitive narratology
Shift from "structure of the story" to "how humans make sense of stories" — narrative as a sense-making
instrument. Relevant to evaluation: an engine output is good when a human can compress it into a coherent
causal chain. (Wikipedia: Narratology)

---

## 3. The Craft Layer: Structural Frameworks (the engine's skeleton library)

All major frameworks are **fractal elaborations of the same unit**: state → disruption → rising
escalation → crisis/climax → resolution → new state. Sources note acts and scenes share the same
rising/climax/falling shape (September Fawkes).

### 3.1 The Western canon (conflict-driven)
| Framework | Granularity | Notes |
|---|---|---|
| Three-act (Field, 1979) | 3 acts, 2 plot points | Setup/Confrontation/Resolution; ~25/50/25. The substrate under all Western frameworks. |
| Freytag's Pyramid | 5 parts | Exposition/rising action/climax/falling action/dénouement; drama-origin. |
| Hero's Journey (Campbell 1949; Vogler 1992, 12 stages) | 12 stages + 7 archetypes | Ordinary World, Call, Refusal, Meeting the Mentor, Crossing the Threshold, Tests/Allies/Enemies, Approach, Ordeal, Reward, Road Back, Resurrection, Return with Elixir. Mythic, transformation-centric. |
| Save the Cat (Snyder) | 15 beats w/ % positions | Opening Image 1%, Theme Stated 5%, Catalyst 10%, Break into Two 25%, B-Story 30%, Fun & Games 30–55%, Midpoint 55%, Bad Guys Close In 55–75%, All Is Lost 75%, Dark Night 75–85%, Break into Three 85%, Finale, Final Image. The industry-dominant beat sheet. |
| Story Circle (Harmon) | 8 steps | You/Need/Go/Search/Find/Take/Return/Changed. Minimal monomyth; explicitly fractal (Harmon applies it to individual episodes and scenes). |
| Story Spine (Kenn Adams) | 7 steps | "Once upon a time... Every day... But one day... Because of that... And because of that... Until finally... Ever since then." Causal-chain formulation; used at Pixar. |
| Truby — Anatomy of Story | 22 steps | Character-web + moral argument driven; 7 key steps (weakness/need → desire → opponent → plan → battle → self-revelation → new equilibrium). |
| Story Grid (Coyne) | 5 commandments per scene + macro | Inciting incident, turning point, crisis, climax, resolution — *required in every scene*. Genre taxonomy by content (Action/Love/Performance/Society/Morality/Status/Worldview/Horror). |
| 7-Point Plot (Weiland) | 7 points | Hook → Plot Turn 1 → Pinch 1 → Midpoint → Pinch 2 → Plot Turn 2 → Resolution. |
| Snowflake (Ingermanson) | process, not skeleton | Progressive elaboration: 1 sentence → paragraph → page → scenes. Matches our planned pipeline shape. |
| Hurricane Model (Loreteller 2024) | 23 stages / 9 phases | Theme-driven synthesis (Stasis/Trigger/Quest/Surprise/Eye/Inflection/Darkness/Reversal/Resolution); maps plot + arc + theme simultaneously. Example of second-generation synthesis models. |

### 3.2 Non-Western and alternative structures
- **Kishōtenketsu** (起承転結; China → Korea → Japan → Vietnam): Ki (introduction) → Shō (development)
  → Ten (twist/turn) → Ketsu (reconciliation). Structure does not require conflict; the engine is
  *development + contrast*, with the major disruption deferred to ~75% (mirror image of the Western
  inciting incident at ~12%). Defined by **audience effect and pace** rather than plot events. Holds back
  a major element that recontextualizes everything before it (*Parasite*, *Your Name*, *Kiki's Delivery
  Service*; also the horror urban legend "The Licked Hand" and short-form yonkoma manga). (Wikipedia;
  Kim Yoon Mi analysis; multiple craft sources)
- **The Heroine's Journey** (Murdock 1990): reconciliation/interiority alternative to the conquest-coded
  monomyth.
- **Episodic / slice-of-life**: Ki/Shō-like development without a twist; requires the character-motivation
  engine (Pearson archetypes) rather than quest machinery.
- **Rashomon / multiperspective**: same fabula, multiple focalizations (Genette's multiple
  focalization) — a discourse operation on one beat-graph.

### 3.3 What the frameworks agree on (the invariants worth hard-coding)
1. A story is a change of state for a character/world (stasis → disruption → transformation).
2. Escalation: each unit raises stakes or reverses expectation relative to the previous.
3. Reversal (peripeteia) and recognition (anagnorisis) recur at every scale — fractal.
4. Setup/payoff symmetry (Chekhov): elements introduced early must transform or resolve late.
5. Midpoint: a false victory/defeat that raises stakes and reorients act two (present in nearly all
   Western frameworks; position varies in Kishōtenketsu-style structures).
6. Darkest-before-dawn: maximal pressure precedes final transformation.
7. Opening/final image mirroring (Save the Cat) = state-comparison proof of transformation.

---

## 4. Character Systems (the engine's cast schema)

### 4.1 Three orthogonal systems — keep them separate
| System | Source | Answers | Units |
|---|---|---|---|
| Narrative functions | Vogler (1992), from Campbell | What role does the character play in the plot? | Hero, Mentor, Threshold Guardian, Herald, Shapeshifter, Shadow, Trickster (+ Ally) |
| Personality motivations | Pearson (1991), *Awakening the Heroes Within* | What core drive animates the character? | Innocent, Orphan/Everyman, Hero, Caregiver, Explorer, Rebel/Outlaw, Lover, Creator, Jester, Sage, Magician, Ruler (grouped under 4 drives: stability/belonging/mastery/independence) |
| Dramatis personae roles | Propp (1928) | What function do they serve in the event grammar? | Villain, Donor, Helper, Princess-sought-for, Dispatcher, Hero, False Hero |

Important correction to common craft-lore: the "12 Jungian archetypes" are **Pearson's**, not Jung's.
Jung's own vocabulary was the collective unconscious with figures like the Self, Persona, Shadow,
Anima/Animus, Wise Old Man, Trickster — an open category he refused to enumerate. (AuthorFlows guide)

### 4.2 Engine rules derived from the literature
- Archetypes are **functions, not boxes**: one character may carry several functions (Hagrid = Herald +
  early Mentor); one function may be distributed across characters. The schema must allow
  `character.archetype_roles = [function × time-range]` mappings.
- Strong casts pair archetypes: Shadow should mirror Hero thematically (Voldemort/Harry share wand core,
  soul; Joker/Batman "we're the same"). Add a `mirror_of` relation to the Shadow schema.
- Supporting systems for richer arcs: **Karpman Drama Triangle** (victim/rescuer/persecutor and its
  empowerment inversion) and the **Enneagram** (9 types, each with a Lie and a growth arc) — both used in
  the Weiland tradition for arc design.

### 4.3 Character arc taxonomy (parallel track to plot)
Primary taxonomy (Weiland): **Positive Change** (overcomes a Lie, accepts a Truth), **Flat/Steadfast**
(possesses the Truth; story tests it; world/cast changes instead), **Negative Change** with three
sub-types: **Disillusionment** (accepts a painful Truth), **Fall** (fails to overcome the Lie), and
**Corruption** (abandons a Truth for a Lie). Alternate framings: ascending / descending / V-shaped /
transformational. (Weiland; multiple craft sources)

**Engine implication:** every major character gets an arc object:
```
arc = {
  type: positive | flat | disillusionment | fall | corruption,
  lie_believed: ..., truth: ...,
  want: ..., need: ...,           // external goal vs internal need
  checkpoints: [ {beat_ref, arc_state}, ... ],   // arc must move at validated story positions
  influence_pair: character_id   // the character whose arc interlocks with theirs
}
```
Flat arcs invert the cast dynamics: the Influence Character changes instead (Moana/Maui, Diana/Steve).
The validator must know this rule.

---

## 5. Plot-Unit Inventories (the engine's slot library)

### 5.1 Polti's 36 Dramatic Situations (1895) — the key artifact for slot-filling
Every situation is defined by **named character roles plus a conflict predicate**. Examples:
- **Supplication**: persecutor; suppliant; power (decision doubtful)
- **Crime pursued by vengeance**: criminal; avenger
- **The Enigma**: problem; interrogator; seeker
- **Obtaining**: solicitor vs. adversary-refusing, or arbitrator vs. opposing parties
- **Ambition**: ambitious person; thing coveted; adversary
- **Obstacles to love**: two lovers; obstacle
- **Rivalry of superior and inferior**: superior rival; inferior rival; object of rivalry

(List: Supplication, Deliverance, Crime Pursued by Vengeance, Vengeance for Kin upon Kin, Pursuit,
Disaster, Falling Prey to Cruelty/Misfortune, Revolt, Daring Enterprise, Abduction, The Enigma,
Obtaining, Enmity of Kin, Rivalry of Kin, Murderous Adultery, Madness, Fatal Imprudence, Involuntary
Crimes of Love, Slaying of Kin Unrecognized, Self-Sacrifice for an Ideal, Self-Sacrifice for Kin, All
Sacrificed for Passion, Necessity of Sacrificing Loved Ones, Rivalry of Superior vs Inferior, Adultery,
Crimes of Love, Discovery of Dishonor of a Loved One, Obstacles to Love, An Enemy Loved, Ambition,
Conflict with a God, Mistaken Jealousy, Erroneous Judgment, Remorse, Recovery of a Lost One, Loss of
Loved Ones.)

**Engine implication:** this is our **Situation template library**: each situation = a typed scene/sequence
unit with role slots bindable to user-supplied characters. Genre packs select situation subsets
(romance → situations 25–29; mystery → 11, 33; revenge thriller → 3, 4, 5; heist → 9, 12...).

### 5.2 Propp's 31 functions — the sequence-constrained beat library
Functions are ordered and conditional (interdiction → violation; lack → mediation → counteraction).
Ideal as mid-level (sequence/act) units: the engine can instantiate a Propp sequence and fill roles from
the cast. Already validated computationally by Gervás's CBR plot generator and subsequent systems.

### 5.3 Micro-units (beats)
- Scene-level 5 commandments (Story Grid): inciting incident → turning point → crisis (best bad choice /
  irreconcilable goods) → climax (choice) → resolution.
- Scene/sequel pattern (Swain): action scene → reaction scene (emotion/thought/decision) — pacing valve.
- Harmon's circle at scene scale: a single scene can be You→Need→Go→...→Changed.

---

## 6. Genre as Constraint Packs

Genres are **promises to the audience**; each carries structural conventions that modify the skeleton.
Source: genre-structure guides (Creator's Hearth; Gointothestory story types; Story Grid genres).

| Genre | Structural signature | Key situations / beats | Arc expectations |
|---|---|---|---|
| Romance | Meet → attraction → barrier/conflict → crisis of trust → reunion/sacrifice | Polti 25–29; B-story occupies A-plot weight | Two interlocking arcs; both must transform |
| Mystery/Whodunit | Crime → investigation loop (clue/red herring) → revelation → confrontation | Enigma, Erroneous Judgment; fabula≠syuzhet (Genette order ops) | Detective often flat-arc; culprit negative arc |
| Thriller | Action hook; escalating threat; ticking clock; final confrontation | Pursuit, Disaster; midpoint as reversal | Hero positive arc under pressure |
| Horror | Safe world → violation → escalation → confrontation (survive/purged) | Falling Prey to Cruelty; Disaster | Often flat/negative arc; theme = survival or corruption |
| Heist | Assembly → planning scene → plan stated (to be broken) → complications → execution (usually silent centerpiece) → fallout/success | Daring Enterprise, Obtaining; ensemble slot-binding | Team arcs; leader arc; trust dynamics |
| Action/Adventure | Quest chain; set-pieces as peaks; macguffin | Daring Enterprise, Abduction | Hero positive/transformational |
| Comedy | Rule-based world → escalation of absurdity → crash → restitution (often marriage) | Trickster/Threshold guardian loops; reversal beats | Exaggerated flat arcs; fool-sage inversions |
| Tragedy | Rise → fatal flaw activation → peripeteia → anagnorisis too late → catastrophe | Ambition, Fatal Imprudence, All Sacrificed for Passion | Negative arc (fall/corruption) |
| Coming-of-age | Ordinary world → test of values → loss of innocence → integration | Kin-conflict situations; heroine's journey variant | Positive/disillusionment arc |
| Science fiction | World-as-argument: premise → extrapolation → consequence | Any; Situation choice subordinate to theme | Theme-driven arcs |

**Note (Story Grid tradition):** genre operates on at least two axes — *content genre* (what the promise
is) and *structure* (how it's delivered). Our engine should treat genre as (a) a situation-subset filter,
(b) a beat-timing modifier, (c) an arc-expectation pack, and (d) a tone register.

---

## 7. Locations & Environments as Typed Narrative Objects

Sources: Bakhtin chronotope; computational-narrative survey (plot vs. space automation); game narrative
design practice.

Location schema should capture:
1. **Chronotope class** (road / threshold / enclosure / meeting-place / labyrinth / frontier / home).
2. **Affordances** — what actions the location permits/provokes (a ballroom affords alliance & revelation;
   a mountain pass affords ambush and pursuit; a vault affords heist centerpiece).
3. **Pressure dynamics** — does the location escalate (collapsing building), contain (locked room),
   or expose (open plain)?
4. **Secret/liminality** — locations as information devices: who can see whom (Bakhtin's salon; the
   threshold where knots are tied/untied).
5. **Emotional register** — ordinary-world vs. special-world anchor (Hero's Journey needs both;
   the engine must guarantee the Ordinary World anchor exists somewhere in the environment set).

The Kybartas & Bidarra survey notes that computational narrative has historically automated *plot* but
not *space* — treating locations as typed, constraint-bearing objects is an underexploited design space
we can occupy.

---

## 8. Computational Story Generation — the prior-art map

### 8.1 Pre-LLM era (selected)
- **TALE-SPIN** (Meehan 1977): character-goal-driven micro-stories; produced incoherence when goals
  conflicted — lesson: *character goals alone don't guarantee plot coherence; structure must constrain.*
- **MEXICA** (Pérez y Pérez & Sharples 2001): cognitive account of creative writing; engagement/rereading
  metrics to evaluate generated plots.
- **Façade** (Mateas & Stern 2003): interactive drama integrating plot + character + NLU; beat goals
  within a dramatic arc — direct ancestor of our "validate generated text against assigned beat" design.
- **Planning-based systems** (Young, Riedl et al.): narrative as plan; intentional suspense/surprise
  models (Bae & Young: flashback/foreshadowing for surprise arousal; O'Neill & Riedl: Dramatis suspense
  model).
- **Case-based reasoning with Propp** (Gervás et al. 2004+): declare which functions must appear + supply
  characters/roles → system adapts similar plots. *Closest historical match to our engine concept.*
- **Gervás (2009)** survey; **Kybartas & Bidarra (2016)** survey: formalizes *degrees of automation* of
  plot and space as two orthogonal axes; calls for a standard narrative model.

### 8.2 LLM era (2022–2026)
- 2026 EACL survey (57 papers): LLMs enable multi-thousand-word generation, but **coherence, character
  consistency, storyline diversity, and plot controllability remain the open challenges** — and recommends
  structured representations as the control lever.
- **Dynamic hierarchical outlining with memory** (2025): long-form generation via dynamic outline
  refinement — mirrors our fractal pipeline (skeleton → act outline → scene list → prose).
- **Multi-agent collaboration** (CollabStory; Smallville-style character agents): multiple LLM agents
  writing segments/playing characters yields more human-level stories; also raises authorship/ethics
  questions to note in repo docs.
- **Human-in-the-loop platforms** (STORIUM): collaborative constraints during generation — our validation
  pass is the deterministic version of this.
- **Character simulation via narrative planning** (StoryVerse); **emotion-action coherence models**
  (MLD-EA): classify each action's emotion to detect and repair logical/emotional breaks — directly
  relevant to our validation layer.

### 8.3 Design pattern that survives all eras
**Deterministic structure layer (grammar/template/constraint engine) + generative surface layer (LLM or
template prose) + validation loop.** Every successful system either had this shape or suffered from its
absence (TALE-SPIN's incoherence, early neural models' plotlessness).

---

## 9. Gap Analysis — what the literature does NOT give us (our contribution space)

1. **A unified, executable object model** spanning beat→scene→sequence→act→film with role binding,
   arc checkpoints, setup/payoff tracking, and discourse operations. Craft books describe; narratology
   analyzes; nobody ships a composable, fractal, genre-parameterized engine as open source.
2. **Cross-framework synthesis**: existing tools implement one skeleton (Save the Cat beat sheets, Hero's
   Journey apps). A swappable skeleton library with a shared fractal unit is missing.
3. **Location/space typing** in generation (noted gap in Kybartas & Bidarra, still open in the LLM era).
4. **Arc-skeleton coupling validation**: rules like "midpoint must force an arc delta", "flat-arc
   protagonist implies the influence character changes", "Shadow must mirror Hero theme" are known in
   craft literature but never encoded as a linter.
5. **Non-Western skeleton parity**: Kishōtenketsu is described but almost never implemented; our template
   library should treat it as a first-class citizen, not a curiosity.

---

## 10. Sourced Reading List (core)

**Theory:** Aristotle, *Poetics* · Propp, *Morphology of the Folktale* (1928) · Genette, *Narrative
Discourse* (1972/1980) · Bakhtin, "Forms of Time and of the Chronotope in the Novel" (1937–, in *The
Dialogic Imagination*) · Barthes, "Introduction to the Structural Analysis of Narratives" (1966) ·
Rimmon-Kenan, *Narrative Fiction* (1983) · Jahn, *Narratology 3.01* (living handbook)

**Craft:** Campbell, *The Hero with a Thousand Faces* (1949) · Vogler, *The Writer's Journey* (1992) ·
Field, *Screenplay* (1979) · McKee, *Story* (1997) · Snyder, *Save the Cat* (2005) · Truby, *The Anatomy
of Story* (2007) · Coyne, *The Story Grid* (2015) · Weiland, *Creating Character Arcs* (2016) & *Structuring
Your Novel* · Yorke, *Into the Woods* (2013) · Polti, *The Thirty-Six Dramatic Situations* (1895) ·
Pearson, *Awakening the Heroes Within* (1991) · Mark & Pearson, *The Hero and the Outlaw* (2001) ·
Murdock, *The Heroine's Journey* (1990)

**Computational:** Meehan 1977 (TALE-SPIN) · Pérez y Pérez & Sharples 2001 (MEXICA) · Mateas & Stern 2003
(Façade) · Gervás 2009; Kybartas & Bidarra 2016 (surveys) · Riedl & Young (planning-based narrative) ·
Wang et al. 2025 (dynamic hierarchical outlining) · EACL 2026, *Text-to-Text Automatic Story Generation:
A Survey* (57 papers) · *A Survey on LLMs for Story Generation* (multi-agent, human-in-the-loop,
structured-representation findings)
