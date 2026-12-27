"""
narrative_engine/core.py — v0.2 reference implementation
Object model + fractal BeatGraph + validation linter (ARCHITECTURE.md §3, §8).
Zero dependencies. Python 3.10+.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import os


# ---------------------------------------------------------------- enums (§3.1.1, §3.3, §3.4, §3.5)

class Scale(int, Enum):
    SERIES = 6
    SEASON = 5
    FILM = 4      # the atomic story unit: feature film / episode / campaign
    EPISODE = 4   # alias of FILM (formats §4.4)
    ACT = 3
    SEQUENCE = 2
    SCENE = 1
    BEAT = 0


class BeatType(str, Enum):
    STASIS = "STASIS"
    SETUP = "SETUP"
    INCITING = "INCITING"
    ESCALATION = "ESCALATION"
    COMPLICATION = "COMPLICATION"
    MIDPOINT = "MIDPOINT"
    REVERSAL = "REVERSAL"
    CRISIS = "CRISIS"
    CLIMAX = "CLIMAX"
    RESOLUTION = "RESOLUTION"
    PAYOFF = "PAYOFF"
    B_STORY = "B_STORY"
    FUN_GAMES = "FUN_GAMES"
    DARK_NIGHT = "DARK_NIGHT"
    TWIST = "TWIST"                    # Kishotenketsu: Ten
    DEVELOPMENT = "DEVELOPMENT"        # Kishotenketsu: Sho
    RECONCILIATION = "RECONCILIATION"  # Kishotenketsu: Ketsu
    THRESHOLD = "THRESHOLD"
    ORDEAL = "ORDEAL"
    RETURN = "RETURN"
    ELIXIR = "ELIXIR"
    ORDINARY_WORLD = "ORDINARY_WORLD"
    CALL = "CALL"
    REFUSAL = "REFUSAL"
    MENTOR = "MENTOR"
    APPROACH = "APPROACH"
    REWARD = "REWARD"
    THEME_STATED = "THEME_STATED"
    DEBATE = "DEBATE"
    BREAK_INTO_TWO = "BREAK_INTO_TWO"
    BAD_GUYS_CLOSE_IN = "BAD_GUYS_CLOSE_IN"
    ALL_IS_LOST = "ALL_IS_LOST"
    BREAK_INTO_THREE = "BREAK_INTO_THREE"
    FINALE = "FINALE"
    FINAL_IMAGE = "FINAL_IMAGE"
    PINCH = "PINCH"


class ArcType(str, Enum):
    POSITIVE = "POSITIVE"
    FLAT = "FLAT"
    DISILLUSIONMENT = "DISILLUSIONMENT"
    FALL = "FALL"
    CORRUPTION = "CORRUPTION"


class Chronotope(str, Enum):
    ROAD = "ROAD"
    THRESHOLD = "THRESHOLD"
    ENCLOSURE = "ENCLOSURE"
    MEETING = "MEETING"
    LABYRINTH = "LABYRINTH"
    FRONTIER = "FRONTIER"
    HOME = "HOME"


class Pressure(str, Enum):
    CONTAINED = "CONTAINED"
    ESCALATING = "ESCALATING"
    EXPOSED = "EXPOSED"
    COLLAPSING = "COLLAPSING"


class PropCharge(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class Severity(str, Enum):
    BLOCKER = "BLOCKER"
    MAJOR = "MAJOR"
    MINOR = "MINOR"


# ---------------------------------------------------------------- characters (§3.2, §3.3)

@dataclass
class TimeRangedRole:
    role: str
    start: str = "0%"
    end: str = "100%"


@dataclass
class ArcCheckpoint:
    beat: str     # BeatUnit id
    state: str    # lie_intact | lie_shaken | lie_rejected | truth_accepted | lie_triumphant | ...


@dataclass
class Arc:
    type: ArcType
    want: str = ""
    need: str = ""
    lie: str = ""
    truth: str = ""
    checkpoints: list[ArcCheckpoint] = field(default_factory=list)
    influence: Optional[str] = None     # interlocking arc partner (character id)


@dataclass
class Character:
    id: str
    name: str
    vogler: list[TimeRangedRole] = field(default_factory=list)
    pearson: list[str] = field(default_factory=list)
    propp: list[TimeRangedRole] = field(default_factory=list)
    mirror_of: Optional[str] = None
    arc: Optional[Arc] = None

    def has_vogler(self, role: str) -> bool:
        return any(r.role.upper() == role.upper() for r in self.vogler)


# ---------------------------------------------------------------- environments & props (§3.4, §3.5)

@dataclass
class Environment:
    id: str
    name: str
    chronotope: Chronotope
    affordances: list[str] = field(default_factory=list)
    pressure: Pressure = Pressure.CONTAINED
    secrecy: str = "medium"
    register: str = "special_world"   # ordinary_world | special_world


@dataclass
class Prop:
    id: str
    name: str
    charge: PropCharge = PropCharge.LOW
    planted_at: Optional[str] = None
    payoff_at: Optional[str] = None
    transformation: str = "none"      # none | physical | symbolic | ironic


# ---------------------------------------------------------------- situations (§3.6)

@dataclass
class SituationTemplate:
    id: str
    name: str
    roles: dict            # role name -> description
    predicate: str
    default_scale: Scale = Scale.SEQUENCE
    genre_tags: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- the fractal unit (§3.1)

@dataclass
class Conflict:
    predicate: str = ""
    stakes: str = ""
    choice: Optional[str] = None


@dataclass
class Discourse:
    order: str = "linear"             # linear | analepsis | prolepsis
    anchor: Optional[str] = None      # node id: where the retelling is presented (Stage 5)
    focalization: Optional[str] = None
    duration: str = "scene"           # scene | summary | ellipsis | pause
    frequency: str = "singulative"


@dataclass
class ArcDelta:
    character: str
    from_state: str = ""
    to_state: str = ""


@dataclass
class BeatUnit:
    id: str
    scale: Scale
    beat_type: BeatType
    summary: str = ""
    pos: float = 0.0          # start offset within parent scope (0..1)
    dur: float = 1.0          # extent as fraction of parent scope
    slot_bound: bool = True   # False for act/film containers: exempt from slot windows
    children: list[str] = field(default_factory=list)
    causal_in: list[str] = field(default_factory=list)
    causal_out: list[str] = field(default_factory=list)
    situation: Optional[str] = None
    roles_bound: dict = field(default_factory=dict)
    location: Optional[str] = None
    arc_deltas: list[ArcDelta] = field(default_factory=list)
    discourse: Discourse = field(default_factory=Discourse)
    setup: list[str] = field(default_factory=list)
    payoff: list[str] = field(default_factory=list)
    conflict: Optional[Conflict] = None
    auto: bool = False                 # scaffold/slot-fill placeholder (§4.4, Stage 3)
    branch_group: Optional[str] = None # video games: divergent choice branch id
    converges_to: Optional[str] = None # video games: branch merge target


@dataclass
class Issue:
    rule: str
    severity: Severity
    message: str
    refs: list[str] = field(default_factory=list)

    def __str__(self):
        return f"[{self.severity.value:7}] {self.rule:4} {self.message}  {self.refs}"


# ---------------------------------------------------------------- story input (§3.7)

@dataclass
class StoryInput:
    id: str
    title: str = ""
    characters: dict = field(default_factory=dict)    # id -> Character
    environments: dict = field(default_factory=dict)  # id -> Environment
    props: dict = field(default_factory=dict)         # id -> Prop
    genre: str = "thriller"
    tone: str = "grounded"
    stakes: str = ""
    skeleton_id: str = "three_act.v0"
    blend: dict = field(default_factory=dict)         # overlay skeleton -> weight (declared only, P3)
    protagonist_id: Optional[str] = None
    nonlinear: bool = False
    format_id: str = "film"                           # formats/*.json (§4.4)
    episode_count: int = 1


# ---------------------------------------------------------------- skeletons (§4)

@dataclass
class Slot:
    beat_type: BeatType
    window: tuple            # (lo, hi) normalized within the story scope
    required_arc_delta: bool = False
    arc_coupling: str = ""
    repeat: bool = False


@dataclass
class Skeleton:
    id: str
    name: str
    philosophy: str
    slots: list[Slot]
    invariants: list[str] = field(default_factory=list)


def three_act_v0() -> Skeleton:
    return Skeleton(
        id="three_act.v0", name="Three-Act (Field)", philosophy="conflict-driven, reversal-centred",
        slots=[
            Slot(BeatType.STASIS,     (0.00, 0.10)),
            Slot(BeatType.INCITING,   (0.08, 0.15), required_arc_delta=True,
                 arc_coupling="protagonist arc enters motion"),
            Slot(BeatType.ESCALATION, (0.15, 0.45), repeat=True),
            Slot(BeatType.MIDPOINT,   (0.45, 0.55), required_arc_delta=True,
                 arc_coupling="arc reverses or deepens"),
            Slot(BeatType.CRISIS,     (0.70, 0.80), required_arc_delta=True),
            Slot(BeatType.CLIMAX,     (0.80, 0.95), required_arc_delta=True,
                 arc_coupling="lie accepted or rejected"),
            Slot(BeatType.RESOLUTION, (0.90, 1.00)),
        ],
        invariants=["midpoint_must_reverse", "darkest_before_dawn"])


def kishotenketsu_v0() -> Skeleton:
    return Skeleton(
        id="kishotenketsu.v0", name="Kishotenketsu", philosophy="development + contrast; no-conflict legal",
        slots=[
            Slot(BeatType.STASIS,         (0.00, 0.25)),
            Slot(BeatType.DEVELOPMENT,    (0.25, 0.55)),
            Slot(BeatType.TWIST,          (0.72, 0.82), required_arc_delta=True,
                 arc_coupling="world-model break"),
            Slot(BeatType.RECONCILIATION, (0.82, 1.00), required_arc_delta=True),
        ],
        invariants=["no_early_disruption", "twist_recontextualizes_prior_acts",
                    "reconciliation_not_conquest"])


SKELETONS = {s.id: s for s in (three_act_v0(), kishotenketsu_v0())}


def load_skeletons(directory: str) -> dict:
    """Load skeleton definitions from a directory of JSON files (ARCHITECTURE.md §4.1, P8)."""
    import json as _json
    out = {}
    for fn in sorted(os.listdir(directory)):
        if not fn.endswith(".json"):
            continue
        with open(os.path.join(directory, fn), encoding="utf-8") as fh:
            d = _json.load(fh)
        out[d["id"]] = Skeleton(
            id=d["id"], name=d["name"], philosophy=d.get("philosophy", ""),
            slots=[Slot(BeatType(s["beat_type"]), tuple(s["window"]),
                        s.get("required_arc_delta", False),
                        s.get("arc_coupling", ""), s.get("repeat", False))
                   for s in d["slots"]],
            invariants=d.get("invariants", []))
    return out


# ---------------------------------------------------------------- beat graph (§3.8)

class BeatGraph:
    """Fractal DAG. pos/dur are relative to the parent scope; abs_interval walks
    the parent chain additively: abs_start = parent_start + pos * parent_span."""

    def __init__(self, story_id: str):
        self.story_id = story_id
        self.nodes: dict[str, BeatUnit] = {}
        self.root: Optional[str] = None

    def add(self, unit: BeatUnit, parent: Optional[str] = None) -> None:
        self.nodes[unit.id] = unit
        if parent:
            self.nodes[parent].children.append(unit.id)
        elif unit.scale == Scale.FILM:
            self.root = unit.id

    def link(self, src: str, dst: str) -> None:
        self.nodes[src].causal_out.append(dst)
        self.nodes[dst].causal_in.append(src)

    def _parent_of(self, node_id: str) -> Optional[str]:
        return next((pid for pid, p in self.nodes.items() if node_id in p.children), None)

    def abs_interval(self, node_id: str) -> tuple[float, float]:
        chain, cur = [], node_id
        while cur is not None:
            chain.append(cur)
            cur = self._parent_of(cur)
        start, span = 0.0, 1.0
        for nid in reversed(chain):       # root first: each pos is relative to its parent scope
            n = self.nodes[nid]
            start += n.pos * span
            span *= n.dur
        return start, span

    def abs_pos(self, node_id: str) -> float:
        return self.abs_interval(node_id)[0]

    def unit_pos(self, node_id: str) -> float:
        """Position within the containing FILM-scale unit (episode/feature scope).
        Skeleton slot windows are defined per story-unit (§4.1); in series formats
        each episode is its own unit, so window checks must be episode-relative."""
        chain = []
        cur = node_id
        while cur is not None:
            chain.append(cur)
            if self.nodes[cur].scale == Scale.FILM:
                break
            cur = self._parent_of(cur)
        start, span = 0.0, 1.0
        for nid in reversed(chain):
            n = self.nodes[nid]
            start += n.pos * span
            span *= n.dur
            if nid == chain[0]:
                break
        # normalise against the containing unit's own extent
        f = next((nid for nid in chain if self.nodes[nid].scale == Scale.FILM), None)
        if f and f != node_id:
            fs, fsp = self.abs_interval(f)
            return (self.abs_interval(node_id)[0] - fs) / fsp if fsp else 0.0
        return start

    def linear_order(self) -> list[str]:
        order, visited = [], set()
        def visit(nid):
            if nid in visited:
                return
            for pre in self.nodes[nid].causal_in:
                visit(pre)
            visited.add(nid)
            order.append(nid)
        for nid in list(self.nodes):
            visit(nid)
        return order


# ---------------------------------------------------------------- linter (§8, R1-R12)

_STATE_ORDINAL = {
    "lie_intact": 0, "lie_shaken": 1, "truth_tested": 1,
    "lie_rejected": 2, "truth_accepted": 2, "painful_truth_accepted": 2,
    "truth_held": 0, "truth_upheld": 2,
    "lie_triumphant": 2, "corrupted": 2,
}


def lint(graph: BeatGraph, story: StoryInput, skeletons: Optional[dict] = None,
           formats: Optional[dict] = None) -> list[Issue]:
    issues: list[Issue] = []
    nodes = graph.nodes

    def add(rule, sev, msg, refs=()):
        issues.append(Issue(rule, sev, msg, list(refs)))

    # auto=True nodes are Stage-3 scaffolds awaiting slot-fill: they must respect windows (R12)
    # but arc-coupling rules (R2/R3) only bind once real deltas are assigned (Stage 4).
    slot_nodes = [n for n in nodes.values() if n.slot_bound]
    bound_nodes = [n for n in slot_nodes if not n.auto]

    # --- R1 Chekhov: charged props must be planted then paid off
    for p in story.props.values():
        if p.charge in (PropCharge.MEDIUM, PropCharge.HIGH):
            if not p.planted_at or not p.payoff_at:
                add("R1", Severity.MAJOR, f"prop '{p.id}' charge={p.charge.value} needs planted_at & payoff_at", [p.id])
            elif p.planted_at in nodes and p.payoff_at in nodes and \
                    not graph.abs_pos(p.payoff_at) > graph.abs_pos(p.planted_at):
                add("R1", Severity.MAJOR, f"prop '{p.id}' payoff not after plant", [p.planted_at, p.payoff_at])

    # --- R2 Midpoint must move the protagonist's arc
    for n in bound_nodes:
        if n.scale != Scale.SCENE:
            continue
        if n.beat_type == BeatType.MIDPOINT and story.protagonist_id:
            acceptable = {story.protagonist_id}
            pa = story.characters.get(story.protagonist_id)
            if pa and pa.arc and pa.arc.type == ArcType.FLAT and pa.arc.influence:
                acceptable.add(pa.arc.influence)   # R4 inversion: the influence moves instead
            if not any(d.character in acceptable for d in n.arc_deltas):
                add("R2", Severity.BLOCKER, "MIDPOINT carries no protagonist/influence arc delta", [n.id])

    # --- R3 Climax arc polarity matches arc type ending
    protag = story.characters.get(story.protagonist_id or "", None)
    for n in bound_nodes:
        if n.scale != Scale.SCENE:
            continue
        if n.beat_type == BeatType.CLIMAX and protag and protag.arc:
            if protag.arc.type != ArcType.FLAT:
                ok = any(_STATE_ORDINAL.get(d.to_state, -1) >= 2
                         for d in n.arc_deltas if d.character == protag.id)
                if not ok:
                    add("R3", Severity.BLOCKER,
                        f"CLIMAX must resolve arc '{protag.arc.type.value}' with an end-state delta", [n.id])

    # --- R4 Flat-arc inversion: the influence character must move instead
    if protag and protag.arc and protag.arc.type == ArcType.FLAT and protag.arc.influence:
        infl = protag.arc.influence
        moved = any(d.character == infl and 0.2 <= graph.abs_pos(nid) <= 0.95
                    for nid, n in nodes.items() for d in n.arc_deltas)
        if not moved:
            add("R4", Severity.MAJOR, f"FLAT protagonist: influence '{infl}' never changes", [infl])

    # --- R5 fractal nesting: exactly one scale down, non-leaves have children
    for n in nodes.values():
        if n.scale > Scale.BEAT and not n.children:
            add("R5", Severity.BLOCKER, f"{n.id} ({n.scale.name}) has no children", [n.id])
        for c in n.children:
            if c in nodes and nodes[c].scale != Scale(n.scale.value - 1):
                add("R5", Severity.BLOCKER,
                    f"{c} scale {nodes[c].scale.name} not exactly one below parent {n.id} ({n.scale.name})",
                    [n.id, c])

    # --- R6 causal DAG: acyclic + weakly connected
    order = graph.linear_order()
    if len(order) != len(nodes):
        add("R6", Severity.BLOCKER, "causal graph has a cycle", [])
    und = {nid: set(n.causal_in) | set(n.causal_out) for nid, n in nodes.items()}
    seen, stack = set(), [next(iter(nodes))]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        stack.extend(und[cur] - seen)
    if len(seen) != len(nodes):
        add("R6", Severity.BLOCKER, "causal graph not weakly connected",
            [nid for nid in nodes if nid not in seen])

    # --- R7 Hero's Journey: ordinary + special world must both exist
    if story.skeleton_id == "hero_journey.v0":
        regs = {e.register for e in story.environments.values()}
        if "ordinary_world" not in regs or len(regs) < 2:
            add("R7", Severity.MAJOR, "HJ skeleton requires ordinary_world + special_world environments", [])

    # --- R8 Shadow must mirror
    for c in story.characters.values():
        if c.has_vogler("SHADOW") and not c.mirror_of:
            add("R8", Severity.MAJOR, f"SHADOW '{c.id}' has no mirror_of", [c.id])

    # --- R9 change-of-state: leaf units must move plot, arc, or world-state
    for n in nodes.values():
        if n.scale == Scale.BEAT:
            if not (n.arc_deltas or n.situation or n.setup or n.payoff
                    or (n.conflict and n.conflict.predicate)):
                add("R9", Severity.MAJOR, f"beat '{n.id}' encodes no state change", [n.id])

    # --- R10 arc checkpoint monotonicity
    for c in story.characters.values():
        if not c.arc or len(c.arc.checkpoints) < 2:
            continue
        seq = [(graph.abs_pos(cp.beat), _STATE_ORDINAL.get(cp.state, -1))
               for cp in c.arc.checkpoints if cp.beat in nodes]
        if any(seq[i][1] > seq[i + 1][1] for i in range(len(seq) - 1)):
            add("R10", Severity.BLOCKER, f"arc '{c.id}' checkpoint states not monotonic", [c.id])

    # --- R11 location discipline: scenes bind locations; escalating pressure late-only
    for n in nodes.values():
        if n.scale == Scale.SCENE and not n.auto and not n.location:
            add("R11", Severity.MAJOR, f"scene '{n.id}' binds no location", [n.id])
        if n.location and n.location in story.environments:
            env = story.environments[n.location]
            if (len(story.environments) > 1
                    and env.pressure in (Pressure.ESCALATING, Pressure.COLLAPSING)
                    and graph.unit_pos(n.id) < 0.5):
                add("R11", Severity.MINOR,
                    f"escalating pressure '{env.id}' used before midpoint ({graph.unit_pos(n.id):.2f})", [n.id])

    # --- R12 window compliance: slot-bound units sit inside their skeleton windows
    skel = (skeletons or SKELETONS).get(story.skeleton_id)
    if skel:
        for slot in skel.slots:
            if slot.repeat:
                continue
            for n in slot_nodes:
                if n.scale != Scale.SCENE or n.beat_type != slot.beat_type:
                    continue
                ap = graph.unit_pos(n.id)
                if not (slot.window[0] - 1e-9 <= ap <= slot.window[1] + 1e-9):
                    add("R12", Severity.MAJOR,
                        f"{n.id} ({n.beat_type.value}) at {ap:.2f} outside window {slot.window}",
                        [n.id])

    # --- R13 format containers: episode count within format bounds; container chain matches
    if formats:
        try:
            pack = resolve_format(formats, story.format_id)
            lo, hi = pack.get("episodes", [1, 1])
            eps = [n for n in nodes.values() if n.scale == Scale.FILM]
            if not (lo <= len(eps) <= hi):
                add("R13", Severity.MAJOR,
                    f"episode count {len(eps)} outside format bounds [{lo}, {hi}] for '{story.format_id}'", [])
            want = [Scale[c] for c in pack.get("containers", [])]
            if want and graph.root and nodes[graph.root].scale != want[0]:
                add("R13", Severity.BLOCKER,
                    f"root scale {nodes[graph.root].scale.name} does not match format container {want[0].name}", [])
            if not want and any(n.scale in (Scale.SERIES, Scale.SEASON) for n in nodes.values()):
                add("R13", Severity.MAJOR,
                    f"format '{story.format_id}' has no containers but series/season nodes exist", [])
        except KeyError:
            add("R13", Severity.MAJOR, f"unknown format '{story.format_id}'", [])

    # --- R14 branching (video games): divergent branches must declare and reach a merge
    for n in nodes.values():
        if n.branch_group:
            if not n.converges_to:
                add("R14", Severity.BLOCKER, f"branch '{n.branch_group}' node '{n.id}' has no merge target", [n.id])
            elif n.converges_to not in nodes:
                add("R14", Severity.BLOCKER, f"branch merge target '{n.converges_to}' missing", [n.id])
            else:
                seen, stack = set(), list(n.causal_out)
                while stack:
                    cur = stack.pop()
                    if cur in seen:
                        continue
                    seen.add(cur)
                    stack.extend(nodes[cur].causal_out)
                if n.converges_to not in seen:
                    add("R14", Severity.BLOCKER,
                        f"branch '{n.branch_group}' from '{n.id}' never converges to '{n.converges_to}'",
                        [n.id, n.converges_to])

    return issues


# ---------------------------------------------------------------- demo

def build_demo() -> tuple[BeatGraph, StoryInput]:
    story = StoryInput(id="demo1", title="The Brass Locket", genre="thriller",
                       skeleton_id="three_act.v0", protagonist_id="char_mara")
    story.characters = {
        "char_mara": Character("char_mara", "Mara Voss",
            vogler=[TimeRangedRole("HERO")], pearson=["REBEL", "EXPLORER"],
            arc=Arc(type=ArcType.POSITIVE, want="clear her brother's name",
                    need="accept help; she cannot act alone",
                    lie="trust no one; alone means safe", truth="trust is a weapon too",
                    checkpoints=[
                        ArcCheckpoint("bt_a1", "lie_intact"),
                        ArcCheckpoint("bt_b1", "lie_shaken"),
                        ArcCheckpoint("beat_lock2", "truth_accepted"),
                    ])),
        "char_dane": Character("char_dane", "Dane Krych",
            vogler=[TimeRangedRole("SHADOW")], pearson=["RULER"], mirror_of="char_mara",
            arc=Arc(type=ArcType.FALL, want="bury the dockyard evidence",
                    lie="control means safety", truth="control is the prison",
                    checkpoints=[ArcCheckpoint("bt_b1", "lie_intact"),
                                 ArcCheckpoint("beat_lock2", "lie_triumphant")])),
    }
    story.environments = {
        "env_home": Environment("env_home", "Mara's flat", Chronotope.HOME,
                                affordances=["intimacy", "concealment"], pressure=Pressure.CONTAINED,
                                register="ordinary_world"),
        "env_dock": Environment("env_dock", "Kestrel Dockyard", Chronotope.ENCLOSURE,
                                affordances=["concealment", "verticality", "restricted_access"],
                                pressure=Pressure.ESCALATING, register="special_world"),
    }
    story.props = {"prop_locket": Prop("prop_locket", "The brass locket", charge=PropCharge.HIGH)}

    g = BeatGraph("demo1")
    N = BeatUnit
    nodes = [
        # film / acts (containers, slot_bound=False)
        N("film", Scale.FILM, BeatType.ESCALATION, "Mara's trust arc — full story", pos=0.0, dur=1.0, slot_bound=False),
        N("act1", Scale.ACT, BeatType.STASIS, "ordinary world destabilized", pos=0.00, dur=0.20, slot_bound=False),
        N("act2", Scale.ACT, BeatType.ESCALATION, "pressure closes in", pos=0.25, dur=0.45, slot_bound=False),
        N("act3", Scale.ACT, BeatType.ESCALATION, "confrontation and fallout", pos=0.70, dur=0.30, slot_bound=False),
        # sequences
        N("seq1", Scale.SEQUENCE, BeatType.STASIS, "the indictment", pos=0.0, dur=1.0, slot_bound=False),
        N("seq2", Scale.SEQUENCE, BeatType.ESCALATION, "the dockyard", pos=0.0, dur=1.0, slot_bound=False),
        N("seq3", Scale.SEQUENCE, BeatType.CRISIS, "endgame", pos=0.0, dur=1.0, slot_bound=False),
        # scenes (slot-bound)
        N("sc1a", Scale.SCENE, BeatType.INCITING, "Dane's indictment forces Mara to run",
          pos=0.40, dur=0.40, location="env_home",
          arc_deltas=[ArcDelta("char_mara", "lie_intact", "lie_intact"),
                      ArcDelta("char_dane", "lie_intact", "lie_intact")],
          conflict=Conflict("flee or stay and fight", "her freedom vs. her brother's case")),
        N("sc1b", Scale.SCENE, BeatType.SETUP, "Mara plants the locket in her flat before running",
          pos=0.85, dur=0.15, location="env_home", setup=["prop_locket"]),
        N("sc2a", Scale.SCENE, BeatType.MIDPOINT, "ambush at the dockyard; Mara's lie shaken",
          pos=0.56, dur=0.40, location="env_dock",
          arc_deltas=[ArcDelta("char_mara", "lie_intact", "lie_shaken"),
                      ArcDelta("char_dane", "lie_intact", "lie_shaken")],
          conflict=Conflict("trust the dockworker or expose herself", "ally vs. cover")),
        N("sc3a", Scale.SCENE, BeatType.CRISIS, "all is lost: Dane has the locket",
          pos=0.10, dur=0.30, location="env_dock",
          arc_deltas=[ArcDelta("char_mara", "lie_shaken", "lie_shaken")],
          conflict=Conflict("surrender the ledger or lose the locket", "evidence vs. family tie")),
        N("sc3b", Scale.SCENE, BeatType.CLIMAX, "Mara trusts the dock crew; the locket opens",
          pos=0.60, dur=0.40, location="env_dock",
          arc_deltas=[ArcDelta("char_mara", "lie_shaken", "truth_accepted"),
                      ArcDelta("char_dane", "lie_shaken", "lie_triumphant")],
          payoff=["prop_locket"],
          conflict=Conflict("open the locket publicly or keep running", "vulnerability vs. safety")),
        # beats (leaves)
        N("bt_a1", Scale.BEAT, BeatType.INCITING, "warrant served at dawn; Mara bolts",
          pos=0.0, dur=1.0, conflict=Conflict("obey or run", "liberty")),
        N("beat_lock1", Scale.BEAT, BeatType.SETUP, "locket glints as she packs — she hides it",
          pos=0.0, dur=1.0, setup=["prop_locket"]),
        N("bt_b1", Scale.BEAT, BeatType.MIDPOINT, "dockworker takes a bullet meant for her",
          pos=0.0, dur=1.0,
          arc_deltas=[ArcDelta("char_mara", "lie_intact", "lie_shaken")],
          conflict=Conflict("leave him or stay", "cover vs. debt")),
        N("bt_c1", Scale.BEAT, BeatType.CRISIS, "Dane's crew tosses the flat; locket gone",
          pos=0.0, dur=1.0, conflict=Conflict("chase or regroup", "evidence vs. survival")),
        N("beat_lock2", Scale.BEAT, BeatType.CLIMAX, "locket opens: the ledger microdot inside",
          pos=0.0, dur=1.0, payoff=["prop_locket"]),
    ]
    parents = {"act1": "film", "act2": "film", "act3": "film",
               "seq1": "act1", "seq2": "act2", "seq3": "act3",
               "sc1a": "seq1", "sc1b": "seq1", "sc2a": "seq2", "sc3a": "seq3", "sc3b": "seq3",
               "bt_a1": "sc1a", "beat_lock1": "sc1b", "bt_b1": "sc2a", "bt_c1": "sc3a",
               "beat_lock2": "sc3b"}
    for n in nodes:
        g.add(n, parents.get(n.id))
    for a, b in [("film", "act1"), ("act1", "act2"), ("act2", "act3"),
                 ("act1", "seq1"), ("act2", "seq2"), ("act3", "seq3"),
                 ("seq1", "sc1a"), ("sc1a", "sc1b"), ("seq2", "sc2a"), ("seq2", "sc3a"),
                 ("sc2a", "sc3a"), ("seq3", "sc3b"), ("sc3a", "sc3b"),
                 ("sc1a", "bt_a1"), ("bt_a1", "beat_lock1"), ("sc1b", "beat_lock1"),
                 ("beat_lock1", "bt_b1"), ("sc2a", "bt_b1"),
                 ("bt_b1", "bt_c1"), ("sc3a", "bt_c1"),
                 ("bt_c1", "beat_lock2"), ("sc3b", "beat_lock2")]:
        g.link(a, b)
    story.props["prop_locket"].planted_at = "beat_lock1"
    story.props["prop_locket"].payoff_at = "beat_lock2"
    return g, story


if __name__ == "__main__":
    graph, story = build_demo()
    print(f"== demo graph: {len(graph.nodes)} nodes")
    print("   scene positions:", {nid: round(graph.abs_pos(nid), 2)
          for nid in ("sc1a", "sc1b", "sc2a", "sc3a", "sc3b")})
    ok = lint(graph, story)
    print(f"== lint (valid story): {len(ok)} issue(s)")
    for i in ok:
        print("  ", i)

    # negative controls: each seeded violation must be caught
    print("== negative controls (each must fire its rule)")
    cases = [
        ("R1 Chekhov",   lambda: setattr(story.props["prop_locket"], "payoff_at", "beat_lock1")),
        ("R10 monotonic", lambda: setattr(story.characters["char_mara"].arc.checkpoints[0], "state", "truth_accepted")),
        ("R2 midpoint arc", lambda: graph.nodes["sc2a"].arc_deltas.clear()),
        ("R8 shadow mirror", lambda: setattr(story.characters["char_dane"], "mirror_of", None)),
        ("R5 nesting",   lambda: graph.nodes["seq1"].children.__setitem__(0, "seq2")),
    ]
    for name, break_fn in cases:
        g2, s2 = build_demo()
        graph, story = g2, s2
        break_fn()
        fired = [i for i in lint(graph, story) if i.rule == name.split()[0]]
        print(f"   {name:18} -> {'CAUGHT: ' + '; '.join(f.message for f in fired) if fired else 'MISS!'}")


# ---------------------------------------------------------------- formats (§4.4)

def load_formats(directory: str) -> dict:
    """Load format packs from a directory of JSON files."""
    import json as _json
    out = {}
    for fn in sorted(os.listdir(directory)):
        if fn.endswith(".json"):
            with open(os.path.join(directory, fn), encoding="utf-8") as fh:
                d = _json.load(fh)
            out[d["id"]] = d
    return out


def resolve_format(formats: dict, fid: str) -> dict:
    """Resolve base_format inheritance (e.g. animation -> film), merging modifiers."""
    d = formats[fid]
    if "base_format" not in d:
        return d
    base = dict(resolve_format(formats, d["base_format"]))
    base.update({k: v for k, v in d.items() if k != "base_format"})
    base["modifiers"] = {**base.get("modifiers", {}), **d.get("modifiers", {})}
    return base


_SEASON_STATES = {
    "POSITIVE": ["lie_intact", "lie_shaken", "truth_accepted"],
    "FLAT": ["truth_held", "truth_tested", "truth_held"],
    "DISILLUSIONMENT": ["lie_intact", "lie_shaken", "painful_truth_accepted"],
    "FALL": ["lie_intact", "lie_shaken", "lie_triumphant"],
    "CORRUPTION": ["truth_held", "truth_tested", "corrupted"],
}


def expand_format(story: StoryInput, formats: dict, skeletons: dict,
                  season_arc: bool = True) -> tuple[BeatGraph, int]:
    """Stage 3a — format expansion (§4.4). Builds the container scaffold and
    instantiates the episode skeleton per episode; returns (graph, episode_count).

    Series formats recurse the fractal unit: the episode IS a story unit (FILM
    scale) with its own skeleton; containers (SEASON/SERIES) hold season/series
    threads via the protagonist's arc checkpoints.
    """
    pack = resolve_format(formats, story.format_id)
    lo, hi = pack.get("episodes", [1, 1])
    n_ep = max(lo, min(hi, story.episode_count or lo))
    skel_id = pack.get("episode_skeleton", story.skeleton_id)
    skel = skeletons.get(skel_id) or SKELETONS.get(skel_id)
    if skel is None:
        raise KeyError(f"episode skeleton '{skel_id}' not found")

    g = BeatGraph(story.id)
    chain: list[str] = []
    prev = None
    for sc in pack.get("containers", []):           # e.g. ["SERIES", "SEASON"]
        nid = sc.lower()
        g.add(BeatUnit(nid, Scale[sc], BeatType.STASIS, f"{sc.title()} container",
                       pos=0.0, dur=1.0, slot_bound=False, auto=True), prev)
        chain.append(nid)
        prev = nid

    ep_ids: list[str] = []
    for k in range(n_ep):
        eid = f"ep{k+1}"
        g.add(BeatUnit(eid, Scale.FILM, BeatType.ESCALATION,
                       f"episode {k+1} (auto scaffold)", pos=k / n_ep, dur=1 / n_ep,
                       slot_bound=False, auto=True), prev)
        body = f"{eid}_body"
        g.add(BeatUnit(body, Scale.ACT, BeatType.ESCALATION, "episode body (act scaffold)",
                       pos=0.0, dur=1.0, slot_bound=False, auto=True), eid)
        j = 0
        for slot in skel.slots:
            reps = 3 if slot.repeat else 1
            wlo, whi = slot.window
            width = (whi - wlo) / reps
            for r in range(reps):
                j += 1
                sid = f"{eid}_s{j:02d}_{slot.beat_type.value}"
                g.add(BeatUnit(sid, Scale.SEQUENCE, slot.beat_type,
                               f"TBD: {slot.beat_type.value}"
                               + (f" ({slot.arc_coupling})" if slot.arc_coupling else ""),
                               pos=min(wlo + r * width, 0.98), dur=max(width, 0.01),
                               slot_bound=False, auto=True), body)
                scid = sid + "_sc"
                g.add(BeatUnit(scid, Scale.SCENE, slot.beat_type,
                               f"TBD scene: {slot.beat_type.value}",
                               pos=0.0, dur=1.0, slot_bound=True, auto=True,
                               conflict=Conflict("TBD at slot-fill (Stage 2)", "TBD")), sid)
                g.add(BeatUnit(scid + "_b", Scale.BEAT, slot.beat_type, "TBD beat",
                               pos=0.0, dur=1.0, auto=True,
                               conflict=Conflict("TBD", "TBD")), scid)
        ep_ids.append(eid)

    # season thread: distribute protagonist arc checkpoints across episode climaxes
    if season_arc and story.protagonist_id in story.characters:
        protag = story.characters[story.protagonist_id]
        if protag and protag.arc:
            states = _SEASON_STATES.get(protag.arc.type.name, [])
            for k, eid in enumerate(ep_ids):
                scenes = [g.nodes[c] for s in g.nodes[eid].children
                          for c in g.nodes[s].children for c in g.nodes[c].children]
                climaxes = [c.id for c in scenes
                            if c.beat_type in (BeatType.CLIMAX, BeatType.RESOLUTION)]
                target = climaxes[-1] if climaxes else (scenes[-1].id if scenes else body)
                st = states[min(2, round(2 * k / max(1, n_ep - 1)))] if states else "lie_shaken"
                protag.arc.checkpoints.append(ArcCheckpoint(target, st))

    def _walk(nid: str):
        yield nid
        for c in g.nodes[nid].children:
            yield from _walk(c)

    flat: list[str] = list(chain)
    for eid in ep_ids:
        flat.extend(_walk(eid))
    for a, b in zip(flat, flat[1:]):
        g.link(a, b)
    return g, n_ep
