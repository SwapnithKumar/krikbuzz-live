import asyncio
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def live_app(tmp_path: Path):
    db_file = tmp_path / "ws_test.db"
    settings = Settings(
        app_env="test",
        database_url=f"sqlite:///{db_file}",
        redis_url="redis://127.0.0.1:6399/0",
        jwt_secret="test-secret-key-at-least-32-bytes-long-12345",
        simulator_enabled=False,
        gemini_api_key="",
        admin_email="admin@krikbuzz.live",
        admin_password="AdminStrongPassword123!",
    )
    app = create_app(settings)
    with TestClient(app) as client:
        yield app, client


def test_websocket_replay_recovers_missed_balls_in_order(live_app):
    _app, client = live_app
    admin = client.post(
        "/api/auth/login",
        json={"email": "admin@krikbuzz.live", "password": "AdminStrongPassword123!"},
    ).json()
    ah = {"Authorization": f"Bearer {admin['token']}"}

    # Generate 5 balls before reconnecting client joins
    client.post("/api/matches/demo/simulate", headers=ah, json={"count": 5, "batter_runs": 1})

    # Reconnect claiming last seen seq = 2 -> must receive seq 3, 4, 5 in strict order
    with client.websocket_connect("/ws?matchId=demo&since=2") as ws:
        replayed = [ws.receive_json() for _ in range(3)]
        assert [m["type"] for m in replayed] == ["ball", "ball", "ball"]
        assert [m["seq"] for m in replayed] == [3, 4, 5]

        # Now trigger ball 6 live -> must receive seq 6 without duplicates
        client.post("/api/matches/demo/simulate", headers=ah, json={"count": 1, "batter_runs": 6})
        live_msg = ws.receive_json()
        while live_msg["type"] != "ball":
            live_msg = ws.receive_json()
        assert live_msg["seq"] == 6
        assert live_msg["total_runs"] == 6


@pytest.mark.asyncio
async def test_50_concurrent_ws_clients_receive_ball_under_1s(tmp_path: Path):
    """Spins up real uvicorn in-process thread-free via sockets to verify 50 concurrent WS clients."""
    import httpx
    import uvicorn
    import websockets

    db_file = tmp_path / "ws_50.db"
    port = 18765
    settings = Settings(
        app_env="test",
        database_url=f"sqlite:///{db_file}",
        redis_url="redis://127.0.0.1:6399/0",
        jwt_secret="test-secret-key-at-least-32-bytes-long-12345",
        simulator_enabled=False,
        gemini_api_key="",
        admin_email="admin@krikbuzz.live",
        admin_password="AdminStrongPassword123!",
    )
    app = create_app(settings)
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    server_task = asyncio.create_task(server.serve())

    try:
        # Wait for server startup
        for _ in range(50):
            try:
                async with httpx.AsyncClient() as hc:
                    r = await hc.get(f"http://127.0.0.1:{port}/api/health")
                    if r.status_code == 200:
                        break
            except Exception:
                await asyncio.sleep(0.05)

        async with httpx.AsyncClient() as hc:
            login = await hc.post(
                f"http://127.0.0.1:{port}/api/auth/login",
                json={"email": "admin@krikbuzz.live", "password": "AdminStrongPassword123!"},
            )
            token = login.json()["token"]

        client_count = 50
        connections = await asyncio.gather(
            *[
                websockets.connect(f"ws://127.0.0.1:{port}/ws?matchId=demo&since=0")
                for _ in range(client_count)
            ]
        )

        try:

            async def wait_for_ball(ws):
                import json

                deadline = time.monotonic() + 2.0
                while time.monotonic() < deadline:
                    raw = await asyncio.wait_for(ws.recv(), timeout=2.0)
                    msg = json.loads(raw)
                    if msg.get("type") == "ball" and msg.get("seq") == 1:
                        return time.monotonic()
                raise AssertionError("Timed out waiting for seq=1")

            receivers = [asyncio.create_task(wait_for_ball(ws)) for ws in connections]
            t_send = time.monotonic()
            async with httpx.AsyncClient() as hc:
                sim = await hc.post(
                    f"http://127.0.0.1:{port}/api/matches/demo/simulate",
                    headers={"Authorization": f"Bearer {token}"},
                    json={"count": 1, "batter_runs": 4},
                )
                assert sim.status_code == 200

            arrivals = await asyncio.gather(*receivers)
            max_latency_s = max(t - t_send for t in arrivals)
            assert len(arrivals) == client_count
            assert max_latency_s < 1.0, f"Max delivery latency {max_latency_s:.3f}s exceeded 1.0s"
        finally:
            await asyncio.gather(*[ws.close() for ws in connections], return_exceptions=True)
    finally:
        server.should_exit = True
        await server_task
