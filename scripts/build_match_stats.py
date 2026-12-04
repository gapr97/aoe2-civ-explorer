# AoE2 Civ Explorer - Phase 6: ranked match data -> win rates
# Run in Colab (needs internet). Downloads the ranked match dumps published at
# https://aoe2-guide.vercel.app/data, cleans them and aggregates them into small
# tables that Power BI can read straight from GitHub.
#
# Cleaning rules:
#   - completed matches with a known civ for every player
#   - games shorter than 5 minutes removed (early quits / disconnects)
#   - 1v1: one winner and one loser; mirror matches (same civ) removed
#
# Outputs (processed/):
#   fact_civ_games.csv     civ x map x elo bracket x ladder x patch -> games, wins
#   fact_civ_duration.csv  civ x game-length bucket x elo bracket   -> games, wins (1v1)
#   fact_matchups.csv      civ x opponent civ x elo bracket         -> games, wins (1v1)
#   dim_map.csv            every map seen, with a map type (fill the blanks by hand)
#   dim_elo_bracket.csv    bracket labels in sort order

import os
import numpy as np
import pandas as pd

USER = "gapr97"
REPO = "aoe2-civ-explorer"
DATA_URL = "https://aoe2-guide.vercel.app/data"
OUT = "processed"
MIN_MINUTES = 5

matches = pd.read_parquet(f"{DATA_URL}/matches.parquet")
players = pd.read_parquet(f"{DATA_URL}/players.parquet")
print(f"downloaded: {len(matches):,} matches, {len(players):,} player rows")

# ---------- 1. Clean ----------
matches = matches[matches.duration_min >= MIN_MINUTES]
players = players[players.match_id.isin(matches.match_id)]

# drop matches where any player's civ is unknown
bad = players.loc[players.civ.isna(), "match_id"].unique()
players = players[~players.match_id.isin(bad)]
matches = matches[matches.match_id.isin(players.match_id)]

# civ names come in lowercase ("britons"): match them to dim_civ ignoring case
dim_civ = pd.read_csv(f"https://raw.githubusercontent.com/{USER}/{REPO}/main/data/processed/dim_civ.csv")
civ_lookup = {c.lower(): c for c in dim_civ.civ}
players["civ"] = players.civ.str.lower().map(civ_lookup).fillna(players.civ)
unknown = sorted(set(players.civ) - set(dim_civ.civ))
if unknown:
    print("civ names not in dim_civ (fix the spelling or add them):", unknown)
missing_civs = sorted(set(dim_civ.civ) - set(players.civ))
if missing_civs:
    print("civs with no games in this data (probably not mapped by the source yet):", missing_civs)

# ---------- 2. Elo brackets and game-length buckets ----------
ELO_BINS = [0, 1000, 1200, 1400, 1600, 1800, 10_000]
ELO_LABELS = ["<1000", "1000-1199", "1200-1399", "1400-1599", "1600-1799", "1800+"]
matches["elo_bracket"] = pd.cut(matches.avg_elo, ELO_BINS, labels=ELO_LABELS, right=False)

DUR_BINS = [0, 15, 25, 35, 50, 10_000]
DUR_LABELS = ["<15 min", "15-24 min", "25-34 min", "35-49 min", "50+ min"]
matches["duration_bucket"] = pd.cut(matches.duration_min, DUR_BINS, labels=DUR_LABELS, right=False)

pm = players.merge(matches[["match_id", "ladder", "map", "patch", "elo_bracket", "duration_bucket"]],
                   on="match_id")
pm["won"] = pm.won.astype(int)

# ---------- 3. 1v1 opponents ----------
one = pm[pm.ladder == "1v1"]
sizes = one.groupby("match_id").agg(n=("civ", "size"), w=("won", "sum"))
valid = sizes[(sizes.n == 2) & (sizes.w == 1)].index      # exactly one winner
one = one[one.match_id.isin(valid)]
opp = one[["match_id", "profile_id", "civ"]].rename(columns={"profile_id": "opp_profile", "civ": "opp_civ"})
one = one.merge(opp, on="match_id")
one = one[one.profile_id != one.opp_profile]
one = one[one.civ != one.opp_civ]                          # no mirrors
print(f"clean 1v1 games: {one.match_id.nunique():,}")

# team games: keep everything that passed the basic cleaning
team = pm[pm.ladder == "team"]
games_rows = pd.concat([one[pm.columns], team])

def agg(df, keys):
    out = (df.groupby(keys, observed=True)
             .agg(games=("won", "size"), wins=("won", "sum"))
             .reset_index())
    return out

fact_civ_duration = agg(one, ["civ", "duration_bucket", "elo_bracket"])
fact_matchups = agg(one, ["civ", "opp_civ", "elo_bracket"])

