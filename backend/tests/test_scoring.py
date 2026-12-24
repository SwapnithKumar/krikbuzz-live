import pytest

from app.core.config import Settings
from app.services.ai.ask_match import classify_intent, is_numerically_grounded
from app.services.ai.commentary import deterministic_ball_commentary
from app.services.ai.moderation import deterministic_moderation
from app.services.ai.provider import GroqClient, NoOpLLMClient, build_llm_client
from app.services.ai.text_to_sql import validate_safe_select_sql
from app.services.scoring import (
    DeliveryInput,
    InningsSnapshot,
    apply_delivery,
    bucket_for_runs,
    calculate_required_run_rate,
    calculate_run_rate,
    format_overs,
    score_prediction,
)


def test_format_overs():
    assert format_overs(0) == "0.0"
    assert format_overs(1) == "0.1"
    assert format_overs(5) == "0.5"
    assert format_overs(6) == "1.0"
    assert format_overs(15) == "2.3"
    assert format_overs(120) == "20.0"


def test_run_rate_and_required_rr():
    assert calculate_run_rate(0, 0) == 0.0
    assert calculate_run_rate(12, 6) == 12.0
    assert calculate_run_rate(15, 10) == 9.0
    req, rrr = calculate_required_run_rate(
        target=161, total_runs=101, legal_balls=60, overs_per_innings=20
    )
    assert req == 60
    assert rrr == 6.0


def test_legal_delivery_and_over_completion():
    state = InningsSnapshot(total_runs=10, wickets=0, legal_balls=5, overs_per_innings=20)
    res = apply_delivery(state, DeliveryInput(batter_runs=4))
    assert res.over_number == 1
    assert res.ball_number == 6
    assert res.is_legal is True
    assert res.new_legal_balls == 6
    assert res.new_total_runs == 14
    assert res.overs_display == "1.0"
    assert res.over_completed is True


def test_wide_does_not_increment_legal_balls():
    state = InningsSnapshot(total_runs=20, wickets=1, legal_balls=14, overs_per_innings=20)
    res = apply_delivery(state, DeliveryInput(batter_runs=0, extras=1, extra_type="wide"))
    assert res.is_legal is False
    assert res.new_legal_balls == 14
    assert res.new_total_runs == 21
    assert res.overs_display == "2.2"
    assert res.over_completed is False
    assert res.run_rate == calculate_run_rate(21, 14)


def test_no_ball_with_boundary_keeps_ball_count():
    state = InningsSnapshot(total_runs=0, wickets=0, legal_balls=0, overs_per_innings=20)
    res = apply_delivery(state, DeliveryInput(batter_runs=4, extras=1, extra_type="no_ball"))
    assert res.is_legal is False
    assert res.total_runs == 5
    assert res.new_total_runs == 5
    assert res.new_legal_balls == 0
    assert res.overs_display == "0.0"


def test_bye_and_leg_bye_are_legal_deliveries():
    state = InningsSnapshot(total_runs=5, wickets=0, legal_balls=2, overs_per_innings=20)
    res_bye = apply_delivery(state, DeliveryInput(extras=2, extra_type="bye"))
    assert res_bye.is_legal is True
    assert res_bye.new_legal_balls == 3
    assert res_bye.new_total_runs == 7

    state2 = InningsSnapshot(total_runs=7, wickets=0, legal_balls=3, overs_per_innings=20)
    res_lb = apply_delivery(state2, DeliveryInput(extras=1, extra_type="leg_bye"))
    assert res_lb.is_legal is True
    assert res_lb.new_legal_balls == 4
    assert res_lb.new_total_runs == 8


def test_wicket_and_all_out_completes_innings():
    state = InningsSnapshot(total_runs=140, wickets=9, legal_balls=95, overs_per_innings=20)
    res = apply_delivery(
        state, DeliveryInput(wicket=True, wicket_type="bowled", striker="J. Bumrah")
    )
    assert res.new_wickets == 10
    assert res.innings_completed is True
    assert res.dismissed_batter == "J. Bumrah"


def test_target_achieved_completes_innings():
    state = InningsSnapshot(
        total_runs=150, wickets=3, legal_balls=100, overs_per_innings=20, target=154
    )
    res = apply_delivery(state, DeliveryInput(batter_runs=4))
    assert res.target_achieved is True
    assert res.innings_completed is True
    assert res.runs_required == 0


def test_invalid_deliveries_raise():
    state = InningsSnapshot(total_runs=0, wickets=0, legal_balls=0)
    with pytest.raises(ValueError):
        apply_delivery(state, DeliveryInput(batter_runs=2, extras=1, extra_type="wide"))
    with pytest.raises(ValueError):
        apply_delivery(state, DeliveryInput(batter_runs=0, extras=2, extra_type=None))
    with pytest.raises(ValueError):
        apply_delivery(
            state, DeliveryInput(wicket=True, wicket_type="bowled", extra_type="no_ball", extras=1)
        )


