"""Deployment configuration, production security defaults, and persistence across two independent processes."""
import asyncio, contextlib, os, pathlib, shutil, socket, subprocess, sys, time
import httpx, pytest, yaml
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

ROOT = pathlib.Path(__file__).parent
read = lambda f: (ROOT / f).read_text(encoding="utf-8")
SERVICES = {s["name"]: s for s in yaml.safe_load(read("render.yaml"))["services"]}
env_of = lambda s: {e["key"]: e for e in SERVICES[s]["envVars"]}

def test_render_services():
    for name, cmd, port in (("twiggy-mcp", "python server.py", "8000"), ("twiggy-genie", "python genie.py", "3000")):
        s = SERVICES[name]; env = env_of(name)
        assert s["type"] == "web" and s["runtime"] == "docker" and s["dockerfilePath"] == "./Dockerfile"
        assert s["dockerCommand"] == cmd and s["healthCheckPath"] == "/health" and s["plan"] != "free"
        assert env["PORT"]["value"] == port and env["PRODUCTION"]["value"] == "1" and env["ENABLE_EVAL_TOKEN"]["value"] == "0"
        assert "TWIGGY_CLOCK" not in env
    assert SERVICES["twiggy-mcp"]["region"] == SERVICES["twiggy-genie"]["region"]
    assert env_of("twiggy-genie")["MCP_HOSTPORT"]["fromService"] == {"type": "web", "name": "twiggy-mcp", "property": "hostport"}

def test_each_database_is_on_its_own_disk():
    disks = []
    for name, key in (("twiggy-mcp", "DB"), ("twiggy-genie", "SESSION_DB")):
        disk = SERVICES[name]["disk"]; disks.append(disk["name"])
        assert env_of(name)[key]["value"].startswith(disk["mountPath"] + "/")
    assert len(set(disks)) == 2
    compose = yaml.safe_load(read("docker-compose.yml"))["services"]
    assert compose["mcp"]["volumes"] != compose["genie"]["volumes"]

def test_secrets_stay_on_the_server():
    assert env_of("twiggy-genie")["GEMINI_API_KEY"] == {"key": "GEMINI_API_KEY", "sync": False}
    assert "GEMINI_API_KEY" not in env_of("twiggy-mcp")
    assert "GEMINI" not in read("static/index.html")
    assert "\nGEMINI_API_KEY=\n" in read(".env.example")
    assert ".env" in read(".dockerignore").split() and ".env" in read(".gitignore").split()

def free_port():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]

