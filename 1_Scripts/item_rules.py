"""Item-name rules used by raw POS ingestion.

These rules turn a raw QuickBooks POS item name into the four descriptive
columns in the Sandwich sales contract:

    category   - the menu category the owner sees on the dashboard
    dish       - the dish name with size codes stripped and spellings unified
    size_code  - the trailing size/tier code from the POS name (P, M, R, ...)
    size_meaning - the owner-facing meaning for that size code

Ported from ``0_Inputs/category_rules.py`` so the production pipeline in
``1_Scripts`` never imports reference material at runtime.
"""
from __future__ import annotations

import re

CATEGORIES = [
    "Soups & Swallow Combos",
    "Local Meals",
    "Rice, Pasta & Beans",
    "Peppersoup",
    "Proteins",
    "Swallow & Extras",
    "Sauces & Stews",
    "Salads & Fruit",
    "Snacks & Chips",
    "Drinks",
    "Packaging & Fees",
    "Other (review)",
]

SIZE_MEANINGS = {
    "P": "Premium",
    "PM": "Premium",
    "R": "Regular",
    "S": "Small (inferred)",
    "M": "Medium (inferred)",
    "B": "Big (inferred)",
    "PR": "Premium tier (inferred)",
    "PRE": "Premium tier (inferred)",
    "BI": "Bigger than B (inferred)",
    "O": "Unknown - confirm",
    "RE": "Unknown - confirm",
    "MN": "Unknown - confirm (between Small and Medium)",
}

# ---------------------------------------------------------------- explicit sets
PACKAGING = {"TAKEAWAY", "BIG TAKEAWAY", "PACK", "DISPATCH FEE", "DELIVERY",
             "SAUCE TAKEAWAY", "TAKEAWAY (SAUCE)", "TAKEAWAY 2LTRS"}

DRINKS = {
    "WATER", "ZOBO", "SPRITE", "CAN SPRITE", "COKE", "CAN COKE", "FANTA", "CAN FANTA",
    "PEPSI", "MIRANDA", "TEEM", "CHIVITA", "CHAMDOR", "CHAMDOR RED WINE", "MALTA GUINNESS",
    "FRESHYO", "HOLLANDIA", "VITAMILK", "MILK", "FOUR COUSINS", "CHIVITA ZEST", "CHI EXOTIC",
    "TIGERNUT DRINK", "SMALL CHIVITA", "SMIRNOFF ICE", "BUDWEISER", "SCHWEPPS", "AMSTEL MALT",
    "HOLLANDIA SMALL", "POWER HORSE", "MALTINA P", "MONSTER", "CHIVITA ACTIVE", "FAYROUZ",
    "CHIVITA EXOTIC 1LTR",
}

SNACKS = {"CHIN CHIN", "POTATOES CHIPS", "CHIPS", "YAM CHIPS", "YAM FRIES", "EXTRA CHIPS",
          "CHICKEN & CHIPS"}

SALADS_FRUIT = {"SALAD", "FRUIT SALAD", "FRUIT SALAD B", "BIG SALAD", "VEGETABLE SALAD", "PINEAPPLE"}

SAUCES = {"STEW", "STEW 1 LTR", "STEW 2LTRS", "SEAFOOD STEW", "GOATMEAT STEW", "BOLOGNESE SAUCE",
          "CHICKEN CURRY SAUCE", "OFADA SAUCE", "OFADA SAUCE.", "EGG SAUCE"}

SWALLOW_EXTRAS = {
    "FUFU/GARRI", "FUFU", "GARRI", "POUNDO/WHEAT/SEMO", "POUNDED YAM", "AMALA", "EXTRA AMALA",
    "EXTRA FUFU", "EXTRA FUFU/GARRI", "EXTRA POUNDO/WHEAT/SEMO", "EXTRA EWEDU/ GBEGIRI",
    "EXTRA SOUP", "EXTRA RICE", "PLANTAIN", "EGG", "COLESLAW", "MOI MOI", "YAM", "FRIED YAM",
}

LOCAL_MEALS = {
    "AMALA AND EWEDU", "AMALA AND EWEDU P", "AMALA AND EWEDU WITH GBEGIRI P", "AMALA & EWEDU",
    "AMALA&EWEDU", "AMALA & CATFISH", "EWA AGOYIN", "EWA AGOYIN P", "ABACHA", "NKWOBI",
    "PORRIDGE YAM", "PLANTAIN PORRIDGE", "YAM & EGG SAUCE", "YAM AND EGG SAUCE",
    "PLANTAIN & EGG SAUCE", "FRIED YAM & EGG SAUCE", "EGG SAUCE&BOILED YAM",
    "FRIED YAM & PEPPERED GOATMEAT", "FRIED YAM&PEPPERED FISH", "PLANTAIN GOATMEAT SAUCE",
    "PLANTAIL AND FISH SAUCE", "PLANTAIN AND SAUCE", "PEPPERED CHICKEN&BOILED YAM",
    "FRIED YAM,EGG SAUCE & TURKEY",
}

PROTEIN_OVERRIDES = set()  # add exact names here if a keyword rule misses a protein

