# AoE2 Civ Explorer - Phase 5: unit counters
# Works out, for every pair of military units, how much damage one does to the other
# and who wins a fight when both sides spend the same amount of resources.
#
# Simplifications (worth mentioning in the README):
#   - base stats only: no Blacksmith upgrades or civ bonuses
#   - ignores range, speed, micro and accuracy: it's a "stand and fight" model
#   - cost-for-cost winner uses Lanchester's square law (army strength ~ N^2)
#
# Outputs (data/processed/):
#   dim_armor_class.csv   class_id -> readable name
#   dim_unit_military.csv military units with their building and type
#   unit_matchups.csv     one row per attacker/defender pair

import os
import numpy as np
import pandas as pd

USER = "gapr97"
REPO = "aoe2-civ-explorer"
SRC = f"https://raw.githubusercontent.com/{USER}/{REPO}/main/data/processed"
OUT = "processed"

dim_unit = pd.read_csv(f"{SRC}/dim_unit.csv")
attacks = pd.read_csv(f"{SRC}/unit_attacks.csv")
armours = pd.read_csv(f"{SRC}/unit_armours.csv")
tree = pd.read_csv(f"{SRC}/civ_tech_tree.csv")

# ---------- 1. Armor class names ----------
# The game only stores numbers. Names are from the AoE2 wiki, checked against
# which units carry each class in this data. "(?)" = not fully sure.
ARMOR_CLASSES = {
    1: "Infantry", 2: "Turtle Ships", 3: "Pierce (base)", 4: "Melee (base)",
    5: "Elephants", 8: "Cavalry", 11: "All Buildings", 13: "Stone Defense",
    14: "Predator Animals", 15: "Archers", 16: "Ships", 17: "Rams / Siege Towers",
    18: "Trees", 19: "Unique Units", 20: "Siege Weapons", 21: "Standard Buildings",
    22: "Walls & Gates", 23: "Gunpowder Units", 25: "Monks", 26: "Castles",
    27: "Spearmen", 28: "Cavalry Archers", 29: "Eagle Warriors", 30: "Camels",
    31: "Leitis armor (?)", 32: "Condottieri", 34: "Fishing Ships", 35: "Mamelukes",
    36: "Heroes", 37: "Heavy Siege / Wagons (?)", 38: "Skirmishers",
    39: "Camels - Royal Heirs (?)", 41: "Fire Ships", 60: "Warships",
}
all_classes = sorted(set(attacks.class_id) | set(armours.class_id))
dim_armor_class = pd.DataFrame({
    "class_id": all_classes,
    "class_name": [ARMOR_CLASSES.get(c, f"Class {c}") for c in all_classes],
    "is_base": [int(c in (3, 4)) for c in all_classes],
})

# ---------- 2. Which units are military, and where they're trained ----------
MILITARY_BUILDINGS = ["Barracks", "Archery Range", "Stable", "Siege Workshop",
                      "Castle", "Dock", "Monastery", "Krepost", "Donjon", "Fortified Church"]
units_in_tree = (tree[(tree.kind == "Unit") & tree.building.isin(MILITARY_BUILDINGS)]
                 .groupby("node_id")
                 .agg(building=("building", "first"), node_type=("node_type", "first"),
                      civs_with_unit=("available", "sum"))
                 .reset_index().rename(columns={"node_id": "unit_id"}))

mil = dim_unit.merge(units_in_tree, on="unit_id")
mil = mil[(mil.total_cost > 0) & (mil.hp > 0)]
# a few units exist twice under different ids - keep the one most civs have
mil = mil.sort_values("civs_with_unit", ascending=False).drop_duplicates("name")
mil["is_unique"] = mil.node_type.isin(["UniqueUnit"]).astype(int)
mil["domain"] = np.where(mil.building == "Dock", "Naval", "Land")

# ---------- 3. Damage of every unit vs every unit ----------
atk = {u: dict(zip(g.class_id, g.amount)) for u, g in attacks.groupby("unit_id")}
arm = {u: dict(zip(g.class_id, g.amount)) for u, g in armours.groupby("unit_id")}

def damage(a, d):
    """AoE2 formula: for each class both share, attack - armor (min 0); total min 1."""
    a_atk, d_arm = atk.get(a, {}), arm.get(d, {})
    total = bonus = 0
    for c, amount in a_atk.items():
        if c in d_arm:
            dmg = max(0, amount - d_arm[c])
            total += dmg
            if c not in (3, 4):
                bonus += dmg
    return max(1, total), bonus

stats = mil.set_index("unit_id")
rows = []
for a in stats.index:
    for d in stats.index:
        if stats.at[a, "domain"] != stats.at[d, "domain"]:
            continue  # land vs land, ships vs ships
        if stats.at[a, "attack"] <= 0 or stats.at[a, "reload_time"] <= 0:
            continue  # monks, transport ships, etc.
        dmg, bonus = damage(a, d)
        hits = int(np.ceil(stats.at[d, "hp"] / dmg))
        rows.append({
            "attacker_id": a, "defender_id": d,
            "damage_per_hit": dmg, "bonus_damage": bonus,
            "hits_to_kill": hits,
            "seconds_to_kill": round(hits * stats.at[a, "reload_time"], 2),
            "dps": dmg / stats.at[a, "reload_time"],
        })
m = pd.DataFrame(rows)

# ---------- 4. Cost-for-cost winner (Lanchester's square law) ----------
# strength of a unit type vs the other = dps * hp / cost^2  (same resources on both sides)
m = m.merge(m[["attacker_id", "defender_id", "dps"]].rename(
    columns={"attacker_id": "defender_id", "defender_id": "attacker_id", "dps": "dps_back"}),
    on=["attacker_id", "defender_id"], how="left")
hp, cost = stats.hp, stats.total_cost
strength_a = m.dps * m.attacker_id.map(hp) / m.attacker_id.map(cost) ** 2
strength_d = m.dps_back * m.defender_id.map(hp) / m.defender_id.map(cost) ** 2
m["advantage"] = np.log2(strength_a / strength_d).round(2)  # >0 attacker wins, <0 loses
m["result"] = np.select([m.advantage >= 1, m.advantage > 0, m.advantage > -1],
                        ["Hard counter", "Favoured", "Unfavoured"], "Countered")
m.loc[m.dps_back.isna(), "result"] = "Defender can't fight back"
m["dps"] = m.dps.round(2)
m = m.drop(columns="dps_back")

# ---------- 5. Save ----------
os.makedirs(OUT, exist_ok=True)
dim_armor_class.to_csv(f"{OUT}/dim_armor_class.csv", index=False, encoding="utf-8-sig")
mil[["unit_id", "name", "building", "node_type", "is_unique", "domain", "civs_with_unit"]] \
    .to_csv(f"{OUT}/dim_unit_military.csv", index=False, encoding="utf-8-sig")
m.to_csv(f"{OUT}/unit_matchups.csv", index=False, encoding="utf-8-sig")
print(f"{len(mil)} military units, {len(m)} matchups")

# quick sanity check
name = dict(zip(mil.unit_id, mil.name))
check = m.assign(attacker=m.attacker_id.map(name), defender=m.defender_id.map(name))
for a, d in [("Pikeman", "Knight"), ("Skirmisher", "Archer"), ("Knight", "Archer"),
             ("Camel Rider", "Knight"), ("Mangonel", "Archer")]:
    r = check[(check.attacker == a) & (check.defender == d)]
    if len(r):
        r = r.iloc[0]
        print(f"{a:12} vs {d:8} dmg/hit {r.damage_per_hit:>3}  advantage {r.advantage:>6}  {r.result}")