@contextlib.contextmanager
def run(script, cwd, port, **env):
    clean = {k: v for k, v in os.environ.items() if k not in
             ("DB", "SESSION_DB", "PRODUCTION", "ENABLE_EVAL_TOKEN", "PUBLIC_URL", "MCP_URL", "MCP_HOSTPORT", "TWIGGY_CLOCK")}
    p = subprocess.Popen([sys.executable, script], cwd=cwd, env={**clean, "PORT": str(port), **env},
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            with contextlib.suppress(httpx.HTTPError):
                if httpx.get(f"http://127.0.0.1:{port}/health", timeout=1).status_code == 200: break
            time.sleep(0.1)
        else: pytest.fail(script + " did not become healthy")
        yield f"http://127.0.0.1:{port}"
    finally:
        p.terminate(); p.wait()

@pytest.fixture
def image(tmp_path):
    """Only the files the Dockerfile copies, so a missing COPY fails here."""
    out = tmp_path / "app"; out.mkdir()
    for line in read("Dockerfile").splitlines():
        if line.startswith("COPY "):
            *sources, _ = line.split()[1:]
            for f in sources:
                src = ROOT / f
                shutil.copytree(src, out / f) if src.is_dir() else shutil.copy(src, out / f)
    return out

def mcp_call(base, token, *calls):
    async def go():
        async with streamablehttp_client(base + "/mcp", headers={"Authorization": f"Bearer {token}"}) as (r, w, _):
            async with ClientSession(r, w) as s:
                await s.initialize()
                return [await s.call_tool(n, a) for n, a in calls]
    return asyncio.run(go())

SIGNUP = {"email": "p@x.co", "password": "long-password", "profile": {"diet": "nonveg", "city": "Pune", "budget": 100000}}
OPEN = {"TWIGGY_CLOCK": "13:00"}  # test only

def first_dish(base, token):
    return mcp_call(base, token, ("search_dishes", {}))[0].structuredContent["result"][0]["id"]

def test_production_rejects_eval_accounts_and_keeps_human_approval(image, tmp_path):
    db = str(tmp_path / "disk" / "twiggy.db"); os.mkdir(tmp_path / "disk"); port = free_port()
    body = {"diet": "nonveg", "city": "Pune"}
    with run("server.py", image, port, DB=db, **OPEN) as base:  # before the switch: an eval account exists
        old = httpx.post(base + "/api/eval/token", json=body).json()["token"]
    for flag in ({}, {"ENABLE_EVAL_TOKEN": ""}, {"ENABLE_EVAL_TOKEN": "0"}, {"ENABLE_EVAL_TOKEN": "false"}, {"ENABLE_EVAL_TOKEN": "1"}):
        with run("server.py", image, port, DB=db, PRODUCTION="1", RENDER_EXTERNAL_URL="https://mcp.example.test", **flag, **OPEN) as base:
            assert httpx.post(base + "/api/eval/token", json=body).status_code == (200 if flag.get("ENABLE_EVAL_TOKEN") == "1" else 404)
            dish = first_dish(base, old)
            _, pv = mcp_call(base, old, ("add_to_cart", {"dish_id": dish}), ("preview_order", {}))
            placed = mcp_call(base, old, ("place_order", {"confirmation_id": pv.structuredContent["confirmation_id"]}))[0]
            assert placed.isError and "signed-up account" in placed.content[0].text
            mcp_call(base, old, ("clear_cart", {}))
    with run("server.py", image, port, DB=db, PRODUCTION="1", PUBLIC_URL="https://shop.example.test/", **OPEN) as base:
        token = httpx.post(base + "/api/signup", json=SIGNUP).json()["token"]
        _, pv = mcp_call(base, token, ("add_to_cart", {"dish_id": first_dish(base, token)}), ("preview_order", {}))
        cid = pv.structuredContent["confirmation_id"]
        assert pv.structuredContent["approval_url"] == f"https://shop.example.test/approve?id={cid}"
        assert mcp_call(base, token, ("place_order", {"confirmation_id": cid}))[0].isError
        assert httpx.post(base + f"/approve?id={cid}", data={"password": "long-password"}).status_code == 200
        assert not mcp_call(base, token, ("place_order", {"confirmation_id": cid}))[0].isError

@pytest.mark.parametrize("url", ["", "http://insecure.example.test"])
def test_production_refuses_to_start_without_https(image, tmp_path, url):
    p = subprocess.run([sys.executable, "server.py"], cwd=image, capture_output=True, text=True, timeout=30,
                       env={**os.environ, "DB": str(tmp_path / "x.db"), "PRODUCTION": "1", "PUBLIC_URL": url, "RENDER_EXTERNAL_URL": ""})
    assert p.returncode != 0 and "https PUBLIC_URL" in p.stderr

def test_two_services_start_link_and_persist(image, tmp_path):
    a, b = tmp_path / "mcp-disk", tmp_path / "genie-disk"; a.mkdir(); b.mkdir()
    mp, gp = free_port(), free_port()
    mcp_env = {"DB": str(a / "twiggy.db"), **OPEN}
    # a non-localhost Host header, as on Render's private network
    genie_env = {"SESSION_DB": str(b / "sessions.db"), "MCP_HOSTPORT": f"127.0.0.2:{mp}"}
    with run("genie.py", image, gp, **genie_env) as web:
        assert httpx.get(web + "/health/mcp").status_code == 503  # starts alone, reports the missing backend
    with run("server.py", image, mp, **mcp_env) as api, run("genie.py", image, gp, **genie_env) as web:
        assert httpx.get(web + "/health/mcp").status_code == 200
        r = httpx.post(web + "/api/signup", json=SIGNUP); assert r.status_code == 200
        token = r.json()["token"]
        cart = httpx.post(web + "/tool", json={"token": token, "name": "add_to_cart", "args": {"dish_id": first_dish(api, token), "quantity": 1}})
        assert cart.json()["total"] > 0
        cid = mcp_call(api, token, ("preview_order", {}))[0].structuredContent["confirmation_id"]
        httpx.post(api + f"/approve?id={cid}", data={"password": "long-password"}).raise_for_status()
        oid = mcp_call(api, token, ("place_order", {"confirmation_id": cid}))[0].structuredContent["order_id"]
        for url in (web + "/", web + "/api/profile", api + "/api/profile"):  # same-origin only: no CORS grant
            got = httpx.get(url, headers={"Origin": "https://evil.example.test"})
            assert "access-control-allow-origin" not in got.headers
        subprocess.run([sys.executable, "-c", "import genie; genie.save_session('k', {'history': [], 'pending': None, 'mark': 1})"],
                       cwd=image, env={**os.environ, **genie_env}, check=True)
    with run("server.py", image, mp, **mcp_env), run("genie.py", image, gp, **genie_env) as web:  # restart both
        assert httpx.get(web + "/api/profile", headers={"Authorization": f"Bearer {token}"}).json()["city"] == "Pune"
        assert httpx.post(web + "/api/login", json=SIGNUP).status_code == 200
        order = httpx.post(web + "/tool", json={"token": token, "name": "track_order", "args": {"order_id": oid}}).json()
        assert order["order_id"] == oid
    out = subprocess.run([sys.executable, "-c", "import genie; print(genie.load_session('k')['mark'])"],
                         cwd=image, env={**os.environ, **genie_env}, check=True, capture_output=True, text=True)
    assert out.stdout.strip() == "1"
    assert not list(image.glob("*.db"))  # nothing written outside the mounted disks