# ---------------------------------------------------------------- soup families
SOUP_FAMILIES = [  # (keyword in upper-case name, family name) - first match wins
    ("UKWO", "Ukwo Afang"),
    ("AFANG", "Afang Soup"),
    ("EDIKA", "Edikang Ikong"), ("EDIKANG", "Edikang Ikong"), ("IKONG", "Edikang Ikong"),
    ("OGBONO", "Ogbono Soup"),
    ("SEAFOOD OKRA", "Seafood Okra"),
    ("OKRA", "Okra Soup"),
    ("ATAMA", "Atama Soup"),
    ("WHITE SOUP", "White Soup"), ("WHITESOUP", "White Soup"),
    ("FISHERMAN", "Fisherman Soup"),
    ("MELON", "Melon Soup"),
    ("BITTERLEAF", "Bitterleaf Soup"),
    ("EDITAN", "Editan Soup"),
    ("EFO RIRO", "Efo Riro"),
    ("OFE AKWU", "Ofe Akwu"),
    ("VEGETABLE", "Vegetable Soup"),
]

SIZE_CODES = {"P", "M", "R", "O", "PM", "PR", "PRE", "B", "S", "RE", "MN", "BI"}

# Exact-name overrides for anything the rules get wrong: {"RAW NAME": ("Category", "Dish")}
OVERRIDES = {
    # POS names that are cut off or have stray punctuation
    "JOLLOF RICE CHICKEN & MOI MOI/": ("Rice, Pasta & Beans", "Jollof Rice, Chicken & Moi Moi"),
    "JOLLOF RICE CHICKEN & PLANTAIN": ("Rice, Pasta & Beans", "Jollof Rice, Chicken & Plantain"),
    "COCONUT RICE GOATMEAT & PLANTAI": ("Rice, Pasta & Beans", "Coconut Rice, Goat Meat & Plantain"),
    "FRIED YAM,EGG SAUCE & TURKEY": ("Local Meals", "Fried Yam, Egg Sauce & Turkey"),
    "SHRIMPS.SNAILS& OYSTER SAUCE": ("Proteins", "Shrimps, Snails & Oyster Sauce"),
}


def _norm(name: str) -> str:
    return re.sub(r"\s+", " ", str(name).strip().upper())


def split_size(name: str):
    """Return (name without trailing size code, size_code or '')."""
    n = _norm(name).rstrip(".")
    parts = n.split(" ")
    if len(parts) > 1 and parts[-1] in SIZE_CODES:
        return " ".join(parts[:-1]), parts[-1]
    return n, ""


def clean_dish(name: str) -> str:
    n, _ = split_size(name)
    n = n.replace(" AND ", " & ")
    n = re.sub(r"\s*&\s*", " & ", n)
    n = n.replace("GOATMEAT", "GOAT MEAT").replace("CHINESE F RICE", "CHINESE FRIED RICE")
    n = n.replace("PASRA", "PASTA").replace("PLANTAIL", "PLANTAIN")
    n = re.sub(r"\s+", " ", n).strip()
    return n.title()


def soup_family(n: str):
    for key, fam in SOUP_FAMILIES:
        if key in n:
            return fam
    return None


def classify(name: str):
    """Return (category, dish, size_code, how) for one POS item name."""
    n = _norm(name)
    base, size = split_size(name)
    if n in OVERRIDES:
        cat, dish = OVERRIDES[n]
        return cat, dish, size, "override"

    dish = clean_dish(name)

    if n in PACKAGING:
        return "Packaging & Fees", dish, size, "rule"
    if n in DRINKS:
        return "Drinks", dish, size, "rule"
    if n in SNACKS:
        return "Snacks & Chips", dish, size, "rule"
    if n in SALADS_FRUIT:
        return "Salads & Fruit", dish, size, "rule"
    if "PEPPERSOUP" in n and n not in PROTEIN_OVERRIDES:
        return "Peppersoup", dish, size, "rule"
    if n in PROTEIN_OVERRIDES:
        return "Proteins", dish, size, "rule"
    if n in LOCAL_MEALS:
        return "Local Meals", dish, size, "rule"
    if n in SWALLOW_EXTRAS:
        return "Swallow & Extras", dish, size, "rule"
    if n in SAUCES:
        return "Sauces & Stews", dish, size, "rule"
    if any(k in n for k in ("RICE", "PASTA", "SPAGHETTI", "SPAG", "JAMBALAYA", "NOODLES", "BEANS",
                            "BASMATI", "PASRA", "OFADA AND SAUCE")):
        return "Rice, Pasta & Beans", dish, size, "rule"
    fam = soup_family(n)
    if fam:
        return "Soups & Swallow Combos", fam, size, "rule"
    if any(k in n for k in ("BEEF", "CHICKEN", "GOAT", "TURKEY", "FISH", "CATFISH", "SNAIL", "ISI EWU",
                            "SHRIMP", "CRAB", "INTESTINE", "COW LEG", "OYSTER", "CROAKER", "PONMO", "ASUN")):
        return "Proteins", dish, size, "rule"
    return "Other (review)", dish, size, "unmatched"


def size_meaning(size_code: str) -> str:
    """Return the owner-facing meaning for a size code ('' when none)."""
    return SIZE_MEANINGS.get(str(size_code or "").strip().upper(), "")
