# AoE2 Civ Explorer - line scores for the radar chart
# Gives every civ a 0-10 score per line (Archery, Cavalry, Infantry...).
#
#   score = 6 x tech-tree completeness of the line   (0-6 points)
#         + 1 per bonus / unique tech / unique unit for the line (max 4 points)
#
# Completeness = share of the line's generic units and techs the civ can get.
# Bonuses come from civ_bonus.csv (line_affected), unique units from dim_civ.csv.
#
# Output: processed/civ_line_scores.csv  (civ, line, tech_pct, bonus_count, score)

import os
import re
import pandas as pd

USER = "gapr97"
REPO = "aoe2-civ-explorer"
SRC = f"https://raw.githubusercontent.com/{USER}/{REPO}/main/data/processed"
OUT = "processed"

tree = pd.read_csv(f"{SRC}/civ_tech_tree.csv")
bonus = pd.read_csv(f"{SRC}/civ_bonus.csv")
dim_civ = pd.read_csv(f"{SRC}/dim_civ.csv")

ARCHER_SMITH = ["Fletching", "Bodkin Arrow", "Bracer",
                "Padded Archer Armor", "Leather Archer Armor", "Ring Archer Armor"]
MELEE_ATTACK = ["Forging", "Iron Casting", "Blast Furnace"]

LINES = {
    "Archery": ["Archer", "Crossbowman", "Arbalester", "Skirmisher", "Elite Skirmisher",
                "Thumb Ring"] + ARCHER_SMITH,
    "Cavalry Archer": ["Cavalry Archer", "Heavy Cavalry Archer", "Parthian Tactics", "Thumb Ring",
                       "Bloodlines", "Husbandry"] + ARCHER_SMITH,
    "Cavalry": ["Scout Cavalry", "Light Cavalry", "Hussar", "Knight", "Cavalier", "Paladin",
                "Bloodlines", "Husbandry", "Scale Barding Armor", "Chain Barding Armor",
                "Plate Barding Armor"] + MELEE_ATTACK,
    "Infantry": ["Militia", "Man-at-Arms", "Long Swordsman", "Two-Handed Swordsman", "Champion",
                 "Spearman", "Pikeman", "Halberdier", "Squires", "Arson", "Gambesons",
                 "Scale Mail Armor", "Chain Mail Armor", "Plate Mail Armor"] + MELEE_ATTACK,
    "Siege": ["Battering Ram", "Capped Ram", "Siege Ram", "Mangonel", "Onager", "Siege Onager",
              "Scorpion", "Heavy Scorpion", "Siege Tower", "Siege Engineers"],
    "Gunpowder": ["Hand Cannoneer", "Bombard Cannon", "Cannon Galleon", "Elite Cannon Galleon",
                  "Chemistry", "Bombard Tower"],
    "Navy": ["Galley", "War Galley", "Galleon", "Fire Galley", "Fire Ship", "Fast Fire Ship",
             "Demolition Raft", "Demolition Ship", "Heavy Demolition Ship", "Careening",
             "Dry Dock", "Shipwright"],
    "Monks": ["Monk", "Redemption", "Atonement", "Herbal Medicine", "Heresy", "Sanctity",
              "Fervor", "Faith", "Illumination", "Block Printing", "Devotion", "Theocracy"],
    "Defence": ["Guard Tower", "Keep", "Fortified Wall", "Masonry", "Architecture",
                "Arrowslits", "Murder Holes", "Heated Shot", "Hoardings"],
    "Eco": ["Horse Collar", "Heavy Plow", "Crop Rotation", "Double-Bit Axe", "Bow Saw",
            "Two-Man Saw", "Gold Mining", "Gold Shaft Mining", "Stone Mining",
            "Stone Shaft Mining", "Gillnets", "Caravan", "Guilds", "Treadmill Crane"],
}

