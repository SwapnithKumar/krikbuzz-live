"""Structured squad rosters with player IDs, roles, styles, jerseys, and team metadata."""

from __future__ import annotations

TEAM_METADATA: list[dict] = [
    {
        "id": "team-ind",
        "name": "India XI",
        "short_name": "India",
        "code": "IND",
        "color": "#2563eb",
        "category": "international",
        "region": "Asia",
    },
    {
        "id": "team-aus",
        "name": "Australia XI",
        "short_name": "Australia",
        "code": "AUS",
        "color": "#eab308",
        "category": "international",
        "region": "Oceania",
    },
    {
        "id": "team-eng",
        "name": "England XI",
        "short_name": "England",
        "code": "ENG",
        "color": "#dc2626",
        "category": "international",
        "region": "Europe",
    },
    {
        "id": "team-sa",
        "name": "South Africa XI",
        "short_name": "South Africa",
        "code": "SA",
        "color": "#16a34a",
        "category": "international",
        "region": "Africa",
    },
    {
        "id": "team-nz",
        "name": "New Zealand XI",
        "short_name": "New Zealand",
        "code": "NZ",
        "color": "#64748b",
        "category": "international",
        "region": "Oceania",
    },
    {
        "id": "team-lnd",
        "name": "London Spirit XI",
        "short_name": "London Spirit",
        "code": "LNS",
        "color": "#0ea5e9",
        "category": "franchise",
        "region": "UK",
    },
    {
        "id": "team-ovl",
        "name": "Oval Invincibles XI",
        "short_name": "Oval Invincibles",
        "code": "OVI",
        "color": "#10b981",
        "category": "franchise",
        "region": "UK",
    },
]

