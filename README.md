# Age of Empires II Civ Explorer

A Power BI report where you pick any of the 56 civilizations in *Age of Empires II: Definitive Edition* and see:

- **Strengths and weaknesses**: a 0–10 score per line (Archery, Cavalry, Infantry, Siege, Navy…)
- **Bonuses**: every civ bonus, unique tech and team bonus, tagged by what it affects
- **What it's missing**: units and upgrades not in its tech tree
- **Counters**: which units beat its units cost-for-cost, and which units it beats
- **Ranked results**: win rate by map, Elo bracket, game length and opponent

> Screenshots and the interactive link go here once the report is finished.

## Data sources

| Source | What it provides |
|---|---|
| [SiegeEngineers/aoe2techtree](https://github.com/SiegeEngineers/aoe2techtree) | Civ tech trees, unit and tech stats, civ bonus texts (the data behind aoe2techtree.net) |
| [aoe2-guide open data](https://aoe2-guide.vercel.app/data) | Ranked 1v1 and team match results from the game's community API |

## Pipeline

```
aoe2techtree JSON ──► build_tables.py ──► dim_civ, dim_unit, dim_tech, civ_tech_tree,
                                          civ_bonus, unit_attacks, unit_armours
                                │
                                ├──► tag_bonuses.py ──► civ_bonus (line_affected, category)
                                ├──► build_counters.py ──► unit_matchups, dim_unit_military
                                └──► build_line_scores.py ──► civ_line_scores

ranked match dumps ──► build_match_stats.py ──► fact_civ_games, fact_civ_duration,
                                                fact_matchups, dim_map, dim_elo_bracket
                                                                   │
                                           all CSVs in data/processed ──► Power BI
```

The scripts run in Google Colab and read their inputs straight from this repo, so nothing has to be installed. Run them in this order: `build_tables`, `tag_bonuses`, `build_counters`, `build_line_scores`, `build_match_stats`. Power BI loads the CSVs from GitHub by URL, so the report works on any computer.

## Methods

**Bonus tagging.** Each of the 392 civ bonuses and unique techs is tagged with the line it affects (Archery, Cavalry, Food…) and whether it's an Eco or Military bonus. A first pass uses keyword rules; 58 rows the rules got wrong were reviewed by hand and stored separately in [`data/manual/bonus_tag_fixes.csv`](data/manual/bonus_tag_fixes.csv), so the manual decisions are visible and re-applied every time the data is rebuilt.

**Unit counters.** For every pair of the 234 military units, damage per hit uses the game's armor-class formula: for each class both units share, attack minus armor (minimum 0), with a minimum of 1 damage in total. The cost-for-cost winner uses [Lanchester's square law](https://en.wikipedia.org/wiki/Lanchester%27s_laws): with equal resources on both sides, a unit type's strength is `dps × HP / cost²`. The `advantage` column is the log2 ratio of the two strengths, so +1 means twice as strong.

**Line scores.** Each civ gets a 0–10 score per line: up to 6 points for how complete its tech tree is in that line, plus 1 point per civ bonus, unique tech or unique unit for that line (up to 4). As a check, a civ's highest-scoring military line matches the game's own label (e.g. "Cavalry civilization") for 48 of the 56 civs. Most of the 8 that differ come from bonuses the labels don't emphasise, for example Byzantines scoring highest on Navy.

**Match data.** Games under 5 minutes, games with an unknown civ and 1v1 mirror matches are removed. Win rates are shown with their game counts so small samples can be spotted.

## Limitations

- Counters use base stats only: no Blacksmith upgrades, civ bonuses, range, speed or micro. Because archers can't kite in this model, tanky melee units look stronger than they are in real games.
- Match data covers the current patch only and resets when a new patch is released.
- Three armor class names are unconfirmed and marked "(?)" in `dim_armor_class.csv`.

## Repository structure

```
data/source/      raw game data from aoe2techtree
data/manual/      hand-reviewed corrections
data/processed/   clean tables used by Power BI
scripts/          Python pipeline (run in Colab)
powerbi/          the report and the model guide
```
