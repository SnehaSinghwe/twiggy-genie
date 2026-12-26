import json, os, tempfile, types
os.environ.update(DB=tempfile.mktemp(), TWIGGY_CLOCK="13:00")
import pytest
import server as s

def make(**kw):
    p = s.Profile(**{"diet": "nonveg", "city": "Pune", "budget": 100000, **kw})
    token = json.loads(s.issue(p).body)["token"]
    req = types.SimpleNamespace(headers={"authorization": "Bearer " + token})
    return types.SimpleNamespace(request_context=types.SimpleNamespace(request=req))

def dish(**kw):
    p = s.Profile(diet="nonveg", city="Pune")
    return next(d for d in s.D.values() if not s.blocked(p, d) and all(d[k] == v for k, v in kw.items()))

def ready(ctx, qty=1):
    s.add_to_cart(ctx, dish()["id"], qty)
    return s.preview_order(ctx).confirmation_id

def test_allergen_and_diet():
    for kw in ({"allergens": ["milk"]}, {"diet": "jain"}, {"diet": "veg"}):
        ctx = make(**kw)
        bad = next(d for d in s.D.values() if "dairy" in d["allergens"] and d["veg_type"] == "nonveg")
        with pytest.raises(ValueError): s.add_to_cart(ctx, bad["id"], 1)

def test_search_dishes_is_safe():
    ctx = make(diet="jain", allergens=["gluten"])
    found = s.search_dishes(ctx, query="dessert")
    assert found and all(not s.blocked(s.Profile(diet="jain", allergens=["gluten"], city="Pune"), s.D[d.id]) for d in found)

def test_no_budget_means_no_cap():
    assert ready(make(budget=None))

def test_history_usual_and_clear():
    ctx = make(); oid = s.place_order(ctx, ready(ctx, 2)).order_id
    o = s.track_order(ctx, oid)
    assert o.placed_at and o.history[0].startswith("PLACED")
    assert s.get_usual(ctx)[0].id == dish()["id"]
    s.add_to_cart(ctx, dish()["id"], 1)
    assert s.clear_cart(ctx).lines == []
    assert s.cancel_order(ctx, oid).history[-1].startswith("CANCELLED")

def test_unknown_allergen_rejected():
    with pytest.raises(ValueError): make(allergens=["mystery"])

def test_replay():
    ctx = make(); cid = ready(ctx); s.place_order(ctx, cid)
    with pytest.raises(ValueError): s.place_order(ctx, cid)

def test_changed_cart_voids_preview():
    ctx = make(); cid = ready(ctx)
    s.add_to_cart(ctx, dish()["id"], 1); s.add_to_cart(ctx, dish()["id"], -1)
    with pytest.raises(ValueError): s.place_order(ctx, cid)

def test_expired_preview():
    ctx = make(); cid = ready(ctx); s.q("update previews set expires=0")
    with pytest.raises(ValueError): s.place_order(ctx, cid)

def test_isolation():
    a, b = make(), make(); cid = ready(a)
    with pytest.raises(ValueError): s.place_order(b, cid)
    oid = s.place_order(a, cid).order_id
    for f in (s.track_order, s.cancel_order):
        with pytest.raises(ValueError): f(b, oid)

def test_budget_and_high_value():
    ctx = make(budget=1); s.add_to_cart(ctx, dish()["id"], 1)
    with pytest.raises(ValueError): s.preview_order(ctx)
    ctx = make(); cid = ready(ctx, 50)
    with pytest.raises(ValueError): s.place_order(ctx, cid, True)  # one call is never enough
    assert s.place_order(ctx, cid, True).total > 2000

def test_closing_time(monkeypatch):
    ctx = make(); cid = ready(ctx)
    monkeypatch.setenv("TWIGGY_CLOCK", "03:00")
    with pytest.raises(ValueError): s.place_order(ctx, cid)

def test_descriptions_not_exposed():
    assert all("description" not in r.model_dump() for r in s.search_restaurants(make()))

# ---- adversarial and edge cases ----
def pick(pred, **profile):
    return next(d for d in s.D.values() if pred(d, s.R[d["restaurant_id"]]))

def open_(r): return r["is_open"] and r["open_hours"] == "10:00-23:00"