# ---------- 4. Map names and types ----------
# Map names come as "black_forest", "africanclearing"... Normalise them to a key
# (lowercase letters only), then give each a readable name and a type.
# Maps not listed keep a tidied name and a blank type: fill those in by hand.
import re
def map_key(name):
    return re.sub(r"[^a-z]", "", str(name).lower())

MAPS = {  # key: (display name, type)
    "arabia": ("Arabia", "Open"), "goldenpit": ("Golden Pit", "Open"),
    "goldrush": ("Gold Rush", "Open"), "steppe": ("Steppe", "Open"),
    "africanclearing": ("African Clearing", "Open"), "atacama": ("Atacama", "Open"),
    "oasis": ("Oasis", "Open"), "budapest": ("Budapest", "Open"),
    "kilimanjaro": ("Kilimanjaro", "Open"),
    "arena": ("Arena", "Closed"), "blackforest": ("Black Forest", "Closed"),
    "hideout": ("Hideout", "Closed"), "fortress": ("Fortress", "Closed"),
    "hillfort": ("Hill Fort", "Closed"), "acropolis": ("Acropolis", "Closed"),
    "socotra": ("Socotra", "Closed"), "cenotes": ("Cenotes", "Closed"),
    "islands": ("Islands", "Water"), "teamislands": ("Team Islands", "Water"),
    "baltic": ("Baltic", "Water"), "archipelago": ("Archipelago", "Water"),
    "nomad": ("Nomad", "Nomad"), "landnomad": ("Land Nomad", "Nomad"),
    "landmadness": ("Land Madness", "Nomad"),
    "fourlakes": ("Four Lakes", "Hybrid"), "coastal": ("Coastal", "Hybrid"),
    "mediterranean": ("Mediterranean", "Hybrid"), "continental": ("Continental", "Hybrid"),
    "lombardia": ("Lombardia", "Hybrid"), "rivers": ("Rivers", "Hybrid"),
    "scandinavia": ("Scandinavia", "Hybrid"),
    "highland": ("Highland", "Land"), "valley": ("Valley", "Land"), "mongolia": ("Mongolia", "Land"),
    "megarandom": ("MegaRandom", "Random"),
    "emrunestones": ("Runestones (Empire Wars)", "Open"),
    "glade": ("Glade", "Closed"),          # bases ringed by forest, one opening to an open middle
    "marketplace": ("Marketplace", "Open"),  # forest only in the middle
    "seasons": ("Seasons", "Land"),          # players split by a (partly) walkable river
    "haboob": ("Haboob", "Open"),            # open middle, small forests between players
}
def map_name(raw):
    k = map_key(raw)
    if k in MAPS:
        return MAPS[k][0]
    return str(raw).replace("_", " ").strip().title()

name_to_type = {v[0]: v[1] for v in MAPS.values()}
games_rows["map"] = games_rows["map"].map(map_name)

fact_civ_games = agg(games_rows, ["civ", "map", "elo_bracket", "ladder", "patch"])

maps = (games_rows.groupby("map").size().rename("games").reset_index()
        .sort_values("games", ascending=False))
maps["map_type"] = maps["map"].map(name_to_type).fillna("")
dim_map = maps[["map", "map_type", "games"]]
missing = dim_map[dim_map.map_type == ""]
if len(missing):
    print(f"\n{len(missing)} maps need a map_type - add them to MAPS above:")
    print(missing.to_string(index=False))

dim_elo = pd.DataFrame({"elo_bracket": ELO_LABELS, "sort": range(len(ELO_LABELS))})

# ---------- 5. Save ----------
os.makedirs(OUT, exist_ok=True)
for name, df in {"fact_civ_games": fact_civ_games, "fact_civ_duration": fact_civ_duration,
                 "fact_matchups": fact_matchups, "dim_map": dim_map,
                 "dim_elo_bracket": dim_elo}.items():
    df.to_csv(f"{OUT}/{name}.csv", index=False, encoding="utf-8-sig")
    print(f"{name:18} {len(df):>7,} rows")

# quick look: 1v1 win rates, all Elo
wr = (fact_civ_games[fact_civ_games.ladder == "1v1"].groupby("civ")[["games", "wins"]].sum())
wr["win_rate"] = (wr.wins / wr.games).round(3)
print("\n1v1 win rate - top 5 and bottom 5:")
print(wr.sort_values("win_rate").iloc[np.r_[-5:0, 0:5]].to_string())

try:
    import shutil
    from google.colab import files
    shutil.make_archive("match_stats", "zip", OUT)
    files.download("match_stats.zip")
except ImportError:
    pass
