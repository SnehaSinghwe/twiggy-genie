"""All eight tools over real Streamable HTTP, using the official MCP client."""
import asyncio, os, socket, subprocess, sys, time
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

BASE = "http://127.0.0.1:8765"

async def flow(token):
    async with streamablehttp_client(BASE + "/mcp", headers={"Authorization": f"Bearer {token}"}) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = (await s.list_tools()).tools
            assert len(tools) >= 8 and all(t.outputSchema for t in tools)
            async def call(name, **args):
                res = await s.call_tool(name, args)
                assert not res.isError, res.content[0].text
                return res.structuredContent
            rid = (await call("search_restaurants"))["result"][0]["id"]
            dish = (await call("get_menu", restaurant_id=rid))["result"][0]["id"]
            await call("add_to_cart", dish_id=dish)
            assert (await call("view_cart"))["lines"]
            assert (await s.call_tool("add_to_cart", {"dish_id": 5})).isError
            stale = (await call("preview_order"))["confirmation_id"]
            httpx.put(BASE + "/api/profile", json={"address": "new"}, headers={"Authorization": f"Bearer {token}"}).raise_for_status()
            assert (await s.call_tool("place_order", {"confirmation_id": stale})).isError
            cid = (await call("preview_order"))["confirmation_id"]
            oid = (await call("place_order", confirmation_id=cid))["order_id"]
            assert (await call("track_order", order_id=oid))["status"] == "PLACED"
            with httpx.stream("GET", f"{BASE}/api/orders/{oid}/events", headers={"Authorization": f"Bearer {token}"}) as ev:
                first = next(l for l in ev.iter_lines() if l.startswith("data: "))
                assert "PLACED" in first
            other = httpx.post(BASE + "/api/eval/token", json={"diet": "veg", "city": "Pune"}).json()["token"]
            assert httpx.get(f"{BASE}/api/orders/{oid}/events", headers={"Authorization": f"Bearer {other}"}).status_code == 404
            assert (await call("cancel_order", order_id=oid))["status"] == "CANCELLED"

async def consent():
    body = {"email": "a@b.co", "password": "long-password", "profile": {"diet": "veg", "city": "Pune", "budget": 2000}}
    token = httpx.post(BASE + "/api/signup", json=body).json()["token"]
    async with streamablehttp_client(BASE + "/mcp", headers={"Authorization": f"Bearer {token}"}) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            async def call(name, **args): return await s.call_tool(name, args)
            rid = (await call("search_restaurants")).structuredContent["result"][0]["id"]
            dish = (await call("get_menu", restaurant_id=rid)).structuredContent["result"][0]["id"]
            await call("add_to_cart", dish_id=dish)
            cid = (await call("preview_order")).structuredContent["confirmation_id"]
            assert (await call("place_order", confirmation_id=cid)).isError
            url = f"{BASE}/approve?id={cid}"
            shown = httpx.get(url)
            assert shown.headers["x-frame-options"] == "DENY" and "frame-ancestors 'none'" in shown.headers["content-security-policy"]
            assert httpx.post(url, data={"password": "wrong"}).status_code == 401
            assert (await call("place_order", confirmation_id=cid)).isError
            assert httpx.post(url, data={"password": "long-password"}).status_code == 200
            assert not (await call("place_order", confirmation_id=cid)).isError
    httpx.post(BASE + "/api/logout", headers={"Authorization": f"Bearer {token}"})
    assert httpx.post(BASE + "/mcp", headers={"Authorization": f"Bearer {token}"}).status_code == 401  # revoked
    for _ in range(5): assert httpx.post(BASE + "/api/login", json={"email": "a@b.co", "password": "nope"}).status_code == 401
    assert httpx.post(BASE + "/api/login", json={"email": "a@b.co", "password": "long-password"}).status_code == 429

