"""Comprehensive unit tests for the configurable cricket format & Laws of Cricket engine."""

import pytest

from app.services.dls import calculate_dls_target, resource_remaining_pct
from app.services.formats import (
    FORMAT_PRESETS,
    MatchFormatConfig,
    check_follow_on_eligible,
    get_format_config,
)
from app.services.scoring import (
    DeliveryInput,
    InningsSnapshot,
    apply_delivery,
    compute_match_result,
    dismissal_counts_as_wicket,
    format_overs,
    is_bowler_credited_wicket,
    should_rotate_strike,
)


def test_format_presets_and_hundred_5_ball_sets():
    hundred = get_format_config("HUNDRED")
    assert hundred.balls_per_over == 5
    assert hundred.effective_max_legal_balls == 100
    assert hundred.bowling_limit_rules.consecutive_overs_allowed is True

    test_fmt = get_format_config("TEST")
    assert test_fmt.is_multi_day is True
    assert test_fmt.innings_per_team == 2
    assert test_fmt.total_regular_innings == 4
    assert test_fmt.effective_max_legal_balls is None
    assert test_fmt.follow_on_enabled is True
    assert test_fmt.declaration_enabled is True

    odi = get_format_config("ODI")
    assert odi.maximum_overs == 50
    assert len(odi.powerplay_rules) == 3
    assert odi.bowling_limit_rules.max_overs_per_bowler == 10
    assert odi.phase_for_over(5) == "powerplay_1"
    assert odi.phase_for_over(25) == "powerplay_2"
    assert odi.phase_for_over(45) == "powerplay_3"


def test_hundred_over_completion_at_5_balls():
    hundred = FORMAT_PRESETS["HUNDRED"]
    state = InningsSnapshot(total_runs=0, wickets=0, legal_balls=4, format_config=hundred)
    scored = apply_delivery(state, DeliveryInput(batter_runs=1))
    assert scored.over_number == 1
    assert scored.ball_number == 5
    assert scored.over_completed is True
    assert scored.overs_display == "1.0"
    assert format_overs(12, balls_per_over=5) == "2.2"


def test_hundred_reaches_100_balls_completes_innings():
    hundred = FORMAT_PRESETS["HUNDRED"]
    state = InningsSnapshot(total_runs=140, wickets=5, legal_balls=99, format_config=hundred)
    scored = apply_delivery(state, DeliveryInput(batter_runs=4))
    assert scored.new_legal_balls == 100
    assert scored.innings_completed is True


def test_no_ball_rejects_stumped_and_hit_wicket_and_caught():
    # Bug fix verification: previously stumped/hit_wicket bypassed validation on no_ball!
    for invalid_wt in ("bowled", "caught", "lbw", "stumped", "hit_wicket"):
        with pytest.raises(ValueError, match="no_ball"):
            DeliveryInput(extras=1, extra_type="no_ball", wicket=True, wicket_type=invalid_wt).validate()

    # Valid on no-ball: run_out, obstructing_field, hit_ball_twice
    for valid_wt in ("run_out", "obstructing_field", "hit_ball_twice"):
        DeliveryInput(extras=1, extra_type="no_ball", wicket=True, wicket_type=valid_wt).validate()


def test_wide_dismissal_validation():
    DeliveryInput(extras=1, extra_type="wide", wicket=True, wicket_type="stumped").validate()
    DeliveryInput(extras=1, extra_type="wide", wicket=True, wicket_type="run_out").validate()
    DeliveryInput(extras=1, extra_type="wide", wicket=True, wicket_type="hit_wicket").validate()
    with pytest.raises(ValueError, match="wide"):
        DeliveryInput(extras=1, extra_type="wide", wicket=True, wicket_type="bowled").validate()


def test_free_hit_carried_from_no_ball_and_restricts_dismissals():
    t20 = FORMAT_PRESETS["T20"]
    s0 = InningsSnapshot(total_runs=10, wickets=0, legal_balls=0, format_config=t20)
    nb = apply_delivery(s0, DeliveryInput(batter_runs=0, extras=1, extra_type="no_ball"))
    assert nb.next_ball_free_hit is True
    assert nb.is_legal is False

    s1 = InningsSnapshot(
        total_runs=nb.new_total_runs,
        wickets=0,
        legal_balls=0,
        format_config=t20,
        is_free_hit_next=nb.next_ball_free_hit,
    )
    # Caught is illegal on a free hit
    with pytest.raises(ValueError, match="free hit"):
        apply_delivery(s1, DeliveryInput(wicket=True, wicket_type="caught"))
    # Wide on a free hit preserves the free hit
    w_fh = apply_delivery(s1, DeliveryInput(extras=1, extra_type="wide"))
    assert w_fh.next_ball_free_hit is True
    # Run out IS allowed on a free hit
    ro_fh = apply_delivery(s1, DeliveryInput(wicket=True, wicket_type="run_out", fielder_name="V. Kohli"))
    assert ro_fh.wicket is True
    assert ro_fh.bowler_credited is False
    assert ro_fh.next_ball_free_hit is False


