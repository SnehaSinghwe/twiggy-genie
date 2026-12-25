"""Regression tests for the Kadai Paneer investigation. Self-contained: needs only server.py, genie.py and data/."""
import json, os, tempfile, types
os.environ.setdefault("DB", tempfile.mktemp()); os.environ.setdefault("SESSION_DB", tempfile.mktemp()); os.environ["TWIGGY_CLOCK"] = "13:00"
import server as s

def ctx(**kw):
    p = s.Profile(**{"diet": "veg", "city": s.R["R073"]["city"], **kw})
    tok = json.loads(s.issue(p).body)["token"]
    return types.SimpleNamespace(request_context=types.SimpleNamespace(request=types.SimpleNamespace(headers={"authorization": "Bearer " + tok})))

def names(menu): return {d.name for d in menu}

def test_runtime_data_matches_the_original_dataset_ids():
    assert len(s.D) == 3000 and len(s.R) == 120 and s.D["D1815"]["name"] == "Kadai Paneer (Regular)"

def test_kadai_paneer_is_on_the_veg_menu_and_removed_only_for_dairy_allergy():
    assert {"Kadai Paneer (Large)", "Kadai Paneer (Regular)", "Kadai Paneer (Special)"} <= names(s.get_menu(ctx(), "R073"))
    assert not any("Kadai" in n for n in names(s.get_menu(ctx(allergens=["dairy"]), "R073")))

def test_mild_spice_zero_dishes_are_not_hidden():
    assert {"Jeera Rice", "Dal Makhani (Regular)"} <= names(s.get_menu(ctx(), "R073"))
    assert "Jeera Rice" in names(s.search_dishes(ctx(), query="jeera rice"))
    assert "Jeera Rice (Regular)" in names(s.get_menu(ctx(diet="jain"), "R073"))

def test_jain_menu_has_only_jain_friendly_dishes():
    assert all(s.D[d.id]["jain_friendly"] for d in s.get_menu(ctx(diet="jain"), "R073"))

def test_unsupported_dish_names_in_a_reply_are_flagged():
    import genie
    blob = json.dumps([{"name": "Kadai Paneer (Large)"}, {"name": "Aloo Paratha"}]).lower()
    assert genie.unsupported_dishes("Try the Kadai Paneer and Aloo Paratha.", blob) == []
    assert genie.unsupported_dishes("Try the Butter Chicken.", blob) == ["butter chicken"]