async def race():
    token = httpx.post(BASE + "/api/eval/token", json={"diet": "nonveg", "city": "Pune"}).json()["token"]
    async def one(name, **args):
        async with streamablehttp_client(BASE + "/mcp", headers={"Authorization": f"Bearer {token}"}) as (r, w, _):
            async with ClientSession(r, w) as s:
                await s.initialize(); return await s.call_tool(name, args)
    rid = (await one("search_restaurants")).structuredContent["result"][0]["id"]
    dish = (await one("get_menu", restaurant_id=rid)).structuredContent["result"][0]["id"]
    await one("add_to_cart", dish_id=dish)
    cid = (await one("preview_order")).structuredContent["confirmation_id"]
    results = await asyncio.gather(one("place_order", confirmation_id=cid), one("place_order", confirmation_id=cid))
    assert sorted(r.isError for r in results) == [False, True]  # exactly one order from one confirmation
    oid = next(r for r in results if not r.isError).structuredContent["order_id"]
    results = await asyncio.gather(one("cancel_order", order_id=oid), one("cancel_order", order_id=oid))
    assert sorted(r.isError for r in results) == [False, True]  # cancelled exactly once

async def high_value():
    body = {"email": "big@b.co", "password": "long-password", "profile": {"diet": "nonveg", "city": "Pune", "budget": 100000}}
    token = httpx.post(BASE + "/api/signup", json=body).json()["token"]
    async with streamablehttp_client(BASE + "/mcp", headers={"Authorization": f"Bearer {token}"}) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            async def call(name, **args): return await s.call_tool(name, args)
            rid = (await call("search_restaurants")).structuredContent["result"][0]["id"]
            menu = (await call("get_menu", restaurant_id=rid)).structuredContent["result"]
            await call("add_to_cart", dish_id=max(menu, key=lambda d: d["price"])["id"], quantity=50)
            pv = (await call("preview_order")).structuredContent; cid = pv["confirmation_id"]; assert pv["total"] > 2000
            url = f"{BASE}/approve?id={cid}"
            assert (await call("place_order", confirmation_id=cid, confirm_high_value=True)).isError  # unapproved
            assert httpx.post(url, data={"password": "long-password"}).status_code == 200
            assert (await call("place_order", confirmation_id=cid, confirm_high_value=True)).isError  # no second approval
            assert httpx.post(url, data={"password": "long-password", "amount": "1"}).status_code == 400
            assert httpx.post(url, data={"password": "long-password", "amount": str(pv["total"])}).status_code == 200
            assert not (await call("place_order", confirmation_id=cid, confirm_high_value=True)).isError

def test_mcp_over_http(tmp_path):
    env = {**os.environ, "DB": str(tmp_path / "m.db"), "PORT": "8765", "TWIGGY_CLOCK": "13:00"}
    server = subprocess.Popen([sys.executable, "server.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try: socket.create_connection(("127.0.0.1", 8765), 0.2).close(); break
            except OSError: time.sleep(0.2)
        assert httpx.post(BASE + "/mcp", headers={"Authorization": "Bearer bad"}).status_code == 401
        token = httpx.post(BASE + "/api/eval/token", json={"diet": "veg", "city": "Pune", "budget": 2000}).json()["token"]
        asyncio.run(flow(token))
        asyncio.run(consent())
        asyncio.run(race())
        asyncio.run(high_value())
    finally:
        server.terminate(); server.wait()


def test_data_survives_a_server_restart(tmp_path):
    env = {**os.environ, "DB": str(tmp_path / "p.db"), "PORT": "8766", "TWIGGY_CLOCK": "13:00"}
    base = "http://127.0.0.1:8766"
    def start():
        p = subprocess.Popen([sys.executable, "server.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try: socket.create_connection(("127.0.0.1", 8766), 0.2).close(); return p
            except OSError: time.sleep(0.2)
        return p
    p = start()
    try:
        token = httpx.post(base + "/api/signup", json={"email": "keep@x.co", "password": "long-password",
                           "profile": {"diet": "veg", "city": "Pune", "address": "7 Persist Lane"}}).json()["token"]
    finally:
        p.terminate(); p.wait()
    p = start()
    try:
        got = httpx.get(base + "/api/profile", headers={"Authorization": f"Bearer {token}"}).json()
        assert got["address"] == "7 Persist Lane" and got["diet"] == "veg"  # token and profile survived the restart
        assert httpx.post(base + "/api/login", json={"email": "keep@x.co", "password": "long-password"}).status_code == 200
    finally:
        p.terminate(); p.wait()
