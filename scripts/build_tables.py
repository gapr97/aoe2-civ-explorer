# AoE2 Civ Explorer - build clean tables from the aoe2techtree data
# Paste this whole file into one Colab cell and run it (Shift+Enter).

import os, re, requests
import pandas as pd

USER = "gapr97"
REPO = "aoe2-civ-explorer"
BASE = f"https://raw.githubusercontent.com/{USER}/{REPO}/main/data/source"

def get_json(path):
    r = requests.get(f"{BASE}/{path}")
    r.raise_for_status()
    return r.json()

data = get_json("data.json")
strings = get_json("locales/en/strings.json")

def txt(string_id):
    """Look up an English text by its string id."""
    return strings.get(str(string_id), "")

def clean(s):
    return re.sub(r"<[^>]+>", "", s).strip(" •\n")

# ---------- 1. Civs + bonuses (parsed from the civ help text) ----------
civ_rows, bonus_rows = [], []
for civ, c in data["civs"].items():
    lines = [l.strip() for l in txt(c["help_string_id"]).split("<br>")]
    lines = [l for l in lines if l]
    specialty = clean(lines[0])
    section = "Civ Bonus"
    unique_units = team_bonus = ""
    for l in lines[1:]:
        if "Unique Unit" in l:
            section = "Unique Unit"; continue
        if "Unique Tech" in l:
            section = "Unique Tech"; continue
        if "Team Bonus" in l:
            section = "Team Bonus"; continue
        text = clean(l)
        if not text:
            continue
        # a long bonus can wrap onto a 2nd line without a bullet - glue it back on
        if section in ("Civ Bonus", "Unique Tech") and not l.startswith("•") \
                and bonus_rows and bonus_rows[-1]["civ"] == civ:
            prev = bonus_rows[-1]["text"]
            bonus_rows[-1]["text"] = prev + ("" if prev.endswith("/") else " ") + text
            continue
        if section == "Unique Unit":
            unique_units = text
        else:
            if section == "Team Bonus":
                team_bonus = text
            bonus_rows.append({"civ": civ, "type": section, "text": text})
    civ_rows.append({"civ": civ, "specialty": specialty,
                     "unique_units": unique_units, "team_bonus": team_bonus})

dim_civ = pd.DataFrame(civ_rows)
civ_bonus = pd.DataFrame(bonus_rows)
civ_bonus.insert(0, "bonus_id", range(1, len(civ_bonus) + 1))
# empty columns for you to fill in by hand later (Phase 4)
civ_bonus["category"] = ""        # Eco / Military
civ_bonus["line_affected"] = ""   # Archery, Cavalry, Food, Wood...

# ---------- 2. Units ----------
unit_rows, attack_rows, armour_rows = [], [], []
for uid, u in data["data"]["Unit"].items():
    cost = u.get("Cost", {})
    unit_rows.append({
        "unit_id": int(uid),
        "name": txt(u.get("LanguageNameId")) or u.get("internal_name"),
        "internal_name": u.get("internal_name"),
        "hp": u.get("HP"), "attack": u.get("Attack"),
        "melee_armor": u.get("MeleeArmor"), "pierce_armor": u.get("PierceArmor"),
        "range": u.get("Range"), "reload_time": u.get("ReloadTime"),
        "speed": u.get("Speed"), "line_of_sight": u.get("LineOfSight"),
        "train_time": u.get("TrainTime"), "accuracy_pct": u.get("AccuracyPercent"),
        "food": cost.get("Food", 0), "wood": cost.get("Wood", 0),
        "gold": cost.get("Gold", 0), "stone": cost.get("Stone", 0),
    })
    for a in u.get("Attacks", []):
        attack_rows.append({"unit_id": int(uid), "class_id": a["Class"], "amount": a["Amount"]})
    for a in u.get("Armours", []):
        armour_rows.append({"unit_id": int(uid), "class_id": a["Class"], "amount": a["Amount"]})

dim_unit = pd.DataFrame(unit_rows)
dim_unit["total_cost"] = dim_unit[["food", "wood", "gold", "stone"]].sum(axis=1)
unit_attacks = pd.DataFrame(attack_rows)
unit_armours = pd.DataFrame(armour_rows)

# ---------- 3. Techs ----------
tech_rows = []
for tid, t in data["data"]["Tech"].items():
    cost = t.get("Cost", {})
    tech_rows.append({
        "tech_id": int(tid),
        "name": txt(t.get("LanguageNameId")) or t.get("internal_name"),
        "research_time": t.get("ResearchTime"),
        "food": cost.get("Food", 0), "wood": cost.get("Wood", 0),
        "gold": cost.get("Gold", 0), "stone": cost.get("Stone", 0),
    })
dim_tech = pd.DataFrame(tech_rows)

# ---------- 4. Tech tree per civ (what each civ has and lacks) ----------
AGES = {1: "Dark", 2: "Feudal", 3: "Castle", 4: "Imperial"}
tree_rows, names = [], {}
for civ in data["civs"]:
    tree = get_json(f"trees/{civ.upper()}.json")
    buildings = {b["node_id"]: b["name"] for b in tree["buildings"]}
    for n in tree["units_techs"]:
        names[(n["use_type"], n["node_id"])] = n["name"]
        tree_rows.append({
            "civ": civ,
            "node_id": n["node_id"],
            "name": n["name"],
            "kind": n["use_type"],            # Unit / Tech / Building
            "node_type": n["node_type"],      # Unit, UnitUpgrade, UniqueUnit, Research...
            "building": buildings.get(n["building_id"], ""),
            "age": AGES.get(n["age_id"], ""),
            "available": 0 if n["node_status"] == "NotAvailable" else 1,
        })
civ_tech_tree = pd.DataFrame(tree_rows)

# use the proper English names from the trees
dim_unit["name"] = [names.get(("Unit", i), n) for i, n in zip(dim_unit.unit_id, dim_unit.name)]
dim_tech["name"] = [names.get(("Tech", i), n) for i, n in zip(dim_tech.tech_id, dim_tech.name)]

# ---------- 5. Save ----------
tables = {
    "dim_civ": dim_civ, "civ_bonus": civ_bonus, "dim_unit": dim_unit,
    "unit_attacks": unit_attacks, "unit_armours": unit_armours, "dim_tech": dim_tech,
    "civ_tech_tree": civ_tech_tree,
}
os.makedirs("processed", exist_ok=True)
for name, df in tables.items():
    df.to_csv(f"processed/{name}.csv", index=False, encoding="utf-8-sig")
    print(f"{name:16} {len(df):>6} rows")

print("\nSample - Armenian bonuses:")
print(civ_bonus[civ_bonus.civ == "Armenians"][["type", "text"]].to_string(index=False))
print("\nSample - what Armenians are missing:")
missing = civ_tech_tree[(civ_tech_tree.civ == "Armenians") & (civ_tech_tree.available == 0)]
print(missing[["name", "building", "age"]].to_string(index=False))

# ---------- 6. Download the CSVs as one zip (Colab only) ----------
import shutil
shutil.make_archive("processed", "zip", "processed")
try:
    from google.colab import files
    files.download("processed.zip")
except ImportError:
    print("\nNot running in Colab - CSVs are in the 'processed' folder.")