def test_bowler_credit_and_retired_hurt_rules():
    for credited in ("bowled", "caught", "caught_and_bowled", "caught_behind", "lbw", "stumped", "hit_wicket"):
        assert is_bowler_credited_wicket(credited) is True
        assert dismissal_counts_as_wicket(credited) is True

    for not_credited in (
        "run_out",
        "retired_out",
        "timed_out",
        "obstructing_field",
        "hit_ball_twice",
        "handled_ball",
    ):
        assert is_bowler_credited_wicket(not_credited) is False
        assert dismissal_counts_as_wicket(not_credited) is True

    # retired_hurt does NOT credit bowler and does NOT increment team wicket count
    assert is_bowler_credited_wicket("retired_hurt") is False
    assert dismissal_counts_as_wicket("retired_hurt") is False
    s = InningsSnapshot(total_runs=50, wickets=3, legal_balls=30)
    res = apply_delivery(s, DeliveryInput(wicket=True, wicket_type="retired_hurt"))
    assert res.new_wickets == 3
    assert res.bowler_credited is False
    assert res.counts_as_wicket is False


def test_penalty_runs_overthrows_and_dead_ball():
    s = InningsSnapshot(total_runs=20, wickets=1, legal_balls=12)
    # Overthrows added to batter runs
    ot = apply_delivery(s, DeliveryInput(batter_runs=1, overthrows=4))
    assert ot.total_runs == 5
    assert ot.new_total_runs == 25
    assert ot.strike_rotated is True  # 1 + 4 = 5 (odd)

    # Penalty runs alone are not a legal ball
    pen = apply_delivery(s, DeliveryInput(extras=5, extra_type="penalty"))
    assert pen.total_runs == 5
    assert pen.is_legal is False
    assert pen.new_legal_balls == 12

    # Dead ball leaves score, balls, wickets unchanged
    db = apply_delivery(s, DeliveryInput(is_dead_ball=True))
    assert db.total_runs == 0
    assert db.new_total_runs == 20
    assert db.new_legal_balls == 12
    assert db.is_legal is False


def test_drs_overturned_cancels_wicket():
    s = InningsSnapshot(total_runs=40, wickets=2, legal_balls=24)
    res = apply_delivery(s, DeliveryInput(wicket=True, wicket_type="lbw", review_outcome="overturned"))
    assert res.wicket is False
    assert res.new_wickets == 2
    assert res.dismissal is None


def test_strike_rotation_rules():
    assert should_rotate_strike(
        batter_runs=1, extras=0, extra_type=None, overthrows=0, over_completed=False
    ) is True
    assert should_rotate_strike(
        batter_runs=1, extras=0, extra_type=None, overthrows=0, over_completed=True
    ) is False
    assert should_rotate_strike(
        batter_runs=0, extras=0, extra_type=None, overthrows=0, over_completed=True
    ) is True
    assert should_rotate_strike(
        batter_runs=0, extras=1, extra_type="leg_bye", overthrows=0, over_completed=False
    ) is True
    assert should_rotate_strike(
        batter_runs=0, extras=2, extra_type="wide", overthrows=0, over_completed=False
    ) is True


def test_follow_on_eligibility_and_test_results():
    test_cfg = FORMAT_PRESETS["TEST"]
    assert check_follow_on_eligible(test_cfg, 450, 240) is True
    assert check_follow_on_eligible(test_cfg, 450, 260) is False

    fc_cfg = FORMAT_PRESETS["FIRST_CLASS"]
    assert check_follow_on_eligible(fc_cfg, 350, 190) is True

    # Test innings win
    winner, rtype, text = compute_match_result(
        format_config=test_cfg,
        innings_scores=[
            {"batting_team": "India XI", "total_runs": 520, "wickets": 8},
            {"batting_team": "Australia XI", "total_runs": 210, "wickets": 10},
            {"batting_team": "Australia XI", "total_runs": 240, "wickets": 10},
        ],
        team_a="India XI",
        team_b="Australia XI",
    )
    assert winner == "India XI"
    assert rtype == "win_by_innings"
    assert "innings and 70 run(s)" in text

    # Test draw
    winner, rtype, text = compute_match_result(
        format_config=test_cfg,
        innings_scores=[
            {"batting_team": "India XI", "total_runs": 400, "wickets": 10},
            {"batting_team": "Australia XI", "total_runs": 380, "wickets": 10},
        ],
        team_a="India XI",
        team_b="Australia XI",
    )
    assert winner is None
    assert rtype == "draw"


def test_dls_target_reduction():
    assert resource_remaining_pct(50, 0, max_overs=50) == 100.0
    assert resource_remaining_pct(0, 0, max_overs=50) == 0.0
    dls = calculate_dls_target(
        team1_score=300,
        original_overs=50,
        team2_revised_overs=30,
        team2_overs_used_at_stop=0,
        team2_wickets_at_stop=0,
    )
    assert dls.revised_target < 301
    assert dls.revised_target > 180
    assert dls.team2_resources_pct < 100.0


def test_custom_format_config_roundtrip():
    raw = {
        "format_type": "CUSTOM",
        "display_name": "Club 15",
        "category": "domestic",
        "innings_per_team": 1,
        "maximum_overs": 15,
        "balls_per_over": 6,
        "powerplay_rules": [{"name": "Powerplay", "start_over": 1, "end_over": 4, "max_fielders_outside": 2}],
    }
    cfg = MatchFormatConfig.from_dict(raw)
    assert cfg.effective_max_legal_balls == 90
    assert cfg.phase_for_over(3) == "powerplay"
    assert cfg.phase_for_over(14) == "death"
