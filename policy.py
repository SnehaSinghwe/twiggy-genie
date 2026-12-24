"""Allergen vocabulary shared by the server (enforcement) and Genie (understanding the user)."""
import re

CANON = ("dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut")
TAGS = {c: [c] for c in CANON} | {
    "peanuts": ["peanut"], "groundnut": ["peanut"], "groundnuts": ["peanut"], "peanut_butter": ["peanut"], "peanut_oil": ["peanut"],
    "milk": ["dairy"], "lactose": ["dairy"], "paneer": ["dairy"], "wheat": ["gluten"], "soya": ["soy"], "eggs": ["egg"],
    "prawn": ["shellfish"], "prawns": ["shellfish"], "shrimp": ["shellfish"], "tree_nuts": ["tree_nut"],
    "cashew": ["tree_nut"], "cashews": ["tree_nut"], "almond": ["tree_nut"], "almonds": ["tree_nut"],
    "nut": ["peanut", "tree_nut"], "nuts": ["peanut", "tree_nut"]}
CUE = re.compile(r"\b(no|without|free|allerg\w*|nahi|mat|bina)\b")

def tags(name):
    key = name.lower().strip().replace(" ", "_")
    if key not in TAGS: raise ValueError(f"unknown allergen: {name}")
    return TAGS[key]

def find_allergens(text):
    """Allergens a message declares. Needs an allergy cue ('no', 'without', 'allergy', 'free'...) plus a known word,
    so 'egg fried rice' declares nothing and 'no sugar' declares nothing."""
    t = re.sub(r"tree[ _]nuts?", "tree_nut", text.lower())
    if not CUE.search(t): return []
    return sorted({tag for w in re.findall(r"[a-z_]+", t) for tag in TAGS.get(w, [])})