PLAYER_PROFILES: dict[str, list[dict]] = {
    "India XI": [
        {"id": "ind-rohit", "name": "R. Sharma", "short_name": "Rohit", "role": "batter", "jersey": 45, "batting_style": "Right-hand bat", "bowling_style": "Right-arm offbreak", "is_captain": True},
        {"id": "ind-kohli", "name": "V. Kohli", "short_name": "Kohli", "role": "batter", "jersey": 18, "batting_style": "Right-hand bat", "bowling_style": "Right-arm medium"},
        {"id": "ind-surya", "name": "S. Yadav", "short_name": "Surya", "role": "batter", "jersey": 63, "batting_style": "Right-hand bat", "bowling_style": "Right-arm offbreak"},
        {"id": "ind-pant", "name": "R. Pant", "short_name": "Pant", "role": "wicket_keeper", "jersey": 17, "batting_style": "Left-hand bat", "bowling_style": None},
        {"id": "ind-pandya", "name": "H. Pandya", "short_name": "Hardik", "role": "all_rounder", "jersey": 33, "batting_style": "Right-hand bat", "bowling_style": "Right-arm fast-medium"},
        {"id": "ind-jadeja", "name": "R. Jadeja", "short_name": "Jadeja", "role": "all_rounder", "jersey": 8, "batting_style": "Left-hand bat", "bowling_style": "Slow left-arm orthodox"},
        {"id": "ind-gill", "name": "S. Gill", "short_name": "Gill", "role": "batter", "jersey": 77, "batting_style": "Right-hand bat", "bowling_style": "Right-arm offbreak"},
        {"id": "ind-axar", "name": "A. Patel", "short_name": "Axar", "role": "all_rounder", "jersey": 20, "batting_style": "Left-hand bat", "bowling_style": "Slow left-arm orthodox"},
        {"id": "ind-bumrah", "name": "J. Bumrah", "short_name": "Bumrah", "role": "bowler", "jersey": 93, "batting_style": "Right-hand bat", "bowling_style": "Right-arm fast"},
        {"id": "ind-siraj", "name": "M. Siraj", "short_name": "Siraj", "role": "bowler", "jersey": 73, "batting_style": "Right-hand bat", "bowling_style": "Right-arm fast-medium"},
        {"id": "ind-arshdeep", "name": "A. Singh", "short_name": "Arshdeep", "role": "bowler", "jersey": 2, "batting_style": "Left-hand bat", "bowling_style": "Left-arm fast-medium"},
    ],
    "Australia XI": [
        {"id": "aus-head", "name": "T. Head", "short_name": "Head", "role": "batter", "jersey": 62, "batting_style": "Left-hand bat", "bowling_style": "Right-arm offbreak"},
        {"id": "aus-warner", "name": "D. Warner", "short_name": "Warner", "role": "batter", "jersey": 31, "batting_style": "Left-hand bat", "bowling_style": "Right-arm legbreak"},
        {"id": "aus-marsh", "name": "M. Marsh", "short_name": "Marsh", "role": "all_rounder", "jersey": 8, "batting_style": "Right-hand bat", "bowling_style": "Right-arm medium"},
        {"id": "aus-maxwell", "name": "G. Maxwell", "short_name": "Maxwell", "role": "all_rounder", "jersey": 32, "batting_style": "Right-hand bat", "bowling_style": "Right-arm offbreak"},
        {"id": "aus-stoinis", "name": "M. Stoinis", "short_name": "Stoinis", "role": "all_rounder", "jersey": 17, "batting_style": "Right-hand bat", "bowling_style": "Right-arm medium"},
        {"id": "aus-david", "name": "T. David", "short_name": "David", "role": "batter", "jersey": 85, "batting_style": "Right-hand bat", "bowling_style": "Right-arm offbreak"},
        {"id": "aus-wade", "name": "M. Wade", "short_name": "Wade", "role": "wicket_keeper", "jersey": 13, "batting_style": "Left-hand bat", "bowling_style": None},
        {"id": "aus-cummins", "name": "P. Cummins", "short_name": "Cummins", "role": "bowler", "jersey": 30, "batting_style": "Right-hand bat", "bowling_style": "Right-arm fast", "is_captain": True},
        {"id": "aus-starc", "name": "M. Starc", "short_name": "Starc", "role": "bowler", "jersey": 56, "batting_style": "Left-hand bat", "bowling_style": "Left-arm fast"},
        {"id": "aus-zampa", "name": "A. Zampa", "short_name": "Zampa", "role": "bowler", "jersey": 88, "batting_style": "Right-hand bat", "bowling_style": "Right-arm legbreak"},
        {"id": "aus-hazlewood", "name": "J. Hazlewood", "short_name": "Hazlewood", "role": "bowler", "jersey": 38, "batting_style": "Left-hand bat", "bowling_style": "Right-arm fast-medium"},
    ],
    "England XI": [
        {"id": "eng-buttler", "name": "J. Buttler", "short_name": "Buttler", "role": "wicket_keeper", "jersey": 63, "batting_style": "Right-hand bat", "bowling_style": None, "is_captain": True},
        {"id": "eng-salt", "name": "P. Salt", "short_name": "Salt", "role": "batter", "jersey": 61, "batting_style": "Right-hand bat", "bowling_style": None},
        {"id": "eng-brook", "name": "H. Brook", "short_name": "Brook", "role": "batter", "jersey": 88, "batting_style": "Right-hand bat", "bowling_style": "Right-arm medium"},
        {"id": "eng-livingstone", "name": "L. Livingstone", "short_name": "Livingstone", "role": "all_rounder", "jersey": 23, "batting_style": "Right-hand bat", "bowling_style": "Right-arm legbreak"},
        {"id": "eng-stokes", "name": "B. Stokes", "short_name": "Stokes", "role": "all_rounder", "jersey": 55, "batting_style": "Left-hand bat", "bowling_style": "Right-arm fast-medium"},
        {"id": "eng-curran", "name": "S. Curran", "short_name": "Curran", "role": "all_rounder", "jersey": 58, "batting_style": "Left-hand bat", "bowling_style": "Left-arm medium-fast"},
        {"id": "eng-archer", "name": "J. Archer", "short_name": "Archer", "role": "bowler", "jersey": 22, "batting_style": "Right-hand bat", "bowling_style": "Right-arm fast"},
        {"id": "eng-wood", "name": "M. Wood", "short_name": "Wood", "role": "bowler", "jersey": 33, "batting_style": "Right-hand bat", "bowling_style": "Right-arm fast"},
        {"id": "eng-rashid", "name": "A. Rashid", "short_name": "Rashid", "role": "bowler", "jersey": 95, "batting_style": "Right-hand bat", "bowling_style": "Right-arm legbreak"},
        {"id": "eng-jacks", "name": "W. Jacks", "short_name": "Jacks", "role": "all_rounder", "jersey": 20, "batting_style": "Right-hand bat", "bowling_style": "Right-arm offbreak"},
        {"id": "eng-topley", "name": "R. Topley", "short_name": "Topley", "role": "bowler", "jersey": 38, "batting_style": "Right-hand bat", "bowling_style": "Left-arm fast-medium"},
    ],
    "South Africa XI": [
        {"id": "sa-dekock", "name": "Q. de Kock", "short_name": "de Kock", "role": "wicket_keeper", "jersey": 12, "batting_style": "Left-hand bat", "bowling_style": None},
        {"id": "sa-markram", "name": "A. Markram", "short_name": "Markram", "role": "batter", "jersey": 4, "batting_style": "Right-hand bat", "bowling_style": "Right-arm offbreak", "is_captain": True},
        {"id": "sa-klaasen", "name": "H. Klaasen", "short_name": "Klaasen", "role": "wicket_keeper", "jersey": 45, "batting_style": "Right-hand bat", "bowling_style": None},
        {"id": "sa-miller", "name": "D. Miller", "short_name": "Miller", "role": "batter", "jersey": 10, "batting_style": "Left-hand bat", "bowling_style": None},
        {"id": "sa-stubbs", "name": "T. Stubbs", "short_name": "Stubbs", "role": "batter", "jersey": 30, "batting_style": "Right-hand bat", "bowling_style": "Right-arm offbreak"},
        {"id": "sa-jansen", "name": "M. Jansen", "short_name": "Jansen", "role": "all_rounder", "jersey": 70, "batting_style": "Right-hand bat", "bowling_style": "Left-arm fast"},
        {"id": "sa-maharaj", "name": "K. Maharaj", "short_name": "Maharaj", "role": "bowler", "jersey": 16, "batting_style": "Right-hand bat", "bowling_style": "Slow left-arm orthodox"},
        {"id": "sa-rabada", "name": "K. Rabada", "short_name": "Rabada", "role": "bowler", "jersey": 25, "batting_style": "Left-hand bat", "bowling_style": "Right-arm fast"},
        {"id": "sa-nortje", "name": "A. Nortje", "short_name": "Nortje", "role": "bowler", "jersey": 20, "batting_style": "Right-hand bat", "bowling_style": "Right-arm fast"},
        {"id": "sa-shamsi", "name": "T. Shamsi", "short_name": "Shamsi", "role": "bowler", "jersey": 26, "batting_style": "Right-hand bat", "bowling_style": "Left-arm wrist-spin"},
        {"id": "sa-coetzee", "name": "G. Coetzee", "short_name": "Coetzee", "role": "bowler", "jersey": 62, "batting_style": "Right-hand bat", "bowling_style": "Right-arm fast"},
    ],
    "New Zealand XI": [
        {"id": "nz-conway", "name": "D. Conway", "short_name": "Conway", "role": "wicket_keeper", "jersey": 88, "batting_style": "Left-hand bat", "bowling_style": None},
        {"id": "nz-ravindra", "name": "R. Ravindra", "short_name": "Ravindra", "role": "all_rounder", "jersey": 8, "batting_style": "Left-hand bat", "bowling_style": "Slow left-arm orthodox"},
        {"id": "nz-williamson", "name": "K. Williamson", "short_name": "Williamson", "role": "batter", "jersey": 22, "batting_style": "Right-hand bat", "bowling_style": "Right-arm offbreak", "is_captain": True},
        {"id": "nz-mitchell", "name": "D. Mitchell", "short_name": "Mitchell", "role": "all_rounder", "jersey": 75, "batting_style": "Right-hand bat", "bowling_style": "Right-arm medium"},
        {"id": "nz-phillips", "name": "G. Phillips", "short_name": "Phillips", "role": "all_rounder", "jersey": 23, "batting_style": "Right-hand bat", "bowling_style": "Right-arm offbreak"},
        {"id": "nz-santner", "name": "M. Santner", "short_name": "Santner", "role": "all_rounder", "jersey": 74, "batting_style": "Left-hand bat", "bowling_style": "Slow left-arm orthodox"},
        {"id": "nz-henry", "name": "M. Henry", "short_name": "Henry", "role": "bowler", "jersey": 21, "batting_style": "Right-hand bat", "bowling_style": "Right-arm fast-medium"},
        {"id": "nz-boult", "name": "T. Boult", "short_name": "Boult", "role": "bowler", "jersey": 18, "batting_style": "Right-hand bat", "bowling_style": "Left-arm fast-medium"},
        {"id": "nz-ferguson", "name": "L. Ferguson", "short_name": "Ferguson", "role": "bowler", "jersey": 69, "batting_style": "Right-hand bat", "bowling_style": "Right-arm fast"},
        {"id": "nz-sodhi", "name": "I. Sodhi", "short_name": "Sodhi", "role": "bowler", "jersey": 61, "batting_style": "Right-hand bat", "bowling_style": "Right-arm legbreak"},
        {"id": "nz-latham", "name": "T. Latham", "short_name": "Latham", "role": "wicket_keeper", "jersey": 48, "batting_style": "Left-hand bat", "bowling_style": None},
    ],
    "London Spirit XI": [
        {"id": "lnd-crawley", "name": "Z. Crawley", "short_name": "Crawley", "role": "batter", "jersey": 11, "batting_style": "Right-hand bat", "bowling_style": None},
        {"id": "lnd-lawrence", "name": "D. Lawrence", "short_name": "Lawrence", "role": "all_rounder", "jersey": 28, "batting_style": "Right-hand bat", "bowling_style": "Right-arm offbreak", "is_captain": True},
        {"id": "lnd-russell", "name": "A. Russell", "short_name": "Russell", "role": "all_rounder", "jersey": 12, "batting_style": "Right-hand bat", "bowling_style": "Right-arm fast"},
        {"id": "lnd-hetmyer", "name": "S. Hetmyer", "short_name": "Hetmyer", "role": "batter", "jersey": 2, "batting_style": "Left-hand bat", "bowling_style": None},
        {"id": "lnd-dawson", "name": "L. Dawson", "short_name": "Dawson", "role": "all_rounder", "jersey": 8, "batting_style": "Right-hand bat", "bowling_style": "Slow left-arm orthodox"},
        {"id": "lnd-stone", "name": "O. Stone", "short_name": "Stone", "role": "bowler", "jersey": 19, "batting_style": "Right-hand bat", "bowling_style": "Right-arm fast"},
    ],
    "Oval Invincibles XI": [
        {"id": "ovl-jacks", "name": "W. Jacks", "short_name": "Jacks", "role": "all_rounder", "jersey": 20, "batting_style": "Right-hand bat", "bowling_style": "Right-arm offbreak"},
        {"id": "ovl-billings", "name": "S. Billings", "short_name": "Billings", "role": "wicket_keeper", "jersey": 7, "batting_style": "Right-hand bat", "bowling_style": None, "is_captain": True},
        {"id": "ovl-curran", "name": "S. Curran", "short_name": "Curran", "role": "all_rounder", "jersey": 58, "batting_style": "Left-hand bat", "bowling_style": "Left-arm medium-fast"},
        {"id": "ovl-narine", "name": "S. Narine", "short_name": "Narine", "role": "all_rounder", "jersey": 74, "batting_style": "Left-hand bat", "bowling_style": "Right-arm offbreak"},
        {"id": "ovl-zampa", "name": "A. Zampa", "short_name": "Zampa", "role": "bowler", "jersey": 88, "batting_style": "Right-hand bat", "bowling_style": "Right-arm legbreak"},
        {"id": "ovl-johnson", "name": "S. Johnson", "short_name": "Johnson", "role": "bowler", "jersey": 41, "batting_style": "Left-hand bat", "bowling_style": "Left-arm fast"},
    ],
}

