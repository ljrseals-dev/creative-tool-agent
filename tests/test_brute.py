"""Basic tests for the combinatorial search engine."""

from creative_agent.tools.brute import BruteGeniusEngine


def test_plan_and_launch():
    eng = BruteGeniusEngine()
    space = {"a": [1, 2], "b": [10, 20]}
    plan = eng.plan(space=space, objective="default", max_cost_usd=1.0)
    assert "plan_id" in plan
    assert plan["estimated_combinations"] == 4
    pid = plan["plan_id"]
    # without confirmed
    bad = eng.launch(pid, confirmed=False)
    assert "error" in bad
    # with confirmed
    out = eng.launch(pid, confirmed=True)
    assert out["status"] == "completed"
    assert out["total_evaluated"] == 4
    res = eng.results(pid, top_k=2)
    assert len(res["results"]) == 2
