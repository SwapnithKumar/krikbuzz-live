from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.session import session_scope
from app.main import create_app
from app.models import Match, User
from app.services.match_engine import commit_delivery
from app.services.scoring import DeliveryInput


@pytest.fixture
def client(tmp_path: Path):
    db_file = tmp_path / "test_krikbuzz.db"
    settings = Settings(
        app_env="test",
        database_url=f"sqlite:///{db_file}",
        redis_url="redis://127.0.0.1:6399/0",  # unreachable -> exercises clean fallback
        jwt_secret="test-secret-key-at-least-32-bytes-long-12345",
        simulator_enabled=False,
        gemini_api_key="",
        admin_email="admin@krikbuzz.live",
        admin_password="AdminStrongPassword123!",
        chat_rate_limit_max=5,
        chat_rate_limit_window_seconds=10,
    )
    app = create_app(settings)
    with TestClient(app) as c:
        yield c


def _signup(client: TestClient, email: str, name: str, password: str = "StrongPass123!", **extra):
    body = {"email": email, "name": name, "password": password, **extra}
    resp = client.post("/api/auth/signup", json=body)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _login(client: TestClient, email: str, password: str):
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_health_exact_contract(client: TestClient):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_auth_signup_forces_fan_and_hashes_password(client: TestClient):
    data = _signup(client, "fan1@example.com", "Fan One", role="admin")
    assert data["user"]["role"] == "fan"
    assert "password_hash" not in data["user"]
    assert data["token"]

    # Confirm DB stores Argon2 hash, never plaintext
    with session_scope() as db:
        user = db.get(User, data["user"]["id"])
        assert user is not None
        assert user.role == "fan"
        assert user.password_hash.startswith("$argon2")
        assert "StrongPass123!" not in user.password_hash

    # Login succeeds
    login_data = _login(client, "fan1@example.com", "StrongPass123!")
    assert login_data["user"]["id"] == data["user"]["id"]

    # Duplicate email returns 409
    dup = client.post(
        "/api/auth/signup",
        json={"email": "fan1@example.com", "name": "Dup", "password": "StrongPass123!"},
    )
    assert dup.status_code == 409

    # Wrong password returns 401
    bad = client.post("/api/auth/login", json={"email": "fan1@example.com", "password": "wrong"})
    assert bad.status_code == 401