TEAM_ROSTERS: dict[str, dict[str, list[str]]] = {
    "India XI": {
        "batters": [p["name"] for p in PLAYER_PROFILES["India XI"]],
        "bowlers": ["J. Bumrah", "A. Singh", "M. Siraj", "H. Pandya", "R. Jadeja", "A. Patel"],
    },
    "Australia XI": {
        "batters": [p["name"] for p in PLAYER_PROFILES["Australia XI"]],
        "bowlers": ["M. Starc", "P. Cummins", "J. Hazlewood", "A. Zampa", "M. Stoinis", "G. Maxwell"],
    },
    "England XI": {
        "batters": [p["name"] for p in PLAYER_PROFILES["England XI"]],
        "bowlers": ["J. Archer", "M. Wood", "A. Rashid", "S. Curran", "R. Topley", "L. Livingstone"],
    },
    "South Africa XI": {
        "batters": [p["name"] for p in PLAYER_PROFILES["South Africa XI"]],
        "bowlers": ["K. Rabada", "A. Nortje", "M. Jansen", "K. Maharaj", "T. Shamsi", "G. Coetzee"],
    },
    "New Zealand XI": {
        "batters": [p["name"] for p in PLAYER_PROFILES["New Zealand XI"]],
        "bowlers": ["T. Boult", "M. Henry", "L. Ferguson", "M. Santner", "I. Sodhi", "R. Ravindra"],
    },
    "London Spirit XI": {
        "batters": [p["name"] for p in PLAYER_PROFILES["London Spirit XI"]],
        "bowlers": ["O. Stone", "A. Russell", "L. Dawson", "D. Lawrence"],
    },
    "Oval Invincibles XI": {
        "batters": [p["name"] for p in PLAYER_PROFILES["Oval Invincibles XI"]],
        "bowlers": ["S. Curran", "S. Narine", "A. Zampa", "S. Johnson"],
    },
}

_NAME_TO_ID: dict[tuple[str, str], str] = {
    (team, p["name"]): p["id"]
    for team, squad in PLAYER_PROFILES.items()
    for p in squad
}


def get_roster(team_name: str) -> dict[str, list[str]]:
    if team_name in TEAM_ROSTERS:
        return TEAM_ROSTERS[team_name]
    return {
        "batters": [f"{team_name} Batter {i}" for i in range(1, 12)],
        "bowlers": [f"{team_name} Bowler {i}" for i in range(1, 7)],
    }


def lookup_player_id(team_name: str, player_name: str | None) -> str | None:
    if not player_name:
        return None
    return _NAME_TO_ID.get((team_name, player_name))
