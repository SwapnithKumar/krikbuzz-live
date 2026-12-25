"""Idempotent seed bootstrap for admin user, teams, players, competitions, providers, and multi-format demo matches."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.models import (
    Ball,
    Competition,
    Innings,
    Match,
    MatchInterruption,
    Player,
    Team,
    TournamentStanding,
    User,
)
from app.services.formats import get_format_config
from app.services.providers import provider_registry
from app.services.rosters import PLAYER_PROFILES, TEAM_METADATA, lookup_player_id
from app.services.tournaments import calculate_nrr

logger = logging.getLogger(__name__)


def _seed_balls_for_innings(
    db: Session,
    *,
    match: Match,
    innings: Innings,
    seq_start: int,
    deliveries: list[tuple[int, int, str | None, bool, str | None, str, str, str]],
    bpo: int = 6,
) -> int:
    """Persist realistic demo ball rows cleanly so scorecards/analytics work immediately."""
    seq = seq_start
    total_runs = 0
    wickets = 0
    legal_balls = 0
    now = datetime.now(UTC)

    for batter_runs, extras, extra_type, wkt, wkt_type, striker, non_striker, bowler in deliveries:
        seq += 1
        is_legal = extra_type not in {"wide", "no_ball", "penalty"}
        over_num = (legal_balls // bpo) + 1
        ball_num = (legal_balls % bpo) + 1
        tot = batter_runs + extras
        total_runs += tot
        if is_legal:
            legal_balls += 1
        if wkt and wkt_type != "retired_hurt":
            wickets += 1

        event_tag = (
            "wicket"
            if wkt
            else extra_type
            if extra_type in {"wide", "no_ball", "bye", "leg_bye"}
            else "six"
            if batter_runs == 6
            else "four"
            if batter_runs == 4
            else "normal"
        )
        db.add(
            Ball(
                match_id=match.id,
                innings_id=innings.id,
                seq=seq,
                cycle=match.current_cycle,
                innings_number=innings.innings_number,
                over_number=over_num,
                ball_number=ball_num,
                batter_runs=batter_runs,
                extras=extras,
                total_runs=tot,
                extra_type=extra_type,
                is_legal=is_legal,
                wicket=wkt,
                wicket_type=wkt_type if wkt else None,
                bowler_credited=wkt and wkt_type not in {"run_out", "retired_hurt", "retired_out"},
                dismissed_batter=striker if wkt else None,
                dismissed_batter_id=lookup_player_id(innings.batting_team, striker) if wkt else None,
                striker=striker,
                striker_id=lookup_player_id(innings.batting_team, striker),
                non_striker=non_striker,
                non_striker_id=lookup_player_id(innings.batting_team, non_striker),
                bowler=bowler,
                bowler_id=lookup_player_id(innings.bowling_team, bowler),
                event_tag=event_tag,
                score_runs=total_runs,
                score_wickets=wickets,
                score_legal_balls=legal_balls,
                score_target=innings.target,
                created_at=now,
            )
        )
    innings.total_runs = total_runs
    innings.wickets = wickets
    innings.legal_balls = legal_balls
    match.last_seq = max(match.last_seq, seq)
    db.flush()
    return seq


def seed_initial_data(db: Session, settings: Settings | None = None) -> None:
    settings = settings or get_settings()

    # 1. Bootstrap admin account strictly from env config
    admin_email = settings.admin_email.lower().strip()
    existing_admin = db.scalar(select(User).where(User.email == admin_email))
    if existing_admin is None:
        db.add(
            User(
                name=settings.admin_name,
                email=admin_email,
                password_hash=hash_password(settings.admin_password),
                role="admin",
                avatar_url=None,
            )
        )
        logger.info("Seeded bootstrap admin account", extra={"fields": {"email": admin_email}})

    # 1b. Seed demo fan account for easy testing/login
    demo_fan_email = "fan@krikbuzz.live"
    existing_fan = db.scalar(select(User).where(User.email == demo_fan_email))
    if existing_fan is None:
        db.add(
            User(
                name="Demo Fan",
                email=demo_fan_email,
                password_hash=hash_password("FanPassword123!"),
                role="fan",
                avatar_url=None,
            )
        )
        logger.info("Seeded demo fan account", extra={"fields": {"email": demo_fan_email}})

    # 2. Seed Teams
    for tm in TEAM_METADATA:
        if db.get(Team, tm["id"]) is None:
            db.add(
                Team(
                    id=tm["id"],
                    name=tm["name"],
                    short_name=tm["short_name"],
                    code=tm["code"],
                    color=tm["color"],
                    category=tm["category"],
                    region=tm["region"],
                    data_source="demo_simulation",
                )
            )
    db.flush()

    # 3. Seed normalized player records with style/captain metadata
    for team_name, squad in PLAYER_PROFILES.items():
        for profile in squad:
            existing_p = db.get(Player, profile["id"])
            if existing_p is None:
                db.add(
                    Player(
                        id=profile["id"],
                        name=profile["name"],
                        short_name=profile["short_name"],
                        team=team_name,
                        role=profile["role"],
                        jersey_number=profile["jersey"],
                        batting_style=profile.get("batting_style"),
                        bowling_style=profile.get("bowling_style"),
                        is_captain=bool(profile.get("is_captain", False)),
                        avatar_url=None,
                    )
                )
            else:
                if not existing_p.batting_style:
                    existing_p.batting_style = profile.get("batting_style")
                if not existing_p.bowling_style:
                    existing_p.bowling_style = profile.get("bowling_style")
                existing_p.is_captain = bool(profile.get("is_captain", False))
    db.flush()

    # 4. Seed Provider Registry rows
    provider_registry.sync_registry_rows(db)

    # 5. Seed Competitions & Standings (labeled demo_simulation)
    competitions = [
        {
            "id": "kpl-t20-2026",
            "name": "Krikbuzz Premier Series 2026",
            "short_name": "KPS T20 2026",
            "season": "2026",
            "format": "T20",
            "category": "international",
            "status": "ongoing",
            "description": "Flagship 4-team T20I demonstration tournament showcasing live rules, standings, and AI intelligence.",
            "start_date": "2026-12-10",
            "end_date": "2026-12-30",
            "playoff_structure": {
                "format": "Top 2 to Final",
                "qualifier": "India XI vs Australia XI (Demo Projection)",
                "final": "Winner vs 2nd Seed — Dec 30, 2026",
            },
            "standings": [
                ("India XI", 4, 3, 1, 0, 0, 0, 6, 728, 78.0, 672, 80.0, ["W", "W", "L", "W"]),
                ("Australia XI", 4, 2, 2, 0, 0, 0, 4, 704, 80.0, 688, 79.0, ["W", "L", "W", "L"]),
                ("England XI", 3, 2, 1, 0, 0, 0, 4, 520, 58.0, 514, 60.0, ["L", "W", "W"]),
                ("South Africa XI", 3, 0, 3, 0, 0, 0, 0, 480, 60.0, 558, 57.0, ["L", "L", "L"]),
            ],
        },
        {
            "id": "test-trophy-2026",
            "name": "Krikbuzz Test Championship 2026",
            "short_name": "Test Series 2026",
            "season": "2026",
            "format": "TEST",
            "category": "international",
            "status": "ongoing",
            "description": "Five-day red-ball demonstration series with 4-innings support, sessions, lead/deficit tracking, and 3-outcome win probability.",
            "start_date": "2026-12-01",
            "end_date": "2026-12-26",
            "playoff_structure": {
                "format": "3-Match Test Series",
                "series_score": "Level 1-1 (Demo)",
            },
            "standings": [
                ("India XI", 2, 1, 1, 0, 0, 0, 12, 1210, 320.0, 1180, 315.0, ["W", "L"]),
                ("England XI", 2, 1, 1, 0, 0, 0, 12, 1180, 315.0, 1210, 320.0, ["L", "W"]),
            ],
        },
        {
            "id": "hundred-demo-2026",
            "name": "The Hundred Showcase 2026",
            "short_name": "The Hundred",
            "season": "2026",
            "format": "HUNDRED",
            "category": "franchise",
            "status": "upcoming",
            "description": "100-ball format showcase using 5-ball sets, 20-ball bowler cap, and consecutive set eligibility.",
            "start_date": "2026-12-22",
            "end_date": "2026-12-28",
            "playoff_structure": {
                "format": "Single Showcase Match",
            },
            "standings": [
                ("London Spirit XI", 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0, 0.0, []),
                ("Oval Invincibles XI", 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0, 0.0, []),
            ],
        },
    ]

    for comp in competitions:
        if db.get(Competition, comp["id"]) is None:
            fmt_cfg = get_format_config(comp["format"]).to_dict()
            db.add(
                Competition(
                    id=comp["id"],
                    name=comp["name"],
                    short_name=comp["short_name"],
                    season=comp["season"],
                    format=comp["format"],
                    category=comp["category"],
                    status=comp["status"],
                    data_source="demo_simulation",
                    description=comp["description"],
                    format_config=fmt_cfg,
                    playoff_structure=comp["playoff_structure"],
                    start_date=comp["start_date"],
                    end_date=comp["end_date"],
                )
            )
            db.flush()
        for row in comp["standings"]:
            t_name, p, w, l_, t_, d_, nr, pts, rf, of, ra, oa, form = row
            existing_st = db.scalar(
                select(TournamentStanding).where(
                    TournamentStanding.competition_id == comp["id"],
                    TournamentStanding.team_name == t_name,
                )
            )
            if existing_st is None:
                db.add(
                    TournamentStanding(
                        competition_id=comp["id"],
                        group_name="Table",
                        team_name=t_name,
                        played=p,
                        won=w,
                        lost=l_,
                        tied=t_,
                        drawn=d_,
                        no_result=nr,
                        points=pts,
                        net_run_rate=calculate_nrr(rf, of, ra, oa),
                        runs_for=rf,
                        overs_for=of,
                        runs_against=ra,
                        overs_against=oa,
                        form_last5=form,
                    )
                )
    db.flush()

    # 6. Persistent always-live T20 demo match (existing ID preserved)
    demo_id = settings.demo_match_id
    # Preserve partial scorecards from older seeds without advertising extra live games.
    db.execute(
        update(Match)
        .where(Match.status == "live", Match.id != demo_id)
        .values(status="innings_break")
    )
    demo_match = db.get(Match, demo_id)
    if demo_match is None:
        demo_match = Match(
            id=demo_id,
            competition_id="kpl-t20-2026",
            name="India XI vs Australia XI — 1st T20I",
            match_number="Match 1",
            match_date="2026-12-21",
            series_name="Krikbuzz Premier Series 2026",
            venue="Wankhede Stadium, Mumbai",
            format="T20",
            category="international",
            data_source="demo_simulation",
            format_config=get_format_config("T20", overs_per_innings=settings.match_overs_per_innings).to_dict(),
            team_a="India XI",
            team_b="Australia XI",
            toss_winner="India XI",
            toss_decision="bat",
            result_text=None,
            status="live",
            current_innings=1,
            current_cycle=1,
            overs_per_innings=settings.match_overs_per_innings,
            last_seq=0,
        )
        db.add(demo_match)
        db.flush()
        db.add(
            Innings(
                match_id=demo_id,
                cycle=1,
                innings_number=1,
                batting_team=demo_match.team_a,
                bowling_team=demo_match.team_b,
                total_runs=0,
                wickets=0,
                legal_balls=0,
                target=None,
                status="in_progress",
            )
        )
        logger.info("Seeded demo match", extra={"fields": {"match_id": demo_id}})
    else:
        if demo_match.status in {"innings_break", "upcoming"}:
            demo_match.status = "live"
        if demo_match.name == "Krikbuzz Premier T20 — Live Demo":
            demo_match.name = "India XI vs Australia XI — 1st T20I"
        if not demo_match.competition_id:
            demo_match.competition_id = "kpl-t20-2026"
        if not demo_match.data_source:
            demo_match.data_source = "demo_simulation"
        if not demo_match.format_config:
            demo_match.format_config = get_format_config(
                demo_match.format, overs_per_innings=demo_match.overs_per_innings
            ).to_dict()
        active = db.scalar(
            select(Innings).where(
                Innings.match_id == demo_id,
                Innings.cycle == demo_match.current_cycle,
                Innings.innings_number == demo_match.current_innings,
            )
        )
        if active is None:
            batting = demo_match.team_a if demo_match.current_innings == 1 else demo_match.team_b
            bowling = demo_match.team_b if demo_match.current_innings == 1 else demo_match.team_a
            db.add(
                Innings(
                    match_id=demo_id,
                    cycle=demo_match.current_cycle,
                    innings_number=demo_match.current_innings,
                    batting_team=batting,
                    bowling_team=bowling,
                    total_runs=0,
                    wickets=0,
                    legal_balls=0,
                    target=None,
                    status="in_progress",
                )
            )

    # 7. Secondary upcoming T20 match (existing ID preserved)
    second_id = "eng-sa-t20"
    m2 = db.get(Match, second_id)
    if m2 is None:
        m2 = Match(
            id=second_id,
            competition_id="kpl-t20-2026",
            name="England XI vs South Africa XI — 2nd T20I",
            match_number="Match 2",
            match_date="2026-12-22",
            series_name="Krikbuzz Premier Series 2026",
            venue="M. Chinnaswamy Stadium, Bengaluru",
            format="T20",
            category="international",
            data_source="demo_simulation",
            format_config=get_format_config("T20", overs_per_innings=settings.match_overs_per_innings).to_dict(),
            team_a="England XI",
            team_b="South Africa XI",
            toss_winner="England XI",
            toss_decision="bowl",
            result_text="Upcoming · Toss completed",
            status="upcoming",
            current_innings=1,
            current_cycle=1,
            overs_per_innings=settings.match_overs_per_innings,
            last_seq=0,
        )
        db.add(m2)
        db.flush()
        db.add(
            Innings(
                match_id=second_id,
                cycle=1,
                innings_number=1,
                batting_team=m2.team_b,
                bowling_team=m2.team_a,
                total_runs=0,
                wickets=0,
                legal_balls=0,
                target=None,
                status="in_progress",
            )
        )
    elif not m2.competition_id:
        m2.competition_id = "kpl-t20-2026"

    # 8. Live Test Match (3 innings active, Day 3 Session 2 — showcases multi-innings!)
    test_id = "ind-eng-test"
    if db.get(Match, test_id) is None:
        tm = Match(
            id=test_id,
            competition_id="test-trophy-2026",
            name="India XI vs England XI — 3rd Test",
            match_number="3rd Test",
            match_date="2026-12-19",
            series_name="Krikbuzz Test Championship 2026",
            venue="Lord's Cricket Ground, London",
            format="TEST",
            category="international",
            data_source="demo_simulation",
            format_config=get_format_config("TEST").to_dict(),
            team_a="India XI",
            team_b="England XI",
            toss_winner="India XI",
            toss_decision="bat",
            status="innings_break",
            current_innings=3,
            current_cycle=1,
            overs_per_innings=90,
            max_days=5,
            current_day=3,
            current_session=2,
            weather_note="Partly cloudy · Demo Simulation",
            last_seq=0,
        )
        db.add(tm)
        db.flush()

        t_inn1 = Innings(
            match_id=test_id, cycle=1, innings_number=1, batting_team="India XI", bowling_team="England XI",
            is_declared=True, day_number=2, session_number=1, status="declared"
        )
        t_inn2 = Innings(
            match_id=test_id, cycle=1, innings_number=2, batting_team="England XI", bowling_team="India XI",
            day_number=2, session_number=3, status="completed"
        )
        t_inn3 = Innings(
            match_id=test_id, cycle=1, innings_number=3, batting_team="India XI", bowling_team="England XI",
            day_number=3, session_number=2, status="in_progress"
        )
        db.add_all([t_inn1, t_inn2, t_inn3])
        db.flush()

        s = _seed_balls_for_innings(
            db, match=tm, innings=t_inn1, seq_start=0,
            deliveries=[
                (4, 0, None, False, None, "R. Sharma", "S. Gill", "J. Archer"),
                (0, 0, None, False, None, "R. Sharma", "S. Gill", "J. Archer"),
                (6, 0, None, False, None, "R. Sharma", "S. Gill", "J. Archer"),
                (4, 0, None, False, None, "R. Sharma", "S. Gill", "J. Archer"),
                (1, 0, None, False, None, "R. Sharma", "S. Gill", "J. Archer"),
                (4, 0, None, False, None, "S. Gill", "R. Sharma", "J. Archer"),
                (4, 0, None, False, None, "V. Kohli", "R. Sharma", "M. Wood"),
                (0, 0, None, True, "caught", "R. Sharma", "V. Kohli", "M. Wood"),
                (2, 0, None, False, None, "V. Kohli", "R. Pant", "M. Wood"),
                (6, 0, None, False, None, "R. Pant", "V. Kohli", "A. Rashid"),
                (4, 0, None, False, None, "R. Pant", "V. Kohli", "A. Rashid"),
                (1, 0, None, False, None, "V. Kohli", "R. Pant", "A. Rashid"),
            ],
        )
        s = _seed_balls_for_innings(
            db, match=tm, innings=t_inn2, seq_start=s,
            deliveries=[
                (4, 0, None, False, None, "P. Salt", "J. Buttler", "J. Bumrah"),
                (0, 0, None, True, "bowled", "P. Salt", "J. Buttler", "J. Bumrah"),
                (2, 0, None, False, None, "H. Brook", "J. Buttler", "J. Bumrah"),
                (4, 0, None, False, None, "J. Buttler", "H. Brook", "M. Siraj"),
                (0, 0, None, True, "lbw", "J. Buttler", "H. Brook", "M. Siraj"),
                (6, 0, None, False, None, "B. Stokes", "H. Brook", "R. Jadeja"),
                (1, 0, None, False, None, "B. Stokes", "H. Brook", "R. Jadeja"),
                (0, 1, "leg_bye", False, None, "H. Brook", "B. Stokes", "R. Jadeja"),
                (4, 0, None, False, None, "H. Brook", "B. Stokes", "R. Jadeja"),
                (0, 0, None, True, "run_out", "B. Stokes", "H. Brook", "R. Jadeja"),
            ],
        )
        _seed_balls_for_innings(
            db, match=tm, innings=t_inn3, seq_start=s,
            deliveries=[
                (1, 0, None, False, None, "R. Sharma", "S. Gill", "J. Archer"),
                (4, 0, None, False, None, "S. Gill", "R. Sharma", "J. Archer"),
                (0, 0, None, False, None, "S. Gill", "R. Sharma", "J. Archer"),
                (2, 0, None, False, None, "S. Gill", "R. Sharma", "J. Archer"),
                (4, 0, None, False, None, "R. Sharma", "S. Gill", "B. Stokes"),
                (0, 0, None, False, None, "R. Sharma", "S. Gill", "B. Stokes"),
            ],
        )
        # Set realistic Test scores while keeping real ball rows for analytics/scorecard
        t_inn1.total_runs = 342
        t_inn1.wickets = 7
        t_inn1.legal_balls = 540
        t_inn2.total_runs = 268
        t_inn2.wickets = 10
        t_inn2.legal_balls = 468
        t_inn3.total_runs = 64
        t_inn3.wickets = 1
        t_inn3.legal_balls = 96

    # 9. Live ODI Match with rain/DLS context
    odi_id = "aus-nz-odi"
    if db.get(Match, odi_id) is None:
        om = Match(
            id=odi_id,
            competition_id="kpl-t20-2026",
            name="Australia XI vs New Zealand XI — 1st ODI",
            match_number="1st ODI",
            match_date="2026-12-21",
            series_name="Trans-Tasman ODI Showcase (Demo)",
            venue="MCG, Melbourne",
            format="ODI",
            category="international",
            data_source="demo_simulation",
            format_config=get_format_config("ODI").to_dict(),
            team_a="Australia XI",
            team_b="New Zealand XI",
            toss_winner="Australia XI",
            toss_decision="bat",
            status="innings_break",
            current_innings=2,
            current_cycle=1,
            overs_per_innings=40,
            dls_applied=True,
            revised_overs=40,
            revised_target=212,
            weather_note="Rain delay — reduced to 40 overs (DLS estimate)",
            last_seq=0,
        )
        db.add(om)
        db.flush()
        db.add(
            MatchInterruption(
                match_id=odi_id,
                interruption_type="dls",
                overs_lost=10.0,
                revised_overs=40,
                revised_target=212,
                note="Rain interruption reduced the chase to 40 overs. Simplified DLS target set to 212.",
                is_active=False,
            )
        )
        o1 = Innings(
            match_id=odi_id, cycle=1, innings_number=1, batting_team="Australia XI", bowling_team="New Zealand XI",
            status="completed", max_balls=300
        )
        o2 = Innings(
            match_id=odi_id, cycle=1, innings_number=2, batting_team="New Zealand XI", bowling_team="Australia XI",
            target=212, max_balls=240, status="in_progress"
        )
        db.add_all([o1, o2])
        db.flush()
        s = _seed_balls_for_innings(
            db, match=om, innings=o1, seq_start=0,
            deliveries=[
                (4, 0, None, False, None, "T. Head", "D. Warner", "T. Boult"),
                (6, 0, None, False, None, "T. Head", "D. Warner", "T. Boult"),
                (1, 0, None, False, None, "T. Head", "D. Warner", "T. Boult"),
                (0, 1, "wide", False, None, "D. Warner", "T. Head", "T. Boult"),
                (4, 0, None, False, None, "D. Warner", "T. Head", "M. Henry"),
                (0, 0, None, True, "caught", "D. Warner", "T. Head", "M. Henry"),
            ],
        )
        _seed_balls_for_innings(
            db, match=om, innings=o2, seq_start=s,
            deliveries=[
                (1, 0, None, False, None, "D. Conway", "R. Ravindra", "M. Starc"),
                (4, 0, None, False, None, "R. Ravindra", "D. Conway", "M. Starc"),
                (2, 0, None, False, None, "R. Ravindra", "D. Conway", "M. Starc"),
                (0, 0, None, False, None, "R. Ravindra", "D. Conway", "P. Cummins"),
                (4, 0, None, False, None, "R. Ravindra", "D. Conway", "P. Cummins"),
                (6, 0, None, False, None, "R. Ravindra", "D. Conway", "P. Cummins"),
            ],
        )
        o1.total_runs, o1.wickets, o1.legal_balls = 246, 8, 300
        o2.total_runs, o2.wickets, o2.legal_balls = 112, 2, 120

    # 10. Upcoming The Hundred Match (5-ball sets)
    hundred_id = "hundred-m1"
    if db.get(Match, hundred_id) is None:
        hm = Match(
            id=hundred_id,
            competition_id="hundred-demo-2026",
            name="London Spirit XI vs Oval Invincibles XI — Match 4",
            match_number="Match 4",
            match_date="2026-12-22",
            series_name="The Hundred Showcase 2026",
            venue="The Oval, London",
            format="HUNDRED",
            category="franchise",
            data_source="demo_simulation",
            format_config=get_format_config("HUNDRED").to_dict(),
            team_a="London Spirit XI",
            team_b="Oval Invincibles XI",
            result_text="Upcoming · 100 balls per side (5-ball sets)",
            status="upcoming",
            current_innings=1,
            current_cycle=1,
            overs_per_innings=20,
            last_seq=0,
        )
        db.add(hm)
        db.flush()
        db.add(
            Innings(
                match_id=hundred_id,
                cycle=1,
                innings_number=1,
                batting_team=hm.team_a,
                bowling_team=hm.team_b,
                max_balls=100,
                status="in_progress",
            )
        )

    # 11. Completed Historical Demo Match
    comp_id = "ind-sa-completed"
    if db.get(Match, comp_id) is None:
        cm = Match(
            id=comp_id,
            competition_id="kpl-t20-2026",
            name="India XI vs South Africa XI — Showcase Final",
            match_number="Final",
            match_date="2026-12-18",
            series_name="Krikbuzz Premier Series 2026",
            venue="Narendra Modi Stadium, Ahmedabad",
            format="T20",
            category="international",
            data_source="historical",
            format_config=get_format_config("T20").to_dict(),
            team_a="India XI",
            team_b="South Africa XI",
            toss_winner="India XI",
            toss_decision="bat",
            winner_team="India XI",
            result_type="win_by_runs",
            result_text="India XI won by 14 runs (Historical Demo Record)",
            player_of_match_id="ind-kohli",
            player_of_match_name="V. Kohli",
            status="completed",
            current_innings=2,
            current_cycle=1,
            overs_per_innings=20,
            last_seq=0,
        )
        db.add(cm)
        db.flush()
        c1 = Innings(
            match_id=comp_id, cycle=1, innings_number=1, batting_team="India XI", bowling_team="South Africa XI",
            status="completed", max_balls=120
        )
        c2 = Innings(
            match_id=comp_id, cycle=1, innings_number=2, batting_team="South Africa XI", bowling_team="India XI",
            target=185, status="completed", max_balls=120
        )
        db.add_all([c1, c2])
        db.flush()
        s = _seed_balls_for_innings(
            db, match=cm, innings=c1, seq_start=0,
            deliveries=[
                (4, 0, None, False, None, "V. Kohli", "R. Sharma", "K. Rabada"),
                (6, 0, None, False, None, "V. Kohli", "R. Sharma", "K. Rabada"),
                (2, 0, None, False, None, "V. Kohli", "R. Sharma", "A. Nortje"),
                (4, 0, None, False, None, "S. Yadav", "V. Kohli", "A. Nortje"),
                (6, 0, None, False, None, "S. Yadav", "V. Kohli", "K. Maharaj"),
                (1, 0, None, False, None, "H. Pandya", "V. Kohli", "K. Maharaj"),
            ],
        )
        _seed_balls_for_innings(
            db, match=cm, innings=c2, seq_start=s,
            deliveries=[
                (4, 0, None, False, None, "Q. de Kock", "A. Markram", "J. Bumrah"),
                (0, 0, None, True, "bowled", "Q. de Kock", "A. Markram", "J. Bumrah"),
                (6, 0, None, False, None, "H. Klaasen", "A. Markram", "A. Singh"),
                (4, 0, None, False, None, "D. Miller", "H. Klaasen", "A. Singh"),
                (0, 0, None, True, "caught", "H. Klaasen", "D. Miller", "J. Bumrah"),
                (1, 0, None, False, None, "D. Miller", "T. Stubbs", "J. Bumrah"),
            ],
        )
        c1.total_runs, c1.wickets, c1.legal_balls = 184, 5, 120
        c2.total_runs, c2.wickets, c2.legal_balls = 170, 8, 120

    db.commit()