def test_simulate_endpoint_rbac(client: TestClient):
    # Unauthenticated -> 401
    assert client.post("/api/matches/demo/simulate").status_code == 401

    # Fan -> 403
    fan = _signup(client, "fan@example.com", "Regular Fan")
    fan_headers = {"Authorization": f"Bearer {fan['token']}"}
    assert client.post("/api/matches/demo/simulate", headers=fan_headers).status_code == 403

    # Admin -> 200
    admin = _login(client, "admin@krikbuzz.live", "AdminStrongPassword123!")
    admin_headers = {"Authorization": f"Bearer {admin['token']}"}
    resp = client.post(
        "/api/matches/demo/simulate",
        headers=admin_headers,
        json={"count": 1, "batter_runs": 4},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["generated"] == 1
    assert body["balls"][0]["seq"] == 1
    assert body["balls"][0]["total_runs"] == 4


def test_predictions_locking_scoring_and_leaderboard(client: TestClient):
    fan_a = _signup(client, "alice@example.com", "Alice")
    fan_b = _signup(client, "bob@example.com", "Bob")
    fan_c = _signup(client, "charlie@example.com", "Charlie")
    admin = _login(client, "admin@krikbuzz.live", "AdminStrongPassword123!")

    h_a = {"Authorization": f"Bearer {fan_a['token']}"}
    h_b = {"Authorization": f"Bearer {fan_b['token']}"}
    h_c = {"Authorization": f"Bearer {fan_c['token']}"}
    h_admin = {"Authorization": f"Bearer {admin['token']}"}

    # Before over 1 starts, all three predict over 1
    assert (
        client.post(
            "/api/matches/demo/predictions",
            headers=h_a,
            json={"innings": 1, "over": 1, "bucket": "6-10"},
        ).status_code
        == 201
    )
    # Duplicate prediction -> 409
    assert (
        client.post(
            "/api/matches/demo/predictions",
            headers=h_a,
            json={"innings": 1, "over": 1, "bucket": "11+"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/matches/demo/predictions",
            headers=h_b,
            json={"innings": 1, "over": 1, "bucket": "0-5"},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/matches/demo/predictions",
            headers=h_c,
            json={"innings": 1, "over": 1, "bucket": "11+"},
        ).status_code
        == 201
    )

    # Bowl 1 ball of over 1 -> over 1 is now LOCKED
    client.post(
        "/api/matches/demo/simulate",
        headers=h_admin,
        json={"count": 1, "batter_runs": 1},
    )
    late_fan = _signup(client, "late@example.com", "Late")
    assert (
        client.post(
            "/api/matches/demo/predictions",
            headers={"Authorization": f"Bearer {late_fan['token']}"},
            json={"innings": 1, "over": 1, "bucket": "0-5"},
        ).status_code
        == 409
    )

    # Bowl 5 more balls: 1+1+1+1+1 = 6 total runs in over 1 -> bucket "6-10"
    client.post(
        "/api/matches/demo/simulate",
        headers=h_admin,
        json={"count": 5, "batter_runs": 1},
    )

    lb = client.get("/api/matches/demo/leaderboard").json()["leaderboard"]
    by_name = {row["username"]: row for row in lb}
    assert by_name["Alice"]["total_points"] == 10
    assert by_name["Alice"]["accuracy_pct"] == 100.0
    assert by_name["Alice"]["rank"] == 1
    assert by_name["Bob"]["total_points"] == 3  # adjacent
    assert by_name["Charlie"]["total_points"] == 3  # adjacent

    # Verify history endpoint
    me_a = client.get("/api/matches/demo/predictions/me", headers=h_a).json()
    assert me_a["total_points"] == 10
    assert me_a["predictions"][0]["actual_bucket"] == "6-10"


def test_chat_moderation_and_rate_limit(client: TestClient):
    fan = _signup(client, "chatter@example.com", "Chatter")
    headers = {"Authorization": f"Bearer {fan['token']}"}

    # Abusive message rejected with HTTP 422 before persistence
    bad = client.post(
        "/api/matches/demo/chat",
        headers=headers,
        json={"text": "You are a complete idiot"},
    )
    assert bad.status_code == 422

    # 5 clean messages succeed (moderation doesn't count against? wait: rate check runs first so 1 blocked + 4 ok -> let's test fresh user)
    clean_fan = _signup(client, "clean@example.com", "Clean Fan")
    ch = {"Authorization": f"Bearer {clean_fan['token']}"}
    for i in range(5):
        r = client.post("/api/matches/demo/chat", headers=ch, json={"text": f"Great shot #{i}!"})
        assert r.status_code == 201, r.text

    # 6th message within 10 seconds -> HTTP 429
    limited = client.post("/api/matches/demo/chat", headers=ch, json={"text": "One too many!"})
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers

    # Chat history excludes the blocked message
    history = client.get("/api/matches/demo/chat").json()["messages"]
    assert len(history) == 5
    assert all("idiot" not in m["text"].lower() for m in history)


def test_ask_the_match_grounded_and_refusals(client: TestClient):
    fan = _signup(client, "asker@example.com", "Asker")
    admin = _login(client, "admin@krikbuzz.live", "AdminStrongPassword123!")
    fh = {"Authorization": f"Bearer {fan['token']}"}
    ah = {"Authorization": f"Bearer {admin['token']}"}

    # Bowl a few known balls: 4, 6, wide(1), wicket
    client.post("/api/matches/demo/simulate", headers=ah, json={"count": 1, "batter_runs": 4})
    client.post("/api/matches/demo/simulate", headers=ah, json={"count": 1, "batter_runs": 6})
    client.post(
        "/api/matches/demo/simulate",
        headers=ah,
        json={"count": 1, "extras": 1, "extra_type": "wide"},
    )
    client.post(
        "/api/matches/demo/simulate",
        headers=ah,
        json={"count": 1, "wicket": True, "wicket_type": "bowled"},
    )

    score_ans = client.post(
        "/api/matches/demo/ask", headers=fh, json={"question": "What is the current score?"}
    ).json()
    assert "11/1" in score_ans["answer"]
    assert score_ans["grounded"] is True

    top_ans = client.post(
        "/api/matches/demo/ask", headers=fh, json={"question": "Who is the highest scorer?"}
    ).json()
    assert "R. Sharma" in top_ans["answer"]
    assert "10 run(s)" in top_ans["answer"]
    assert "3 ball(s)" in top_ans["answer"]

    wkt_ans = client.post(
        "/api/matches/demo/ask", headers=fh, json={"question": "Who took the most wickets?"}
    ).json()
    assert "M. Starc" in wkt_ans["answer"]
    assert "1" in wkt_ans["answer"]

    # Target in innings 1 must refuse cleanly
    target_ans = client.post(
        "/api/matches/demo/ask", headers=fh, json={"question": "What is the target?"}
    ).json()
    assert target_ans["grounded"] is False
    assert "no target" in target_ans["answer"].lower()

    # Unsupported question must refuse cleanly without inventing numbers
    unsup = client.post(
        "/api/matches/demo/ask",
        headers=fh,
        json={"question": "Who will win the World Cup 2030?"},
    ).json()
    assert unsup["grounded"] is False
    assert unsup["intent"] == "unsupported"


def test_cycle_rollover_preserves_monotonic_seq(client: TestClient):
    with session_scope() as db:
        match = db.get(Match, "demo")
        assert match is not None
        match.overs_per_innings = 1
        db.commit()

        # Innings 1: 6 legal balls
        for _ in range(6):
            commit_delivery(
                db,
                "demo",
                DeliveryInput(
                    batter_runs=2, striker="R. Sharma", non_striker="V. Kohli", bowler="M. Starc"
                ),
            )
        db.refresh(match)
        assert match.current_innings == 2
        assert match.current_cycle == 1
        assert match.last_seq == 6

        # Innings 2: 6 legal balls (target=13, 1 run each -> completes 1 over)
        for _ in range(6):
            commit_delivery(
                db,
                "demo",
                DeliveryInput(
                    batter_runs=1, striker="T. Head", non_striker="D. Warner", bowler="J. Bumrah"
                ),
            )
        db.refresh(match)
        assert match.current_cycle == 2
        assert match.current_innings == 1
        assert match.last_seq == 12

    resp = client.get("/api/matches/demo/balls?since=0")
    seqs = [b["seq"] for b in resp.json()["balls"]]
    assert seqs == list(range(1, 13))

    # Player of the Match & match result must be populated after cycle completion
    match_data = client.get("/api/matches/demo").json()
    assert match_data["player_of_match_id"] == "ind-rohit"
    assert match_data["player_of_match_name"] == "R. Sharma"
    assert match_data["result_text"] == "India XI won by 6 run(s)"


def test_players_metadata_event_visuals_and_chat_soft_delete(client: TestClient):
    # Match includes Cricbuzz-style metadata & toss details
    match = client.get("/api/matches/demo").json()
    assert match["series_name"] == "Krikbuzz Premier Series 2026"
    assert match["venue"] == "Wankhede Stadium, Mumbai"
    assert match["format"] == "T20"
    assert match["toss_winner"] == "India XI"
    assert match["toss_decision"] == "bat"

    # Normalized squad endpoint returns 22 players across both teams
    players_resp = client.get("/api/matches/demo/players")
    assert players_resp.status_code == 200
    players = players_resp.json()["players"]
    assert len(players) == 22

    # Admin triggers a SIX -> ball carries player IDs, event_tag='six', and moment card SVG
    admin = _login(client, "admin@krikbuzz.live", "AdminStrongPassword123!")
    ah = {"Authorization": f"Bearer {admin['token']}"}
    sim = client.post(
        "/api/matches/demo/simulate",
        headers=ah,
        json={"count": 1, "batter_runs": 6},
    ).json()
    ball = sim["balls"][0]
    assert ball["event_tag"] == "six"
    assert ball["image_url"] == "/moments/six.svg"
    assert ball["striker_id"] == "ind-rohit"
    assert ball["bowler_id"] == "aus-starc"

    # Fan posts chat; admin soft-deletes it; fan cannot delete (403)
    fan = _signup(client, "modfan@example.com", "Mod Fan")
    fh = {"Authorization": f"Bearer {fan['token']}"}
    msg = client.post("/api/matches/demo/chat", headers=fh, json={"text": "Hello stadium!"}).json()
    assert client.delete(f"/api/matches/demo/chat/{msg['id']}", headers=fh).status_code == 403
    assert client.delete(f"/api/matches/demo/chat/{msg['id']}", headers=ah).status_code == 200
    history = client.get("/api/matches/demo/chat").json()["messages"]
    assert all(m["id"] != msg["id"] for m in history)


def test_only_demo_can_run(client: TestClient):
    matches = client.get("/api/matches").json()["matches"]
    assert [m["id"] for m in matches if m["status"] == "live"] == ["demo"]
    admin = _login(client, "admin@krikbuzz.live", "AdminStrongPassword123!")
    for match in matches:
        if match["id"] == "demo":
            continue
        response = client.post(
            f"/api/matches/{match['id']}/simulate",
            headers={"Authorization": f"Bearer {admin['token']}"},
            json={"count": 1},
        )
        assert response.status_code == 409
    with session_scope() as db:
        with pytest.raises(ValueError, match="active live match"):
            commit_delivery(db, "ind-eng-test", DeliveryInput(batter_runs=1))