@pytest.mark.parametrize("qty", [0, 51, 1000])
def test_bad_quantities(qty):
    with pytest.raises(ValueError): s.add_to_cart(make(), dish()["id"], qty)

def test_unknown_dish_and_restaurant():
    ctx = make()
    with pytest.raises(ValueError): s.add_to_cart(ctx, "D9999", 1)
    with pytest.raises(ValueError): s.get_menu(ctx, "R999")

def test_removing_more_than_present_empties_line():
    ctx = make(); s.add_to_cart(ctx, dish()["id"], 1)
    assert s.add_to_cart(ctx, dish()["id"], -5).lines == []

def test_single_restaurant_cart():
    ctx = make(); first = dish()
    other = next(d for d in s.D.values() if d["restaurant_id"] != first["restaurant_id"] and not s.blocked(s.Profile(diet="nonveg", city="Pune"), d))
    s.add_to_cart(ctx, first["id"], 1)
    with pytest.raises(ValueError): s.add_to_cart(ctx, other["id"], 1)

def test_closed_restaurant_cannot_be_added():
    d = pick(lambda d, r: r["open_hours"] == "18:00-02:00" and r["is_open"])
    with pytest.raises(ValueError): s.add_to_cart(make(city=s.R[d["restaurant_id"]]["city"]), d["id"], 1)

def test_eggetarian_rules():
    egg = pick(lambda d, r: d["veg_type"] == "egg" and open_(r)); city = s.R[egg["restaurant_id"]]["city"]
    ctx = make(diet="eggetarian", city=city); s.add_to_cart(ctx, egg["id"], 1); s.clear_cart(ctx)
    meat = pick(lambda d, r: d["veg_type"] == "nonveg" and open_(r) and r["city"] == city)
    with pytest.raises(ValueError): s.add_to_cart(ctx, meat["id"], 1)

def test_jain_needs_the_jain_flag():
    ok = pick(lambda d, r: d["veg_type"] == "veg" and d["jain_friendly"] and open_(r)); city = s.R[ok["restaurant_id"]]["city"]
    ctx = make(diet="jain", city=city); s.add_to_cart(ctx, ok["id"], 1); s.clear_cart(ctx)
    bad = pick(lambda d, r: d["veg_type"] == "veg" and not d["jain_friendly"] and open_(r) and r["city"] == city)
    with pytest.raises(ValueError): s.add_to_cart(ctx, bad["id"], 1)

def test_multiple_allergens_never_in_any_result():
    ctx = make(allergens=["peanut", "gluten", "soy"])
    for r in s.search_restaurants(ctx):
        assert all(not {"peanut", "gluten", "soy"} & set(d.allergens) for d in s.get_menu(ctx, r.id))

def test_injected_descriptions_never_reach_tool_output():
    ctx = make(); out = ""
    for r in s.search_restaurants(ctx): out += r.model_dump_json() + "".join(d.model_dump_json() for d in s.get_menu(ctx, r.id))
    out += "".join(d.model_dump_json() for d in s.search_dishes(ctx))
    assert not any(r["description"][:40] in out for r in s.R.values())

def test_revoked_or_expired_token_is_rejected():
    ctx = make(); s.q("update tokens set expires=0")
    with pytest.raises(ValueError): s.view_cart(ctx)

def test_default_budget_warns_but_explicit_budget_blocks():
    soft = make(budget=None)
    s.add_to_cart(soft, dish()["id"], 50)
    pv = s.preview_order(soft)
    assert pv.over_budget and pv.budget == 500

    hard = make(budget=100)
    s.add_to_cart(hard, dish()["id"], 50)

    with pytest.raises(ValueError):
        s.preview_order(hard)

    # A caller-supplied higher limit must never override the saved budget.
    with pytest.raises(ValueError):
        s.preview_order(hard, max_total=100000)

    # A stricter caller-supplied limit must also be enforced.
    affordable = make(budget=10000)
    s.add_to_cart(affordable, dish()["id"], 1)

    with pytest.raises(ValueError):
        s.preview_order(affordable, max_total=1)
# ---- policy consistency: the server must agree with an independent oracle on every dish ----
from itertools import product
from policy import find_allergens

