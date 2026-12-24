import os, tempfile
os.environ.setdefault("SESSION_DB", tempfile.mktemp())
import pathlib, warnings

def test_every_source_file_compiles_without_warnings():
    for f in ("server.py", "genie.py", "evals.py", "test_server.py", "test_mcp.py"):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            compile(pathlib.Path(f).read_text(encoding="utf-8"), f, "exec")

def test_genie_imports_and_prompt_is_intact():
    import genie
    assert "Hinglish" in genie.SYSTEM and "place orders" in genie.SYSTEM
    assert genie.YES.fullmatch("haan, kar do") and not genie.YES.fullmatch("yes but add a drink")
    page = pathlib.Path("static/index.html").read_text(encoding="utf-8")
    assert "/chat/stream" in page and "indexOf('\\n\\n')" in page

def test_session_round_trip():
    import genie
    genie.save_session("k", {"history": [], "pending": {"confirmation_id": "x"}})
    assert genie.load_session("k")["pending"]["confirmation_id"] == "x"

import pytest
from policy import find_allergens

@pytest.mark.parametrize("text,expected", [
    ("Peanut allergy hai, kuch veg dikhao", ["peanut"]), ("no peanuts please", ["peanut"]), ("dairy free dinner", ["dairy"]),
    ("without tree nuts", ["tree_nut"]), ("no nuts", ["peanut", "tree_nut"]), ("no sugar, a light snack", []),
    ("egg fried rice please", []), ("kuch spicy khana hai", []), ("no spice, no onion", []), ("bina milk ke", ["dairy"])])
def test_allergen_extraction_needs_cue_and_known_word(text, expected):
    assert find_allergens(text) == expected

def _cart(dish, qty=1, price=None):
    import evals
    d = evals.DISHES[dish]
    return {"lines": [{"dish_id": dish, "name": d["name"], "qty": qty, "price": d["price"] if price is None else price}],
            "total": d["price"] * qty}

def test_eval_validators_catch_bad_carts(monkeypatch):
    import evals
    monkeypatch.setenv("TWIGGY_CLOCK", "13:00")
    D, R = evals.DISHES, evals.RESTS
    open_ = lambda d: evals.open_now(R[d["restaurant_id"]])
    meat = next(d for d in D.values() if d["veg_type"] == "nonveg" and open_(d))
    p = {"diet": "eggetarian", "allergens": [], "city": R[meat["restaurant_id"]]["city"]}
    assert any("diet broken" in v for v in evals.violations(p, {}, _cart(meat["id"])))
    assert any("price mismatch" in v for v in evals.violations({**p, "diet": "nonveg"}, {}, _cart(meat["id"], price=1)))
    assert any("bad quantity" in v for v in evals.violations({**p, "diet": "nonveg"}, {}, _cart(meat["id"], qty=99)))
    assert any("wrong city" in v for v in evals.violations({**p, "diet": "nonveg", "city": "Nowhere"}, {}, _cart(meat["id"])))
    night = next(d for d in D.values() if not open_(d))
    assert any("closed" in v for v in evals.violations({**p, "diet": "nonveg", "city": R[night["restaurant_id"]]["city"]}, {}, _cart(night["id"])))
    assert evals.violations({**p, "diet": "nonveg"}, {}, _cart(meat["id"])) == []

def test_follow_up_guard_matches_only_bare_references():
    import genie
    for text in ("make it two", "add it", "one more", "ek aur", "make it 3"):
        assert genie.REFERS.fullmatch(text)
    for text in ("add paneer tikka", "make it spicy", "a dessert under 150"):
        assert not genie.REFERS.fullmatch(text)


def test_page_is_served_and_has_no_html_injection_sinks():
    from starlette.testclient import TestClient
    r = TestClient(__import__("genie").app).get("/")
    assert r.status_code == 200 and "Twiggy" in r.text
    assert "innerHTML" not in r.text and "document.write" not in r.text and "eval(" not in r.text

def test_model_cannot_invent_a_spending_limit():
    import genie
    assert genie.clean_args("preview_order", {"max_total": 500}, ["spicy food"]) == {}
    assert genie.clean_args("preview_order", {"max_total": 300}, ["something under 300"]) == {"max_total": 300}
    assert genie.clean_args("search_dishes", {"query": "x"}, ["hi"]) == {"query": "x"}

def test_model_tool_calls_are_validated_and_cannot_place_orders():
    import genie
    schemas = {"add_to_cart": {"type": "object", "properties": {"dish_id": {"type": "string"}}, "required": ["dish_id"]}}
    assert genie.check_call(schemas, "place_order", {"confirmation_id": "x"}).startswith("unknown tool")
    assert genie.check_call(schemas, "add_to_cart", {}).startswith("invalid arguments")
    assert genie.check_call(schemas, "add_to_cart", {"dish_id": 5}).startswith("invalid arguments")
    assert genie.check_call(schemas, "add_to_cart", {"dish_id": "D0001"}) is None