# bonus tag (civ_bonus.line_affected) -> radar line
BONUS_TO_LINE = {
    "Archery": "Archery", "Cavalry Archer": "Cavalry Archer", "Cavalry": "Cavalry",
    "Elephants": "Cavalry", "Infantry": "Infantry", "Siege": "Siege", "Gunpowder": "Gunpowder",
    "Navy": "Navy", "Monks": "Monks", "Defence": "Defence",
    "Food": "Eco", "Wood": "Eco", "Gold": "Eco", "Stone": "Eco", "Trade": "Eco",
    "Villagers/Eco": "Eco",
}

# unique unit type in dim_civ, e.g. "Longbowman (Foot Archer)" -> radar line
UNIT_TYPE_TO_LINE = [
    (r"mounted archer|cavalry archer", "Cavalry Archer"),
    (r"foot archer|archer|skirmisher", "Archery"),
    (r"gunpowder", "Gunpowder"),
    (r"siege", "Siege"),
    (r"naval|ship", "Navy"),
    (r"cavalry|camel|elephant", "Cavalry"),
    (r"infantry", "Infantry"),
    (r"monk", "Monks"),
]

# ---------- 1. Tech-tree completeness ----------
# a civ "has" a unit/tech if it's available in any building (Folwark, Settlement, etc. count)
has = tree.groupby(["civ", "name"]).available.max()
rows = []
for civ in dim_civ.civ:
    for line, names in LINES.items():
        got = sum(int(has.get((civ, n), 0)) for n in names)
        rows.append({"civ": civ, "line": line, "tech_have": got,
                     "tech_total": len(names), "tech_pct": round(got / len(names), 3)})
scores = pd.DataFrame(rows)

# ---------- 2. Bonuses, unique techs and unique units per line ----------
b = bonus[bonus.type.isin(["Civ Bonus", "Unique Tech"])].copy()
b["line"] = b.line_affected.map(BONUS_TO_LINE)
counts = b.dropna(subset=["line"]).groupby(["civ", "line"]).size()

uu_rows = []
for civ, units in zip(dim_civ.civ, dim_civ.unique_units.fillna("")):
    for kind in re.findall(r"\(([^)]+)\)", units):
        for pattern, line in UNIT_TYPE_TO_LINE:
            if re.search(pattern, kind.lower()):
                uu_rows.append((civ, line))
                break
uu = pd.Series(1, index=pd.MultiIndex.from_tuples(uu_rows, names=["civ", "line"])) \
    .groupby(level=[0, 1]).sum()

scores["bonus_count"] = [int(counts.get((c, l), 0)) for c, l in zip(scores.civ, scores.line)]
scores["unique_unit_count"] = [int(uu.get((c, l), 0)) for c, l in zip(scores.civ, scores.line)]
extras = (scores.bonus_count + scores.unique_unit_count).clip(upper=4)
scores["score"] = (6 * scores.tech_pct + extras).round(1)

# ---------- 3. Save ----------
os.makedirs(OUT, exist_ok=True)
scores.to_csv(f"{OUT}/civ_line_scores.csv", index=False, encoding="utf-8-sig")
print(f"civ_line_scores: {len(scores)} rows ({scores.civ.nunique()} civs x {len(LINES)} lines)")

# sanity check: does each civ's best military line match the game's own label?
mil = scores[scores.line != "Eco"]
best = mil.loc[mil.groupby("civ").score.idxmax(), ["civ", "line", "score"]]
best = best.merge(dim_civ[["civ", "specialty"]], on="civ")
LABEL_WORDS = {"Archery": ["archer"], "Cavalry Archer": ["cavalry archer", "archer"],
               "Cavalry": ["cavalry", "camel", "elephant"], "Infantry": ["infantry"],
               "Siege": ["siege"], "Gunpowder": ["gunpowder"], "Navy": ["naval"],
               "Monks": ["monk"], "Defence": ["defensive"]}
best["matches_label"] = [any(w in s.lower() for w in LABEL_WORDS[l])
                         for l, s in zip(best.line, best.specialty)]
print(f"best line matches the game's civ label for {best.matches_label.sum()} of {len(best)} civs")
print(best[~best.matches_label].to_string(index=False))
