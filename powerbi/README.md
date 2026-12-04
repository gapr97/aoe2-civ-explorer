# Power BI model guide

## 1. Load the tables

In Power BI Desktop, use **Get Data → Web** for each file, with this URL pattern:

```
https://raw.githubusercontent.com/gapr97/aoe2-civ-explorer/main/data/processed/<file>.csv
```

| Table | Type | Notes |
|---|---|---|
| `dim_civ` | Dimension | One row per civ: the centre of the model |
| `dim_map` | Dimension | Map and map type |
| `dim_elo_bracket` | Dimension | Sort `elo_bracket` by the `sort` column |
| `dim_unit_military` | Dimension | Military units |
| `civ_bonus` | Fact | Bonuses with `line_affected` and `category` |
| `civ_tech_tree` | Fact | `available` = 1 or 0 per civ, unit and tech |
| `civ_line_scores` | Fact | 0–10 score per civ and line (radar chart) |
| `unit_matchups` | Fact | Attacker vs defender results |
| `fact_civ_games` | Fact | Games and wins by civ, map, Elo, ladder, patch |
| `fact_civ_duration` | Fact | Games and wins by civ and game length (1v1) |
| `fact_matchups` | Fact | Games and wins by civ and opponent civ (1v1) |

The last three, plus `dim_map` and `dim_elo_bracket`, exist after `build_match_stats.py` has been run.

Also add two copies for role-playing dimensions (right-click the table → **Reference**):
- `dim_opponent` = copy of `dim_civ`, for the opponent side of `fact_matchups`
- `dim_defender` = copy of `dim_unit_military`, for the defender side of `unit_matchups`

## 2. Relationships

All one-to-many, single direction, from the dimension to the fact.

| From (one) | To (many) |
|---|---|
| `dim_civ[civ]` | `civ_bonus[civ]`, `civ_tech_tree[civ]`, `civ_line_scores[civ]`, `fact_civ_games[civ]`, `fact_civ_duration[civ]`, `fact_matchups[civ]` |
| `dim_opponent[civ]` | `fact_matchups[opp_civ]` |
| `dim_map[map]` | `fact_civ_games[map]` |
| `dim_elo_bracket[elo_bracket]` | `fact_civ_games`, `fact_civ_duration`, `fact_matchups` (each on `elo_bracket`) |
| `dim_unit_military[unit_id]` | `unit_matchups[attacker_id]` |
| `dim_defender[unit_id]` | `unit_matchups[defender_id]` |

## 3. Measures

Put them in an empty table called `_Measures` (**Enter data** → name it → load).

```DAX
Games = SUM ( fact_civ_games[games] )
Wins = SUM ( fact_civ_games[wins] )
Win Rate = DIVIDE ( [Wins], [Games] )

-- average of all civs under the current filters (map, Elo...)
Win Rate All Civs = CALCULATE ( [Win Rate], REMOVEFILTERS ( dim_civ ) )
Win Rate vs Avg = [Win Rate] - [Win Rate All Civs]

-- share of all player-games where this civ was picked
Pick Rate = DIVIDE ( [Games], CALCULATE ( [Games], REMOVEFILTERS ( dim_civ ) ) )

-- maps page: how a map shifts this civ's win rate
Civ Win Rate All Maps = CALCULATE ( [Win Rate], REMOVEFILTERS ( dim_map ) )
Map Effect = [Win Rate] - [Civ Win Rate All Maps]

-- matchups page
Matchup Games = SUM ( fact_matchups[games] )
Matchup Win Rate = DIVIDE ( SUM ( fact_matchups[wins] ), [Matchup Games] )

-- game length (economy page)
Duration Win Rate = DIVIDE ( SUM ( fact_civ_duration[wins] ), SUM ( fact_civ_duration[games] ) )

-- flag small samples: grey these out with conditional formatting
Low Sample = IF ( [Games] < 100, 1, 0 )

-- tech tree
Missing Units and Techs = CALCULATE ( COUNTROWS ( civ_tech_tree ), civ_tech_tree[available] = 0 )
Line Score = AVERAGE ( civ_line_scores[score] )
```

## 4. Pages

| Page | Main visuals |
|---|---|
| Overview | Civ slicer, specialty card, radar of `Line Score` by line (or a bar chart), bonus table, team bonus card |
| Military | Missing units and techs by building and age, unique units |
| Economy | Eco bonuses, `Duration Win Rate` by game length |
| Matchups | `Matchup Win Rate` by opponent civ (sorted bar), Elo bracket slicer |
| Maps | `Map Effect` by map (diverging bar), grouped by map type |
| Unique unit | Drill-through from a unit: stats, and `unit_matchups` filtered by attacker and defender |

Sync the civ slicer across all pages: **View → Sync slicers**.

Power BI has no built-in radar chart. Get one from **AppSource** (e.g. "Radar Chart" by Microsoft), or use a bar chart sorted by line.
