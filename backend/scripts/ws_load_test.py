"""Standalone load test: connects N concurrent WebSocket clients and measures ball delivery latency.

Usage:
    python scripts/ws_load_test.py --url http://localhost:8000 --clients 50 \
        --admin-email admin@krikbuzz.live --admin-password AdminStrongPassword123!
"""
from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time

import httpx
import websockets


async def run_load_test(
    base_url: str,
    match_id: str,
    clients: int,
    admin_email: str,
    admin_password: str,
) -> None:
    ws_base = base_url.replace("https://", "wss://").replace("http://", "ws://").rstrip("/")
    async with httpx.AsyncClient(timeout=10.0) as hc:
        login = await hc.post(
            f"{base_url.rstrip('/')}/api/auth/login",
            json={"email": admin_email, "password": admin_password},
        )
        login.raise_for_status()
        token = login.json()["token"]
        match_resp = await hc.get(f"{base_url.rstrip('/')}/api/matches/{match_id}")
        match_resp.raise_for_status()
        start_seq = int(match_resp.json()["last_seq"])

    ws_url = f"{ws_base}/ws?matchId={match_id}&since={start_seq}"
    sockets = await asyncio.gather(*[websockets.connect(ws_url) for _ in range(clients)])
    target_seq = start_seq + 1

    try:
        async def wait_ball(ws):
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline:
                raw = await asyncio.wait_for(ws.recv(), timeout=5.0)
                msg = json.loads(raw)
                if msg.get("type") == "ball" and int(msg.get("seq", 0)) >= target_seq:
                    return time.monotonic()
            raise TimeoutError(f"Client missed seq >= {target_seq}")

        waiters = [asyncio.create_task(wait_ball(ws)) for ws in sockets]
        t0 = time.monotonic()
        async with httpx.AsyncClient(timeout=10.0) as hc:
            sim = await hc.post(
                f"{base_url.rstrip('/')}/api/matches/{match_id}/simulate",
                headers={"Authorization": f"Bearer {token}"},
                json={"count": 1, "batter_runs": 4},
            )
            sim.raise_for_status()

        arrivals = await asyncio.gather(*waiters)
        latencies_ms = sorted((t - t0) * 1000 for t in arrivals)
        p50 = statistics.median(latencies_ms)
        p95 = latencies_ms[int(len(latencies_ms) * 0.95) - 1]
        p99 = latencies_ms[-1]
        print(f"Clients: {clients} | Target seq: {target_seq}")
        print(f"Latency ms -> p50: {p50:.1f}ms | p95: {p95:.1f}ms | max: {p99:.1f}ms")
        assert p99 < 1000.0, f"Max latency {p99:.1f}ms exceeded 1000ms SLO!"
        print("PASS: All clients received the live ball in under 1 second.")
    finally:
        await asyncio.gather(*[ws.close() for ws in sockets], return_exceptions=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--match-id", default="demo")
    parser.add_argument("--clients", type=int, default=50)
    parser.add_argument("--admin-email", default="admin@krikbuzz.live")
    parser.add_argument("--admin-password", default="AdminStrongPassword123!")
    args = parser.parse_args()
    asyncio.run(
        run_load_test(args.url, args.match_id, args.clients, args.admin_email, args.admin_password)
    )


if __name__ == "__main__":
    main()