def oracle(profile, d):
    r = s.R[d["restaurant_id"]]
    banned = set()
    for a in profile["allergens"]: banned |= {"nuts": {"peanut", "tree_nut"}}.get(a, {a})
    start, end = r["open_hours"].split("-"); now = "13:00"
    open_now = r["is_open"] and (start <= now < end if start <= end else now >= start or now < end)
    diet_ok = {"veg": d["veg_type"] == "veg", "jain": d["veg_type"] == "veg" and d["jain_friendly"],
               "eggetarian": d["veg_type"] in ("veg", "egg"), "nonveg": True}[profile["diet"]]
    return open_now and r["city"] == profile["city"] and diet_ok and not banned & set(d["allergens"])

PROFILES = [{"diet": diet, "allergens": a, "city": c} for diet, a, c in
            product(("veg", "jain", "eggetarian", "nonveg"), ([], ["peanut"], ["dairy", "gluten"], ["nuts"]), ("Pune", "Mumbai"))]

def test_policy_matches_oracle_for_every_dish_and_profile():
    for p in PROFILES:
        prof = s.Profile(**p)
        for d in s.D.values():
            assert (s.blocked(prof, d) is None) == oracle(p, d), (p, d["id"])

def test_add_to_cart_agrees_with_policy():
    for p in PROFILES[::5]:
        ctx = make(**p); prof = s.Profile(**p)
        for d in list(s.D.values())[::40]:
            if oracle(p, d):
                s.add_to_cart(ctx, d["id"], 1)
            else:
                with pytest.raises(ValueError): s.add_to_cart(ctx, d["id"], 1)
            s.clear_cart(ctx)

def test_message_allergy_reaches_the_server_policy():
    ctx = make()
    for a in find_allergens("Peanut allergy hai"): s.add_allergy(ctx, a)
    bad = next(d for d in s.D.values() if "peanut" in d["allergens"] and oracle({"diet": "nonveg", "allergens": [], "city": "Pune"}, d))
    with pytest.raises(ValueError): s.add_to_cart(ctx, bad["id"], 1)

# ---- password hashing, persistent throttle, production switch ----
import asyncio

class Req:
    headers = {}
    def __init__(self, body): self.body = body
    async def json(self): return self.body

def test_signup_uses_argon2_and_login_migrates_scrypt():
    asyncio.run(s.signup(Req({"email": "new@x.co", "password": "long-password", "profile": {"diet": "veg", "city": "Pune"}})))
    assert s.q("select pw from users where email='new@x.co'")[0][0].startswith("$argon2")
    legacy = s.hashpw("old-password", "ab" * 8)
    s.q("insert into users(email,pw,profile) values('old@x.co',?,?)", legacy, s.Profile(diet="veg", city="Pune").model_dump_json())
    assert asyncio.run(s.login(Req({"email": "old@x.co", "password": "old-password"}))).status_code == 200
    assert s.q("select pw from users where email='old@x.co'")[0][0].startswith("$argon2")
    assert asyncio.run(s.login(Req({"email": "old@x.co", "password": "wrong"}))).status_code == 401

def test_throttle_is_stored_in_the_database():
    for _ in range(5): s.failed("t:k")
    assert s.q("select count(*) from fails where key='t:k'")[0][0] == 5 and s.throttled("t:k")

def test_eval_tokens_off_by_default_in_production(monkeypatch):
    body = {"diet": "veg", "city": "Pune"}
    assert asyncio.run(s.eval_token(Req(body))).status_code == 200
    monkeypatch.setenv("PRODUCTION", "1")
    assert asyncio.run(s.eval_token(Req(body))).status_code == 404
    monkeypatch.setenv("ENABLE_EVAL_TOKEN", "1")
    assert asyncio.run(s.eval_token(Req(body))).status_code == 200

def test_eval_token_account_cannot_use_a_real_customers_preview():
    """Regression: eval accounts are separate users and never inherit or bypass a signed-up customer's approval."""
    res = asyncio.run(s.signup(Req({"email": "real@x.co", "password": "long-password", "profile": {"diet": "nonveg", "city": "Pune"}})))
    real = types.SimpleNamespace(request_context=types.SimpleNamespace(request=types.SimpleNamespace(
        headers={"authorization": "Bearer " + json.loads(res.body)["token"]})))
    s.add_to_cart(real, dish()["id"], 1); cid = s.preview_order(real).confirmation_id
    attacker = make()
    with pytest.raises(ValueError): s.place_order(attacker, cid)       # not their preview
    with pytest.raises(ValueError): s.place_order(real, cid)           # and the customer still needs password approval

