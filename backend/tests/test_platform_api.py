"""Integration tests for multi-format platform APIs: tournaments, teams, players, analytics, strategist, predictions, preferences, providers."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture()
def platform_client(tmp_path: Path):
    db_file = tmp_path / "platform.db"
    settings = Settings(
        app_env="test",
        database_url=f"sqlite:///{db_file}",
        redis_url="redis://127.0.0.1:6399/0",
        simulator_enabled=False,
        ai_provider="none",
    )
    app = create_app(settings)
    with TestClient(app) as client:
        yield client


def test_formats_and_providers_endpoints(platform_client: TestClient):
    r_fmt = platform_client.get("/api/formats")
    assert r_fmt.status_code == 200
    keys = {f["format_type"] for f in r_fmt.json()["formats"]}
    assert {
        "TEST",
        "ODI",
        "T20",
        "T10",
        "HUNDRED",
        "FIRST_CLASS",
        "LIST_A",
        "WOMENS_T20",
        "YOUTH_T20",
    }.issubset(keys)

    r_prov = platform_client.get("/api/providers/status")
    assert r_prov.status_code == 200
    provs = r_prov.json()["providers"]
    assert any(p["mode"] == "demo_simulation" and p["status"] == "healthy" for p in provs)
    assert any(p["mode"] == "live_feed" and p["status"] == "unconfigured" for p in provs)


def test_multi_format_seed_matches_present(platform_client: TestClient):
    r = platform_client.get("/api/matches")
    assert r.status_code == 200
    matches = r.json()["matches"]
    formats = {m["format"] for m in matches}
    assert {"T20", "TEST", "ODI", "HUNDRED"}.issubset(formats)

    test_match = next(m for m in matches if m["id"] == "ind-eng-test")
    assert len(test_match["innings_scores"]) == 3
    assert test_match["lead_deficit_text"] is not None
    assert test_match["data_source"] == "demo_simulation"

    odi_match = next(m for m in matches if m["id"] == "aus-nz-odi")
    assert odi_match["dls_applied"] is True
    assert odi_match["revised_target"] == 212


def test_tournaments_standings_teams_and_players(platform_client: TestClient):
    r_t = platform_client.get("/api/tournaments")
    assert r_t.status_code == 200
    comps = r_t.json()["tournaments"]
    assert len(comps) >= 3

    r_detail = platform_client.get("/api/tournaments/kpl-t20-2026")
    assert r_detail.status_code == 200
    standings = r_detail.json()["standings"]
    assert len(standings) == 4
    assert standings[0]["team_name"] == "India XI"
    assert standings[0]["points"] == 6
    assert isinstance(standings[0]["net_run_rate"], float)

    r_teams = platform_client.get("/api/teams")
    assert r_teams.status_code == 200
    assert len(r_teams.json()["teams"]) >= 7

    r_team = platform_client.get("/api/teams/team-ind")
    assert r_team.status_code == 200
    assert r_team.json()["code"] == "IND"
    assert len(r_team.json()["squad"]) == 11

    r_player = platform_client.get("/api/players/ind-kohli")
    assert r_player.status_code == 200
    p = r_player.json()
    assert p["name"] == "V. Kohli"
    assert p["totals"]["runs"] > 0
    assert "format_stats" in p


def test_analytics_and_strategist_endpoints(platform_client: TestClient):
    r_an = platform_client.get("/api/matches/ind-eng-test/analytics")
    assert r_an.status_code == 200
    an = r_an.json()
    assert an["spatial_telemetry_mode"] == "simulated_estimate"
    assert len(an["innings"]) == 3
    assert len(an["turning_points"]) >= 1
    assert len(an["innings"][0]["wagon_wheel"]) > 0
    assert len(an["innings"][0]["pitch_map"]) > 0

    r_st = platform_client.get("/api/matches/ind-eng-test/strategist")
    assert r_st.status_code == 200
    st = r_st.json()
    assert st["verified_stats"]
    assert st["calculated_insights"]
    assert st["model_estimates"]
    assert st["tactical_suggestions"]
    assert "estimate" in st["disclaimer"].lower()


def test_advanced_predictions_and_preferences_auth(platform_client: TestClient):
    # Sign up fan
    s = platform_client.post(
        "/api/auth/signup",
        json={"name": "Aria Fan", "email": "aria@example.com", "password": "Password123!"},
    )
    assert s.status_code == 201
    token = s.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Markets list is public
    m_res = platform_client.get("/api/matches/demo/predictions/markets")
    assert m_res.status_code == 200
    assert len(m_res.json()["markets"]) >= 4

    # Submit market prediction
    p_res = platform_client.post(
        "/api/matches/demo/predictions/markets",
        headers=headers,
        json={"market_type": "match_winner", "selection": "India XI", "innings": 1},
    )
    assert p_res.status_code == 201

    # Duplicate rejected
    dup = platform_client.post(
        "/api/matches/demo/predictions/markets",
        headers=headers,
        json={"market_type": "match_winner", "selection": "Australia XI", "innings": 1},
    )
    assert dup.status_code == 409

    # Preferences save & read
    pref_put = platform_client.put(
        "/api/me/preferences",
        headers=headers,
        json={
            "favorite_teams": ["India XI"],
            "favorite_players": ["ind-kohli"],
            "followed_matches": ["demo", "ind-eng-test"],
            "notify_wickets": True,
            "notify_milestones": True,
        },
    )
    assert pref_put.status_code == 200
    assert pref_put.json()["favorite_teams"] == ["India XI"]

    pref_get = platform_client.get("/api/me/preferences", headers=headers)
    assert pref_get.status_code == 200
    assert "ind-eng-test" in pref_get.json()["followed_matches"]

    # Unauthenticated preference read rejected
    assert platform_client.get("/api/me/preferences").status_code == 401


def test_market_prediction_validation_and_settlement(platform_client):
    signup = platform_client.post(
        "/api/auth/signup",
        json={
            "name": "Market Tester",
            "email": "market_tester@example.com",
            "password": "Password123!",
        },
    )
    assert signup.status_code == 201
    fan_headers = {"Authorization": f"Bearer {signup.json()['token']}"}

    # Invalid option rejected
    bad = platform_client.post(
        "/api/matches/demo/predictions/markets",
        headers=fan_headers,
        json={"market_type": "next_boundary", "selection": "BOGUS", "innings": 1},
    )
    assert bad.status_code == 422

    # Valid live-event predictions
    b_pred = platform_client.post(
        "/api/matches/demo/predictions/markets",
        headers=fan_headers,
        json={"market_type": "next_boundary", "selection": "FOUR (4)", "innings": 1},
    )
    assert b_pred.status_code == 201

    w_pred = platform_client.post(
        "/api/matches/demo/predictions/markets",
        headers=fan_headers,
        json={"market_type": "next_wicket", "selection": "Yes (≤ 2 overs)", "innings": 1},
    )
    assert w_pred.status_code == 201

    # Admin simulates a FOUR and a WICKET -> both markets settle automatically
    admin_login = platform_client.post(
        "/api/auth/login",
        json={"email": "admin@krikbuzz.live", "password": "AdminStrongPassword123!"},
    )
    assert admin_login.status_code == 200
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['token']}"}

    sim_four = platform_client.post(
        "/api/matches/demo/simulate",
        headers=admin_headers,
        json={"batter_runs": 4, "count": 1},
    )
    assert sim_four.status_code == 200

    sim_wkt = platform_client.post(
        "/api/matches/demo/simulate",
        headers=admin_headers,
        json={"wicket": True, "wicket_type": "caught", "count": 1},
    )
    assert sim_wkt.status_code == 200

    mine = platform_client.get("/api/matches/demo/predictions/markets/me", headers=fan_headers)
    assert mine.status_code == 200
    by_type = {p["market_type"]: p for p in mine.json()["predictions"]}
    assert by_type["next_boundary"]["status"] == "scored"
    assert by_type["next_boundary"]["actual_outcome"] == "FOUR (4)"
    assert by_type["next_boundary"]["points"] == 10

    assert by_type["next_wicket"]["status"] == "scored"
    assert by_type["next_wicket"]["actual_outcome"] == "Yes (≤ 2 overs)"
    assert by_type["next_wicket"]["points"] == 15


def test_strategist_rejects_ungrounded_llm_numbers(platform_client):
    from app.db.session import session_scope
    from app.models import Match
    from app.services.ai.strategist import generate_match_strategy

    class FakeHallucinatingLLM:
        is_configured = True
        provider_label = "fake-llm"
        model = "fake"

        async def generate_json(self, *args, **kwargs):
            return {
                "headline": "Fake 99999 runs headline",
                "direct_answer": "Score is 88888/9",
                "tactical_suggestions": ["Target 77777 runs in next over."],
            }

    import asyncio

    with session_scope() as db:
        match = db.get(Match, "demo")
        assert match is not None
        report = asyncio.run(generate_match_strategy(db, match, FakeHallucinatingLLM()))
    assert report["provider"] == "deterministic"
    assert "99999" not in report["headline"]
    assert report["direct_answer"] is None
    assert all("77777" not in s for s in report["tactical_suggestions"])


def test_text_to_sql_blocks_aliased_predictions_wildcard():
    from app.services.ai.text_to_sql import validate_safe_select_sql

    for bad_sql in (
        "SELECT * FROM predictions",
        "SELECT p.* FROM predictions p",
        "SELECT predictions.* FROM predictions",
        "SELECT m.name, p.* FROM matches m JOIN predictions p ON p.match_id = m.id",
    ):
        ok, _, reason = validate_safe_select_sql(bad_sql)
        assert not ok, f"Expected rejection for: {bad_sql}"
        assert "Wildcard" in reason

    ok_count, _, _ = validate_safe_select_sql("SELECT COUNT(*) FROM predictions")
    assert ok_count is True


def test_dead_ball_excluded_from_analytics_balls_faced(platform_client):
    from app.db.session import session_scope
    from app.services.analytics import compute_match_analytics
    from app.services.match_engine import commit_delivery
    from app.services.scoring import DeliveryInput

    with session_scope() as db:
        before = compute_match_analytics(db, "demo")
        before_balls = sum(b["balls"] for b in before["innings"][0]["batters"])
        commit_delivery(
            db,
            "demo",
            DeliveryInput(
                is_dead_ball=True,
                striker="R. Sharma",
                non_striker="V. Kohli",
                bowler="M. Starc",
            ),
        )
        after = compute_match_analytics(db, "demo")
        after_balls = sum(b["balls"] for b in after["innings"][0]["batters"])
        assert after_balls == before_balls


def test_market_prediction_defaults_innings_to_current_innings(platform_client):
    from app.db.session import session_scope
    from app.models import Match

    signup = platform_client.post(
        "/api/auth/signup",
        json={
            "name": "Innings Tester",
            "email": "innings_tester@example.com",
            "password": "Password123!",
        },
    )
    assert signup.status_code == 201
    headers = {"Authorization": f"Bearer {signup.json()['token']}"}

    with session_scope() as db:
        match = db.get(Match, "demo")
        assert match is not None
        match.current_innings = 2
        db.commit()

    # Omitting innings uses match.current_innings (2) instead of failing with 409
    ok_res = platform_client.post(
        "/api/matches/demo/predictions/markets",
        headers=headers,
        json={"market_type": "match_winner", "selection": "India XI"},
    )
    assert ok_res.status_code == 201
    assert ok_res.json()["innings"] == 2

    # Explicitly submitting a completed innings still returns 409
    old_res = platform_client.post(
        "/api/matches/demo/predictions/markets",
        headers=headers,
        json={"market_type": "next_boundary", "selection": "FOUR (4)", "innings": 1},
    )
    assert old_res.status_code == 409

