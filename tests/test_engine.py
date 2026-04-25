import json
from laminate.engine import LaminateAnalyzer, demo_schedule
from laminate.models import FiberType, TimeBlock, Schedule, DIMENSIONS


def test_timeblock_duration_and_angle():
    block=TimeBlock("Mon", 6, 12, "Deep")
    assert block.duration == 6
    assert 40 <= block.angle <= 90


def test_timeblock_rejects_negative_duration():
    import pytest
    with pytest.raises(ValueError):
        TimeBlock("Mon", 10, 9, "Deep")


def test_schedule_rejects_unknown_fiber():
    import pytest
    with pytest.raises(ValueError):
        Schedule({}, [TimeBlock("Mon", 9, 10, "Missing")])


def test_demo_schedule_valid():
    sched=demo_schedule()
    assert len(sched.fibers) >= 5
    assert len(sched.blocks) >= 10


def test_stiffness_contains_all_dimensions():
    result=LaminateAnalyzer().analyze(demo_schedule())
    assert set(result.stiffness) == set(DIMENSIONS)
    assert all(0 <= v <= 1 for v in result.stiffness.values())


def test_dominant_fiber_is_known():
    sched=demo_schedule()
    assert LaminateAnalyzer().dominant_fiber(sched) in sched.fibers


def test_balance_score_range():
    score=LaminateAnalyzer().balance_score(demo_schedule())
    assert 0 <= score <= 1


def test_symmetry_score_range():
    score=LaminateAnalyzer().symmetry_score(demo_schedule())
    assert 0 <= score <= 1


def test_delamination_increases_with_repetition():
    f=FiberType("Deep", {d:.8 for d in DIMENSIONS})
    blocks=[TimeBlock(day,9,12,"Deep") for day in ["Mon","Tue","Wed","Thu","Fri"]]
    sched=Schedule({"Deep":f}, blocks)
    assert LaminateAnalyzer().delamination_risk(sched) > .7


def test_interlaminar_stress_detects_hard_switch():
    sched=demo_schedule()
    stress=LaminateAnalyzer().interlaminar_stress_map(sched)
    assert stress
    assert all("from" in item and "to" in item and "stress" in item for item in stress)


def test_tsai_wu_index_range():
    r=LaminateAnalyzer().analyze(demo_schedule())
    assert 0 <= r.tsai_wu_index <= 1.5


def test_status_is_known_value():
    r=LaminateAnalyzer().analyze(demo_schedule())
    assert r.status in {"resilient", "watch", "strained", "critical"}


def test_warnings_nonempty():
    r=LaminateAnalyzer().analyze(demo_schedule())
    assert r.warnings


def test_recommendations_nonempty():
    r=LaminateAnalyzer().analyze(demo_schedule())
    assert r.recommendations


def test_fiber_from_dict_defaults():
    f=FiberType.from_dict({"name":"Admin","strengths":{"maintenance":.9}})
    assert f.name == "Admin"
    assert f.shear_tolerance == .55


def test_schedule_roundtrip_json(tmp_path):
    path=tmp_path/"s.json"
    demo_schedule().write_json(path)
    loaded=Schedule.from_json_file(path)
    assert loaded.name == "demo laminate"
    assert len(loaded.blocks) == len(demo_schedule().blocks)


def test_empty_schedule_fails():
    import pytest
    f=FiberType("Deep", {d:.5 for d in DIMENSIONS})
    with pytest.raises(ValueError):
        LaminateAnalyzer().analyze(Schedule({"Deep":f}, []))


def test_highly_unbalanced_schedule_has_lower_balance_than_demo():
    f=FiberType("Deep", {d:.8 for d in DIMENSIONS})
    blocks=[TimeBlock(day,9,17,"Deep") for day in ["Mon","Tue","Wed","Thu","Fri"]]
    unbalanced=Schedule({"Deep":f}, blocks)
    analyzer=LaminateAnalyzer()
    assert analyzer.balance_score(unbalanced) < analyzer.balance_score(demo_schedule())


def test_crash_probability_between_zero_and_one():
    r=LaminateAnalyzer().analyze(demo_schedule())
    assert 0 <= r.crash_probability <= 1


def test_result_property_status_critical_for_bad_schedule():
    f=FiberType("Deep", {"focus":.9}, shear_tolerance=.1)
    blocks=[TimeBlock(day,9,20,"Deep", load=1.5) for day in ["Mon","Tue","Wed","Thu","Fri","Sat"]]
    r=LaminateAnalyzer().analyze(Schedule({"Deep":f}, blocks, matrix_resilience=.1))
    assert r.status in {"strained", "critical"}
