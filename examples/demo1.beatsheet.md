# The Brass Locket — Beat Sheet

- **skeleton:** three_act.v0 (Three-Act (Field)) | **genre:** thriller | **tone:** grounded neo-noir | **stakes:** her brother's name vs. her life
- **shape:** 3 acts / 5 scenes / 5 beats

## Validation

✅ PASS — 0 issues (linter R1–R12)

## Dramatis Personae

### Mara Voss (`char_mara`)
- **Vogler:** HERO · **Pearson:** REBEL, EXPLORER
- **Arc (POSITIVE):** want: *clear her brother's name* — need: *accept help; she cannot act alone*
  - lie: “trust no one; alone means safe” → truth: “trust is a weapon too”
  - checkpoints: `bt_a1` (lie_intact) → `bt_b1` (lie_shaken) → `beat_lock2` (truth_accepted)

### Dane Krych (`char_dane`)
- **Vogler:** SHADOW · **Pearson:** RULER · **mirrors:** `char_mara`
- **Arc (FALL):** want: *bury the dockyard evidence* — need: **
  - lie: “control means safety” → truth: “control is the prison”
  - checkpoints: `bt_b1` (lie_intact) → `beat_lock2` (lie_triumphant)

## Environments

- **Mara's flat** (`env_home`) — HOME, pressure CONTAINED, affordances: intimacy, concealment, ordinary_world
- **Kestrel Dockyard** (`env_dock`) — ENCLOSURE, pressure ESCALATING, affordances: concealment, verticality, restricted_access, special_world

## Props

- **The brass locket** (`prop_locket`) — charge HIGH, planted `beat_lock1` → payoff `beat_lock2`

## Timeline

| pos | scene | beat | location | summary |
|---|---|---|---|---|
| 0.08 | `sc1a` | INCITING | Mara's flat | Dane's indictment forces Mara to run |
| 0.17 | `sc1b` | SETUP | Mara's flat | Mara plants the locket in her flat before running |
| 0.50 | `sc2a` | MIDPOINT | Kestrel Dockyard | ambush at the dockyard; Mara's lie shaken |
| 0.73 | `sc3a` | CRISIS | Kestrel Dockyard | all is lost: Dane has the locket |
| 0.88 | `sc3b` | CLIMAX | Kestrel Dockyard | Mara trusts the dock crew; the locket opens |

## Scene-by-Scene Breakdown

### 1. `sc1a` — INCITING @ 0.08 — Mara's flat
Dane's indictment forces Mara to run.
- **Conflict:** flee or stay and fight — *stakes: her freedom vs. her brother's case*
- **Arc movement:** char_mara: lie_intact → lie_intact; char_dane: lie_intact → lie_intact
  - `bt_a1`: **INCITING** · warrant served at dawn; Mara bolts · conflict: obey or run

### 2. `sc1b` — SETUP @ 0.17 — Mara's flat
Mara plants the locket in her flat before running.
- **Plants:** `prop_locket`
  - `beat_lock1`: **SETUP** · locket glints as she packs — she hides it · plants prop_locket

### 3. `sc2a` — MIDPOINT @ 0.50 — Kestrel Dockyard
ambush at the dockyard; Mara's lie shaken.
- **Conflict:** trust the dockworker or expose herself — *stakes: ally vs. cover*
- **Arc movement:** char_mara: lie_intact → lie_shaken; char_dane: lie_intact → lie_shaken
  - `bt_b1`: **MIDPOINT** · dockworker takes a bullet meant for her · conflict: leave him or stay

### 4. `sc3a` — CRISIS @ 0.73 — Kestrel Dockyard
all is lost: Dane has the locket.
- **Conflict:** surrender the ledger or lose the locket — *stakes: evidence vs. family tie*
- **Arc movement:** char_mara: lie_shaken → lie_shaken
  - `bt_c1`: **CRISIS** · Dane's crew tosses the flat; locket gone · conflict: chase or regroup

### 5. `sc3b` — CLIMAX @ 0.88 — Kestrel Dockyard
Mara trusts the dock crew; the locket opens.
- **Conflict:** open the locket publicly or keep running — *stakes: vulnerability vs. safety*
- **Arc movement:** char_mara: lie_shaken → truth_accepted; char_dane: lie_shaken → lie_triumphant
- **Pays off:** `prop_locket`
  - `beat_lock2`: **CLIMAX** · locket opens: the ledger microdot inside · pays off prop_locket
