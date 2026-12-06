"""WebSocket chat load test (Locust has no native WS):
    python tests/load/ws_load.py --users 50 --messages 3
Raise CHAT_RATE_LIMIT / AUTH_RATE_LIMIT in .env first. Reports p50/p95 time-to-first-token."""
import argparse
import asyncio
import json
import secrets
import statistics
import time

import httpx
import websockets


async def one_user(api, origin, n_msgs, ttft, errors):
    email, pw = f"ws-{secrets.token_hex(5)}@example.com", "Load-Test-Passw0rd!"
    try:
        async with httpx.AsyncClient(base_url=api, timeout=30) as c:
            await c.post("/auth/register", json={"email": email, "password": pw})
            r = await c.post("/auth/login", data={"username": email, "password": pw})
            cookie = "; ".join(f"{k}={v}" for k, v in r.cookies.items())
        async with websockets.connect(api.replace("http", "ws", 1) + "/ws/chat",
                                      additional_headers={"Origin": origin, "Cookie": cookie}) as ws:
            for i in range(n_msgs):
                start, first = time.perf_counter(), None
                await ws.send(json.dumps({"message": f"Summarise the uploaded document. ({i})"}))
                while True:
                    ev = json.loads(await asyncio.wait_for(ws.recv(), 90))
                    if ev["type"] == "TEXT_MESSAGE_CONTENT" and first is None:
                        first = time.perf_counter() - start
                        ttft.append(first)
                    if ev["type"] == "RUN_ERROR":
                        errors.append(ev["message"])
                        break
                    if ev["type"] == "RUN_FINISHED":
                        break
    except Exception as e:
        errors.append(repr(e))


async def main(a):
    ttft, errors = [], []
    t0 = time.perf_counter()
    await asyncio.gather(*(one_user(a.api, a.origin, a.messages, ttft, errors) for _ in range(a.users)))
    print(f"users={a.users} messages={len(ttft)} errors={len(errors)} wall={time.perf_counter() - t0:.1f}s")
    if len(ttft) > 1:
        q = statistics.quantiles(ttft, n=20)
        print(f"time-to-first-token p50={statistics.median(ttft):.2f}s p95={q[18]:.2f}s")
    for e in errors[:5]:
        print("error:", e)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--origin", default="http://localhost:3000")
    ap.add_argument("--users", type=int, default=20)
    ap.add_argument("--messages", type=int, default=2)
    asyncio.run(main(ap.parse_args()))
