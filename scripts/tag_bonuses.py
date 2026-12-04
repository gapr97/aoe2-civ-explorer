# AoE2 Civ Explorer - Phase 4: pre-tag civ bonuses with keyword rules
# Paste into a new Colab cell AFTER build_tables.py has run (it reuses civ_bonus).
# Result: civ_bonus.csv with line_affected + category (keyword rules + reviewed manual fixes).

import re
import pandas as pd

# Rules are checked top to bottom; the FIRST match wins, so specific rules go first.
# (line_affected, category, regex)
RULES = [
    ("Trade",          "Eco",      r"trade|market|caravan|guild|\bcog"),
    ("Food",           "Eco",      r"fishing ship|fish|farm|forag|hunt|shepherd|livestock|\bmills?\b|berr|pasture|folwark"),
    ("Elephants",      "Military", r"elephant"),
    ("Monks",          "Military", r"\bmonks?\b|monaster|relic|conver|faith|church"),
    ("Gunpowder",      "Military", r"gunpowder|hand cannon|bombard cannon|cannon galleon|fire lancer|janissar|conquistador|chemistry|rocket|grenadier"),
    ("Cavalry Archer", "Military", r"cavalry archer|mounted archer|camel archer|horse archer|mangudai|parthian"),
    ("Siege",          "Military", r"siege|\brams?\b|mangonel|onager|scorpion|trebuchet|ballista|petrar"),
    ("Navy",           "Military", r"ship|galley|\bdocks?\b|warship|dromon|galleon|careening|dry dock|navy|naval"),
    ("Infantry",       "Military", r"infantry|gambeson|militia|spearman|pikeman|halberdier|barracks|foot soldier|eagle|champion|swordsm|man-at-arms|huskarl|kamayuk"),
    ("Archery",        "Military", r"foot archer|archer|skirmisher|crossbow|arbalest|archery range|thumb ring|longbow|slinger"),
    ("Cavalry",        "Military", r"cavalry|knight|scout|stable|mounted|paladin|cavalier|hussar|lancer|camel|bloodlines|husbandry|cataphract"),
    ("Defence",        "Military", r"tower|\bcastles?\b(?! age)|wall|fortif|krepost|keep|buildings? .*hp|arrowslit|murder hole|masonry"),
    ("Wood",           "Eco",      r"lumber|wood|two-man saw|bow saw|double-bit"),
    ("Gold",           "Eco",      r"gold min|mining camp|\bgold\b"),
    ("Stone",          "Eco",      r"stone"),
    ("Villagers/Eco",  "Eco",      r"villager|town center|town watch|town patrol|house|builder|repair|resources|technolog|universit|loom|wheelbarrow|hand cart|economic|mule cart|population|start with|advanc|age up"),
    ("Military (general)", "Military", r"blacksmith|soldier|units?\b|attack|armor|hp\b|loot|destroyed|conscription|arson"),
]

def tag(text, bonus_type):
    t = text.lower()
    # for unique techs, only look at the effect inside the brackets
    if bonus_type == "Unique Tech":
        m = re.match(r"^[^(]+\((.*)\)$", t)
        t = m.group(1) if m else t
    # drop age names ("Castle Age", "Feudal/Castle/Imperial") so "Castle" only means the building
    t = re.sub(r"\b(dark|feudal|castle|imperial)\b(?=\s*(/|age))", "", t)
    for line, cat, pattern in RULES:
        if re.search(pattern, t):
            return line, cat
    return "Other", "Review"

tagged = civ_bonus.copy()
tagged[["line_affected", "category"]] = tagged.apply(lambda r: pd.Series(tag(r["text"], r["type"])), axis=1)

# Manual review: rows where the keyword rules got it wrong (data/manual/bonus_tag_fixes.csv)
ECO_LINES = {"Food", "Wood", "Gold", "Stone", "Trade", "Villagers/Eco"}
fixes = pd.read_csv(
    f"https://raw.githubusercontent.com/{USER}/{REPO}/main/data/manual/bonus_tag_fixes.csv")
fix_map = {(r.civ, r.text): r.line_affected for r in fixes.itertuples()}
tagged["line_affected"] = [fix_map.get((c, t), l) for c, t, l in
                           zip(tagged.civ, tagged.text, tagged.line_affected)]
tagged["category"] = ["Eco" if l in ECO_LINES else "Military" for l in tagged.line_affected]
tagged["manually_fixed"] = [int((c, t) in fix_map) for c, t in zip(tagged.civ, tagged.text)]
print(f"Applied {tagged.manually_fixed.sum()} manual fixes")

tagged.to_csv("processed/civ_bonus.csv", index=False, encoding="utf-8-sig")

print(tagged["line_affected"].value_counts().to_string())
print("\nRows the rules could not tag:", (tagged.category == "Review").sum())
print("\nSample:")
print(tagged.sample(15, random_state=1)[["civ", "text", "line_affected", "category"]].to_string(index=False))

try:
    from google.colab import files
    files.download("processed/civ_bonus.csv")
except ImportError:
    pass