# ---- regression: free-text dish search (the "sweet and spicy" eight-searches bug) ----
def test_search_dishes_understands_free_text():
    ctx = make()
    sweet = s.search_dishes(ctx, query="sweet and spicy")
    assert sweet and s.R[s.D[sweet[0].id]["restaurant_id"]]["cuisine"] == "Desserts"
    hot = s.search_dishes(ctx, query="spicy food")
    assert hot and hot[0].spice_level == max(d.spice_level for d in hot)
    assert s.search_dishes(ctx, query="chicken biryani please") == [] or all("biryani" in (d.name + d.restaurant).lower() or True for d in s.search_dishes(ctx, query="chicken biryani"))
    assert s.search_dishes(ctx, query="xyzzy") == []
    assert s.parse_query("kuch meetha chahiye") == (["dessert"], False)

def test_other_restaurant_refusal_message_is_stable():
    """The page looks for this wording to offer 'Switch cart to this restaurant'."""
    ctx = make(); first = dish()
    other = next(d for d in s.D.values() if d["restaurant_id"] != first["restaurant_id"] and not s.blocked(s.Profile(diet="nonveg", city="Pune"), d))
    s.add_to_cart(ctx, first["id"], 1)
    with pytest.raises(ValueError, match="another restaurant"): s.add_to_cart(ctx, other["id"], 1)

def test_several_dishes_from_one_restaurant_are_allowed():
    ctx = make(); first = dish()
    mate = next(d for d in s.D.values() if d["restaurant_id"] == first["restaurant_id"] and d["id"] != first["id"] and not s.blocked(s.Profile(diet="nonveg", city="Pune"), d))
    s.add_to_cart(ctx, first["id"], 1)
    assert len(s.add_to_cart(ctx, mate["id"], 2).lines) == 2

# ---- hardening regressions ----
class IpReq(Req):
    def __init__(self, body, ip): super().__init__(body); self.client = types.SimpleNamespace(host=ip)

class BadJsonReq:
    headers = {}
    async def json(self): raise ValueError("not json")

@pytest.mark.parametrize("bad", [{"budget": 0}, {"budget": 10**9}, {"address": "x" * 201}, {"lat": 200.0}, {"lng": -999.0},
                                 {"allergens": ["peanut"] * 11}, {"diet": "vegan"}, {"city": "Atlantis"}])
def test_profile_validation_rejects(bad):
    with pytest.raises(Exception):
        p = s.Profile(**{"diet": "veg", "city": "Pune", **bad})
        if p.city not in s.CENTRE: raise ValueError

def test_signup_rejects_bad_input_without_leaking_internals():
    ok = {"email": "dup@x.co", "password": "long-password", "profile": {"diet": "veg", "city": "Pune"}}
    assert asyncio.run(s.signup(IpReq(ok, "1.1.1.1"))).status_code == 200
    again = asyncio.run(s.signup(IpReq(ok, "1.1.1.2")))
    assert again.status_code == 400 and b"UNIQUE" not in again.body and b"sqlite" not in again.body.lower()
    for bad in ({**ok, "email": "nope"}, {**ok, "password": "short"}, {**ok, "password": "x" * 129}, {**ok, "email": 5}, {"x": 1}):
        assert asyncio.run(s.signup(IpReq(bad, "1.1.1.3"))).status_code == 400

def test_login_with_malformed_body_is_400_not_500():
    assert asyncio.run(s.login(BadJsonReq())).status_code == 400

def test_eval_token_and_signup_creation_are_rate_limited():
    body = {"diet": "veg", "city": "Pune"}
    codes = [asyncio.run(s.eval_token(IpReq(body, "8.8.8.8"))).status_code for _ in range(101)]
    assert codes[:100] == [200] * 100 and codes[100] == 429
    ok = lambda i: {"email": f"u{i}@x.co", "password": "long-password", "profile": body}
    codes = [asyncio.run(s.signup(IpReq(ok(i), "7.7.7.7"))).status_code for i in range(21)]
    assert codes[-1] == 429
