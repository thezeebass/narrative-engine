import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from narrative_engine.core import build_demo, lint

def test_valid_story_lints_clean():
    graph, story = build_demo()
    assert lint(graph, story) == []

def test_negative_controls_fire():
    import narrative_engine.core as core
    # R1
    g, s = build_demo(); s.props["prop_locket"].payoff_at = "beat_lock1"
    assert any(i.rule == "R1" for i in lint(g, s))
    # R2
    g, s = build_demo(); g.nodes["sc2a"].arc_deltas.clear()
    assert any(i.rule == "R2" for i in lint(g, s))
    # R10
    g, s = build_demo(); s.characters["char_mara"].arc.checkpoints[0].state = "truth_accepted"
    assert any(i.rule == "R10" for i in lint(g, s))