def test_prediction_bucket_and_scoring():
    assert bucket_for_runs(0) == "0-5"
    assert bucket_for_runs(5) == "0-5"
    assert bucket_for_runs(6) == "6-10"
    assert bucket_for_runs(10) == "6-10"
    assert bucket_for_runs(11) == "11+"
    assert bucket_for_runs(24) == "11+"

    assert score_prediction("0-5", 3) == ("0-5", 10)
    assert score_prediction("0-5", 7) == ("6-10", 3)
    assert score_prediction("0-5", 14) == ("11+", 0)
    assert score_prediction("6-10", 14) == ("11+", 3)
    assert score_prediction("11+", 18) == ("11+", 10)
    assert score_prediction("11+", 4) == ("0-5", 0)


def test_numeric_grounding_guardrail():
    facts = {"top_scorer": "V. Kohli", "runs": 42, "balls": 28, "strike_rate": 150.0}
    assert (
        is_numerically_grounded("V. Kohli leads with 42 runs off 28 balls (SR 150.0).", facts)
        is True
    )
    assert (
        is_numerically_grounded("V. Kohli leads with 42 runs off 28 balls (SR 150).", facts) is True
    )
    # Hallucinated number 99 must be rejected!
    assert is_numerically_grounded("V. Kohli has 99 runs in the match.", facts) is False


def test_intent_classifier():
    assert classify_intent("Who is the highest scorer?") == "highest_scorer"
    assert classify_intent("Who took the most wickets?") == "most_wickets"
    assert classify_intent("What is the current score?") == "current_score"
    assert classify_intent("What is the run rate?") == "run_rate"
    assert classify_intent("What happened in the previous over?") == "previous_over"
    assert classify_intent("Who will win the World Cup 2027?") == "unsupported"
    assert classify_intent("What is the weather forecast?") == "unsupported"
    assert classify_intent("What type of match is this?") == "match_info"
    assert classify_intent("Who won the toss?") == "toss"
    assert classify_intent("Who is the player of the match?") == "player_of_match"
    assert classify_intent("Who is batting right now?") == "current_players"


def test_deterministic_moderation():
    assert deterministic_moderation("What a cover drive!").allowed is True
    assert deterministic_moderation("You are a complete idiot").allowed is False
    assert deterministic_moderation("fuck this bowler").allowed is False
    # Regional Indian abusive slang blocked (Telugu / Hindi / Tamil / Kannada)
    assert deterministic_moderation("Reyy howle").allowed is False
    assert deterministic_moderation("gandu bowler").allowed is False
    assert deterministic_moderation("thevdiya").allowed is False


def test_text_to_sql_safety_validator():
    ok, sql, _ = validate_safe_select_sql(
        "SELECT striker, SUM(batter_runs) AS runs FROM balls GROUP BY striker"
    )
    assert ok is True
    assert "LIMIT 50" in sql

    # Forbidden tables (users / password hashes / chat_messages / outbox_events)
    assert validate_safe_select_sql("SELECT email, password_hash FROM users")[0] is False
    assert validate_safe_select_sql("SELECT text FROM chat_messages")[0] is False
    assert validate_safe_select_sql("SELECT payload FROM outbox_events")[0] is False

    # Mutating / multi-statement / comments / bypasses blocked
    assert validate_safe_select_sql("DROP TABLE balls")[0] is False
    assert validate_safe_select_sql("DELETE FROM predictions WHERE 1=1")[0] is False
    assert validate_safe_select_sql("SELECT * FROM balls; DROP TABLE balls")[0] is False
    assert validate_safe_select_sql("SELECT * FROM balls -- comment")[0] is False
    assert validate_safe_select_sql("PRAGMA table_info(users)")[0] is False
    assert validate_safe_select_sql("SELECT * FROM pragma_table_info('balls')")[0] is False
    assert validate_safe_select_sql("SELECT * FROM matches, users")[0] is False
    assert validate_safe_select_sql("SELECT user_id FROM predictions")[0] is False
    assert validate_safe_select_sql("SELECT * FROM predictions")[0] is False
    assert validate_safe_select_sql("SELECT * FROM sqlite_schema")[0] is False


def test_deterministic_commentary_always_single_line():
    evt = {
        "seq": 10,
        "over": 2,
        "ball": 4,
        "striker": "V. Kohli",
        "bowler": "M. Starc",
        "batter_runs": 6,
        "extras": 0,
        "extra_type": None,
        "total_runs": 6,
        "wicket": False,
        "score": {"runs": 22, "wickets": 0},
    }
    line = deterministic_ball_commentary(evt)
    assert "\n" not in line
    assert "V. Kohli" in line
    assert "M. Starc" in line
    assert "22/0" in line


def test_ai_provider_switching():
    # Auto prefers Groq when GROQ_API_KEY is present
    llm = build_llm_client(
        Settings(ai_provider="auto", groq_api_key="gsk_test", gemini_api_key="gem_test")
    )
    assert isinstance(llm, GroqClient)
    assert llm.provider_label == "groq:openai/gpt-oss-20b"

    # Explicit gemini switches to GeminiClient
    llm_gem = build_llm_client(
        Settings(ai_provider="gemini", groq_api_key="gsk_test", gemini_api_key="gem_test")
    )
    assert llm_gem.provider_label == "gemini:gemini-2.5-flash"

    # Explicit none disables external calls
    llm_none = build_llm_client(Settings(ai_provider="none", groq_api_key="gsk_test"))
    assert isinstance(llm_none, NoOpLLMClient)
    assert llm_none.is_configured is False
